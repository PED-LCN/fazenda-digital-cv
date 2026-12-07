# YOLO11l no app configurável

O CLI trabalha com arquivo local ou URL RTSP; cada execução informa a fonte, o
identificador da câmera e sua linha/portão. Polígonos de área ficam em arquivo de
configuração próprio e são selecionados por `source-id`. O detector é selecionado
por model card. Não há URLs de vídeo, coordenadas de demo ou contagens presumidas
no código do modelo.

## Preparar o peso

Obtenha o checkpoint `Trained models/yolo11l/train_ultralytics/weights/best.pt`
de [`Trained models.zip` no registro MooTrack360](https://zenodo.org/records/20287681).
Confirme os termos CC BY-NC-SA 4.0 antes de uso; o cartão espera SHA-256
`f96c38d37b3e2de4f605de7ac6e72b78aadfa8b5f42994504ace50f94b37a5bc`.
Coloque-o em `models/mootrack360/yolo11l-best.pt` ou ajuste `path` em
`configs/models/mootrack360-yolo11l.toml`. O peso é local, ignorado pelo Git e
verificado antes de abrir o runtime.

## Licenças antes de distribuir

Há duas licenças diferentes a observar. O checkpoint MooTrack360 está sob
CC BY-NC-SA 4.0: exige atribuição, restringe uso comercial e impõe compartilhamento
pela mesma licença de adaptações cobertas. O pacote de inferência
`ultralytics==8.3.230` é AGPL-3.0 por padrão; a própria Ultralytics informa que uso
de seu código/modelos requer publicar o projeto derivado sob AGPL-3.0 ou obter uma
licença Enterprise para manter um produto fechado/comercial. Essas obrigações não
são substituídas pela licença do checkpoint.

O repositório ainda não declara uma licença de projeto (`LICENSE`). Assim, a
integração e validação local estão feitas, mas a distribuição do app ou implantação
comercial não está liberada por este trabalho. Antes de publicar/implantar, o
responsável deve confirmar compatibilidade do projeto com AGPL-3.0 e CC BY-NC-SA 4.0
ou escolher outro detector/runtime com termos compatíveis. Veja a
[licença oficial da Ultralytics](https://www.ultralytics.com/license) e a
[licença do checkpoint MooTrack360](https://github.com/SDU-Robotics/MooTrack360).

## Parâmetros e visualização

O cartão reproduz os parâmetros de detector e ByteTrack do MooTrack360: entrada 800,
confiança 0,25, NMS 0,70, máximo 100 detecções, ativação 0,45, buffer perdido 100,
associação 0,80 e 10 FPS. Não usamos `half=True` porque a execução validada foi em
CPU. O NMS permanece agnóstico à classe: o checkpoint separa vacas deitadas e em pé,
mas a aplicação conta um animal, evitando caixas duplicadas por postura.

A validação A/B em 900 imagens 8-Calves favoreceu o NMS 0,70/máximo 100 para contagem:
MAE 0,69 e F1 0,891, contra 0,90 e 0,883 no perfil anterior (NMS 0,45/máximo 300).
A precisão caiu 93,1%→91,1% e a revocação subiu 84,1%→87,1%; por isso o cartão é um
ponto inicial ajustável por câmera, não uma garantia universal.

O overlay agora associa o identificador do rastreador à detecção bovina correspondente,
mostra ID e confiança junto à caixa e desenha a linha de passagem como faixa translúcida.
O painel superior resume detector e contagens. As posições de linha/áreas continuam
configuráveis por fonte; nenhuma geometria das demonstrações é fixa no detector.

### Excluir texto ou áreas fixas da detecção

Quando a própria câmera grava relógio, carimbo ou outra área que gere caixas falsas,
adicione polígonos normalizados em `excluded_detection_regions` na entrada da câmera
do arquivo de áreas. A caixa é descartada quando seu centro cai no polígono; o restante
do quadro continua com a escala original. O filtro ocorre antes do rastreador e afeta
caixas, ocupação e eventos dessa câmera. O campo é opcional; as configurações existentes
sem ele mantêm o comportamento atual. Confira a máscara visualmente para cada posição
e resolução de câmera. A configuração de ensaio do relógio MooTrack360 está em
`configs/validacao-externa/mootrack-cowfeeding-1h-areas-exclude-timestamp.json`.

O repositório Cow-TrackingbyClassification declara Apache-2.0 para o código e combina
YOLOv8 com classificador de identidade e associação de duas etapas para um estábulo
específico. Isso não substitui o detector bovino genérico nem o contador de passagem;
os pesos ligados externamente não trazem licença independente explícita. Por isso,
este pipeline aproveita o checkpoint de detecção MooTrack360 e seus parâmetros
compatíveis, sem incorporar o classificador especializado.

## Instalar o runtime

Use Python 3.12 e um ambiente isolado. Instale PyTorch CPU conforme a plataforma,
depois as dependências do projeto e Ultralytics. Preserve a variante headless do
OpenCV do projeto; Ultralytics não precisa de outro pacote OpenCV.

```bash
python3.12 -m venv .venv-yolo
.venv-yolo/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu \
  'torch==2.8.0' 'torchvision==0.23.0'
.venv-yolo/bin/python -m pip install -e .
.venv-yolo/bin/python -m pip install 'transformers==4.57.6' 'scipy<2' matplotlib \
  defusedxml pyyaml requests tqdm pillow
.venv-yolo/bin/python -m pip install --no-deps 'ultralytics==8.3.230'
.venv-yolo/bin/python -m pip install --no-deps 'supervision==0.25.1' 'lap==0.5.12'
```

## Executar em uma câmera

```bash
.venv-yolo/bin/fazenda-cv \
  --source 'rtsp://CAMERA/stream' \
  --source-id ordenha-leste \
  --model-card configs/models/mootrack360-yolo11l.toml \
  --tracker bytetrack \
  --gate 0.42 0.97 0.42 0.55 \
  --access-id saida-ordenha \
  --outbox artifacts/eventos-ordenha.sqlite \
  --annotated artifacts/ordenha-anotada.mp4 \
  --run-report artifacts/ordenha-run.json
```

Substitua a URL e as coordenadas pela câmera real. Para contagem de ocupação, use
`--detection-only --areas-config <arquivo> --occupancy-events <arquivo>`. Para
comparar sensibilidade sem editar o cartão, acrescente
`--confidence-threshold 0.30`. Guarde credenciais RTSP em um gerenciador externo;
evite colocá-las em scripts, histórico de shell ou relatórios.

## Estado da validação

O cartão YOLO11l passou nos replays dos dois vídeos independentes usados na
apresentação. Também comparei os dois modelos nos primeiros 150 quadros (10
segundos) do vídeo oficial de avaliação MooTrack360. O YOLO11l obteve precisão
87,2%, revocação 100% e MAE de ocupação 0,44 boi por quadro (450 verdadeiros
positivos, 66 caixas extras e nenhuma omissão). O RT-DETR, com limiar 0,35, não
produziu detecções e teve MAE 3,00. Na CPU usada, as velocidades foram 1,79 q/s e
1,04 q/s, respectivamente. É evidência clara para favorecer o modelo treinado em
bovinos nessa vista fisheye; o recorte ainda cobre só o começo da hora e não inclui
um cruzamento de acesso. Não valida ID individual nem contagem de ordenha nessa
câmera.

As caixas MOT estão no plano 1472×1472 devido a `img_resize: 0.5`, enquanto o vídeo
é 2944×2944 e o `seqinfo.ini` declara 2944 px. A avaliação usa o fator explícito
`960/1472` para o resize do app e registra essa divergência de metadados. O pacote
com as anotações e o pipeline oficial permanece local/ignorado pelo Git sob a
licença CC BY-NC-SA 4.0.
