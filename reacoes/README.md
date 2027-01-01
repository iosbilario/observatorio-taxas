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

Nenhum workflow deste repositório faz deploy deste Worker (o
`deploy-admin.yml` publica só a admin privada). Então mergear uma
mudança aqui não publica nada sozinho: depois do merge, rodar
`npx wrangler deploy` dentro desta pasta, com a mesma versão usada
no deploy da admin. Se um dia o repositório for conectado no painel
da Cloudflare com caminho `/reacoes`, esse passo passa a ser o
deploy dessa conexão e este texto precisa ser atualizado.

## Logs

O `wrangler.toml` liga o Workers Logs com `[observability] enabled = true`,
a mesma forma da admin privada. Isso vale a partir do deploy acima:
sem deploy, o Worker em produção continua sem guardar logs.

## Backup das contagens

As contagens vivem só neste KV. O workflow semanal
`.github/workflows/backup-reacoes.yml` roda
`scripts/backup_reacoes.py` e grava o retrato em
`data/reacoes-backup.json`, commitando só quando algo muda.

A leitura tenta primeiro a API de KV da Cloudflare com os secrets
que o repositório já tem (`CLOUDFLARE_API_TOKEN` e
`CLOUDFLARE_ACCOUNT_ID`, os mesmos do deploy da admin), porque só ela
enxerga as chaves `audio:<slug>` dos plays, que não têm leitura
pública. Se esse token não tiver permissão de leitura do KV, o
script cai para a leitura pública do próprio Worker
(`GET /?slug=...` com a origem do site, uma chamada por notícia do
repositório) e o retrato sai marcado como parcial, sem os plays.
Chaves `limite:` (hash de IP com validade de um minuto, proteção
contra abuso) nunca entram no backup.

## Reproduções da narração

O mesmo Worker conta os plays da narração "Ouvir esta notícia" na
rota `POST /audio` (corpo `{"slug": "..."}` e cabeçalho `X-Ouvir: 1`),
gravando `audio:<slug>` no mesmo KV. É o site quem chama, uma vez por
carregamento de página, em fire-and-forget: o play nunca espera a
contagem. A leitura dos totais é só na admin privada, no ranking de
notícias engajadas; nada é exibido publicamente.
