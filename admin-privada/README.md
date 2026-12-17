# Admin privada

Admin do Observatório fora do GitHub Pages: Cloudflare Worker servindo a
página e os JSONs de um KV privado, atrás do Cloudflare Access liberado só
para o e-mail do Leandro. Custo zero nos planos gratuitos (Worker, KV e
Zero Trust até 50 usuários).

## Setup, na ordem

1. Criar conta no Cloudflare: https://dash.cloudflare.com/sign-up
2. Workers & Pages, criar namespace KV chamado `observatorio-admin` e copiar
   o id para `wrangler.toml` (campo `id` de `kv_namespaces`).
3. Preencher `ALLOWED_EMAILS` no `wrangler.toml` com o e-mail liberado.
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
6. Zero Trust, Access, Applications: adicionar aplicação para
   `admin.observatoriodetaxas.tec.br`, política Allow só para o e-mail do
   Leandro, login por código no e-mail ou Google.
7. GitHub, Settings, Secrets and variables, Actions: criar os secrets
   `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_KV_NAMESPACE_ID` e
   `CLOUDFLARE_API_TOKEN` (token criado no Cloudflare com permissão só de
   KV, colado direto no GitHub, nunca em chat) e a variável
   `ADMIN_MODO_PRIVADO` com valor `1`.
8. Rodar o monitor e o workflow de backlinks uma vez e conferir a admin
   nova logado e deslogado (deslogado tem que cair na tela do Access).
9. Só depois: PR de remoção da admin pública (`docs/admin/`, `docs/admin.js`,
   `docs/data/stats.json`, `docs/data/backlinks.json`, `data/stats.json`,
   `data/backlinks.json`) e validação de 404 nos caminhos antigos.

Limite honesto: o histórico do Git continua com os números agregados até a
migração. Reescrever histórico não vale o estrago por dado agregado sem dado
pessoal nem credencial.
