# Avaliação contínua de 30 minutos — #44

O ensaio de dois segundos da #42 é somente diagnóstico. Não satisfaz o aceite de duração e movimentação desta entrega. A avaliação longa usa vídeos completos com GT por quadro do [Cow Tracking](https://github.com/meiqing-wang/Cow-TrackingbyClassification), distribuídos pelo [ETH Zurich](https://doi.org/10.3929/ethz-c-000796658).

## Material e sequência

O pacote oficial `tracking.tar.gz` tem 8.263.032.538 bytes e MD5 `7aab872f1117aa46317b370b7f53b91d`, consultados na API do acervo. Condição de uso: In Copyright — Non-Commercial Use Permitted, conforme metadados DataCite do DOI. Os arquivos ficam fora do Git.

Os autores descrevem video3 como diurno de 30min01s, 11 animais e 12 reaparições, e video4 como noturno de 30min, 11 animais e 10 reaparições. Esses números são metadados dos autores, não resultados do nosso CV. A atividade será conferida com GT, deslocamento, reaparições e imagens de revisão ao longo de toda a gravação. Não se selecionam apenas intervalos fáceis.

Video1 é material de desenvolvimento e não entra no resultado reservado desta avaliação. O perfil de teste é fixado pelo model card MooTrack360 YOLO11l: entrada 800, confiança 0,25, NMS 0,70, máximo 100 detecções e quadro completo. Os parâmetros vêm do model card e da qualificação independente em 8-Calves; não há busca de parâmetros nos vídeos reservados. O perfil e os hashes do modelo e do card ficam em `frozen_configuration.json`; retomadas recusam qualquer alteração. Uma comparação com recortes exigirá estudo separado.

## Execução

```bash
PYTHONPATH=src .venv/bin/python -u scripts/run_long_cattle_job.py \
  --archive ../cv-monitoring/datasets/cow_tracking/downloads/tracking.tar.gz \
  --data ../cv-monitoring/datasets/cow_tracking/extracted \
  --model-card configs/models/mootrack360-yolo11l.toml \
  --output artifacts/long44-yolo11l
```

Ajuste os caminhos ao checkout com os dados. O download usa blocos HTTP de 16 MiB, verifica `Content-Range`, retoma bytes já recebidos e respeita espera de retentativa. O MD5 do pacote completo é obrigatório antes do relatório final. Quando a extração integral já existe, ela é reutilizada sem descompactar novamente; se não existir, o arquivo é extraído com validação de membros e arquivos `.part`. O relatório final só aparece depois da verificação do pacote e da execução dos dois vídeos.

O worker processa **todos os quadros decodificados**, sem looping, interpolação ou amostragem para inflar a duração. A coluna de classe dos rótulos YOLO significa ID do bovino, não classe COCO. Ausência de arquivo de rótulo falha; arquivo vazio é um quadro negativo válido. A sequência de rótulos deve começar em zero e não pode ter lacunas.

O avaliador usa a cobertura dos rótulos, confirma o EOF real, guarda timestamps crescentes de cada quadro e calcula a duração a partir desses timestamps. Não usa somente `frame_count/FPS` para declarar 30 minutos. Ao retomar, reconstrói a posição por decodificação sequencial, evitando deslocamento de quadros em arquivos VFR.

## Persistência e resultados

Cada vídeo tem SQLite próprio com metadados imutáveis e observações por quadro. Commits a cada 100 quadros permitem retomar sem duplicar contagens; quadros do lote não confirmado podem ser inferidos novamente. Alterações no vídeo, rótulos, detector, parâmetros ou código invalidam o checkpoint. A permanência global atravessa fronteiras de minutos; não reinicia artificialmente a aquisição a cada minuto.

A pasta `artifacts/long44-yolo11l` contém:

- `job.json`: estado global, sem declarar aprovação antes de concluir os dois vídeos e conferir o pacote.
- `download.json` e `download.log`: origem, integridade e progresso/retentativas.
- `frozen_configuration.json`: configuração e proveniência imutáveis do detector escolhido previamente.
- `video3.sqlite3` / `video4.sqlite3`: rótulos, caixas atuais, correspondências e timestamp de cada quadro.
- `video3.progress.json` / `video4.progress.json`: quantidade confirmada e tempo de vídeo analisado.
- `video3.summary.json` / `video4.summary.json`: TP/FP/FN, revocação, precisão, permanência global, por minuto e por ID, reaparições, movimento em pixels e maior sequência de perdas.
- `video3_scene_review/` / `video4_scene_review/`: quadros originais de 0, 5, 10, 15, 20, 25 e 29min59s para revisão visual de atividade.

```bash
PYTHONPATH=src .venv/bin/python scripts/long_evaluation_status.py \
  artifacts/long44-yolo11l \
  --archive ../cv-monitoring/datasets/cow_tracking/downloads/tracking.tar.gz
```

O comando de status é somente leitura. O ensaio do YOLO11l em CPU a 800px pode levar várias horas para cada vídeo; não significa processar em tempo real nem alcançar 30 FPS. O conjunto ETH declara uso não comercial permitido nos metadados consultados e o checkpoint MooTrack360 declara CC BY-NC-SA 4.0; distribuição comercial requer revisão própria, inclusive da licença Ultralytics/AGPL-3.0.

## Critérios e testes

As definições de pareamento IoU 0,5 e permanência seguem BATERIA_DETECCAO.md. Nenhuma caixa é carregada para pontuar um quadro sem inferência atual. `global_targets_met` exige todo o vídeo, pelo menos 1.800 s reais analisados, revocação >=60% e permanência global >=70%. `target_met` exige adicionalmente permanência >=70% de **cada** ID adquirido e mensurável. Uma aquisição só no último quadro não é prova de permanência. A precisão e os bovinos nunca adquiridos continuam explícitos.

A atividade dos vídeos e os casos de oclusão precisam de revisão humana dos artefatos. O estado final automatizado é `completed_requires_scene_review`, e não homologação do CV em campo. Se a métrica falhar, não se ajusta usando o mesmo vídeo para depois chamá-lo de teste reservado.

Testes unitários verificam parser de IDs, duplicatas, rejeição de vídeo curto/rótulo ausente, retomada equivalente à execução contínua, ausência de duplicação, estado temporal atravessando minutos, cabeçalho com contagem exagerada, leitura do arquivo em crescimento e download por intervalo com checksum. Execute `PYTHONPATH=src .venv/bin/pytest -q tests/test_long_evaluation.py`. Esses fixtures sintéticos validam o executor; não contam como os testes reais de 30 minutos.

## Resultado medido — YOLO11l

Execução concluída em 27/11/2026 usando o peso MooTrack360 (`f96c38d37b3e`),
entrada 800, confiança 0,25, NMS 0,70, limite 100, quadro completo e CPU. O pacote
ETH foi verificado antes do relatório (MD5 `7aab872f1117aa46317b370b7f53b91d`).
Vídeo 3 contém 27.030/27.030 quadros (1.801,52 s); vídeo 4, 22.512/22.512
(1.800,50 s). Não houve amostragem e os checkpoints atingiram EOF confirmado.

| Vídeo | Recall | Precisão | Retenção global | Retenção consecutiva | Inferência média | Critério completo |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 3 — diurno | 86,0% | 64,4% | 86,4% | 99,42% | 3,25 quadros/s | Não passou |
| 4 — noturno | 95,9% | 72,8% | 96,2% | 99,91% | 2,32 quadros/s | Não passou |

Os dois vídeos superaram os limites globais de recall (60%) e retenção (70%), mas
`target_met` é falso nos dois porque exige pelo menos 70% de retenção para cada
animal adquirido: no vídeo 3 o ID 0 ficou em 15,9%; no vídeo 4 o ID 4 ficou em
6,7%. Há também muitos falsos positivos (87.454 diurnos; 47.823 noturnos), refletidos
na precisão. O resultado mostra boa cobertura global, mas ainda não satisfaz o
critério rigoroso de retenção de todos os IDs nem está homologado para contagem de
acesso/ordenha. A métrica de retenção aqui mede detecção alinhada
ao ID do GT por IoU >=0,5; não mede a identidade gerada pelo ByteTrack.

Revisamos visualmente amostras sem desenho de caixas em 0 s, 900 s e 1.799 s nos
dois vídeos. As sete imagens por vídeo permanecem disponíveis nas pastas
`video3_scene_review/` e `video4_scene_review/`. Esta revisão confirma que as imagens
representam as cenas esperadas e contêm bovinos, mas não substitui vídeo da própria
fazenda. A saída final conserva o status `completed_requires_scene_review` para que
a revisão visual detalhada dos artefatos possa ser feita antes de homologação.
