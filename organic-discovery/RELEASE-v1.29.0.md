# v1.29.0: calculadoras financeiras e tributárias e navegação remodelada

Desde a v1.28.0, publicada em 28/12/2026, o Observatório ganhou uma família de calculadoras financeiras e tributárias, públicas, gratuitas e sem cadastro, que rodam no navegador sobre regras versionadas com vigência e fonte oficial. Entraram o comparador de renda fixa, o cálculo de DARF em atraso, o simulador de empréstimos e financiamentos e a apuração simplificada de ações. O período fecha também o trabalho de metadados do dataset do Kaggle, atualiza duas notícias com o fechamento do dia e remodela o menu principal e a home a partir das métricas de acesso do próprio site. O sitemap chegou a 1.072 endereços.

## Metadados do dataset do Kaggle (PRs #268 e #269)

O pipeline mensal de datasets passou a aplicar, depois de publicar a versão, a atualização de metadados que grava a descrição de cada arquivo e os descritores de coluna dos arquivos tabulares, os dois itens que a página do dataset no Kaggle apontava como pendentes. A atualização reconstrói as configurações a partir do arquivo de metadados, então a proveniência digitada na interface entrou no exportador, para não ser apagada a cada rodada. A plataforma rejeita, nesse caminho mais estrito, sete das nove palavras-chave do pacote, e o publicador passou a filtrar essas sete só do arquivo da atualização, mantendo a lista completa na criação e nas versões (PR #269). A rodada seguinte fechou verde nas duas plataformas, com o Kaggle e o Hugging Face publicando a mesma versão.

## Fundação de regras e comparador de renda fixa (PR #271)

As quatro famílias de cálculo ganharam arquivos de regras versionados (regras/renda-fixa.json, regras/bolsa.json, regras/darf-atraso.json e regras/credito.json), cada regra com vigência, fonte oficial e data de conferência, e um índice de fontes em regras/FONTES.md. As regras entram no pacote de dados do site e o motor de cálculo se recusa a calcular numa data sem versão de regra vigente. O núcleo trabalha com dinheiro em centavos e é o mesmo para as quatro calculadoras.

O comparador de renda fixa compara CDB e Tesouro Direto prefixado com o imposto de renda regressivo, o IOF dos resgates antes de 30 dias e a custódia da B3 de 0,20% ao ano, e LCI e LCA com o regime decidido pela data de emissão: as emitidas e integralizadas até 31/12/2026 seguem isentas e as emitidas a partir de 01/01/2027 têm o IRRF de 5% da Lei 15.588/2026, relida no texto oficial durante a implementação. A página mostra a equivalência entre o título tributado e o isento, o rendimento real e a memória de cálculo de cada produto.

## DARF em atraso (PR #274)

A calculadora de DARF em atraso aplica a multa e os juros da Lei 9.430/1996 usando a série mensal da Selic que o próprio site coleta, com a memória de cálculo aberta e a legislação aplicada identificada na página. A conferência de amostras contra o Sicalc segue como portão manual e a página se declara simulação. No caminho, a análise do CodeQL apontou um alerta de XSS no código novo (texto digitado pelo usuário voltando ao HTML sem escapar) e a correção foi no código, com os valores entrando por textContent, até o alerta zerar. Um defeito que a suíte não pegava, a página carregar a série da Selic sem passá-la ao motor, foi achado no teste de ponta a ponta da interface e corrigido no mesmo PR.

## Empréstimos e financiamentos (PR #276)

O simulador calcula Price e SAC, com carência, IOF financiado ou descontado na liberação (parâmetros do Decreto nº 6.306/2007), custo efetivo total mensal e anual pela taxa interna de retorno do fluxo, na fórmula da Resolução CMN nº 4.881/2020, tabela de amortização completa, amortização antecipada comparando reduzir prazo e reduzir parcela e a comparação de duas ofertas. A taxa inicial vem preenchida com a mediana da modalidade na seção de juros por banco do próprio site, com a janela e a data da coleta ao lado, e segue editável. O caso de teste âncora reproduz o exemplo resolvido da Calculadora do Cidadão do Banco Central (R$ 1.290,00 a 1,99% ao mês em 4 meses, parcela de R$ 338,70); o total diverge em um centavo do publicado pela calculadora oficial, por causa da convenção de arredondamento do motor, e a divergência está documentada no teste e no PR. A página é simulação de custo, sem indicação de instituição nem de operação.

## Preço médio e apuração simplificada de ações (PR #277)

A apuração de ações calcula preço médio com custos, lucro e prejuízo, compensação de prejuízos por caixa (comum a 15% e day trade a 20%), a isenção das vendas de até R$ 20 mil no mês só na caixa comum e os dados do DARF 6015, com importação de lista colada e estado na URL. Os casos de teste incluem o caso resolvido da Receita, conferido centavo a centavo (imposto de R$ 1.495,05 e DARF de R$ 1.492,05). Ficaram fora, por falta de confirmação oficial, os dividendos de BDR e a caixa separada de prejuízos de FII e Fiagro, registrados como limitação no PR.

## Notícias do período (PRs #270, #272, #273 e #275)

A notícia do crédito de novembro saiu das Estatísticas Monetárias e de Crédito do Banco Central de 28/12/2026: inadimplência total de 5,2%, recorde da série revisada desde março de 2011, inadimplência das famílias de 6,3% e juro médio do crédito livre de 50,4% ao ano, com o embed da série 21082 da própria coleta. A matéria entrou primeiro sem a narração, por um merge feito no meio da preparação, e o PR #272 completou o pacote com o áudio de 7 minutos e 2 segundos, corrigiu um link interno quebrado e devolveu a suíte ao verde; o PR #273 ajustou o teste que contava o ícone do player em notícia sem narração. A notícia do ataque dos Estados Unidos a Cuba ganhou a atualização de fechamento na mesma URL (PR #275), com a PTAX oficial de 28/12 em R$ 5,6691, queda de 0,15% sobre a de 24/12, e a narração regerada com os fatos novos.

## Menu e home pelas métricas de acesso (PR #279)

Um estudo sobre as métricas da admin do site (janela de 30 dias) mostrou que a navegação interna é a maior origem de visitas e que o menu apontava a entrada de calculadoras para a página antiga de reajuste, deixava notícias no fim e mantinha dois itens sem tráfego registrado, enquanto juros por banco e combustíveis estavam fora do menu. A remodelação foi pontual: o menu passou a ter Indicadores, Calculadoras, Notícias, Juros por banco, Combustíveis e Painel, com o item de calculadoras apontando para o hub novo, e o Rebobinador e o VAR da Economia desceram para o bloco Explore da home, onde já apareciam. Na home, Notícias e Indicadores por tema subiram na ordem dos blocos. O desenho em vidro, as respostas rápidas do topo e a home em inglês não mudaram.

## Verificação

Cada PR do período entrou com CI verde e merge do mantenedor, e as peças foram conferidas em produção depois dos merges: as quatro calculadoras e o hub respondendo, o menu novo no ar na home e a notícia do crédito com o player da narração. O período inclui ainda a atualização da dependência do servidor MCP de 2.4.0 para 2.4.1 (PR #278). A suíte completa fecha esta release com 803 testes.
