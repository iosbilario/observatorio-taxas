# v1.19.0: ranking de notícias, Cloudflare na frente e versão no rodapé

Desde a v1.18.0, também de 17/12/2026, entraram 7 pull requests. A admin privada ganhou o ranking das notícias mais engajadas, o site passou a sair pela Cloudflare e o rodapé passou a mostrar a versão, linkada para esta release.

## Ranking de notícias na admin

A admin privada ganhou o card de notícias mais engajadas, ordenado pela soma das reações com emoji de cada notícia, com a quebra por emoji e barra proporcional ao primeiro lugar. Notícia sem reação entra com zero, para dar para ver o que ainda não engajou. A leitura usa o mesmo armazenamento das reações e só aparece atrás do login, sem expor nada novo ao público.

## Cloudflare na frente do site

O site principal passou a ser servido com o cache da Cloudflare na frente do GitHub Pages, no plano gratuito e sem cartão. Páginas e dados ficam 5 minutos na borda, estáticos 1 hora, e admin e reações sem cache, para a coleta de hora em hora não servir número velho. Entraram também as proteções gratuitas do domínio, com DNSSEC, bloqueio de sondagem em caminhos inexistentes e limite de pedidos nas reações. O Bot Fight Mode ficou desligado de propósito, porque no gratuito ele não tem exceção e pode desafiar robô legítimo de busca e IA, que é canal de distribuição do Observatório.

## Estatística da borda e alertas

A admin ganhou o card da borda da Cloudflare, com pedidos, visitas, cache e erros das últimas 24 horas contados no servidor, cruzado com a régua do GoatCounter. É outra medida, porque aqui entram robô, imagem e erro. As contagens de reações ganharam cache curto de 30 segundos e a admin reaproveita as respostas por 60 segundos só depois do login. Uma verificação de saúde confere site, coleta, admin fechada e reações de hora em hora e só avisa quando algo falha, já que o Health Checks da Cloudflare é de plano pago.

## Versão no rodapé

O rodapé do site todo passou a mostrar a versão atual, linkada para as notas da release. A versão é lida do CITATION.cff, a mesma fonte que o PR companheiro de cada release já atualiza, então ela muda sozinha no próximo release, sem ninguém precisar lembrar do rodapé. Um teste trava versão escrita à mão e confere o link em todas as páginas.

## Correções

A consulta de estatística da borda foi corrigida para o formato que a API aceita, a admin parou de reaproveitar resposta antiga do navegador, que era o que escondia o card da borda mesmo com tudo ligado, e a verificação de saúde aprendeu a lidar com leitura parcial e soluço de rede. O identificador da zona ficou gravado na configuração, para deploy futuro não apagar o que foi cadastrado no painel.

## Verificação

Cada mudança entrou por PR com CI verde nos dois jobs e o pipeline completo regenerando o site sem diff inesperado. Depois das mudanças de painel, home, notícia, indicador, dados, feed, admin, reações e e-mail foram conferidos em produção, e o card da borda foi confirmado logado com os números reais.
