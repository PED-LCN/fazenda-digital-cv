# Validação de monitoramento por uma hora

Fonte independente do treinamento do checkpoint MooTrack360: `Maa10.20210304_000000.mp4`, Zenodo 6792640. A gravação tem 3.601,122 s, 1.944 × 2.592 pixels, H.264 e cerca de 20 FPS; o checksum MD5 conferido é `23f0db1f3af100a8ca9b2bfcda8fd5e7`. O registro descreve duas câmeras em um compartimento de pesquisa com 24 vacas e declara CC BY 4.0. Crédito: Victor Bloch, Lilli Frondelius, Claudia Arcidiacono, Massimo Mancino e Matti Pastell, “Video of cows in a barn for training cow's feeding behavior classifier” (2022), DOI 10.5281/zenodo.6792640.

## Protocolo

O pipeline selecionado é o checkpoint MooTrack360 YOLO11l (`configs/models/mootrack360-yolo11l.toml`), com o rastreador de centróides e a passagem desativada. A inferência usa CPU, entrada 800, confiança 0,25, NMS 0,70 e máximo de 100 detecções. Para concluir em tempo operacional, os quadros são amostrados a 1 FPS ao longo da hora completa. Essa cadência mede tendências de ocupação; não mede continuidade de rastreamento nem permite validar contagem de entrada/saída.

A área `vista-completa` cobre o campo visível inteiro, então o valor é quantidade detectada dentro do enquadramento, não a lotação total do estábulo. Este vídeo não traz anotação humana de caixas/ocupação; os resultados são prova operacional em domínio externo, sem alegação de precisão. Uma avaliação de precisão exigiria rotular manualmente quadros de referência.

Nenhum evento é enviado ao backend durante este ensaio. Os eventos v2 e as observações ficam na pasta local ignorada pelo Git:

- `artifacts/validacao-uma-hora-cowfeeding-1fps/occupancy-events.jsonl`
- `artifacts/validacao-uma-hora-cowfeeding-1fps/observations.jsonl`
- `artifacts/validacao-uma-hora-cowfeeding-1fps/run-report.json`
- `artifacts/validacao-uma-hora-cowfeeding-1fps/hourly-occupancy-summary.json`

## Resultado da execução completa

O vídeo foi processado do início ao fim em 3.602 amostras. Há 3.602 eventos de ocupação e 3.602 observações, com identificadores únicos. Os offsets vão de 0 a 3.600.122 ms, sem lacunas nem duplicidades (intervalos de 999–1.000 ms). Não houve falhas de leitura; todas as amostras contêm pelo menos uma detecção.

| Métrica | Resultado |
| --- | ---: |
| Detecções acumuladas | 36.585 |
| Detecções por quadro, média | 10,16 |
| Ocupação detectada, mínimo / mediana / máximo | 6 / 11 / 15 |
| Percentil 95 da ocupação detectada | 13 |
| Quadros sem bovinos detectados | 0 de 3.602 |
| Eventos de passagem | 0 (desativados neste ensaio) |

A ocupação média detectada variou ao longo do vídeo: 7,24 nos primeiros 10 minutos; 9,26 entre 10–20 min; 11,34 entre 20–30 min; 10,71 entre 30–40 min; 10,71 entre 40–50 min; e 11,68 entre 50–60 min. Isso é contagem de detecções visíveis por quadro, não uma contagem de animais únicos. Os relatórios por trecho ficam em `artifacts/validacao-uma-hora-cowfeeding-1fps/segments/`. O relatório consolidado registra a cobertura e os resultados; como a execução precisou ser retomada em blocos, não há uma medição única confiável do tempo total de processamento.

**Conclusão:** o teste operacional de monitoramento por uma hora foi concluído e cobriu toda a linha temporal a aproximadamente 1 FPS usando o checkpoint MooTrack360 YOLO11l. O detector produziu caixas em todo o intervalo e a contagem variou de 6 a 15 animais visíveis. Sem rótulos humanos independentes, isso não comprova precisão de detecção ou de ocupação. A segunda tarefa de passagem continua dependendo de filmagem adequada com cruzamento observável e referência manual.

## Revisão visual de uma amostra e artefato de câmera

Revisei visualmente uma amostra anotada de 60 s iniciada em 20:00 do vídeo. Em 60/60 quadros há caixas; o relatório registra 604 detecções, média de 10,07 caixas por quadro e máximo 12. A inspeção encontrou pelo menos uma caixa sobre o relógio digital embutido no canto superior direito. No arquivo de uma hora, candidatos nessa mesma posição aparecem em 691/3.602 amostras (19,2%), geralmente com confiança entre 0,25 e 0,53. O relógio é texto do vídeo, não evidência de bovino; isso é uma fonte concreta de falsos positivos.

Experimentei recortar a faixa superior de 10% durante a inferência. O recorte retirou as caixas sobre o relógio na amostra, mas mudou a escala/contexto de toda a imagem: o total passou de 604 para 629 detecções e 29 dos 60 quadros tiveram contagens diferentes. Sem rótulos humanos não sabemos se as outras caixas mudaram para melhor; esse recorte não foi adotado.

Implementei uma opção de exclusão por polígono configurável por câmera. Ela filtra caixas cujo centro cai dentro da máscara, depois da inferência e antes do rastreamento, contagem e desenho; não recorta nem redimensiona o quadro analisado pelo modelo e não altera o limiar geral. Na mesma amostra, removeu exatamente as 10 caixas do relógio em 10 quadros e preservou as outras detecções. A configuração de teste fica em `configs/validacao-externa/mootrack-cowfeeding-1h-areas-exclude-timestamp.json`.

Aplicar essa máscara às observações já salvas da hora completa remove 694 caixas em 691 amostras. O total cai de 36.585 para 35.891 (média de 10,16 para 9,96 por amostra); todas as 3.602 amostras continuam com detecções. Este resultado é pós-processamento determinístico das caixas originais, não uma nova inferência nem pontuação de precisão. Arquivos derivados estão em `artifacts/validacao-uma-hora-cowfeeding-1fps/diagnostics/`; os originais foram preservados.

A amostra de inspeção e os overlays com recorte e exclusão estão em `artifacts/demos-cv/cowfeeding-review/segment-20m.mp4`, `segment-20m-roi.mp4` e `segment-20m-excluded.mp4`. Os eventos e observações são locais e não foram enviados ao backend. Use a máscara somente em câmera cuja geometria tenha sido conferida; ela não prova precisão nem é uma demo final.
