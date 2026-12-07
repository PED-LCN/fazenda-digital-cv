# Resultado dos testes com modelos pré-treinados

## O que foi executado

Executei os checkpoints congelados, sem treinamento ou ajuste, em vídeos públicos
que não pertencem às sessões de treino dos modelos. Os arquivos de entrada têm SHA-256
registrado em `configs/demos-academicas/midias.csv`. O processamento foi em CPU no
Ryzen 7 5825U. Os dois modelos foram avaliados sobre o mesmo recorte, linha de acesso,
rastreador ByteTrack e rótulos humanos. Os limiares mantêm os valores de cada cartão:
0,35 no RT-DETR e 0,25 no MooTrack360.

## Resultados observados

| Cenário e medida | RT-DETR R50 | MooTrack360 YOLO11l | Leitura |
| --- | ---: | ---: | --- |
| Cocho: MAE de ocupação em quatro quadros | 1,25 | **0,00** | YOLO11l acertou a contagem total nos quatro instantes amostrados. |
| Cocho: precisão / revocação por caixa, IoU ≥ 0,5 | **82,4% / 87,5%** | 75,0% / 75,0% | RT-DETR localizou melhor os indivíduos. Em cada quadro, YOLO11l trocou uma caixa correta por uma falsa, embora a soma tenha ficado certa. |
| Saída da ordenha: saída de referência encontrada | **1/1**, em 7,975 s | **1/1**, em 8,008 s | Ambos contaram a saída e não criaram entrada ou passagem extra no trecho de 18 s. |
| Saída da ordenha: velocidade observada no replay | 0,39 q/s (4 threads) | **2,21 q/s** (2 threads) | YOLO11l foi mais rápido nesta execução de CPU; configurações de threads diferem. |
| Sequência oficial MooTrack360: primeiros 10 s, 150 quadros | P não definido / R 0%; MAE 3,00; 1,04 q/s | **P 87,2% / R 100%; MAE 0,44; 1,79 q/s** | RT-DETR não detectou bovinos a 0,35. YOLO11l teve 450 verdadeiros positivos, 66 falsos e nenhuma omissão contra o GT MOT oficial. Recorte curto, não validação da hora completa. |
| 8-Calves: 900 imagens anotadas, 7.249 caixas de referência | P 72,6% / R 54,3%; MAE 2,39 | **P 91,1% / R 87,1%; MAE 0,69** | YOLO11l: 6.311 verdadeiros positivos, 615 falsos e 938 omissões; o perfil MooTrack reduziu o erro de contagem. RT-DETR: 3.939/1.483/3.310. Modelos congelados, limiares dos cartões (0,25/0,35); avaliação de caixas/ocupação, sem rastreamento. |
| Appleton, pasto denso: MAE em quatro quadros | **4,00** | 4,50 | Nenhum ficou próximo de contagem confiável sob oclusão. YOLO11l teve P/R de 77,8%/41,2%; RT-DETR, 69,4%/84,3%. |
| Bronów: YOLO11n do MooTrack360, cenário de saída | 1/1 | **0/1** | A versão n perdeu a saída; trocar pelo modelo l recuperou este caso específico. |

No cocho, cada quadro de referência contém quatro bovinos. O YOLO11l estimou quatro
em todos, mas as caixas não correspondem integralmente aos animais corretos. Por isso,
MAE zero não significa detecção perfeita. Foram quatro quadros manuais em um vídeo de
520 quadros; a conclusão serve para triagem, não para homologação.

No acesso, a avaliação cobre uma saída visível em primeiro plano. Não houve entrada
visível nesta sequência. Um acerto não demonstra confiabilidade para todos os ângulos,
animais simultâneos, oclusões ou câmeras de fazenda.

## Artefatos para assistir e conferir

Todos os vídeos anotados mantêm os créditos do original. As métricas detalhadas,
observações por quadro, eventos, configurações e horários de execução estão juntos
com cada saída:

| Cenário | RT-DETR | MooTrack360 YOLO11l |
| --- | --- | --- |
| Monitoramento do cocho (520 quadros) | [`feno.mp4`](../artifacts/demos-cv/entrega/feno.mp4) · [métricas](../artifacts/demos-cv/entrega/feno-metrics.json) | [`feno.mp4`](../artifacts/demos-cv/moo11l-feno-entrega/feno.mp4) · [observações](../artifacts/demos-cv/moo11l-feno-entrega/feno-observations.jsonl) |
| Saída da ordenha (540 quadros) | [`bronow.mp4`](../artifacts/demos-cv/entrega/bronow.mp4) · [métricas](../artifacts/demos-cv/entrega/bronow-metrics.json) | [`bronow.mp4`](../artifacts/demos-cv/moo11l-bronow-entrega/bronow.mp4) · [observações](../artifacts/demos-cv/moo11l-bronow-entrega/bronow-observations.jsonl) |
| Appleton, diagnóstico de pasto denso | [métricas RT-DETR](../artifacts/demos-cv/rt/appleton-metrics.json) | [métricas YOLO11l](../artifacts/demos-cv/appleton-yolo11l-amostra.json) |

Arquivos de saída dos dois novos replays: `artifacts/demos-cv/moo11l-feno-entrega/` e
`artifacts/demos-cv/moo11l-bronow-entrega/` (overlay e parâmetros revisados). Os caminhos são locais e ignorados pelo Git,
pois os vídeos e pesos de terceiros não são incorporados ao repositório.

A amostra de 10 segundos do vídeo oficial de avaliação MooTrack360, o GT MOT,
as observações e o relatório estão em `artifacts/demos-cv/mootrack360-official/`.
O recorte foi alinhado por índice de quadro com as primeiras 150 linhas/quadros do
GT. A escala das caixas segue `img_resize: 0.5` na configuração oficial: o vídeo
original mede 2944×2944 e as caixas MOT estão no plano de 1472×1472 antes do resize
para 960 px. O `seqinfo.ini` informa 2944 px, inconsistente com as caixas; o fator
aplicado está registrado no resultado. O arquivo parcial intermediário e quadros
temporários de inspeção foram removidos.

O avaliador reprodutível `scripts/evaluate_mot_video.py` também foi exercitado em
10 quadros distribuídos por esse trecho de 10 s. O alinhamento foi feito pelos
números originais dos quadros, usando o YOLO11l congelado e o fator de escala
`960/1472`. Resultado do smoke test: 30 TP, 3 FP, 0 FN (precisão 90,9%,
revocação 100%, MAE de ocupação 0,30). As observações e o relatório estão em
`artifacts/demos-cv/mootrack360-official/sparse-smoke-10s/`. É apenas uma checagem
do avaliador e do início da sequência; não substitui medir a hora completa. Para
repetir a avaliação de toda a gravação anotada, depois de baixar e verificar o MP4:

```bash
PYTHONPATH=src:../cv-monitoring-detectors/src \
  ../cv-monitoring-detectors/.venv/bin/python scripts/evaluate_mot_video.py \
  data/external/mootrack360/1hour_annotated_sequence.mp4 \
  artifacts/demos-cv/mootrack360-official/gt.txt \
  artifacts/demos-cv/mootrack360-official/full-hour-yolo11l-1fps \
  --model-card configs/models/mootrack360-yolo11l.toml \
  --sample-interval-seconds 1 --cpu-threads 2 --require-full-ground-truth
```

Também executei o aplicativo real com o checkpoint e ByteTrack no trecho contínuo
dos primeiros 30 quadros. O GT teve 90 caixas: 90 TP, 0 FP e 0 FN; os três IDs
anotados foram detectados em todos os quadros e o rastreador manteve cada ID durante
esse trecho. A saída anotada, observações, relatório e métricas estão em
`artifacts/demos-cv/mootrack360-official/runtime-smoke-30f/`. É validação interna
do runtime com o vídeo de teste oficial, não uma das duas demonstrações do produto
nem evidência de passagem. O processamento nesta CPU foi 1,63 quadro/s; por isso,
este ensaio ainda não prova operação em tempo real na taxa nativa do vídeo.

Também foram avaliadas todas as 900 imagens rotuladas do conjunto externo 8-Calves
nos dois modelos congelados. O conjunto totaliza 7.249 caixas nessa partição. As
métricas e hashes estão em `artifacts/demos-cv/8-calves/`; seleção, snapshot dos
arquivos e atribuição CC BY 4.0 estão em `source.json`. Os autores informam que as
caixas foram geradas por YOLOv8m e revisadas manualmente, e alertam sobre relação
temporal das imagens com o vídeo de teste deles. Como esse checkpoint foi treinado
em MooTrack360, usei os dados externos apenas para avaliação. Essa rodada mede caixas
e contagem em imagem estática; não é demonstração, validação de passagem ou
homologação em campo.

### Diagnóstico do limiar de confiança

Rodei uma varredura exploratória com o mesmo YOLO11l nas 900 imagens 8-Calves,
mantendo NMS 0,70 e os demais parâmetros do cartão. A saída foi inferida uma vez com
confiança mínima 0,10 e pontuada depois nos limiares abaixo. Isso não altera o modelo.

| Confiança | Precisão | Revocação | F1 | MAE de ocupação |
| ---: | ---: | ---: | ---: | ---: |
| 0,10 | 85,62% | **89,27%** | 87,40% | 0,84 |
| 0,15 | 87,89% | 88,59% | 88,24% | 0,70 |
| 0,20 | 89,69% | 87,72% | 88,70% | **0,65** |
| 0,25 (cartão atual) | 91,12% | 87,06% | 89,04% | 0,69 |
| 0,30 | 91,99% | 86,36% | **89,08%** | 0,74 |
| 0,45 | 93,96% | 83,05% | 88,17% | 1,02 |
| 0,60 | **95,66%** | 75,65% | 84,49% | 1,70 |

O limiar 0,20 reduz o MAE para 0,65, mas perde 1,43 ponto de precisão frente a 0,25.
O limiar 0,30 eleva o F1 em apenas 0,04 ponto percentual e já perde 51 caixas
corretas; 0,60 reduz mais falsos positivos, mas deixa de detectar 1.765 caixas de
referência. **Mantemos 0,25 como perfil provisório**: o F1 fica praticamente empatado
com o máximo em 0,30, com mais revocação e menor MAE. Este conjunto já foi usado para
comparar o perfil NMS, portanto a varredura é diagnóstico e não uma avaliação final
independente. O relatório com a varredura e hashes de entrada está em
`artifacts/demos-cv/8-calves/yolo11l-confidence-sweep.json`.

As 938 omissões no perfil 0,25 não são explicadas somente por animais muito pequenos:
657 caixas de referência têm lado curto de pelo menos 64 px, e apenas 233 omissões
tinham uma caixa de baixa confiança com IoU ≥ 0,5. Testei recortes 512/64 nos 30
quadros mais difíceis (selecionados pelas falhas do quadro inteiro). Com NMS global
0,50, o F1 caiu de 51,7% para 49,5%; com NMS 0,70, subiu a revocação, mas o F1 ficou
em 50,1% e o MAE aumentou para 3,23 por quadro. Nenhuma das duas opções de recorte
melhorou o F1 neste diagnóstico enviesado; não a ativamos no app. Os relatórios estão
em `artifacts/demos-cv/8-calves/yolo11l-tiled-worst30-diagnostic.json` e
`yolo11l-tiled-worst30-nms07.json`.

No recorte oficial MooTrack360 de 10 s, os 66 falsos positivos da pontuação estão
concentrados numa única região estável da imagem (quadros 79–150), em vez de serem
66 erros visuais independentes. A caixa fica fora das três caixas anotadas. A revisão
visual não permite concluir se é fundo ou um bovino real sem anotação; por isso não
subimos o limiar com base nesse recorte. A imagem de revisão e o resumo da região
estão em `artifacts/demos-cv/mootrack360-official/diagnostics/`.

Para refazer somente a pontuação sobre observações já salvas, com o GT extraído do
ZIP oficial para o diretório local acima:

```bash
PYTHONPATH=src ../cv-monitoring-detectors/.venv/bin/python \
  scripts/evaluate_mot_observations.py \
  artifacts/demos-cv/mootrack360-official/yolo11l-observations.jsonl \
  artifacts/demos-cv/mootrack360-official/gt.txt \
  artifacts/demos-cv/mootrack360-official/metrics-reproduced.json \
  --coordinate-scale 0.6521739130434783
```

Esse comando reavalia as caixas; ele não baixa os 17,59 GB do vídeo nem executa a
inferência novamente. Os arquivos e checkpoints locais ficam fora do Git.

Para repetir a inferência sobre as 900 imagens externas já baixadas, execute com cada
cartão:

```bash
PYTHONPATH=src:artifacts/demos-cv/deps MPLCONFIGDIR=artifacts/demos-cv/matplotlib \
  ../cv-monitoring-detectors/.venv/bin/python scripts/evaluate_yolo_label_folder.py \
  artifacts/demos-cv/8-calves/images configs/models/mootrack360-yolo11l.toml \
  artifacts/demos-cv/8-calves/yolo11l-params-full-metrics.json --cpu-threads 2

PYTHONPATH=src:artifacts/demos-cv/deps MPLCONFIGDIR=artifacts/demos-cv/matplotlib \
  ../cv-monitoring-detectors/.venv/bin/python scripts/evaluate_yolo_label_folder.py \
  artifacts/demos-cv/8-calves/images configs/demos-academicas/rtdetr.toml \
  artifacts/demos-cv/8-calves/rtdetr-full-metrics.json --cpu-threads 4
```

### Comparação do ajuste de parâmetros YOLO11l

Na mesma partição de 900 imagens, mesma confiança 0,25 e mesmo checkpoint, o perfil
base (NMS 0,45, máximo 300 caixas) obteve P 93,1%, R 84,1%, F1 0,883 e MAE 0,90.
O perfil MooTrack360 (NMS 0,70, máximo 100) obteve P 91,1%, R 87,1%, F1 0,891
e MAE 0,69. Adotamos provisoriamente o segundo: ganha revocação e contagem/F1,
com pequena perda de precisão. É um ajuste, não um novo treinamento.

### Diagnóstico de desempenho PyTorch × ONNX

Com o mesmo checkpoint, parâmetros e 30 quadros, comparei 1, 2, 4 e 8 threads:
todos ficaram entre 1,60 e 1,64 quadro/s e produziram as mesmas 90 caixas. A
exportação ONNX opset 17 também produziu as mesmas 90 correspondências do GT; a
diferença máxima em coordenadas/confiança foi 0,000092. Porém, processou 1,58
quadro/s contra 1,64 do PyTorch. Removi o arquivo ONNX candidato porque não melhorou
a velocidade; relatório e observações ficam em
`artifacts/demos-cv/mootrack360-official/runtime-smoke-onnx-30f/`. Essa amostra
curta só serve para comparação de runtime e não altera a escolha do modelo.

## Decisão provisória por cenário

- **Contagem de saída em um acesso controlado:** MooTrack360 YOLO11l é candidato
  melhor que YOLO11n e mais rápido que RT-DETR neste computador. A evidência atual é
  apenas um cruzamento; não habilita contagem operacional.
- **Ocupação do cocho sem muita oclusão:** ambos são candidatos. YOLO11l acertou a
  soma na amostra, mas RT-DETR teve melhor correspondência de caixas. Ampliar a
  anotação antes de escolher.
- **Pasto denso:** rejeitar ambos como solução pronta. Erro médio entre 4 e 4,5
  bovinos nos quadros amostrados não atende uma contagem útil.
- **Rastreamento individual do Cow-TrackingbyClassification:** não é um substituto
  direto para contagem de passagem. O repositório combina detector YOLOv8, classificador
  de identidade e associação temporal e relata resultados em um estábulo de 13 vacas.
  Seu código declara Apache-2.0, mas a licença dos checkpoints externos não está
  declarada de forma independente; não incluir esses pesos nem promovê-los a uso do
  produto sem esclarecer os direitos. O detector/classificador também requer outra
  avaliação independente na nossa câmera.

## Reproduzir os dois novos replays

No checkout com dependências de CPU e vídeos locais já registrados no manifesto:

```bash
PYTHONPATH=src:artifacts/demos-cv/deps MPLCONFIGDIR=artifacts/demos-cv/matplotlib \
  ../cv-monitoring-detectors/.venv/bin/python scripts/demo_academica.py monitoramento \
  --media-dir artifacts/demos-cv/media --output artifacts/demos-cv/moo11l-feno-entrega \
  --model-card configs/demos-academicas/mootrack360-yolo11l.toml \
  --confidence-threshold 0.25 --cpu-threads 2

PYTHONPATH=src:artifacts/demos-cv/deps MPLCONFIGDIR=artifacts/demos-cv/matplotlib \
  ../cv-monitoring-detectors/.venv/bin/python scripts/demo_academica.py acesso \
  --media-dir artifacts/demos-cv/media --output artifacts/demos-cv/moo11l-bronow-entrega \
  --model-card configs/demos-academicas/mootrack360-yolo11l.toml \
  --confidence-threshold 0.25 --cpu-threads 2
```

O perfil MooTrack360 segue CC BY-NC-SA 4.0: atribuição e compartilhamento pela mesma
licença; uso não comercial. Serve para a apresentação acadêmica não comercial, não
autoriza adoção comercial. Os originais de feno (CC0) e Bronów (CC BY-SA 4.0) são
externos aos dados de treino conhecidos e têm créditos registrados no manifesto.
