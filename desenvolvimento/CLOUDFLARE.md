# Cloudflare no plano gratuito

Decisão de Leandro em 17/12/2026: ligar as cinco melhorias da
Cloudflare só se forem sem custo. Plano gratuito, sem cartão e sem
plano pago. Item que pedir pagamento fica de fora e é registrado aqui.

## Estado conferido em 17/12/2026

- DNS da zona na Cloudflare, conta gratuita.
- `admin.observatoriodetaxas.tec.br` e
  `reacoes.observatoriodetaxas.tec.br` são Workers com domínio próprio.
- O site principal ainda responde direto do GitHub Pages, sem a nuvem
  da Cloudflare na frente: os registros do apex e do `www` estão só
  como DNS, sem proxy. É por isso que ainda não há cache de borda nem
  estatística de borda do site principal.
- E-mail do domínio continua no ImprovMX, com MX e TXT replicados.

## 1. Cache na frente do GitHub Pages

No painel, nesta ordem, conferindo o site depois de cada passo:

1. SSL/TLS em Full. Não usar Flexible, que cria laço de redirecionamento
   com o GitHub Pages forçando HTTPS.
2. Ligar o proxy, a nuvem laranja, no apex e no `www`. Não mexer nos
   registros de e-mail, MX e TXT, que ficam sem proxy.
3. Conferir home, uma notícia, um indicador, `/data/meta.json`, o feed
   e o e-mail. Se algo quebrar, desligar o proxy volta ao estado atual.
4. Regras de cache, que no gratuito são 10, nesta ordem:
   - Admin e reações: nunca guardar em cache. Elas já respondem
     `no-store`, a regra é cinto e suspensório.
   - Dados, `/data/*`, feeds e sitemap: guardar na borda por 5 minutos
     e no navegador por 1 minuto. A coleta tenta de hora em hora, então
     o número velho dura no máximo 5 minutos.
   - Páginas HTML: guardar na borda por 5 minutos. Notícia nova pode
     levar até 5 minutos para aparecer para quem já visitou.
   - CSS, JavaScript, fontes e imagens: guardar na borda por 1 hora.
     Os nomes de arquivo não mudam a cada deploy, então prazo maior
     serviria visual velho depois de uma correção.
5. Always Online ligado, para servir cópia guardada se o GitHub Pages
   cair. Cache Reserve e APO são pagos e ficam de fora.

## 2. Proteções gratuitas do domínio

- Always Use HTTPS ligado e TLS mínimo 1.2.
- Browser Integrity Check ligado.
- Conjunto de regras gerenciado gratuito da Cloudflare ligado.
- Regras próprias de WAF, 5 no gratuito: bloquear sondagem conhecida
  em caminhos que o site não tem, como `/.env`, `/.git/`, `/wp-admin`
  e `/xmlrpc.php`, sem tocar em caminho real do site.
- Uma regra de limite de pedidos, que é o teto do gratuito, no caminho
  das reações, para abuso não virar custo nem poluir a contagem.
- DNSSEC ligado na zona e DS publicado no Registro.br.
- Bot Fight Mode fica desligado de propósito: no gratuito ele não tem
  exceção e pode desafiar robô legítimo de busca e de IA, que hoje é
  canal de distribuição do Observatório. Proteção que espanta leitor
  não é proteção aqui.

## 3. Estatística da borda na admin

O código já está na admin privada: card de borda das últimas 24 horas,
cruzado com o GoatCounter, atrás do login. Para ligar, no painel:

1. Criar token de API só de leitura, permissão Zone Analytics Read,
   restrito à zona `observatoriodetaxas.tec.br`. Nada além disso.
2. No Worker `observatorio-admin`, cadastrar o token como secret
   `CLOUDFLARE_ANALYTICS_TOKEN`, colando direto no painel, nunca no
   chat nem no repositório.
3. Cadastrar o id da zona como variável `CLOUDFLARE_ZONE_ID`.
4. Recarregar a admin logado e conferir o card. Sem token, o card diz
   que ainda não está ligado e o resto da admin segue normal.

A borda só conta o site principal depois do proxy do item 1. Antes
disso, ela enxerga basicamente admin e reações.

## 4. Cache curto nas contagens

Feito no código, sem painel:

- Reações: contagem pública guardada 30 segundos na borda, por notícia
  e por origem permitida. Reagir apaga a entrada daquele centro de
  dados na hora e a resposta de quem reagiu nunca vem do cache.
- Admin: stats, backlinks, ranking e borda reaproveitados por 60
  segundos dentro do Worker, só depois do login, com resposta
  `no-store` para fora. Coleta nova limpa o cache do que ela gravou.

## 5. Alertas de queda e de coleta parada

Health Checks da Cloudflare é recurso de plano pago e fica de fora.
O substituto gratuito é `scripts/verificar_saude.py`: confere site no
ar, coleta pelo carimbo público, admin fechada deslogada, reações
respondendo e o servidor MCP respondendo no `/health`, e sai com erro
quando algo está fora. A conferência do MCP espera ele acordar, porque
ele roda no plano gratuito do Render e dorme sem uso: são até 90
segundos por chamada, com nova tentativa antes de acusar problema,
para sono não virar alarme de queda. Quem chama de hora
em hora é o agendador do Muse ou um workflow do GitHub, e o aviso
chega ao Leandro pelo chat ou pelo e-mail do GitHub.

No painel, ligar só as notificações gratuitas que existirem para a
zona, como ataque DDoS e vencimento de certificado, sem aceitar
qualquer tela que peça plano ou cartão.

## Fora por custo

- Health Checks e alertas de origem da Cloudflare: plano pago.
- Cache Reserve, APO, Super Bot Fight Mode e regras gerenciadas
  completas de WAF: plano pago.
- Zero Trust Access: já descartado antes por pedir cartão.
