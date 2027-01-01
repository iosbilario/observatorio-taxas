# v1.35.0: teto de tempo em toda coleta e o MCP dentro da checagem de saúde

Desde a v1.34.0, publicada em 01/01/2027, entraram 2 PRs, os dois de infraestrutura e confiabilidade. O fio que amarra o período é simples de contar: uma execução que trava não pode mais ficar pendurada sem ninguém perceber, e um serviço que o público usa não pode ficar fora da vigilância. Os quatro workflows de coleta que ainda rodavam sem limite ganharam teto de execução, e com isso todo workflow do repositório tem um, e a checagem de saúde que confere o site de hora em hora passou a conferir também o servidor MCP, com a paciência que um serviço que dorme no plano gratuito pede. Para quem visita, os endereços das páginas, os dados e a API continuam os mesmos, e nada muda no uso do site nem do MCP.

## Teto de execução nos workflows de coleta (PRs #338 e #339)

Os workflows de publicação, de validação, de datasets, de IndexNow e o que mantém o MCP acordado já tinham teto de tempo. Quem não tinha era justamente quem coleta, que é quem conversa com serviço de fora e pode ficar esperando uma resposta que não vem.

O PR #338 colocou 15 minutos no `monitor.yml`, que é a coleta de hora em hora das séries, da agenda, do Focus e do Tesouro Direto, e 10 minutos no `backlinks.yml`, a coleta semanal de quem cita o Observatório. O PR #339 fechou a outra metade no mesmo dia: 10 minutos no `combustiveis.yml`, a coleta dos preços da ANP de sábados e terças, e 15 minutos no `taxas-juros.yml`, a coleta semanal das taxas de juros de crédito no serviço Olinda do Banco Central.

O efeito prático é que uma coleta travada agora morre sozinha no teto e aparece como execução falhada no Actions, em vez de ocupar a fila por horas até o limite genérico da plataforma. Coleta que demora de verdade continua tendo folga, porque os tetos ficaram bem acima do tempo normal de cada uma, e a coleta seguinte roda do zero na tentativa seguinte.

## O servidor MCP na checagem de saúde (PR #338)

A checagem de saúde gratuita do Observatório, o `scripts/verificar_saude.py`, conferia o site no ar, a coleta pelo carimbo público do `meta.json`, a admin fechada para quem não logou e as reações respondendo. O servidor MCP, que é público e atende assistentes como ChatGPT e Claude, ficava fora dela: ele podia cair e a rotina de hora em hora não avisava nada.

Ele entrou na lista. A checagem agora chama o `/health` dele e só considera o MCP de pé com resposta 200, e a mensagem de tudo certo passou a citar o MCP junto dos outros. A parte delicada é que ele roda no plano gratuito do Render e dorme sem uso, e acordar leva cerca de 1 minuto. Uma chamada com o timeout comum de 20 segundos confundiria sono com queda e a rotina apitaria à toa. A busca do MCP tem regra própria, com até 90 segundos por chamada (o mesmo teto que o workflow `mcp-acordado` usa) e uma segunda rodada antes de a falha virar problema. Três testes novos cobrem o comportamento: o MCP que acorda na segunda tentativa não gera problema, o que fica fora de verdade aparece na lista e a busca dele usa mesmo o timeout generoso.

A documentação acompanhou a mudança nesta release. A página da Cloudflare em `desenvolvimento/CLOUDFLARE.md`, que é onde a checagem de saúde está descrita, listava só site, coleta, admin e reações e ganhou o MCP com a espera para ele acordar. O README em português, o README em inglês e o Guia do desenvolvedor ganharam o teto de cada coleta na descrição dos quatro workflows.

## O que muda para quem contribui

- **Toda execução de workflow tem teto.** Quem criar ou mexer num workflow define o `timeout-minutes` do job, como os de coleta ganharam agora (15 minutos para monitor e taxas de juros, 10 para combustíveis e backlinks).
- **A checagem de saúde cobre também o MCP.** Mudança no servidor MCP conta com a conferência de hora em hora do `scripts/verificar_saude.py`, e sono do Render não é queda: a espera de até 90 segundos por chamada e a segunda tentativa fazem parte do comportamento esperado.

## O que muda para quem usa os dados

- Os endereços das páginas, os arquivos em /data/ e a API não mudam.
- Quem consome o servidor MCP não ganha limite novo nesta release. O que muda é que uma queda dele passa a ser detectada pela mesma rotina que vigia o site, em vez de depender de alguém tropeçar nela.

## Verificação

Cada PR do período entrou com merge do mantenedor, e a conferência de cada um está registrada no corpo dele:

- **#338**: tetos de 15 minutos no monitor e de 10 minutos no backlinks, e a checagem de saúde com o MCP dentro, com 3 testes novos para o MCP dormindo, o MCP fora e o timeout generoso da busca dele.
- **#339**: tetos de 10 minutos no combustíveis e de 15 minutos no taxas de juros, fechando os quatro workflows de coleta.

A suíte completa desta branch, do jeito que o CI roda (site e MCP), e a conferência de que a geração não altera arquivo versionado fora dos desta release estão relatadas no corpo do PR da release.
