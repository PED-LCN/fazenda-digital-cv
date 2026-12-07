# Vídeos externos para validação do CV

Os arquivos brutos ficam em `data/external/`, que é ignorado pelo Git. Eles não são demos aprovadas até inspeção visual, checagem de integridade e execução do pipeline.

| Fonte | Material selecionado | Licença declarada | Uso indicado |
|---|---|---|---|
| [MooTrack360, Zenodo 15470268](https://zenodo.org/records/15470268) | sequência não anotada `5-hour-farm1-sample-sequence-cam1.zip`, 62.408.264.648 bytes; MD5 validado `c960b9b22ab1ad51851a386a73919b36` em 28/11/2026; arquivo lista um MP4 não anotado | CC BY-NC-SA 4.0 | Validação longa de monitoramento e movimento. O benchmark do projeto separa 1.500 imagens de treino, vídeo anotado de 1 hora para avaliação e sequências sample não anotadas; confirmar os arquivos internos depois da extração antes de chamá-los de independentes do treino. |
| [MooTrack360, Zenodo 20287681](https://zenodo.org/records/20287681) | `1hour_annotated_sequence.mp4`, 18.890.553.141 bytes (17,59 GiB), MD5 esperado `a02f16e91a60dcb276d9746760e02cbd`, 53.920 quadros anotados no `gt.txt`; vídeo separado das imagens de treino | CC BY-NC-SA 4.0 | Avaliação quantitativa de detecção no vídeo inteiro, com caixas MOT e IDs por quadro. Está em download; até agora só o trecho de 10 s foi pontuado. |
| [Vídeo de comportamento alimentar, Zenodo 6792640](https://zenodo.org/records/6792640) | `Maa10.20210304_000000.mp4`, segmento de aproximadamente 1 hora, uma das câmeras de um compartimento com 24 vacas; MD5 esperado `23f0db1f3af100a8ca9b2bfcda8fd5e7` | CC BY 4.0 | Conjunto externo ao treino do checkpoint MooTrack360; bom candidato para monitoramento geral e comparação de domínio. A cena ainda deve ser inspecionada para confirmar se oferece cruzamento claro de linha/portão para a segunda demonstração. |

## Download em andamento

Os downloads começaram no ambiente em 27/11/2026. O ZIP de cinco horas foi validado pelo MD5 oficial; uma retomada defeituosa havia anexado bytes extras, então preservamos somente o prefixo validado do tamanho oficial. O MP4 anotado continua em transferência retomável por `Range`; só será promovido para arquivo de teste após atingir 18.890.553.141 bytes e passar no MD5 `a02f16e91a60dcb276d9746760e02cbd`. A gravação independente CowBhave, de cerca de 755 MB, já foi baixada e teve o MD5 conferido. Nenhum vídeo de teste é uma demonstração aprovada.

```bash
md5sum data/external/mootrack360/5-hour-farm1-sample-sequence-cam1.zip
md5sum data/external/cow-feeding-behavior/Maa10.20210304_000000.mp4
```

Use a atribuição dos autores e DOI para qualquer visualização/publicação. CC BY-NC-SA proíbe uso comercial e exige compartilhar adaptações cobertas sob a mesma licença. CC BY exige crédito, link da licença e indicação de alterações. As licenças de datasets não mudam as obrigações AGPL do runtime Ultralytics nem autorizam distribuição comercial do checkpoint MooTrack360.

Outras opções verificadas: CVB tem 502 clipes de 15 s sob CC BY-NC-SA 4.0, útil para análise de comportamento mas curto para passagem; MmCows oferece gravações/recortes longos, porém a licença MIT declarada pelo GitHub é do código e não esclarece os direitos dos vídeos; CBVD-5 informa 96 horas de gravação e acesso livre para pesquisa, mas a licença de redistribuição dos arquivos não ficou explícita. Por isso, não iniciamos o download desses dois últimos.
