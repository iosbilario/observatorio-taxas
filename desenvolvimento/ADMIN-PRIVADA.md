# Migração da admin para fora do GitHub Pages

Decisão de Leandro em 17/12/2026, caminho B da auditoria: admin em
`admin.observatoriodetaxas.tec.br`, Cloudflare Worker + KV + login do GitHub só para
o e-mail dele, coletores entregando em armazenamento privado e página
pública removida ao final.

## Estado conferido em 17/12/2026

- DNS de `observatoriodetaxas.tec.br` no Registro.br (`b.sec.dns.br`,
  `c.sec.dns.br`), apex e www apontando para o GitHub Pages.
- `admin.observatoriodetaxas.tec.br` ainda não existe.
- Nenhum login Cloudflare salvo; conta e DNS são passos do Leandro.

## Ordem segura

1. Código pronto e mergeado com a admin pública ainda no ar: pasta
   `admin-privada/`, modo privado nos coletores desligado por padrão.
2. Leandro cria a conta Cloudflare, o KV, o OAuth App do GitHub e o deploy, seguindo
   `admin-privada/README.md`. Atenção ao DNS: custom domain no Cloudflare
   pede zona gerenciada por ele; replicar os registros atuais antes de
   qualquer troca de nameserver no Registro.br, para o site principal não
   cair.
3. Secrets e variável `ADMIN_MODO_PRIVADO=1` no GitHub Actions. A partir
   daí os coletores gravam só no KV e param de commitar os JSONs.
4. Validar a admin nova logado e deslogado, e uma coleta completa.
5. PR final removendo `docs/admin/`, `docs/admin.js`,
   `docs/data/stats.json`, `docs/data/backlinks.json`, `data/stats.json` e
   `data/backlinks.json`, com 404 conferido nos caminhos antigos.

## Limites honestos

- Histórico do Git guarda os números agregados até a migração; não há como
  despublicar sem reescrever histórico, e não vale por dado agregado.
- `data/backlinks-conhecidos.json` continua no repositório: é o registro
  manual de citações conquistadas, sem tráfego nem segredo. Se um dia
  incomodar, ele também pode ir para o KV.
- Sem `ADMIN_MODO_PRIVADO=1`, nada muda. Com o modo ligado e credencial
  faltando, o coletor não grava em lugar nenhum e avisa no log: falha
  segura, nunca volta a publicar por engano.

## Env dos workflows (aplicar pelo GitHub, token sem escopo workflow)

Nos steps de coleta de `monitor.yml` (fetch_stats) e `backlinks.yml`
(fetch_backlinks), adicionar ao `env:` existente:

```yaml
          ADMIN_MODO_PRIVADO: ${{ vars.ADMIN_MODO_PRIVADO }}
          CLOUDFLARE_ACCOUNT_ID: ${{ secrets.CLOUDFLARE_ACCOUNT_ID }}
          CLOUDFLARE_KV_NAMESPACE_ID: ${{ secrets.CLOUDFLARE_KV_NAMESPACE_ID }}
          CLOUDFLARE_API_TOKEN: ${{ secrets.CLOUDFLARE_API_TOKEN }}
```

O espelho em `desenvolvimento/backlinks-workflow.yml` já traz o bloco.
