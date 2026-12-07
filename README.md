# Fazenda Digital — ferramenta local de visão computacional

Este módulo recebe quadros de uma janela Godot, arquivo de vídeo ou câmera RTSP, detecta bovinos, acompanha trajetórias e gera registros de passagem e ocupação. Outro sistema pode consumir os eventos JSON do `stdout`, ler um arquivo JSONL ou chamar `CvPipeline.process()` em Python.

```
janela Godot / vídeo / RTSP → detector substituível → rastreador → linha → eventos JSON
                                                              ↘ vídeo anotado opcional
```

## Preparar o ambiente

Requer Python 3.12. Para a demonstração Godot em Linux, também requer FFmpeg, `xprop` e uma sessão X11 ou XWayland. `ffplay` é opcional para prévia ao vivo.

```bash
cd cv-monitoring
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps -e .
```

O perfil travado inclui ONNX Runtime e ferramentas de teste. O detector principal para vídeo de fazenda é o checkpoint MooTrack360 YOLO11l; instale o extra `.[mootrack]` e siga o preparo de PyTorch CPU descrito em [YOLO11 no app configurável](docs/YOLO11_APP.md). O extra `.[onnx]` mantém compatibilidade com o adaptador YOLOX legado, não é requisito do caminho principal.

## Demonstração com o executável fornecido

```bash
.venv/bin/fazenda-cv \
  --godot ../ttttttttttttttttttttttttttttttttttttttttttt.x86_64 \
  --simulator --preview \
  --events artifacts/passagens.jsonl \
  --annotated artifacts/apresentacao.avi
```

O comando abre o Godot e captura **somente a janela do simulador**. No jogo, use **Spawn Vacas**, **Porteira** e **Passar Porteira** para produzir movimento. O terminal mostra objetos visíveis, entradas e saídas; `--preview` mostra as caixas e a linha em tempo real, e o AVI pode ser reproduzido após encerrar com `Ctrl+C`. O modo simulador reconhece o corpo cinza das vacas dessa cena por cor; não usa esse critério em vídeo de fazenda. A linha padrão fica sobre a abertura da porteira observada no vídeo (`--line 0.34 0.32 0.34 0.13`). Ajuste os quatro valores normalizados com `--line X1 Y1 X2 Y2` se mudar o enquadramento.

O exemplo supõe que o executável esteja na pasta ao lado do repositório. Em outro computador, informe seu caminho em `--godot`.

Para desenhar a linha sobre a porteira, instale a variante gráfica do OpenCV no ambiente virtual e acrescente `--draw-line` ao comando acima:

```bash
.venv/bin/python -m pip uninstall -y opencv-python-headless
.venv/bin/python -m pip install 'opencv-python>=4.10,<5'
```

Com `--draw-line`, o Godot e a janela de monitoramento abrem juntos. Avance até o curral; na janela de monitoramento pressione **L**, arraste o mouse para desenhar a linha sobre a imagem ao vivo e pressione **Enter**. **Q** encerra a espera. A contagem e a gravação anotada começam após a confirmação. O terminal imprime os quatro valores de `--line` para reutilização. A captura da janela solicita 30 FPS por padrão; para ajudar o computador a acompanhar, experimente `--width 640 --height 360 --max-width 640` e retire `--annotated` se não precisar gravar. O terminal mostra a taxa efetiva de processamento. Reduzir a resolução pode fazer perder vacas pequenas, então confira a contagem com o vídeo apresentado.

Se a captura da janela não estiver disponível no computador de apresentação, grave o executável com o recurso `--write-movie` do Godot e processe o AVI com `--source arquivo.avi --simulator`. A gravação requer interação com o jogo e driver gráfico funcional. [Godot: gravação de filmes](https://docs.godotengine.org/en/4.7/tutorials/animation/creating_movies.html), [FFmpeg: captura de janela X11](https://www.ffmpeg.org/ffmpeg-devices.html#x11grab).

## Trocar pela câmera real

```bash
.venv/bin/fazenda-cv \
  --source 'rtsp://camera/stream' \
  --model-card configs/models/mootrack360-yolo11l.toml \
  --tracker bytetrack \
  --source-id corredor-1 \
  --line 0.5 1 0.5 0 \
  --events artifacts/passagens-reais.jsonl
```

A fonte e o acesso são escolhidos na execução. Coordenadas da linha e do `source-id`
devem ser calibradas por câmera; use `--gate ... --access-id ...` para um segmento
finito. No vídeo anotado, cada caixa bovina mostra a confiança e o ID do rastreador
quando disponível; os rótulos alternam entre acima e abaixo para reduzir colisões.
A faixa de passagem é translúcida, e o painel exibe entradas/saídas ou ocupação.
Essas informações fazem parte da visualização; linhas e áreas são configuração por
câmera. O `model-card` seleciona o detector e registra hash, origem, licença, classes,
resolução de entrada e limiar padrão. `--confidence-threshold` pode substituir o
limiar por execução. O checkpoint YOLO11l não é versionado: obtenha `best.pt` de
`Trained models.zip`, respeite a licença CC BY-NC-SA 4.0 e coloque-o em
`models/mootrack360/yolo11l-best.pt`. O cartão falha fechado se o peso não existir ou
o hash divergir. Para instalar o runtime e reproduzir o procedimento, consulte
[YOLO11 no app configurável](docs/YOLO11_APP.md).

O checkpoint MooTrack360 tem licença CC BY-NC-SA 4.0 e o runtime Ultralytics usa
AGPL-3.0 por padrão. A integração local não concede automaticamente direitos de
distribuição ou uso comercial; confira os requisitos em
[licenças e distribuição](docs/YOLO11_APP.md#licenças-antes-de-distribuir).

Ao processar um arquivo com FPS válido, `--annotated` e `--preview` usam o FPS informado pelo próprio arquivo para manter a velocidade de reprodução. Para RTSP e fontes sem FPS válido, usam o valor de `--fps` (30 por padrão). O FPS de processamento medido em `--run-report` é separado da velocidade de reprodução.

Para hardware mais limitado, comece com `--fps 5 --width 640 --height 360` na captura da janela e `--max-width 640` em vídeo ou RTSP; compare perda de passagens e latência antes de reduzir ainda mais. A prévia e a gravação anotada são opcionais.

## Contrato de saída

Cada linha do `stdout` ou de `--events` é um objeto JSON independente:

```json
{"source_id":"corredor-1","direction":"out","occurred_at":"2026-10-21T03:18:02+00:00","confidence":1.0,"detector_version":"simulator-gray-cow-1","track_id":1,"event_id":"b57cfc99-af30-4174-97ac-5aef92f9365a","schema_version":1}
```

`event_id` permite deduplicação pelo consumidor. `occurred_at` está em UTC. Em vídeo gravado, o intervalo entre quadros segue o FPS do arquivo, ancorado ao instante do replay. A confiança `1.0` do detector da simulação representa uma regra de cor, não uma probabilidade calibrada. A integração externa fica responsável por sessões, total esperado, alertas, armazenamento e ERP.

Em gravações, os eventos também incluem `session_id`, `video_offset_ms` e `time_basis: "replay"`. O deslocamento em milissegundos localiza o quadro no arquivo independentemente de quando ele é reproduzido; `occurred_at` continua indicando o horário do replay, não o horário original de captura. Em RTSP, `time_basis` é ao vivo e não há deslocamento no arquivo.

O [contrato v2](docs/CONTRATO_EVENTOS_V2.md) distingue passagens, ocupação e alertas. O publicador já tem a URL padrão do ERP e a fila persistente; consulte o [guia de publicação](docs/WEBHOOK.md) e o [que falta no backend hospedado](docs/INTEGRACAO_BACKEND.md). A integração em produção depende de o backend publicar a rota, configurar o segredo e vincular a câmera à fazenda.

## Validação e limites

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
```

Um hook Git executa esses comandos antes de cada commit e o fluxo de CI repete os testes. Vídeos, modelos, eventos locais e credenciais ficam fora do Git.

Os testes cobrem o pipeline configurável, model cards, YOLO11/RT-DETR, ByteTrack, contagem nos dois sentidos, reprodução de vídeo até eventos anotados e o adaptador YOLOX legado. Neste ambiente, a captura da janela Godot foi verificada com curral vazio (80 quadros, zero contagens) e com duas vacas visíveis; uma reprodução com a porteira produziu uma passagem. Isso demonstra a integração, não precisão em fazenda. Sobreposição de animais, mudança de ângulo e câmera RTSP ainda exigem avaliação com dados reais.

O procedimento e as métricas para essa avaliação estão em [docs/VALIDACAO.md](docs/VALIDACAO.md).

Para entregar eventos v2 a um receptor HTTP com fila persistente e retentativas,
consulte [docs/WEBHOOK.md](docs/WEBHOOK.md). O publicador funciona em processo
separado da análise do vídeo.
A reprodução temporal com um clipe real está registrada em [docs/VALIDACAO_TEMPO_VIDEO.md](docs/VALIDACAO_TEMPO_VIDEO.md).

As duas frentes planejadas para gravações reais, o protocolo de dados e as dependências de implementação estão em [docs/PREPARACAO_GRAVACOES_REAIS.md](docs/PREPARACAO_GRAVACOES_REAIS.md).

As histórias pequenas e os links das issues no GitHub estão em [docs/BACKLOG_GRAVACOES_REAIS.md](docs/BACKLOG_GRAVACOES_REAIS.md).

O catálogo inicial de fotos e vídeos reais, com origem e hashes, está em [docs/CATALOGO_MIDIAS_REAIS.md](docs/CATALOGO_MIDIAS_REAIS.md).

Para demonstrar o detector com gravação real e gerar um relatório de execução, veja [docs/QUALIFICACAO_MODELO.md](docs/QUALIFICACAO_MODELO.md).

Para vídeos de alta resolução com bovinos pequenos, a inferência opcional por recortes e o ensaio MooTrack360 estão em [docs/INFERENCIA_RECORTES.md](docs/INFERENCIA_RECORTES.md).

A comparação dos conjuntos públicos considerados está em [docs/FONTES_VIDEO_REAL.md](docs/FONTES_VIDEO_REAL.md).

Para a apresentação com vídeos reais, seleção de trechos e eventos persistidos
para um receptor HTTP, consulte [docs/DEMONSTRACAO_VIDEO_REAL.md](docs/DEMONSTRACAO_VIDEO_REAL.md).

A estimativa de ocupação por região, com eventos JSON v2, está em
[docs/OCUPACAO.md](docs/OCUPACAO.md).

Os registros históricos da comparação YOLOX-S/Tiny e da configuração de threads de CPU estão em
[docs/DETECTOR_CPU.md](docs/DETECTOR_CPU.md); YOLOX já não é o detector principal.

A bateria reproduzível de parâmetros, as definições de revocação e permanência,
e o perfil que atingiu as metas locais de 60%/70% estão em
[docs/BATERIA_DETECCAO.md](docs/BATERIA_DETECCAO.md). Os resultados medidos são
restritos aos trechos declarados, sem homologação em campo.

A avaliação longa concluída de video3/video4 com YOLO11l, os resultados e os
critérios que ainda falharam estão em
[docs/AVALIACAO_30_MINUTOS.md](docs/AVALIACAO_30_MINUTOS.md).

A comparação histórica de YOLOX e RT-DETR está em [docs/COMPARACAO_DETECTORES.md](docs/COMPARACAO_DETECTORES.md). A avaliação atual do checkpoint treinado YOLO11l e o perfil adotado estão em [docs/RESULTADO_TESTES_MODELOS_PRE_TREINADOS.md](docs/RESULTADO_TESTES_MODELOS_PRE_TREINADOS.md).

Para reproduzir o monitoramento geral e a contagem de saída da ordenha em
gravações públicas independentes, veja [docs/DEMOS_ACADEMICAS.md](docs/DEMOS_ACADEMICAS.md). Os resultados completos de YOLO11l, a comparação de parâmetros e os dois vídeos
gerados estão em [docs/RESULTADO_TESTES_MODELOS_PRE_TREINADOS.md](docs/RESULTADO_TESTES_MODELOS_PRE_TREINADOS.md).

Os novos vídeos longos externos, licenças e estado de integridade/download estão
em [docs/DADOS_EXTERNOS_CV.md](docs/DADOS_EXTERNOS_CV.md). Não use os arquivos brutos
como demo até confirmar que não se sobrepõem ao treinamento e que a cena é adequada.
O protocolo do teste de uma hora em uma filmagem externa está em
[docs/VALIDACAO_COWFEEDING_1H.md](docs/VALIDACAO_COWFEEDING_1H.md).
