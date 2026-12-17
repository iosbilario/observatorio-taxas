# Reações nas notícias

Worker público e separado que conta reações com emoji por notícia.
Sem login, sem dado pessoal e sem guardar IP. O navegador do leitor
guarda só qual emoji ele escolheu, em `localStorage`.

## Como publicar

1. No Cloudflare, criar o namespace KV gratuito `observatorio-reacoes`.
2. Trocar `PREENCHER_ID_DO_KV` no `wrangler.toml` pelo id real.
3. Publicar com `npx wrangler deploy` dentro desta pasta, ou conectar
   o repositório no Cloudflare com caminho `/reacoes`.
4. Conferir `https://reacoes.observatoriodetaxas.tec.br/` respondendo
   só para pedidos vindos do domínio do site.

Enquanto o Worker não estiver no ar, as pílulas aparecem na notícia e
a escolha fica guardada no navegador, sem quebrar a leitura.
