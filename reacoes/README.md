# Reações nas notícias

Worker público e separado que conta reações com emoji por notícia.
Sem login, sem dado pessoal e sem guardar IP. O navegador do leitor
guarda só qual emoji ele escolheu, em `localStorage`.

## Como publicar

1. Namespace KV gratuito `observatorio-reacoes` já criado no Cloudflare,
   com o id real no `wrangler.toml`.
2. Publicar com `npx wrangler deploy` dentro desta pasta, ou conectar
   o repositório no Cloudflare com caminho `/reacoes`.
3. Conferir `https://reacoes.observatoriodetaxas.tec.br/` respondendo
   só para pedidos vindos do domínio do site.

Enquanto o Worker não estiver no ar, as pílulas aparecem na notícia e
a escolha fica guardada no navegador, sem quebrar a leitura.
