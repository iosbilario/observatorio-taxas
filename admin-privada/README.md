# Admin privada

Admin do Observatório fora do GitHub Pages: Cloudflare Worker servindo a
página e os JSONs de um KV privado, com login pelo GitHub liberado só para o usuário `iosbilario`. Sem
Cloudflare Access, porque o Zero Trust Free exige método de pagamento.
Custo zero nos planos gratuitos de Worker e KV.

## Setup, na ordem

1. Criar conta no Cloudflare: https://dash.cloudflare.com/sign-up
2. Workers & Pages, criar namespace KV chamado `observatorio-admin` e copiar
   o id para `wrangler.toml` (campo `id` de `kv_namespaces`).
3. GitHub, Settings, Developer settings, OAuth Apps: criar app com
   callback `https://admin.observatoriodetaxas.tec.br/auth/callback`,
   copiar o Client ID para `GITHUB_CLIENT_ID` no `wrangler.toml` e
   cadastrar os segredos direto no Worker, sem passar por chat nem repo:
   `npx wrangler secret put GITHUB_CLIENT_SECRET` e
   `npx wrangler secret put SESSION_SECRET` (valor aleatório longo).
4. Deploy: dentro desta pasta, `npx wrangler login` e `npx wrangler deploy`.
   O login abre o navegador do próprio Leandro; nenhum token passa por chat.
5. DNS: o domínio está no Registro.br. Para o custom domain funcionar, o
   Cloudflare precisa gerenciar o DNS da zona ou o subdomínio. Caminho sem
   mexer no site principal: adicionar a zona no Cloudflare só se aceitar
   trocar os nameservers no Registro.br, replicando antes os registros
   atuais (A do apex para o GitHub Pages e CNAME do www). Sem trocar
   nameserver, alternativa é delegar só `admin` com registros NS no
   Registro.br para uma zona separada, se o plano permitir. Conferir no
   painel o que ele pede antes de salvar qualquer registro.
6. Sem Access: a barreira é o login do GitHub no próprio Worker, escopo
   mínimo `read:user`, sessão HttpOnly Secure SameSite=Lax de 7 dias.
7. Coletores: nada a configurar. Eles gravam no KV pelo endpoint
   `/api/coleta/` do Worker, apresentando a credencial que já têm no step
   (token do GoatCounter para stats, chave do Bing para backlinks), que o
   Worker valida na fonte antes de aceitar. Sem token do Cloudflare.
8. Rodar o monitor e o workflow de backlinks uma vez e conferir a admin
   nova logado e deslogado (deslogado tem que cair no login do GitHub e a API responder 401).
9. Só depois: PR de remoção da admin pública (`docs/admin/`, `docs/admin.js`,
   `docs/data/stats.json`, `docs/data/backlinks.json`, `data/stats.json`,
   `data/backlinks.json`) e validação de 404 nos caminhos antigos.

Ranking de notícias engajadas: o card soma as reações com emoji de cada
notícia, da maior para a menor, com a quebra por emoji. A leitura usa o
binding `REACOES_KV`, o mesmo namespace do Worker público de reações,
servida só atrás do login em `/api/noticias-engajadas`. Os títulos vêm do
feed público de notícias e notícia sem reação entra com zero.

Limite honesto: o histórico do Git continua com os números agregados até a
migração. Reescrever histórico não vale o estrago por dado agregado sem dado
pessoal nem credencial.
