# Expor o vídeo anotado do CV ao frontend

O processo do CV pode publicar os quadros anotados por HTTP MJPEG. O frontend recebe apenas imagens por essa rota; os eventos JSON de passagem, ocupação e alertas continuam nos fluxos próprios descritos em [WEBHOOK.md](WEBHOOK.md) e [CONTRATO_EVENTOS_V2.md](CONTRATO_EVENTOS_V2.md).

## Preparar a execução

Siga [INSTALACAO_E_USO.md](INSTALACAO_E_USO.md) para criar o ambiente Python. O repositório não inclui vídeos nem pesos ONNX. Para detecção em vídeo, providencie um modelo YOLOX ONNX compatível com a saída bruta aceita pelo adaptador e confirme que origem e licença permitem o uso. Veja [QUALIFICACAO_MODELO.md](QUALIFICACAO_MODELO.md). O CLI usa classe bovino 19 e entrada 416 por padrão; ajuste os valores se o modelo exigir outra configuração.

## Iniciar o stream de um replay

Execute na raiz do clone, substituindo os dois caminhos por arquivos existentes na máquina:

```bash
.venv/bin/python -m fazenda_cv \
  --source /caminho/para/video.mp4 \
  --model /caminho/para/modelo-bovino.onnx \
  --source-id camera-demo \
  --stream-port 8081 \
  --loop
```

O comando aplica detecção, rastreamento e contagem; não use `--detection-only` se quiser contar cruzamentos. A linha de contagem padrão é apenas um ponto de partida: calibre-a para coincidir com o acesso no enquadramento, usando `--line x1 y1 x2 y2` com coordenadas normalizadas entre 0 e 1. Uma contagem produzida pelo modelo não substitui a validação dos cruzamentos contra anotações do vídeo.

`--loop` reinicia o arquivo quando ele termina. Para uma fonte RTSP, informe a URL em `--source` e retire `--loop`. O tempo de processamento depende do detector e do hardware; o stream acompanha os quadros processados, não promete a taxa de quadros original do arquivo.

## Abrir o endpoint

Com o processo ativo, abra `http://127.0.0.1:8081/stream.mjpg` no navegador que está no mesmo computador. O servidor aceita também `GET /`. A resposta é contínua e usa `multipart/x-mixed-replace; boundary=frame`; feche a aba e interrompa o processo com `Ctrl+C` ao terminar.

| Propriedade | Valor |
| --- | --- |
| Método e rota | `GET /stream.mjpg` |
| Endereço padrão local | `http://127.0.0.1:8081/stream.mjpg` |
| Tipo de conteúdo | `multipart/x-mixed-replace; boundary=frame` |
| Quadros | JPEG anotado, sem áudio |

O endpoint `GET /status` retorna JSON com `available`, `source_id`, `frame`, `detections`, `entries` e `exits`. `detections` descreve o último quadro processado; `entries` e `exits` são os totais acumulados na sessão. Antes do primeiro quadro, `available` é `false`. A resposta usa `Cache-Control: no-store` e permite CORS para que o frontend leia as métricas pelo proxy. Isso é um resumo para demonstração; os eventos completos continuam no fluxo de eventos do CV.

## Consumir no frontend local

Para uma verificação simples, um `<img>` pode apontar diretamente ao endpoint local:

```jsx
export function CameraCv() {
  return (
    <img
      src="http://127.0.0.1:8081/stream.mjpg"
      alt="Quadros anotados pelo sistema de visão computacional"
    />
  );
}
```

O endereço local funciona quando o navegador e o processo CV estão no mesmo computador. Em uma aplicação Vite, outra opção é encaminhar uma rota same-origin para o CV:

```js
server: {
  proxy: {
    '/api/camera-stream': {
      target: 'http://127.0.0.1:8081',
      changeOrigin: true,
      rewrite: () => '/stream.mjpg',
    },
  },
}
```

Nesse caso, o componente usa `src="/api/camera-stream"`. O proxy evita que o componente dependa de um host diferente. Ele deve ser configurado no próprio frontend; esta aplicação CV não instala nem configura o proxy.

## Frontend hospedado

Uma página servida pela Vercel ou por outro host remoto não consegue alcançar o `127.0.0.1` do computador onde o processo CV está rodando. O serviço CV precisa ter um endereço HTTPS acessível ao frontend, por exemplo por meio de um túnel autorizado ou de um host dedicado. Configure o proxy/rewrite do frontend para encaminhar a rota de vídeo a `https://seu-host/stream.mjpg` e faça um novo deploy.

O endpoint não possui autenticação própria. Evite expor câmeras ou gravações sem controle de acesso. Use replays autorizados e identifique-os na interface como replay, não como câmera ao vivo.

## Conferir a demonstração

1. Inicie o processo CV e abra a rota local; confirme que novos quadros chegam e que há detecções no vídeo.
2. Abra a rota do frontend local e confirme que o elemento de vídeo consome o proxy.
3. Para Vercel, confirme a URL HTTPS final no dispositivo da apresentação e verifique que o túnel/host CV permanece ativo durante todo o consumo do stream.
4. Se demonstrar contagem, confirme separadamente a posição da linha e os eventos de passagem em relação às anotações do vídeo.
