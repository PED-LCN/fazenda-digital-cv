# Decisões de trabalho da Fazenda Digital CV

## Uma base de código

A [PR #47](https://github.com/PED-LCN/fazenda-digital-cv/pull/47) consolidou o pipeline, os eventos e as ferramentas de avaliação na `main`. Faça mudanças em branches curtas a partir dessa base. Use perfis, configurações e scripts versionados para repetir experimentos com o mesmo código. Acompanhe o trabalho restante nas [issues](https://github.com/PED-LCN/fazenda-digital-cv/issues).

## Contrato entre CV e ERP

O CLI preserva a saída de passagens v1. Para o ERP, grave eventos v2 na fila SQLite e use o publicador HTTP em processo separado. A identidade de uma trilha é limitada à fonte e à sessão. Consulte o [contrato](CONTRATO_EVENTOS_V2.md) e o [guia do webhook](WEBHOOK.md). A transmissão de vídeo para o navegador é uma entrega própria e ainda está fora da base consolidada.

## Evolução e evidência

Ferramentas e resultados experimentais podem evoluir na `main` com revisão e checks aprovados. Registre no [relatório](RELATORIO_CV.md) o commit, os dados, a configuração, as métricas e as limitações, preservando os resultados anteriores com seus protocolos. Ensaios sintéticos verificam o fluxo de software. Para medir desempenho na fazenda, use gravações rotuladas e separadas do ajuste, conforme o [protocolo de validação](VALIDACAO.md).
