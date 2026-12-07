# Integração com a API da Fazenda Digital

## O que este repositório já prepara

- Fila SQLite persistente para eventos v2, executada separada da inferência.
- Reenvio com espera crescente, preservação do mesmo `event_id` e header `Idempotency-Key`.
- Falhas transitórias (rede, 408, 425, 429 e 5xx) são retentadas; `Retry-After` é respeitado, limitado a cinco minutos.
- Falhas permanentes (demais 4xx, incluindo 400/401/409) ficam registradas como permanentes na fila e não são reenviadas em loop.
- A saída do processo informa total, entregues, pendentes/em retentativa e lista os IDs/status das falhas permanentes. Ela não imprime token nem payload.
- Destinos fora da máquina local exigem HTTPS e `CV_WEBHOOK_TOKEN`; HTTP fica permitido somente para testes em loopback.
- Bearer token lido de `CV_WEBHOOK_TOKEN`, sem guardar segredo nos arquivos.
- URL padrão `https://fazenda-digital-api.onrender.com/api/v1/cv/events`, sobrescrita por `CV_WEBHOOK_URL`.
- Modos de evento `passage`, `occupancy`, `crowding`, `immobility`, `boundary_exit` e `outside_area`.

O comando de publicação é:

```bash
export CV_WEBHOOK_TOKEN='<mesmo segredo definido no backend>'
python -m fazenda_cv.webhook --database artifacts/eventos.sqlite --once
```

Para manter a fila sendo entregue e retentada, remova `--once`. A inferência cria a fila usando `--outbox`; não há envio à API dentro do loop de vídeo.

## O que falta no servidor publicado

O checkout local do backend tem uma implementação de ingestão nas branches `feat/cv-event-ingestion` e `feat/cv-monitoring-queries`; a segunda contém a primeira e adiciona as consultas por fazenda. O `main` inspecionado (`bca72fe`) não contém `CvEventController` nem a tabela `cv_events`, e as duas branches existem só no checkout local, sem refs correspondentes no `origin`. O caminho menor é publicar/revisar a branch `feat/cv-monitoring-queries` (ela já inclui as duas entregas), então fazer merge em `main`, configurar os segredos/migrações no serviço e redeploy. Nenhum arquivo do backend foi alterado por esta tarefa.

O backend deve:

1. Expor `POST /api/v1/cv/events` com TLS e limitar o corpo a 16 KiB.
2. Exigir `Authorization: Bearer <CV_WEBHOOK_TOKEN>` configurado como segredo do serviço; responder 503 se o segredo não estiver configurado e 401 para token inválido.
3. Validar `schema_version: 2`, `event_id` igual a `Idempotency-Key`, `source_id`, `session_id`, horário RFC 3339, `time_basis` e os campos específicos de cada evento.
4. Persistir o envelope sem perda, usar unicidade por `event_id` e fazer idempotência transacional: 201 em novo evento, 200 no reenvio igual, 409 se o mesmo ID chegar com corpo diferente.
5. Aplicar as migrações da tabela de eventos e do vínculo câmera-fazenda; cadastrar cada `source_id` real para um `fazenda_id`. Sem esse vínculo, gravar não torna o evento visível no resumo da fazenda.
6. Publicar `GET /api/v1/cv/fazendas/{fazendaId}/resumo`, protegido por credencial de relatório no serviço e, no painel, por autorização de usuário/fazenda. Não expor `CV_REPORT_TOKEN` no navegador.
7. Monitorar erros 4xx/5xx e filas pendentes. No cliente, 400/401/409 passam a exigir correção e reenvio explícito após a causa ser resolvida; 408/425/429 e 5xx continuam com retentativa automática.

Eventos marcados como falha permanente continuam armazenados no SQLite para inspeção. Corrija primeiro a causa (por exemplo, token em 401, esquema em 400 ou colisão de idempotência em 409); depois, reenvie explicitamente apenas o evento revisado:

```bash
python -m fazenda_cv.webhook --database artifacts/eventos.sqlite --retry-permanent-event '<event_id>' --once
```

O cliente preserva o payload original; se o conteúdo precisar mudar, gere um evento novo com outro `event_id`. Bancos SQLite existentes recebem as colunas de estado adicionais automaticamente na inicialização.

O checkout local ainda precisa de validação contra o ambiente hospedado depois do merge/deploy, incluindo migrações, segredos, cadastro `cv_camera`, envio de um evento autorizado e conferência do resumo. Em uma checagem sem autenticação, o domínio e a rota não responderam a GET em 45 segundos (27/11/2026); isso não valida o POST nem distingue serviço suspenso, indisponibilidade de rede ou rota não publicada. A documentação detalhada existente no checkout do backend está em `fazenda-digital-erp/docs/integracao-visao.md`.

## Variáveis de operação

```bash
export CV_WEBHOOK_URL='https://fazenda-digital-api.onrender.com/api/v1/cv/events'
export CV_WEBHOOK_TOKEN='<segredo fornecido pelo responsável do backend>'
```

Mantenha a saída de cada fonte identificada por câmera real (`--source-id`) e sessão. `access_id` deve representar o acesso físico configurado, e `area_id` uma região configurada. Não transmita os vídeos de treinamento/demonstração como monitoramento de produção. Replays de validação devem usar uma base de teste no backend.
