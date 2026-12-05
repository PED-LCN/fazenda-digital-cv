# Consumir a transmissão do CV no frontend

Este guia descreve a transmissão MJPEG do processo de CV. Confirme que o checkout do CV oferece `--stream-port` em `python -m fazenda_cv --help`.

## Iniciar a transmissão

Na raiz desse checkout, com o ambiente Python do projeto ativo:

```bash
python -m fazenda_cv \
  --source datasets/demo.mp4 --model models/yolox_tiny.onnx \
  --source-id camera-demo --detection-only --stream-port 8081 --loop
```

Substitua o vídeo e os pesos pelos seus arquivos. `--loop` repete o arquivo até encerrar o processo. Para RTSP, informe a fonte da câmera e retire `--loop`. No exemplo, `--detection-only` mostra as detecções. Para demonstrar passagens, retire essa opção e configure a linha na porteira. A velocidade de exibição segue a capacidade de processamento do CV.

## Contrato do endpoint

| Item | Valor |
| --- | --- |
| Método e rota | `GET /stream.mjpg` |
| URL local | `http://127.0.0.1:8081/stream.mjpg` |
| Tipo de resposta | `multipart/x-mixed-replace; boundary=frame` |
| Conteúdo | Sequência contínua de quadros anotados em JPEG, sem áudio |

O navegador abre a URL diretamente no processo de CV. Os eventos de passagem, ocupação e alertas continuam no fluxo separado do ERP. A rota entrega somente imagem.

## Exibir no React

Use um elemento `<img>`, que recebe o MJPEG diretamente. No projeto Vite, configure a URL completa em `VITE_CV_STREAM_URL` no arquivo `.env.local` para a execução local:

```dotenv
VITE_CV_STREAM_URL=http://127.0.0.1:8081/stream.mjpg
```

```jsx
export function CameraCv() {
  const url = import.meta.env.VITE_CV_STREAM_URL;
  if (!url) return <p>Transmissão não configurada.</p>;

  return <img src={url} alt="Imagem anotada da câmera de demonstração" />;
}
```

Para a aplicação hospedada, exponha a porta 8081 por um túnel HTTPS autorizado e acessível ao navegador da apresentação. Configure `VITE_CV_STREAM_URL` no ambiente de build com `https://seu-host/stream.mjpg` e gere uma nova implantação se a URL mudar. O endereço `127.0.0.1` sempre aponta para o computador de quem abriu a página. Variáveis `VITE_` são públicas. O endpoint local não tem autenticação própria, então controle o acesso no túnel ou na rede e use material autorizado.

## Conferir antes da apresentação

1. Abra a rota diretamente em um navegador. Verifique se aparecem quadros novos, se o vídeo chega ao fim e se volta ao início quando o replay estiver em loop.
2. Abra a URL HTTPS no dispositivo que será usado na apresentação. Depois confira a imagem na tela hospedada. Se ficar em branco, verifique a URL final, o processo de CV, os logs da captura e se o túnel encaminha a resposta contínua.
3. Identifique o arquivo como **replay** na interface. Se a apresentação incluir contagem, confira separadamente se os cruzamentos aparecem nos eventos e se os totais coincidem com a anotação manual.
