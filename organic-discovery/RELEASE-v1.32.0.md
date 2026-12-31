# v1.32.0: o segundo mapa do Refy, a hora da última mudança e os formulários das calculadoras

Desde a v1.31.0, publicada em 30/12/2026, o Observatório fechou o segundo mapa de adoção do Refy Design: as sete famílias que o cruzamento do catálogo v1.51.0 com o site apontou como lacuna real entraram num PR só, separadas por commit (Charts, ReferenceRange, EventTimeline, EmptyState, Skeleton, Segmented e Toast). Na mesma janela, o carimbo de última mudança das séries ganhou a hora da coleta e o diário de mudanças foi corrigido para todas as séries, os formulários das calculadoras foram redesenhados pela régua do Refy que o mantenedor aprovou, a calculadora de preço médio ganhou duas correções de largura e o site publicou a notícia do Relatório Mensal da Dívida de novembro. Foram 5 PRs mergeados desde a v1.31.0, mais este PR do mapa 2, que já sai com a release.

## O segundo mapa do Refy (este PR)

O mapa 2 nasceu da mesma pergunta do mapa 1: o que o Refy Design entrega que o site ainda não usa? A consulta ao MCP público do Refy (servidor v1.51.0, 190 famílias) apontou sete famílias, e cada uma entrou por porte estático, com os tokens do Tema Vidro e sem framework, provada por bancada executável e pela matriz de dispositivos.

Charts: o gráfico das séries é um SVG próprio dentro do embed (docs/embed.html), não uma configuração de Chart.js, então a régua da família foi aplicada nele: legenda nomeada com a unidade do eixo vertical e o eixo horizontal nomeado, descrição textual do gráfico (mínimo, máximo e último valor, com as datas), um único formato de tooltip para mouse, toque e teclado, e a navegação por teclado da família (setas entre os pontos, Home e End para as pontas, Enter ou Espaço fixa o ponto, Escape limpa). A tabela completa dos pontos, que já existia desde a auditoria de acessibilidade de 19/12/2026, continua.

ReferenceRange: o IPCA em 12 meses ganhou a barra com a banda da meta de inflação (1,5% a 4,5%, centro de 3,0%, do CMN), o ponto do valor atual e o selo de status com palavra. A faixa é configuração nos dados do catálogo (série 13522) e aparece nas páginas do IPCA em 12 meses (4,82%, acima da banda), do IPCA mensal pelo acumulado e da meta de inflação (3,00%, dentro da banda), com um único role="meter" para o leitor de tela. A Selic não ganhou faixa, de propósito: a meta da Selic é um ponto definido pelo Copom, sem banda oficial, e faixa inventada é pior que faixa nenhuma. Nenhuma outra série tem faixa configurada.

EventTimeline: a página /mudancas/ virou uma linha do tempo no padrão da família: as revisões e as observações novas da coleta mais recente viram eventos agrupados pela data da coleta, cada um com autor (a coleta do Observatório), hora, conteúdo (indicador, referência, classificação do período e valores de antes e depois, ou o valor novo com o anterior e a variação) e a ação para o diff no GitHub; as coletas anteriores viram grupos de data com um evento cada. A página é só em português (o site em inglês aponta para ela a partir de /en/dados/), então o porte é PT.

EmptyState: um padrão único de vazio (docs/vazio.css) com título que diz o que falta, mensagem curta que diz por que e ação com o próximo passo, aplicado no ICE-UF sem dados (a UF sem nota na edição e a ficha de estado sem nota, com ação para os dados em JSON ou para a metodologia), na busca global sem resultado (título, mensagem e o botão de limpar a busca, nos partials PT e EN), no embed sem observações no recorte e na primeira publicação do diário de mudanças.

Skeleton: a área do gráfico do embed nasce com o esqueleto na forma do conteúdo final e aria-busy, desmarcado quando os dados entram ou a carga falha; a moldura do iframe nas páginas de série ganha um esqueleto com a altura final que some por animação (a CSP não permite handler inline para desligar, e com movimento reduzido ele nem aparece); e os minigráficos da home mostram o esqueleto enquanto a hidratação não desenha. As páginas em inglês não embutem o gráfico, então não ganham a moldura.

Segmented: o seletor de período do embed virou o padrão da família: um radiogroup com uma seleção (6 meses, 1 ano, 2 anos, 5 anos, Tudo), setas que andam a seleção levando o foco, Home e End para as pontas e só a opção escolhida tabulável. A janela padrão segue a de 24 meses, a que o embed sempre mostrou. Com de/ate na URL, quem pediu o embed fixou o recorte e o controle fica escondido, que é o caso dos embeds de notícia.

Toast: um aviso único de resultado para todas as ações de cópia do site, com a região vinda dos partials de navegação e folha e script próprios ligados pelo sync_nav: compartilhar e copiar link das notícias, demonstrativo, referência da página Sobre, link das calculadoras e ferramentas, código e link de embed da Retransmissora, link do recibo do VAR, link do mês do Rebobinador e o código Pix do Apoie. Em /mcp/ (PT e EN), o endereço do servidor ganhou botão de copiar; em /api/, os botões de copiar são do Swagger UI e a confirmação entra por delegação de clique, sem tocar no pacote de terceiros.

## A hora da última mudança e o diário completo (PR #316)

O carimbo de última mudança das séries passou a mostrar data e hora (no fuso de Brasília) quando o dado traz o instante: a Referência continua só com a data, e quem carimba é o coletor, que registra o instante em que observou cada mudança nova, sem backfill inventado. O mesmo PR corrigiu o diário de mudanças para todas as séries: uma observação nova agora mostra o valor da referência anterior e a coluna de variação, e as 78 observações já registradas foram completadas com os valores anteriores a partir do histórico commitado.

## Formulários das calculadoras na régua do Refy (PR #319) e os ajustes do preço médio (PRs #317 e #318)

Os formulários das calculadoras foram redesenhados pela especificação montada a partir do Refy (a régua .fcalc compartilhada), depois de o mantenedor rejeitar o formulário antigo e aprovar o protótipo novo com a condição de funcionar em qualquer dispositivo: a matriz de aparelhos fechou 16 de 16. A página de preço médio é a implementação de referência do desenho. Antes dele, dois PRs corrigiram a mesma calculadora: a tabela de operações passou a caber na largura do cartão e o preço médio ganhou as casas decimais do valor digitado (PR #317), e o seletor de tipo de operação ganhou largura para o rótulo caber com folga (PR #318).

## Notícia do período (PR #320)

O Relatório Mensal da Dívida de novembro, do Tesouro Nacional: a dívida pública federal fechou o mês em R$ 9,673 trilhões e os juros responderam por 94,9% da alta do ano. A matéria diz abertamente o que o site coleta e o que não coleta (o embed é o da dívida bruta, série 13762; o estoque da dívida pública federal o site não coleta), com narração na voz fixa e os extras de LinkedIn e Facebook agendados sem deslocar os posts já marcados.

## Verificação

Cada PR do período entrou com CI verde e merge do mantenedor. A conferência destas notas cruzou os PRs mergeados desde a v1.31.0 com o GitHub: #316, #317, #318, #319 e #320, todos cobertos acima, mais este PR do mapa 2 com a release. A suíte completa e a matriz de dispositivos desta branch fecham a release e estão relatadas no corpo do PR.
