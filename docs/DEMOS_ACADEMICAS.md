# Demonstrações acadêmicas de visão computacional

Os dois replays usam gravações de terceiros, independentes das sessões de treino dos
detectores avaliados. A execução local em CPU produz MP4 anotado, observações e eventos
JSONL, créditos e relatórios. Os IDs são locais à sessão.

| Cenário | Sessão reservada | Evidência |
| --- | --- | --- |
| Monitoramento geral | Rebanho no cocho de feno, outubro de 2025, JaredMcKenzie | Caixas individuais e ocupação na região do cocho. Avaliação em quatro quadros anotados manualmente. |
| Saída da ordenha | Bronów, Polônia, abril de 2025, Mikinisk | Uma saída observável em primeiro plano. O trecho de 18 s inclui o cruzamento e o movimento anterior e posterior. |

A gravação do cocho é CC0 1.0. A da ordenha é CC BY-SA 4.0 e usa o transcode 720p do
Commons. O manifesto registra fonte, autor, licença, divisão e SHA-256 do arquivo
exato. Os MP4s mostram os créditos e cada saída inclui um arquivo com a fonte e
a descrição das alterações. Para compartilhar a adaptação da ordenha, conserve
CC BY-SA 4.0. O manifesto e os rótulos ficam em `configs/demos-academicas/`.
Os vídeos e pesos ficam locais, fora do Git.

Appleton Farms, Massachusetts, setembro de 2024, permanece como diagnóstico de
pastagem com animais próximos. Use o identificador `pasto-denso` para reproduzir
essa medição no mesmo pipeline.

O perfil do cocho usa um recorte de inferência calibrado para esse enquadramento.
As caixas são devolvidas ao quadro completo. O filtro de escala reaproveita a área
mínima publicada na configuração do MooTrack360, 10.000 px² no quadro de
1.472 × 1.472, como fração da imagem. A referência humana cobre os bovinos
distinguíveis na região. [Configuração do MooTrack360](https://github.com/SDU-Robotics/MooTrack360/blob/main/MooTrack360_code/src/configs/tracker_configs.yaml)

## Replays da entrega com YOLO11l pré-treinado

Os arquivos da entrega atual ficam separados dos replays RT-DETR de comparação
descritos abaixo. `artifacts/demos-cv/moo11l-feno-entrega/feno.mp4` é o cenário de
monitoramento geral; `artifacts/demos-cv/moo11l-bronow-entrega/bronow.mp4` é o
cenário de saída da ordenha. Ambos usam o checkpoint local MooTrack360 YOLO11l
(SHA-256 `f96c38d37b3e2de4f605de7ac6e72b78aadfa8b5f42994504ace50f94b37a5bc`),
ByteTrack e gravações distintas dos dados de treino do checkpoint. As origens e os
hashes dos arquivos de entrada coincidem com `configs/demos-academicas/midias.csv`.

No cocho, foram processados 520 quadros; quatro quadros revisados tiveram ocupação
MAE 0,00, precisão e revocação por caixa de 75% (um FP e um FN por quadro). Na
saída de Bronów, 540 quadros produziram uma saída observada em 8,008 s, dentro da
referência de 8–11 s, sem entrada, omissão ou evento extra no trecho de 18 s. Os
relatórios, observações, créditos e vídeos anotados ficam nas respectivas pastas.
O vídeo do cocho é CC0 1.0; Bronów é CC BY-SA 4.0; o checkpoint é CC BY-NC-SA 4.0,
logo o uso do checkpoint e de suas exportações permanece não comercial. Os vídeos
de saída conservam a atribuição e os termos próprios de cada gravação.

## Modelos e licenças

- O [checkpoint RT-DETR R50 da PekingU](https://huggingface.co/PekingU/rtdetr_r50vd/tree/df939e661d8c52e80608d1ec566561aabd25a4e7)
  declara Apache-2.0 e identifica COCO como dados de treinamento. As duas gravações
  são posteriores. O cartão verifica o peso Safetensors e a configuração de modelo e entrada.
- [MooTrack360 v1.1](https://zenodo.org/records/20287681) declara CC BY-NC-SA 4.0
  nos [metadados do registro](https://zenodo.org/api/records/20287681), que inclui
  `Trained models.zip` e `MooTrack360_source_code.zip`. Os vídeos usados na
  comparação com MooTrack360 foram gravados nos EUA e na Polônia, fora das fazendas dinamarquesas
  do estudo. YOLO11n e YOLO11l são elegíveis para o ensaio acadêmico não comercial.
  O runtime [Ultralytics](https://www.ultralytics.com/license) entra como dependência
  opcional desse perfil. O código do MooTrack360 tem sua própria licença CC BY-NC-SA 4.0.
- O ByteTrack é usado por meio do [Supervision 0.25.1](https://pypi.org/project/supervision/0.25.1/),
  MIT, em CPU. O uso de RT-DETR passa por Transformers e PyTorch. Os termos
  do checkpoint externo da ETH no Drive requerem confirmação própria.

## Reproduzir

Use Python 3.12. Em um ambiente dedicado, instale a Fazenda Digital e as dependências
de CPU. O OpenCV headless do projeto atende ao replay. A instalação sem dependências
do Supervision evita instalar uma segunda variante do OpenCV no mesmo ambiente.

```bash
python3.12 -m venv .venv-demo
.venv-demo/bin/python -m pip install -e .
.venv-demo/bin/python -m pip install --index-url https://download.pytorch.org/whl/cpu \
  'torch==2.8.0' 'torchvision==0.23.0'
.venv-demo/bin/python -m pip install 'transformers==4.57.6' \
  'scipy<2' matplotlib defusedxml pyyaml requests tqdm pillow
.venv-demo/bin/python -m pip install --no-deps 'supervision==0.25.1'
```

Obtenha os três arquivos do RT-DETR indicados no cartão `rtdetr.toml`.
O cartão aponta para a pasta de modelos da worktree vizinha `cv-monitoring`.
Para outro local, copie o cartão, atualize `path` e passe `--model-card`.
Obtenha os vídeos nos URLs abaixo e use os nomes indicados.

```bash
mkdir -p artifacts/demos-cv/media
curl --fail --location --output artifacts/demos-cv/media/feno.webm \
  'https://upload.wikimedia.org/wikipedia/commons/e/e1/Herd_of_cows_enjoying_hay.webm'
bronow='Automatic_cow_milking_system_at_work_in_Bron%C3%B3w.webm'
curl --fail --location --output artifacts/demos-cv/media/bronow.webm \
  "https://upload.wikimedia.org/wikipedia/commons/transcoded/b/b4/$bronow/$bronow.720p.vp9.webm"
```

```bash
.venv-demo/bin/python scripts/demo_academica.py monitoramento \
  --media-dir artifacts/demos-cv/media --output artifacts/minha-demo
.venv-demo/bin/python scripts/demo_academica.py acesso \
  --media-dir artifacts/demos-cv/media --output artifacts/minha-demo
```

Os perfis especializados usam `--confidence-threshold 0.25 --cpu-threads 2`
e requerem `ultralytics==8.3.230` com o OpenCV indicado pelo pacote.
Cada cartão informa onde colocar o checkpoint extraído de `Trained models.zip`
e verifica o SHA-256 antes de carregar o arquivo.

| Cartão | Membro do ZIP |
| --- | --- |
| `configs/demos-academicas/mootrack360.toml` | `Trained models/yolo11n/train_ultralytics/weights/best.pt` |
| `configs/demos-academicas/mootrack360-yolo11l.toml` | `Trained models/yolo11l/train_ultralytics/weights/best.pt` |

O portão é um segmento finito. Um track precisa ter observações sucessivas dos
dois lados, e o percurso entre elas precisa interceptar o segmento. A orientação
da linha define o sentido. O JSONL v2 exportado da fila local conserva o `access_id`
e o relógio de replay.

Para verificar arquivos já produzidos, repita o comando com `--audit-only`.
São esperados 520 quadros na demo geral e 540 na de acesso. Os resultados de
ocupação são amostrais. Na ordenha, cada cruzamento tem de coincidir no sentido
e no intervalo de referência, com tolerância de um quadro na comparação temporal.
O relatório também reaplica o rastreador de centróides às mesmas caixas para
isolar a contribuição do rastreador. As medições cobrem as gravações apresentadas.

## Resultados da primeira entrega

| Replay | Quadros | Resultado |
| --- | ---: | --- |
| Cocho, RT-DETR + ByteTrack | 520 | Precisão de 82,4% e revocação de 87,5% por caixa em quatro quadros revisados. MAE de 1,25 bovino por quadro e viés de +0,25 na região. |
| Saída da ordenha, RT-DETR + ByteTrack | 540 | Uma saída em 7,975 s, zero entradas e zero eventos extras ou omitidos no trecho. O acesso ficou registrado no JSONL v2 como `saida-ordenha`. |
| Pasto denso, RT-DETR + ByteTrack | 501 | MAE de 4,00 bovinos e viés de +4,00 nos quatro quadros revisados. |
| Pasto denso, MooTrack360 YOLO11n + ByteTrack | 501 | MAE de 6,75 bovinos nos mesmos quadros. No acesso, o YOLO11n perdeu a saída de referência. |

O YOLO11l do MooTrack360 teve MAE de 4,50 nos quatro quadros de Appleton,
avaliados como amostra. Os dois vídeos da apresentação usam RT-DETR + ByteTrack.
A renderização final do cocho reaproveita a inferência dos 520 quadros e
reexecuta o filtro de escala, o rastreamento e a sobreposição. Seu relatório
de desempenho de inferência está separado do relatório da renderização.

Os cinco YAMLs oficiais de detector, execução, câmera, rastreador e visualização
foram extraídos do ZIP por faixa HTTP. Eles conferem com o checkout dos autores
no commit `9782faa9ca2702f29298f0a5af58046a83a79f8d`. O download integral do
ZIP de código ficou parcial. O checkout contém o código usado no ensaio de
ConfTrack em CPU. O ensaio exigiu adaptações locais de importação e de NumPy
e registrou a mesma saída do ByteTrack com as mesmas detecções do RT-DETR.
