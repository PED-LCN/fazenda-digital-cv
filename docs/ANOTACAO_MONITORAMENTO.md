# Anotação de monitoramento

Liste cada mídia no manifesto antes de rotular. `boxes` registra bovinos em quadros amostrados, com coordenadas `xyxy` normalizadas e região. Em fotos, use `frame_ms: 0`. `episodes` registra intervalos positivos e negativos de `crowding`, `immobility`, `boundary_exit` ou `outside_area` em vídeos; não use fotos para avaliar eventos temporais.

```json
{
  "boxes": [
    {"media_id": "clip_1", "frame_ms": 1000, "region_id": "curral", "xyxy": [0.1, 0.2, 0.4, 0.6]}
  ],
  "episodes": [
    {"media_id": "clip_1", "kind": "crowding", "region_id": "curral", "start_ms": 1000, "end_ms": 4000, "positive": true},
    {"media_id": "clip_1", "kind": "outside_area", "region_id": "curral", "start_ms": 5000, "end_ms": 7000, "positive": false}
  ]
}
```

Um trecho negativo deve representar uma situação em que o alerta seria plausível, mas incorreto, como animais próximos sem aglomeração. Guarde a regra de rotulagem e registre revisão de discordâncias entre anotadores. Separe ajuste e avaliação por vídeo ou origem. O carregador `fazenda_cv.monitoring_annotations.load_monitoring_annotations` valida referências, caixas e intervalos.

## Caixas MOT do MooTrack360

O pacote público `TrackEval_evaluation_code.zip` fornece caixas e IDs temporários por quadro. `read_mot_boxes` lê as caixas MOT e exige que a escala para o vídeo decodificado seja informada. No plano nativo do MP4 (2944 × 2944), as coordenadas MOT são aproximadamente metade da resolução e podem ser projetadas com fator 2. O aplicativo reduz o quadro para 960 × 960; nessa saída, o fator correto é `960/1472=0.652173913`, confirmado na comparação do trecho inicial. Os metadados `seqinfo.ini` declaram 2944 × 2944, mas não refletem o plano de coordenadas efetivamente usado para as caixas.

O início do MP4 correspondente foi obtido por requisição parcial em 15/11/2026 e permanece fora do Git. O arquivo MOT tem 53.920 quadros; o MP4 declara cerca de 53.946 quadros e 14,985 FPS, enquanto `seqinfo.ini` declara 10 FPS. Alinhe por número de quadro, sem converter pelo FPS do INI. Essas caixas permitem avaliar detecção e rastreamento no trecho correspondente. Elas **não** fornecem região autorizada nem episódios de alerta; a issue #3 ainda precisa desses rótulos independentes.

O `gt.txt` local cobre todos os 53.920 quadros anotados e oito IDs. A referência varia
de 3 a 8 animais visíveis por quadro. A avaliação executada até agora usa apenas os
primeiros 150 quadros, onde aparecem três IDs; não representa a variedade de ocupação
da hora completa. Para as observações da aplicação reduzidas a 960 × 960, o fator de
escala correto do GT é `960 / 1472 = 0.652173913`, pois o pacote oficial declara que
as imagens foram reduzidas a 50% antes de gerar as caixas. O valor `2` citado em
registros antigos não deve ser usado para comparar essas observações. O vídeo completo
de 17,59 GB ainda não está local; o trecho de 10 s serve apenas para smoke test.

O GT tem 350.272 caixas. A distribuição por quadro é: 3 bovinos em 1.580 quadros;
4 em 4.760; 5 em 450; 6 em 19.730; 7 em 13.338; e 8 em 14.062. O avaliador
amostra a cada segundo e inclui o último quadro anotado; com
`--require-full-ground-truth`, recusa resultados que não alcancem essa cobertura.
