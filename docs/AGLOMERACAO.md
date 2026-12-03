# Alerta de aglomeração por região

O CLI pode emitir um evento `crowding` v2 quando uma região permanece com a contagem igual ou acima do limite por uma duração mínima. Cada episódio contínuo emite um único evento. Uma medição abaixo do limite encerra o episódio. Uma lacuna acima do intervalo máximo invalida a continuidade. O replay usa o relógio do vídeo.

A configuração é por fonte e lista regiões já presentes no arquivo de áreas. Exemplo para ensaio:

```json
{
  "source_id": "cam",
  "regions": {
    "baia": {"threshold": 4, "duration_ms": 5000, "max_gap_ms": 250}
  }
}
```

Use `--areas-config` e `--crowding-config` com o identificador de fonte correspondente. `--alert-events` grava os alertas em JSONL. `--outbox` também insere os alertas v2 na fila persistente. A saída de passagens do CLI continua seguindo o contrato v1.

```bash
PYTHONPATH=src .venv/bin/python -m fazenda_cv \
  --source video.mp4 --source-id cam --model modelos/yolox_s.onnx \
  --detection-only --areas-config areas.json --crowding-config aglomeracao.json \
  --alert-events artifacts/alertas-v2.jsonl --outbox artifacts/eventos.sqlite
```

O evento inclui o limiar, a contagem no disparo, a duração observada, a região e o instante da confirmação. Em replay, o início observado pode ser recuperado por `video_offset_ms - data.duration_ms`. A regra usa contagem estimada na área e exige calibração de região, limite e duração antes de uso operacional.

## Ensaio offline no Cow Tracking

O replay local reaproveitou as detecções dos 45.025 quadros de video6 e as comparou com intervalos calculados a partir das caixas oficiais. Usou 4 animais por 5 s nas fileiras e 1 animal por 2 s no corredor para testar a regra temporal. Cada alerta teve direito a um único pareamento dentro de um intervalo de referência já confirmado.

| Região | Corretos | Extras | Omitidos |
|---|---:|---:|---:|
| Fileira esquerda | 1 | 7 | 0 |
| Fileira direita | 2 | 5 | 2 |
| Corredor lateral | 3 | 11 | 7 |
| Total | 6 | 23 | 9 |

O ensaio mede concordância com a regra de contagem. A validação de aglomeração operacional depende de limites aprovados e episódios humanos positivos e negativos. Os resultados e a configuração do diagnóstico estão em `artifacts/validacao-aglomeracao` quando rodados no ambiente do projeto.

Para reproduzir, use o banco completo emitido pelo avaliador contínuo e um banco SQLite de referência com a tabela `regions(frame, counts)`. O campo `counts` guarda um objeto JSON com contagens oficiais por região. Ambos devem cobrir os mesmos quadros. A referência do video6 foi gerada pelo script `reference_video6.py` da rodada de validação. O avaliador confere o fim do replay e o alinhamento antes de produzir o relatório e os eventos.

```bash
PYTHONPATH=src .venv/bin/python scripts/evaluate_crowding.py \
  --database replay.sqlite3 --reference referencia.sqlite3 \
  --areas areas.json --config aglomeracao.json --source-id cam \
  --width 2560 --height 1440 --output artifacts/resultado-aglomeracao
```
