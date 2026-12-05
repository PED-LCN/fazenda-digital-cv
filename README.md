# Fazenda Digital — ferramenta local de visão computacional

Este módulo recebe quadros de uma janela Godot, arquivo de vídeo ou câmera RTSP, detecta objetos, acompanha trajetórias e pode emitir passagens, ocupação por região e alertas de aglomeração. A saída v1 de passagens permanece disponível no `stdout` e em JSONL; eventos v2 podem ser enviados ao ERP por uma fila persistente. O projeto não oferece página web.

```
janela Godot / vídeo / RTSP → detector substituível → rastreador → linha → eventos JSON
                                                              ↘ vídeo anotado opcional
```

## Visão geral e resultados do projeto

Para entender a arquitetura, o funcionamento e o estado das frentes de CV e ERP, leia o [guia do projeto](docs/GUIA_PROJETO.md). O [relatório técnico de CV](docs/RELATORIO_CV.md) reúne a evolução, os comparativos de modelos, as métricas e as limitações. O código consolidado está na `main`. Alguns resultados do relatório vêm de experimentos externos à versão publicada e são identificados como tal.

Para seguir uma instalação completa em outra máquina, consultar [instalação e execução](docs/INSTALACAO_E_USO.md). Todos os caminhos de exemplo partem da raiz do repositório; vídeos, pesos, dados e artefatos não acompanham o clone.

Para contribuir, consulte as [instruções para agentes](AGENTS.md) e as [decisões de trabalho](docs/DECISOES.md).

## Preparar o ambiente

Requer Python 3.12. O arquivo `requirements.lock` foi preparado para Linux x86_64; em outros sistemas use as dependências declaradas no guia. Para a demonstração Godot em Linux, também requer FFmpeg, `xprop` e uma sessão X11 ou XWayland. `ffplay` é opcional para prévia ao vivo.

```bash
cd fazenda-digital-cv
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps -e .
```

O perfil travado inclui ONNX Runtime e ferramentas de teste. Uma instalação apenas do núcleo pode usar `pip install -e .`; para inferência real, `pip install -e '.[onnx]'`.

## Demonstração com o simulador Godot

```bash
.venv/bin/fazenda-cv \
  --godot /caminho/para/simulador.x86_64 \
  --simulator --preview \
  --events artifacts/passagens.jsonl \
  --annotated artifacts/apresentacao.avi
```

O comando abre o Godot e captura **somente a janela do simulador**. No jogo, use **Spawn Vacas**, **Porteira** e **Passar Porteira** para produzir movimento. O terminal mostra objetos visíveis, entradas e saídas; `--preview` mostra as caixas e a linha em tempo real, e o AVI pode ser reproduzido após encerrar com `Ctrl+C`. O modo simulador reconhece o corpo cinza das vacas dessa cena por cor; não usa esse critério em vídeo de fazenda. A linha padrão fica sobre a abertura da porteira observada no vídeo (`--line 0.34 0.32 0.34 0.13`). Ajuste os quatro valores normalizados com `--line X1 Y1 X2 Y2` se mudar o enquadramento.

O executável do simulador não acompanha este repositório. Substitua o caminho pelo arquivo obtido separadamente; este modo requer Linux com X11 ou XWayland.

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
  --model ./models/bovinos.onnx \
  --source-id corredor-1 \
  --line 0.5 1 0.5 0 \
  --events artifacts/passagens-reais.jsonl
```

A fonte muda sem alterar o rastreamento, a contagem ou o contrato de eventos. O detector real espera um modelo **YOLOX ONNX com saída bruta** e classe bovino 19 no mapa COCO por padrão; `--class-id` e `--input-size` permitem ajustar outro modelo compatível. O pré-processamento segue a [demonstração oficial de YOLOX para ONNX Runtime](https://github.com/Megvii-BaseDetection/YOLOX/blob/main/demo/ONNXRuntime/onnx_inference.py). Nenhum peso está incluído. O identificador do detector registra parte do SHA-256 dos pesos usados. Antes da distribuição, registre também origem e licença dos pesos e dos dados. Trocar a entrada pela câmera não comprova a qualidade das detecções: serão necessários pesos licenciados, ajuste da linha, vídeo real anotado e medição em campo.

Ao processar um arquivo com FPS válido, `--annotated` e `--preview` usam o FPS informado pelo próprio arquivo para manter a velocidade de reprodução. Para RTSP e fontes sem FPS válido, usam o valor de `--fps` (30 por padrão). O FPS de processamento medido em `--run-report` é separado da velocidade de reprodução.

Para hardware mais limitado, comece com `--fps 5 --width 640 --height 360` na captura da janela e `--max-width 640` em vídeo ou RTSP; compare perda de passagens e latência antes de reduzir ainda mais. A prévia e a gravação anotada são opcionais.

## Transmissão de vídeo

Use o [guia de transmissão MJPEG](docs/TRANSMISSAO_VIDEO.md) para exibir os quadros anotados no frontend.

## Contrato de saída

Cada linha do `stdout` ou de `--events` é um objeto JSON independente:

```json
{"source_id":"corredor-1","direction":"out","occurred_at":"2026-10-21T03:18:02+00:00","confidence":1.0,"detector_version":"simulator-gray-cow-1","track_id":1,"event_id":"b57cfc99-af30-4174-97ac-5aef92f9365a","schema_version":1}
```

`event_id` permite deduplicação pelo consumidor. `occurred_at` está em UTC. Em vídeo gravado, o intervalo entre quadros segue o FPS do arquivo, ancorado ao instante do replay. A confiança `1.0` do detector da simulação representa uma regra de cor, não uma probabilidade calibrada. O ERP pode consumir eventos v2 da fila; o fluxo de etapas e as regras operacionais dependem da configuração no ERP.

Em gravações, os eventos também incluem `session_id`, `video_offset_ms` e `time_basis: "replay"`. O deslocamento em milissegundos localiza o quadro no arquivo independentemente de quando ele é reproduzido; `occurred_at` continua indicando o horário do replay, não o horário original de captura. Em RTSP, `time_basis` é ao vivo e não há deslocamento no arquivo.

O [contrato v2](docs/CONTRATO_EVENTOS_V2.md) distingue passagens, ocupação e alertas; a [entrega por webhook](docs/WEBHOOK.md) foi verificada com o receptor local do ERP.

## Validação e limites

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
```

Execute esses comandos antes de enviar alterações; o fluxo de CI também verifica o projeto. Um hook local pode ser configurado pelo desenvolvedor. Vídeos, modelos, eventos locais e credenciais ficam fora do Git.

Os testes cobrem detecção da cena simulada, contagem nos dois sentidos, reprodução de AVI até JSON e vídeo anotado, e formato de entrada do adaptador YOLOX. Neste ambiente, a captura da janela Godot foi verificada com curral vazio (80 quadros, zero contagens) e com duas vacas visíveis; uma reprodução com a porteira produziu uma passagem. Isso demonstra a integração, não precisão em fazenda. Sobreposição de animais, mudança de ângulo e câmera RTSP ainda exigem avaliação com dados reais.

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

A comparação YOLOX-S/Tiny e a configuração de threads de CPU estão em
[docs/DETECTOR_CPU.md](docs/DETECTOR_CPU.md).

A bateria reproduzível de parâmetros, as definições de revocação e permanência,
e o perfil que atingiu as metas locais de 60%/70% estão em
[docs/BATERIA_DETECCAO.md](docs/BATERIA_DETECCAO.md). Os resultados medidos são
restritos aos trechos declarados, sem homologação em campo.

A avaliação contínua diurna/noturna de pelo menos 30 minutos, com download,
checkpoints e métricas por minuto/animal, está em
[docs/AVALIACAO_30_MINUTOS.md](docs/AVALIACAO_30_MINUTOS.md).

Para comparar YOLOX, YOLOv8n e RT-DETR nas mesmas janelas e avaliar um perfil
congelado, consulte [docs/COMPARACAO_DETECTORES.md](docs/COMPARACAO_DETECTORES.md).

Para selecionar a linha e fonte do curral ou ordenha, veja
[docs/PASSAGENS_ACESSO.md](docs/PASSAGENS_ACESSO.md).

A consulta de entradas e saídas por acesso, fonte e sessão está em
[docs/TOTAIS_ACESSO.md](docs/TOTAIS_ACESSO.md).

Para uma cópia H.264 interpolada a 30/60 FPS para apresentação, preservando os
resultados da análise, veja [docs/APRESENTACAO_30FPS.md](docs/APRESENTACAO_30FPS.md).

O ensaio na gravação local de 60 segundos, com 87 combinações de parâmetros e filtros,
rótulos visuais provisórios e falsos positivos explicitados, está em
[docs/BATERIA_60S.md](docs/BATERIA_60S.md). O documento também registra um snapshot
com rótulos oficiais de mais de seis minutos do Cow Tracking; as metas de
qualidade permanecem pendentes.
