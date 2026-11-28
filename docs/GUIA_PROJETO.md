# Fazenda Digital — guia do projeto

## O que é

A Fazenda Digital reúne um sistema de gestão agropecuária (ERP) e um módulo de visão computacional (CV) para observar bovinos em vídeo. O CV recebe uma janela do simulador Godot, um arquivo ou um fluxo RTSP; detecta bovinos, associa detecções entre quadros e pode gerar eventos de passagem, ocupação por região e alertas. O ERP é o destino planejado dos eventos e consultas por fazenda. **As demonstrações e os testes públicos ainda não constituem homologação em fazenda.**

```text
simulador / vídeo / câmera → detector → rastreador → regras de área e acesso
                                                ↓
                             JSON/JSONL, vídeo anotado e fila HTTP
                                                ↓
                                 API do ERP e consultas por fazenda
```

## Por onde começar

| Interesse | Local |
| --- | --- |
| Executar o CV, conhecer as opções de entrada e a saída JSON | [README do módulo CV](../README.md) |
| Preparar o modelo YOLO11l e seus termos de uso | `cv-monitoring-occupancy-evaluation/docs/YOLO11_APP.md` (checkout local experimental) |
| Entender regiões, ocupação e eventos | `cv-monitoring-occupancy-evaluation/docs/OCUPACAO.md` (checkout local experimental) e `cv-monitoring-occupancy-evaluation/docs/CONTRATO_EVENTOS_V2.md` (checkout local experimental) |
| Integrar CV e ERP | `cv-monitoring-occupancy-evaluation/docs/INTEGRACAO_BACKEND.md` (checkout local experimental) e [estado do ERP](https://github.com/Luiz451/PIEC2_Project) |
| Conferir resultados e limites | [Relatório técnico de CV](RELATORIO_CV.md) |

## Execução básica do CV

Para a versão publicada na `main`, use Python 3.12 e siga a instalação do [README do módulo](../README.md). O modelo YOLO11l aparece no checkout local experimental `cv-monitoring-occupancy-evaluation`. O exemplo abaixo pertence à worktree experimental e requer suas alterações locais; não é um comando da `main` remota:

```bash
cd cv-monitoring-occupancy-evaluation
.venv-yolo/bin/fazenda-cv \
  --source /caminho/para/video.mp4 \
  --source-id camera-1 \
  --model-card configs/models/mootrack360-yolo11l.toml \
  --tracker bytetrack \
  --events artifacts/eventos.jsonl \
  --annotated artifacts/video-anotado.mp4
```

O peso `best.pt` não acompanha o código; o cartão do modelo verifica sua presença e SHA-256. No checkout experimental, instale as dependências e prepare o peso pelo arquivo `docs/YOLO11_APP.md` da mesma worktree. A câmera, o identificador, as regiões e a linha de passagem precisam de configuração própria. Para o simulador Godot, use `--simulator` como descrito no README do módulo; a detecção por cor do simulador não é o detector de bovinos reais.

## Organização do trabalho

- `cv-monitoring-occupancy-evaluation/`: worktree experimental mais recente, com código e documentação de detecção, ocupação, passagens e integração. Esta pasta é uma worktree local; o exemplo experimental não está na `main` remota.
- `cv-monitoring/`: checkout da base histórica do pipeline e dos testes iniciais.
- `cv-monitoring-detectors/`: comparação de detectores e validações com rótulos públicos, incluindo o replay MooTrack360.
- `fazenda-digital-erp/`: backend de eventos e consultas; verifique branch e implantação antes de presumir disponibilidade da API.
- Outras pastas `cv-monitoring-*`: worktrees de issues, benchmarks e apresentações; não representam versões independentes do produto.

## Estado atual e próximos passos

O pipeline local, os contratos de evento e replays reproduzíveis existem. A qualificação continua por cenário: algumas regiões em vídeo público atingiram metas locais, enquanto contagem geral, persistência de todos os indivíduos, cruzamentos e alertas ainda falharam em avaliações relevantes. A integração HTTP foi demonstrada com receptor local; disponibilidade do backend hospedado deve ser confirmada separadamente. Para avançar, obter filmagens e rótulos independentes da própria fazenda, revisar erros por câmera, treinar ou ajustar um modelo com divisão de dados adequada, medir latência no hardware alvo e validar eventos ponta a ponta. Veja resultados, critérios e prioridades no [relatório técnico](RELATORIO_CV.md).
