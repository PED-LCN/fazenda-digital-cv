# Ocupação por região — #10

Cada quadro processado pode gerar um evento v2 `occupancy` por região configurada, com count, source_id, session_id e video_offset_ms. Uma caixa pertence à região quando seu centro está dentro ou sobre a borda. Regiões sobrepostas contam a mesma caixa independentemente. Não há identificação individual nem inferência de população real: falsos positivos e omissões do detector afetam a estimativa. Uma região sem detecção emite count=0; isso não prova curral vazio. `authorized_area` serve de limite visual; as contagens usam `regions`.

```bash
PYTHONPATH=src .venv/bin/python -m fazenda_cv \
  --source ./datasets/mootrack360/annotated_prefix.mp4 \
  --model ./models/yolox_tiny.onnx \
  --source-id mootrack --areas-config configs/areas-local.json \
  --detection-only --max-width 0 --tile-size 512 --tile-overlap 64 \
  --max-frames 5 --occupancy-events artifacts/ocupacao-v2.jsonl \
  --outbox artifacts/ocupacao.sqlite3
```

Salve o JSON abaixo em `configs/areas-local.json` antes de executar. É uma região de teste, não uma calibração de curral:

```json
{"sources":[{"source_id":"mootrack","authorized_area":[[0,0],[1,0],[1,1],[0,1]],"regions":[{"region_id":"quadro","polygon":[[0,0],[1,0],[1,1],[0,1]]}]}]}
```

A prévia/vídeo anotado mostra os polígonos. O arquivo occupancy-events é v2; o stdout legado permanece reservado às passagens v1. O outbox pode ser entregue pelo worker da #8. O CLI emite uma medição por quadro e região, sem limitação de frequência adicional: use frame-step para ensaios amostrados. Vídeos amostrados não validam trajetórias ou passagens.

Testes cobrem borda, interior/exterior, regiões sobrepostas, zero detecções e referência temporal. Para aceite final, compare as contagens com caixas reais de avaliação por região e publique erro por quadro. A baixa revocação já observada nos pesos impede declarar precisão operacional; a validação operacional permanece pendente.

## Ensaio real executado

Em MooTrack360 `annotated_prefix.mp4`, quadros 1–5, recortes 512/64 e limiar 0,35, a região de teste cobriu o quadro inteiro. Foram emitidos cinco eventos count=1, com offsets 0, 67, 133, 200 e 267 ms, e cinco registros na fila. O GT MOT correspondente contém três caixas por quadro: erro absoluto 2 em cada quadro, média 2 e subcontagem total 10 nas cinco observações. A referência temporal e a comparação foram verificadas por frame, conforme protocolo de escala da avaliação de detector. Esse trecho já foi usado no ajuste; o ensaio comprova emissão real e evidencia subcontagem, sem ser avaliação independente. Artefatos locais: `./artifacts/ocupacao-v2.jsonl` e `ocupacao.sqlite3`. Não equivale a cinco bovinos distintos: são cinco observações temporais.

## Métricas por região em um vídeo reservado

Depois da avaliação contínua, compare as detecções com os rótulos do mesmo
vídeo. Use um JSON de regiões revisado para o enquadramento dessa câmera.

```bash
PYTHONPATH=src .venv/bin/python scripts/evaluate_region_occupancy.py \
  --database artifacts/avaliacao/video3.sqlite3 \
  --video datasets/cow_tracking/extracted/tracking_new/video3/video3.mp4 \
  --areas configs/areas-revisadas.json --source-id video3 \
  --output artifacts/avaliacao/video3-ocupacao.json
```

O MAE é a média do erro absoluto por quadro. O viés é a média de
`contagem estimada − contagem de referência`. Ambas usam o centro da caixa
e incluem pontos na borda de cada polígono.

### Conferência de uma caixa por bovino

O avaliador registra em `box_metrics` o número de correspondências (TP),
caixas previstas sem par (FP) e caixas de referência sem par (FN) por região.
Usa o pareamento do benchmark em ordem de confiança, com uma referência por
previsão e IoU ≥ 0,5. A precisão e a revocação ficam nulas quando o
denominador é zero. `exact_with_box_errors` conta quadros em que a ocupação
coincide com a referência e ainda assim há FP e FN. Uma caixa que envolve dois
bovinos pode receber crédito por, no máximo, um deles.

Para revisar um caso, visualize o quadro original e a ampliação da região no
mesmo instante. Identifique o polígono pelo nome, cada detecção interna em
verde e cada externa em azul. O CLI desenha as regiões em amarelo e, com
regiões configuradas, a área autorizada em lilás e a linha de passagem em laranja.
O total verde da legenda conta uma vez cada detecção presente em pelo menos
uma região. Cada região mantém sua medição independente. Marque o centro que determina a inclusão. Nas
prévias com numeração por quadro, o número identifica a caixa apenas naquele
instante. Na gravação com rótulos individuais, compare os pares e inspecione
exemplos de omissão, duplicata, oclusão e erro junto à borda. Uma contagem
humana sem coordenadas serve de referência para ocupação. O cálculo de IoU
requer caixas individuais de referência.
