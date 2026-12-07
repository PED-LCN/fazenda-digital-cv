# Consolidação de curto prazo: CV, backend e YOLO11

## Estado validado localmente

### CV → backend

O CV publica eventos v2 em `POST /api/v1/cv/events`, com `Authorization: Bearer <CV_WEBHOOK_TOKEN>` e `Idempotency-Key` igual ao `event_id`. O backend confirma a recepção com `201`, repetição idempotente com `200` e conflito de mesmo ID com conteúdo diferente com `409`. A outbox do CV retenta erros transitórios e preserva falhas permanentes para consulta/reenvio.

A regra operacional fica por fazenda e sessão. O painel/cliente chama `POST /api/v1/cv/fazendas/{farmId}/etapas` com `Authorization: Bearer <CV_REPORT_TOKEN>` e JSON contendo `session_id`, `access_id` e `action`:

* `start-entry`: começa etapa que espera passagens `in`;
* `start-exit`: começa etapa que espera passagens `out`;
* `close`: encerra a etapa, compara eventos de passagem esperados com animais cadastrados ativos e cria aviso informativo se houver diferença.

Passagem no sentido oposto durante etapa ativa cria alerta `wrong_direction` de severidade `warning`. Divergência ao encerrar cria `count_mismatch` de severidade `info`, recomendando contagem manual. O total esperado exclui animais com status `vendido` ou `morto`. As tabelas de etapa e alertas são criadas pela migração V6.

### Testes executados

* Backend, `bash mvnw -q -Dtest=CvEventHttpTest test`: **3 testes aprovados**, incluindo sucesso, contagem divergente e passagem contra o fluxo. Requer execução com permissão de loopback, pois o teste inicia Tomcat HTTP local.
* CV, `PYTHONPATH=src ../cv-monitoring-detectors/.venv/bin/pytest -q tests/test_webhook.py tests/test_integration_events.py`: **10 testes aprovados**, incluindo envio, persistência da outbox e conversão de eventos.
* Avaliação YOLO11 de uma hora completa: **concluída**, cobertura do último quadro anotado verificada e métricas recalculadas independentemente das observações com resultado idêntico.

Essas verificações são locais. Não comprovam que a V6 foi implantada nem que o backend hospedado tenha as credenciais e configuração necessárias.

## Avaliação quantitativa do YOLO11

Vídeo oficial de teste do MooTrack360, modelo YOLO11l congelado, 800 px, confiança 0,25, IoU de NMS 0,7, amostragem a aproximadamente 1 quadro por segundo, IoU de avaliação 0,5 e escala de coordenadas `960/1472`.

| Métrica | Resultado |
|---|---:|
| Quadros decodificados / último quadro GT | 53.920 / 53.920 |
| Quadros amostrados | 3.596 |
| Caixas de referência / previstas | 23.360 / 23.724 |
| Verdadeiros positivos | 21.725 |
| Falsos positivos / falsos negativos | 1.999 / 1.635 |
| Precisão | 91,57% |
| Revocação | 93,00% |
| MAE de ocupação | 0,179 animais por quadro amostrado |
| Viés de ocupação | +0,101 animais por quadro amostrado |

O relatório completo, hashes e parâmetros estão em `artifacts/demos-cv/mootrack360-official/full-hour-yolo11l-1fps/evaluation.json`; observações por quadro em `observations.jsonl`. O peso foi avaliado sob licença **CC BY-NC-SA 4.0**. Verificar as obrigações da licença antes de redistribuir pesos ou incorporar em produto comercial.

## Limites e próximo gate

O vídeo de uma hora é conjunto oficial de avaliação e serve para validação técnica, não para as demonstrações do produto. As métricas são de detecção por caixas e ocupação nos quadros amostrados; não medem desempenho em tempo real, qualidade numa câmera da fazenda nem acurácia de entradas/saídas. Os três cenários de etapa foram exercitados com eventos mockados no backend. Ainda falta validar passagem com vídeo independente e anotações humanas. A publicação de V6 e da configuração de tokens no backend hospedado também requer confirmação de implantação e smoke test remoto autorizado.
