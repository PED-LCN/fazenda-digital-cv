# Entrega de eventos por webhook — issue #8

A fila SQLite guarda eventos v2 antes de enviá-los. O publicador roda em processo separado da inferência: a indisponibilidade do receptor não bloqueia a análise. Use um único publicador por banco. A entrega é pelo menos uma vez: se houver queda depois do POST e antes da confirmação local, o receptor pode receber novamente o mesmo evento e deve deduplicar por `event_id`. `Idempotency-Key` contém esse identificador.

```bash
export CV_WEBHOOK_URL=https://fazenda-digital-api.onrender.com/api/v1/cv/events
export CV_WEBHOOK_TOKEN='<token configurado no servidor do ERP>'
python -m fazenda_cv.webhook --database artifacts/outbox.sqlite \
  --import-jsonl artifacts/eventos-v2.jsonl --once
# Para continuar retentativas e recuperar eventos após reinício:
python -m fazenda_cv.webhook --database artifacts/outbox.sqlite
```

Respostas 2xx confirmam entrega. Falhas HTTP, timeout e rede retentam após 2, 4, 8 segundos até o limite de 300 segundos. Não há descarte automático; erros 4xx também permanecem pendentes para corrigir URL/autenticação. O payload e ID persistem entre tentativas. Importações repetidas não duplicam eventos; reutilizar ID com payload diferente é rejeitado. O log imprime somente o número de confirmações.

Protocolo automatizado: `PYTHONPATH=src .venv/bin/pytest -q tests/test_webhook.py`. Um receptor HTTP local responde 503 e depois 200; o teste recria a fila, confirma espera, reenvio com ID/payload iguais, autenticação e ausência de novo envio após confirmação. Teste adicional rejeita conflitos de payload e versão v1.

O publicador usa por padrão o endpoint do ERP acima; `CV_WEBHOOK_URL` pode sobrescrevê-lo para homologação/local. No destino ERP, o programa interrompe antes de tentar enviar quando `CV_WEBHOOK_TOKEN` está ausente. O token deve ser o mesmo configurado no serviço do backend e nunca deve ser gravado no Git.

**Estado de conectividade:** o contrato do CV corresponde ao controlador de ingestão no checkout local do ERP, mas esse controlador não existe no branch `main` atualmente inspecionado. Portanto, a URL está pronta do lado do CV, porém o serviço hospedado só aceitará os eventos depois que o backend incorporar e publicar a rota. A saída v2 é coberta por testes contra um receptor local; a disponibilidade e o token do serviço hospedado ainda precisam ser verificados com credencial válida. Não envie eventos de demonstração ao banco de produção: use uma câmera/fazenda e um acesso reais já cadastrados.

Os eventos recebidos são persistidos primeiro como eventos CV. Para aparecerem em consultas por fazenda, o backend precisa vincular `source_id` a `fazenda_id` e o painel precisa consultar o endpoint de resumo com autorização da sessão de usuário. Ver [INTEGRACAO_BACKEND.md](INTEGRACAO_BACKEND.md) para o checklist específico do backend, sem alterações feitas por este repositório.
