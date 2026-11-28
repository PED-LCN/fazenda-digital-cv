# Fazenda Digital — relatório técnico de visão computacional

**Corte:** 28/11/2026. Os documentos experimentais e artefatos citados por caminho local ainda não foram publicados na `main`; os números e protocolos essenciais estão reproduzidos neste relatório. **Escopo:** resultados locais registrados nas branches e worktrees do projeto; não equivale a versão implantada. As métricas de estudos diferentes têm cenas, amostras, modelos e protocolos distintos e não devem ser comparadas como se fossem um único benchmark.

## Objetivo, arquitetura e medidas

O CV busca detectar bovinos em vídeo, estimar ocupação de regiões, acompanhar indivíduos temporariamente e identificar cruzamentos de um acesso. O pipeline separa fonte (Godot, arquivo, RTSP), detector, rastreador, geometria de áreas/linhas, regras de evento e publicação. A saída pode ser JSONL, vídeo anotado ou fila SQLite para entrega HTTP. `track_id` identifica uma trilha na fonte e sessão, não um animal permanentemente.

Neste relatório, **precisão** = TP/(TP+FP), **revocação** = TP/(TP+FN), **MAE de ocupação** = média de |contagem prevista − referência| por quadro, e **viés** = média da diferença assinada. Correspondência de caixas usa IoU ≥ 0,5 nos ensaios indicados. Retenção ou permanência mede cobertura de detecção de um ID anotado; não prova que o rastreador manteve a mesma identidade. FPS medido em CPU não é FPS da mídia. Metas locais são critérios de engenharia, não certificação operacional.

## Evolução e motivação dos modelos

1. **Protótipo Godot e YOLOX ONNX.** A regra de cor viabilizou a demonstração do fluxo completo no simulador. YOLOX Tiny/S forneceu um adaptador real substituível, mas no `video1` ETH o Tiny detectou apenas 2,9% das referências; S em quadro completo chegou a 32,0% de revocação. Recortes elevaram a revocação de S a 64,4%, ao custo de 1.384 ms de latência mediana por quadro. Era necessário aumentar a cobertura de bovinos pequenos sem inviabilizar o processamento.
2. **Comparação YOLOv8n, YOLOX e RT-DETR.** Nos mesmos 90 quadros de desenvolvimento do `video1`, YOLOv8n ETH em quadro completo obteve o melhor equilíbrio inicial: precisão 90,8%, revocação 84,6%, retenção 98,6% e mediana 74,6 ms. RT-DETR alcançou revocação 87,0%, mas precisão 42,4% e mediana 2.113 ms; recortes pioraram falsos positivos e custo. Essa comparação motivou sair do caminho YOLOX como detector principal, sem declarar YOLOv8n homologado.
3. **Validação longa e checkpoint bovino YOLO11l MooTrack360.** O perfil YOLO11n do replay de 30 minutos subcontou animais e falhou nas metas. O YOLO11l pré-treinado, com cartão e parâmetros congelados, melhorou a detecção em 8-Calves e cobriu vídeos ETH completos. A escolha atual é **candidata provisória** por cenário: requer sessões independentes da fazenda e revisão de licença antes de distribuição.
4. **Diagnósticos complementares.** Grounding DINO foi estudado para apoiar anotação offline, não como detector operacional. Recortes de 960 px melhoraram contagem em quatro janelas MooTrack360, porém um ID ficou com permanência de 26,7%; recortes em 30 quadros difíceis de 8-Calves não melhoraram F1. Máscara de exclusão removeu falsos positivos de relógio embutido, mas depende da geometria da câmera.

### Benchmark inicial: 90 quadros ETH `video1`

| Detector/perfil | Precisão | Revocação | Retenção | Latência mediana |
| --- | ---: | ---: | ---: | ---: |
| YOLOX Tiny, quadro completo | 63,8% | 2,9% | 50,9% | 58,6 ms |
| YOLOX S, quadro completo | 82,8% | 32,0% | 78,8% | 229,6 ms |
| YOLOX S, recortes | 73,8% | 64,4% | 95,0% | 1.384,2 ms |
| YOLOv8n ETH, quadro completo | 90,8% | 84,6% | 98,6% | 74,6 ms |
| RT-DETR R50, quadro completo | 42,4% | 87,0% | 98,9% | 2.112,8 ms |

Fonte: `cv-monitoring-detectors/artifacts/comparacao-01/comparison.csv` (artefato local, fora do Git). O conjunto foi usado para desenvolvimento; retenção alta pode coexistir com animais nunca adquiridos. Não extrapolar latência para outro hardware ou pipeline completo.

## Resultados de validação

### Detecção e contagem

| Cenário e protocolo | Modelo | Resultado | Interpretação |
| --- | --- | --- | --- |
| MooTrack360, 26.974 quadros consecutivos rotulados (~30 min) | YOLO11n, quadro completo | P 89,86%; R 78,84%; MAE 0,855; viés −0,838; erro ≤1 em 79,31% | **Reprovou** metas provisórias MAE ≤0,50, |viés| ≤0,25 e ≥95% dos quadros com erro ≤1. Subcontagem concentrada especialmente nos minutos 24–36. |
| Cow Tracking `video6`, 45.025 quadros (~1 h) | perfil do ensaio `validation-11` | P 94,72%; R 88,85%; MAE quadro inteiro 0,836; fileira esquerda 0,810; direita 0,106; corredor 0,020 | Apenas direita e corredor atingiram as metas locais de contagem. Geometrias específicas, sem extrapolação. |
| 8-Calves, 900 imagens e 7.249 caixas | RT-DETR R50 / YOLO11l | RT-DETR: P 72,6%, R 54,3%, MAE 2,39. YOLO11l: P 91,1%, R 87,1%, MAE 0,69 (6.311 TP, 615 FP, 938 FN) | Favorece YOLO11l para ocupação nessa partição, mas mede imagens estáticas, não passagens. |
| Cocho, quatro quadros anotados de vídeo de 520 quadros | RT-DETR / YOLO11l | MAE 1,25 / 0; P/R por caixa 82,4/87,5% / 75/75% | A contagem correta de YOLO11l ocultou trocas entre caixa correta e falsa; amostra pequena. |
| Appleton, pasto denso, quatro quadros | RT-DETR / YOLO11l | MAE 4,0 / 4,5 | Oclusão impede contagem confiável com ambos os perfis. |

Fontes: `cv-monitoring-detectors/artifacts/mootrack360-farm1-area1-01/fisheye-review/annotated-long/RELATORIO_FINAL.md` (artefato local, fora do Git), `cv-monitoring-detectors/artifacts/mootrack360-farm1-area1-01/fisheye-review/validation-11/VALIDACAO.md` (artefato local, fora do Git) e `cv-monitoring-occupancy-evaluation/docs/RESULTADO_TESTES_MODELOS_PRE_TREINADOS.md` (checkout local experimental).

O ajuste do YOLO11l de NMS 0,45/máximo 300 para NMS 0,70/máximo 100, na mesma partição 8-Calves, elevou R de 84,1% para 87,1% e F1 de 0,883 para 0,891, baixando MAE de 0,90 para 0,69; P caiu de 93,1% para 91,1%. Não houve novo treinamento. Uma varredura exploratória de confiança de 0,10 a 0,60 manteve 0,25 como valor provisório: em 0,30 o F1 foi 89,08% contra 89,04% em 0,25, mas com menos caixas corretas. Esses dados já serviram para escolher parâmetros, portanto não são teste final independente. `cv-monitoring-occupancy-evaluation/docs/RESULTADO_TESTES_MODELOS_PRE_TREINADOS.md` (checkout local experimental).

### Vídeos longos, rastreamento e passagem

Nos vídeos ETH completos `video3` (diurno, 27.030 quadros, 1.801,52 s) e `video4` (noturno, 22.512 quadros, 1.800,50 s), o YOLO11l congelado obteve, respectivamente, revocação **86,0% / 95,9%**, precisão **64,4% / 72,8%** e retenção global **86,4% / 96,2%**. Ambos falharam no critério de retenção mínima de 70% **para cada animal**: ID 0 do diurno 15,9% e ID 4 do noturno 6,7%. A inferência média em CPU foi **3,25 / 2,32 quadros/s**, sem comprovar tempo real. `cv-monitoring-occupancy-evaluation/docs/AVALIACAO_30_MINUTOS.md` (checkout local experimental).

No `video6`, o rastreador por centróides teve **154 trocas de ID** entre referências inequívocas; o ID 1 foi detectado em **10.378/44.265** oportunidades (23,44%). Um rótulo duplicado tornou a continuidade de outros IDs inconclusiva. O segmento virtual teve **4 cruzamentos pareados, 8 extras e 0 perdidos**. O acesso ainda requer filmagem e referência humana aceitas para qualificar contagem de entrada/saída. Na demonstração curta de saída da ordenha, RT-DETR e YOLO11l encontraram **1/1 saída** em 18 s, sem eventos extras; um cruzamento isolado não estabelece taxa de erro. `cv-monitoring-detectors/artifacts/mootrack360-farm1-area1-01/fisheye-review/validation-11/VALIDACAO.md` (artefato local, fora do Git) · `cv-monitoring-occupancy-evaluation/docs/RESULTADO_TESTES_MODELOS_PRE_TREINADOS.md` (checkout local experimental).

### Operação de uma hora e alertas

Em vídeo externo CowFeeding de **3.601,122 s**, o YOLO11l processou **3.602 amostras a ~1 FPS**, sem lacunas ou falhas de leitura, produzindo 36.585 detecções (média 10,16 por amostra; mínimo/mediana/máximo de ocupação visível 6/11/15). Não há rótulos humanos dessa hora, logo isso verifica cobertura temporal e execução, **não acurácia**. Um relógio embutido gerou caixas em 691 amostras; a máscara geométrica removeu 694 caixas sem alterar as outras detecções salvas, reduzindo a média para 9,96. Foi pós-processamento, não nova inferência. `cv-monitoring-occupancy-evaluation/docs/VALIDACAO_COWFEEDING_1H.md` (checkout local experimental).

O protótipo de alerta de aglomeração gerou **6 alertas correspondentes, 23 extras e 9 omissões** no replay registrado. A revisão humana dos episódios e a calibração por área permanecem abertas; não há taxa de acerto operacional estabelecida. `cv-monitoring-occupancy-evaluation/artifacts/validacao-aglomeracao/revisao/REVISAO.md` (artefato local, fora do Git).

## Limitações e trabalho pendente

| Prioridade | Evidência do problema | Trabalho necessário |
| --- | --- | --- |
| Dados da própria fazenda | Todos os números acima vêm de cenas públicas ou demonstrações. | Registrar câmeras, ângulos, horários, oclusões e acessos reais; separar sessões de treino, ajuste e teste; anotar caixas, IDs, ocupação, cruzamentos e episódios de alerta. |
| Treinamento e generalização | Subcontagem, falsos positivos, baixa retenção individual e falha em pasto denso. | Treinamento/ajuste fino com volume representativo, revisão humana de rótulos e avaliação reservada por câmera e cenário. Não reutilizar a sessão de teste para ajustar limiares. |
| Hardware e tempo real | YOLO11l mediu 2,32–3,25 quadros/s nos vídeos longos em CPU; 1 FPS bastou apenas para tendência de ocupação. | Medir no equipamento alvo, com decodificação, rastreamento, visualização e fila juntos; considerar GPU/edge, modelos menores ou amostragem somente após medir perda de eventos. Uma GTX 1050 Ti foi considerada para teste de ajuste, sem prova aqui de treinamento viável. |
| Identidade, passagens e alertas | Retenção por ID falhou em vídeos longos; `video6` teve 154 trocas e 8 cruzamentos extras. | Melhorar associação e geometria, anotar acessos reais, medir erros por sentido/episódio e latência; validar imobilidade, saída de área e aglomeração contra revisão humana. |
| Integração e operação | Publicação HTTP foi demonstrada com receptor local; estado do serviço hospedado não está comprovado por esses ensaios. | Revisar/implantar rotas e migrações do ERP, cadastrar câmera-fazenda, configurar segredos, confirmar idempotência e consultas com teste ponta a ponta. |
| Distribuição | Checkpoint MooTrack360 CC BY-NC-SA 4.0; runtime Ultralytics AGPL-3.0; projeto sem licença declarada no checkout consultado. | Definir licença e estratégia de distribuição antes de uso comercial. `cv-monitoring-occupancy-evaluation/docs/YOLO11_APP.md` (checkout local experimental). |

## Síntese

O primeiro MVP demonstrou aquisição de vídeo, inferência, rastreamento, eventos e integração local. A fase seguinte produziu avaliações longas e comparações reproduzíveis, identificando YOLO11l como candidato mais promissor em alguns cenários. O aceite de campo permanece pendente: desempenho varia por região e animal, os acessos e alertas têm erros, e a vazão medida em CPU é inferior à taxa nativa de vídeo. A próxima decisão de modelo deve seguir uma bateria anotada da situação real e medição no hardware de implantação.
