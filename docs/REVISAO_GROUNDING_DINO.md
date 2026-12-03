# Sugestões de caixas com Grounding DINO

Prepare uma cópia local de uma revisão de
[Grounding DINO base](https://huggingface.co/IDEA-Research/grounding-dino-base)
com os pesos `safetensors`, configurações e tokenizer. Registre a revisão
baixada. Use o ambiente opcional descrito na comparação de detectores.
Escolha quadros novos para anotação, de preferência com oclusão, animais
próximos e diferentes condições de luz.

```bash
PYTHONPATH=src .venv/bin/python scripts/grounding_dino_review.py suggest \
  --model models/grounding-dino-base --output artifacts/revisao-01 \
  datasets/novos/01.jpg datasets/novos/02.jpg
```

Confira cada imagem original junto da versão com caixas laranja. Anote em
`review.csv` quantas sugestões foram aceitas, corrigidas ou descartadas,
quantas caixas precisaram ser adicionadas e o tempo total de revisão em
segundos por imagem. Salve as caixas finais no conjunto de rótulos revisados.
O `suggestions.json` guarda somente as propostas do modelo e a procedência.

```bash
PYTHONPATH=src .venv/bin/python scripts/grounding_dino_review.py summarize \
  --suggestions artifacts/revisao-01/suggestions.json \
  --review artifacts/revisao-01/review.csv
```

Para decidir se vale expandir, compare o tempo por quadro com anotação
manual em outra amostra equivalente, pelo mesmo revisor e mantendo as mesmas
regras de conferência.
