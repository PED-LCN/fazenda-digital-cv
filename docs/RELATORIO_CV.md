# Fazenda Digital — relatório técnico de visão computacional

**Corte inicial:** 28/11/2026; última atualização: 03/12/2026. A PR #47 consolidou na `main` o pipeline e ferramentas de avaliação disponíveis no repositório. Alguns resultados abaixo, especialmente os de YOLO11l, usam código, pesos ou artefatos locais experimentais que não acompanham essa versão; seus caminhos são referências históricas, não instruções de instalação. **Escopo:** resultados de pesquisa e testes locais; não equivale a versão implantada ou homologada em fazenda. Estudos diferentes usam cenas, amostras, modelos e protocolos distintos e não constituem um único benchmark.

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

## Atualização de 29/11/2026 — novos ensaios e integração

### Avaliação oficial de uma hora com referência anotada

Não há registro de novo treinamento de pesos nesta rodada. Os novos resultados vêm de avaliações mais longas do checkpoint já treinado. O checkpoint **MooTrack360 YOLO11l** foi executado congelado no vídeo oficial de teste, com entrada 800 px, confiança 0,25, NMS 0,70, máximo 100 caixas e CPU com duas threads. Dos 53.920 quadros decodificados, 3.596 foram amostrados a aproximadamente 1 FPS; a cobertura chegou ao último quadro de referência. A correspondência usa IoU ≥ 0,5 e escala de coordenadas 960/1472. O vídeo, os rótulos, o cartão e o peso têm SHA-256 registrados no arquivo local `cv-monitoring-occupancy-evaluation/artifacts/demos-cv/mootrack360-official/full-hour-yolo11l-1fps/evaluation.json`.

![Taxas de acerto e erro na avaliação oficial](graficos/taxas-sucesso-erro.svg)

![Verdadeiros positivos, falsos positivos e falsos negativos na avaliação de uma hora](graficos/avaliacao-oficial-yolo11l.svg)

| Medida | Resultado |
| --- | ---: |
| Caixas de referência / previstas | 23.360 / 23.724 |
| Verdadeiros positivos / falsos positivos / falsos negativos | 21.725 / 1.999 / 1.635 |
| Precisão / revocação | 91,57% / 93,00% |
| Retenção de detecção após aquisição | 93,02% |
| MAE / viés de ocupação | 0,179 / +0,101 animal por quadro amostrado |
| Tempo de execução | 1.758,08 s para a amostra; não mede vazão da câmera em tempo real |

As oito trilhas rotuladas foram adquiridas. A menor retenção por animal foi 81,69% (ID 0) e a maior, 98,75% (ID 4). Essa retenção usa correspondência de detecção com o ID da referência; **não** mede estabilidade dos IDs produzidos pelo ByteTrack. A precisão mede a sequência oficial amostrada, não operação em uma câmera da fazenda nem acerto de passagens. Comparações com o replay YOLO11n de 30 minutos acima mostram evolução da investigação e dos perfis, mas usam intervalos e cadências diferentes; a diferença numérica não é ganho causal medido em teste pareado.

### Execução de quatro horas sem referência humana

Em MooTrack360 Farm1 Cam1, um processamento a 1 FPS cobriu **14.400 amostras em quatro horas**, com 864.974 detecções e nenhuma amostra vazia. A média foi 60,07 caixas por amostra (mediana 60; mínimo 51; máximo 73). As médias horárias foram 59,50, 58,74, 62,77 e 59,26. O arquivo local `cv-monitoring-occupancy-evaluation/artifacts/validacao-mootrack360-cam1-4h-1fps/extended-analysis-4h.json` registra os agregados. Como não há *ground truth* independente, o gráfico mostra **volume de detecções**, não taxa de sucesso ou erro.

![Média horária de caixas detectadas nas quatro horas](graficos/quatro-horas-deteccoes.svg)

### Backend, regras e segurança

Na branch local `feat/cv-monitoring-queries` do ERP, o recebimento de eventos v2 valida o corpo, exige `Idempotency-Key` igual ao `event_id` e usa token Bearer configurado no servidor. A outbox SQLite do CV preserva o evento para retentativas. A regra de etapa de ordenha inicia entrada ou saída por fazenda e sessão, conta animais ativos no cadastro, registra `wrong_direction` para passagem no sentido oposto e `count_mismatch` ao encerrar com divergência. Os testes locais registrados foram **3 de HTTP no backend** e **10 de webhook/conversão no CV**; a demonstração Godot→CV→API local recebeu três eventos HTTP 201. Esses testes não comprovam implantação remota nem precisão do detector no simulador.

**JWT ainda não foi implementado nesse checkout do backend.** `SecurityConfig` usa `permitAll()` e CORS aberto; os controladores de CV fazem comparação de tokens Bearer estáticos. Isso autentica chamadas específicas do CV quando os segredos estão configurados, mas não fornece identidade de usuário, expiração, papéis ou autorização por fazenda. Para o MVP hospedado, ainda é preciso configurar JWT/RBAC, restringir CORS e testar acesso cruzado entre fazendas, além de publicar migrações e validar o fluxo remoto. Evidência local: `fazenda-digital-erp/backend-java/src/main/java/com/sigg/fazendadigital/infraestructure/SecurityConfig.java` e `cv-monitoring-occupancy-evaluation/docs/ENTREGA_CURTO_PRAZO_CV_BACKEND.md`.

## Atualização de 03/12/2026 — consolidação e integração

A PR #47 reuniu as cadeias de detecção, avaliação, ocupação, aglomeração, acessos e publicação na `main`, no commit de mesclagem `dc8fbaa`. A execução do projeto consolidado e a reprodução dos ensaios disponíveis são descritas em [INSTALACAO_E_USO.md](INSTALACAO_E_USO.md). A integração de streaming de vídeo para o frontend não faz parte desse commit.

Na verificação do commit `6ee33bc`, os **135 testes Python**, Ruff e formatação passaram; no ERP local, **7 testes Java** passaram. Um ensaio entre processos usou o publicador Python, fila SQLite, ERP Java local e banco H2 para enviar os seis tipos previstos no contrato em modo ao vivo e replay. A rejeição de token incorreto, a retentativa autenticada e a ausência de duplicação na fila foram verificadas. Isso comprova a troca naquele ambiente, não configuração hospedada, aceite operacional ou autorização por usuário.

O rastreador com YOLOX Tiny, recortes de 512 px e sobreposição 64 px foi reexecutado nos quadros 101–120 do vídeo MooTrack360 associado ao GT: **20 de 60 posições encontradas, 40 perdidas, nenhuma trilha extra, troca ou fragmento reportados**. A revocação foi 33,3%; esse trecho já havia sido usado na escolha de parâmetros e a escassez de correspondências impede qualificar continuidade. Uma cópia parcial da mídia não decodificou até o quadro 101; outra cópia local permitiu concluir o ensaio. A integridade integral dessa cópia não foi verificada nessa execução.

Um teste operacional separado processou 100 quadros do `video1` Cow Tracking com YOLOX Tiny em quadro inteiro, limiar 0,35 e sem recortes: nenhuma detecção, a 23,49 quadros/s no relatório da execução. A taxa é específica das condições locais e o teste não comparou caixas com GT; não serve como métrica de precisão ou demonstração de desempenho em câmera real. Os resultados experimentais anteriores, inclusive YOLO11l e avaliações longas, continuam sujeitos aos protocolos e limitações já apresentados.
