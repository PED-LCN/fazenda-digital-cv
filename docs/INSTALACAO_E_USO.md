# Instalação e uso em outra máquina

Este guia usa comandos executados na raiz do clone. Os caminhos são exemplos: substitua-os pelos seus arquivos. O código publicado não inclui vídeos, pesos ONNX, credenciais, banco de eventos ou o executável do simulador. Verifique origem, licença e integridade dos arquivos externos antes de usá-los. Não coloque credenciais ou dados de câmera no Git.

## 1. Preparar o projeto

Instale Git e Python **3.12**. Para vídeo, instale FFmpeg e confirme que os codecs necessários estão disponíveis. A captura de janela Godot descrita no README requer Linux com X11/XWayland, FFmpeg e `xprop`; a leitura de arquivo ou RTSP não depende da captura de janela. O suporte em outros sistemas depende das versões disponíveis de OpenCV, ONNX Runtime e FFmpeg; não há validação de todos os sistemas nesta documentação.

```bash
git clone https://github.com/PED-LCN/fazenda-digital-cv.git
cd fazenda-digital-cv
python3.12 -m venv .venv
```

No Linux x86_64, o conjunto de dependências travado foi preparado para Python 3.12:

```bash
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-deps -e .
```

Para outra plataforma, em vez do lock específico de Linux, instale as dependências compatíveis declaradas no projeto:

```bash
.venv/bin/python -m pip install -e '.[onnx,dev]'
```

No Windows, use `py -3.12 -m venv .venv` e substitua `.venv/bin/python` por `.venv\\Scripts\\python.exe` nos comandos. Ajuste também caminhos de arquivos e sintaxe de variáveis ao terminal utilizado. Os exemplos com `PYTHONPATH=src` são para shell Unix; depois da instalação editável, chame os módulos com o Python do ambiente virtual.

Confirme a instalação e os testes:

```bash
.venv/bin/python -m fazenda_cv --help
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
```

O teste de webhook abre um servidor HTTP em loopback. A execução completa requer que o ambiente permita conexões locais. Os testes sintéticos verificam comportamento do código, não acurácia do modelo em uma fazenda.

## 2. Analisar um vídeo

Crie `datasets/`, `models/` e `artifacts/` na raiz e coloque neles seus próprios arquivos. Use um modelo YOLOX ONNX compatível com saída bruta, com classe e tamanho de entrada correspondentes aos pesos. Os padrões do CLI são classe 19 e entrada 416; para outro modelo, ajuste `--class-id` e `--input-size`.

```bash
mkdir -p datasets models artifacts
.venv/bin/python -m fazenda_cv \
  --source datasets/video.mp4 --model models/bovinos.onnx \
  --source-id camera-1 --detection-only \
  --annotated artifacts/video-anotado.mp4 --run-report artifacts/execucao.json
```

O vídeo anotado e o relatório são escritos em `artifacts/`. Retire `--detection-only` e defina `--line X1 Y1 X2 Y2` com coordenadas normalizadas para contar passagens. Valide a direção e a posição da linha em cada câmera antes de interpretar contagens. `--help` descreve as demais opções; [QUALIFICACAO_MODELO.md](QUALIFICACAO_MODELO.md) explica o perfil de modelo e suas limitações.

Para RTSP, substitua `--source` pelo endereço de sua câmera. A URL pode conter credenciais: evite colá-la em arquivos, comandos compartilhados ou logs. A captura tenta reconectar em falhas. A execução do CV e o acesso RTSP dependem da rede e dos codecs do computador.

## 3. Configurar áreas e enviar eventos

Para ocupação e aglomeração, siga os exemplos de [áreas](AREAS_MONITORAMENTO.md), [ocupação](OCUPACAO.md) e [aglomeração](AGLOMERACAO.md). Para passagens por acesso, veja [PASSAGENS_ACESSO.md](PASSAGENS_ACESSO.md). Use identificadores de fonte consistentes nos arquivos de configuração e no ERP.

Para publicar eventos v2, configure o receptor e sua credencial conforme [WEBHOOK.md](WEBHOOK.md). O processo de análise grava na fila com `--outbox`; o publicador é iniciado separadamente. O ERP precisa estar acessível e configurado para receber o token e vincular a fonte à fazenda. Esses exemplos não expõem vídeo para o frontend.

## 4. Reproduzir avaliações

Os documentos de avaliação usam caminhos relativos a esta raiz, como `datasets/`, `models/` e `artifacts/`. Instale ou produza cada entrada indicada antes de executar; arquivos citados como artefatos históricos podem não estar disponíveis. Modelos adicionais, como YOLOv8 ou RT-DETR, exigem as dependências e pesos específicos descritos em [COMPARACAO_DETECTORES.md](COMPARACAO_DETECTORES.md). A disponibilidade dos dados e seu direito de uso devem ser verificados na fonte.

Os parâmetros de um experimento são específicos da fonte e não devem ser tratados como calibração pronta para uma câmera diferente. Registre versão do código, arquivos, hashes, configuração, hardware e divisão dos dados; mantenha testes reservados separados dos dados usados para ajustes.

Para publicar os quadros anotados ao frontend, use `--stream-port 8081` no processo de análise. O stream é contínuo e o processo precisa permanecer ativo. Consulte [TRANSMISSAO_VIDEO.md](TRANSMISSAO_VIDEO.md) para o comando completo, proxy local e configuração de um frontend hospedado.
