# Fazenda Digital — guia do projeto

O projeto reúne um módulo de visão computacional (CV) e um ERP. O CV lê uma gravação ou câmera RTSP, detecta objetos, acompanha trajetórias e pode gerar passagens, medições de ocupação e alertas de aglomeração. Uma fila SQLite pode entregar eventos ao ERP por HTTP. Os resultados dependem da câmera, do modelo e da configuração; os testes públicos ainda não constituem homologação em fazenda.

```text
arquivo / RTSP / simulador → detector → rastreador → regras de acesso e área
                                                   ↓
                               JSONL / vídeo anotado / fila SQLite
                                                   ↓
                                         webhook → API do ERP
```

## Começar

| Objetivo | Documentação |
| --- | --- |
| Instalar e executar em outra máquina | [Instalação e uso](INSTALACAO_E_USO.md) |
| Conhecer entradas, opções e resultados | [README](../README.md) |
| Configurar áreas e ocupação | [Áreas](AREAS_MONITORAMENTO.md) e [ocupação](OCUPACAO.md) |
| Configurar acessos e passagens | [Passagens por acesso](PASSAGENS_ACESSO.md) |
| Publicar eventos no ERP | [Webhook](WEBHOOK.md) e [contrato v2](CONTRATO_EVENTOS_V2.md) |
| Consultar métricas e limitações | [Relatório técnico](RELATORIO_CV.md) |

A `main` consolidada reúne o pipeline, os scripts de avaliação e as configurações versionadas. Dados, modelos, artefatos gerados e o executável Godot são obtidos separadamente. As referências a experimentos antigos no relatório indicam a origem histórica dos resultados: não é necessário criar worktrees antigas para usar o código da `main`. Alguns experimentos descritos no relatório usaram código ou pesos externos que não fazem parte desta versão.

## Estrutura

- `src/fazenda_cv/`: fontes, detectores, rastreador, regras e publicação.
- `scripts/`: ferramentas de avaliação, comparação e apresentação.
- `configs/`: configurações de benchmark versionadas.
- `docs/`: protocolos, guias e resultados.
- `tests/`: testes automatizados.
- `datasets/`, `models/` e `artifacts/`: diretórios locais sugeridos, não distribuídos no Git.

O ERP é um projeto separado: [PIEC2_Project](https://github.com/Luiz451/PIEC2_Project). Confirme a branch, credenciais, migrações e implantação do seu ambiente antes de depender da API hospedada. O contrato e o webhook foram exercitados com o ERP local; isso não comprova implantação remota nem autorização de usuários por fazenda.
