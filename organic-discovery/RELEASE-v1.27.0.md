# v1.27.0: a Rodada 2, juros por banco e combustíveis

Desde a v1.26.0, de 27/12/2026, o Observatório ganhou duas seções alimentadas por fontes oficiais fora do catálogo de séries do SGS: as taxas de juros de crédito por instituição, do serviço Olinda do Banco Central, e os preços de combustíveis do levantamento da ANP. Com elas, o site passou a se apresentar como indicadores e preços de fontes oficiais, e o sitemap chegou a 1.064 endereços.

## Taxas de juros por banco (PRs #247 e #248)

A seção /taxas-de-juros/ publica a taxa média de 29 modalidades de crédito por instituição financeira, a partir do conjunto de taxas de juros de operações de crédito do Portal de Dados Abertos do Banco Central, servido pelo serviço Olinda taxaJuros v2. A licença do conjunto é a ODbL, confirmada no campo de licença do portal (license_id odc-odbl) antes da implementação. A coleta é semanal, às quartas, às 10h47 de Brasília, e grava um retrato versionado em data/taxas_juros.json, em passo separado da coleta horária do SGS.

O retrato de estreia traz a janela de apuração de 4 a 10 de dezembro de 2026 nas modalidades de janela diária e novembro de 2026 nas mensais de financiamento imobiliário, com 818 linhas e 177 instituições distintas. Cada página de modalidade traz a tabela completa ordenada por taxa, e o índice mostra menor, mediana e maior de cada modalidade. As páginas avisam que são médias de contratos fechados, não ofertas, e que a ordem é só numérica, sem recomendação de instituição ou de crédito, sem destaque promocional e sem link de contratação. As duas linhas com taxa de 0,00% que a fonte publica foram mantidas, com a nota editorial que explica o que elas significam. A média de mercado do SGS só aparece onde existe série correspondente: nas três modalidades de financiamento imobiliário com taxas de mercado, com a série 20772. Não há páginas por instituição nesta leva.

## Preços de combustíveis (PRs #250, #251 e #252)

A seção /combustiveis/ publica os preços médios de revenda do Levantamento de Preços de Combustíveis da ANP, a partir de um segundo catálogo, o catálogo de preços, separado do catálogo de séries do SGS. A página nacional traz os cinco produtos pesquisados (gasolina comum, etanol hidratado, óleo diesel, GNV e botijão de GLP de 13 kg), e cada estado tem uma página só com gasolina comum e botijão, sempre com as médias oficiais da agência, sem recálculo. Não há páginas por município. O histórico mensal vai desde julho de 2001, com a linha do gráfico quebrada nas lacunas da pesquisa.

A coleta roda aos sábados e às terças, às 10h37 de Brasília, baixa a planilha agregada da semana e relê as seis semanas mais recentes, porque a ANP corrige planilhas já publicadas e vale a versão mais recente. A semana de referência da estreia é a de 13 a 19 de dezembro de 2026, com gasolina comum a R$ 6,45 o litro, etanol hidratado a R$ 4,38, óleo diesel a R$ 6,80, GNV a R$ 4,84 o metro cúbico e botijão a R$ 116,06. Cada página mostra a semana de referência em destaque e avisa que o valor é a média da semana pesquisada, não o preço do dia. O diesel publicado é o óleo diesel B S500 das planilhas da agência; gasolina aditivada e diesel S10 ficaram fora do recorte desta rodada, e as páginas dizem isso no método. Os termos de republicação estão registrados no LICENSE-DADOS.md: a ANP não nomeia uma licença fechada para a série, e a base é o Decreto nº 8.777/2016, com o Plano de Dados Abertos da ANP 2026-2028 declarando a reutilização dos dados públicos como objetivo, sempre com atribuição à agência.

## Posicionamento (PRs #249 e #252)

Com duas fontes além do SGS, os textos que descreviam o site como só indicadores do Banco Central foram varridos. A formulação que vale agora é indicadores e preços de fontes oficiais, e a linha de base do rodapé passou a dizer Dados de fontes oficiais (Banco Central e ANP). A página /mcp não mudou, porque o servidor MCP continua expondo só as séries do SGS.

## Documentação

Este fechamento também atualizou a documentação que a rodada deixou para trás: a contagem de URLs do sitemap e a tabela de automações dos READMEs em português e em inglês, com os dois workflows semanais, a árvore de workflows e os retratos novos no guia do desenvolvedor, a procedência da ANP no llms.txt e as páginas da wiki do GitHub, com contagens, ferramentas e licenças conferidas contra o estado atual.

## Verificação

Cada PR da rodada entrou com CI verde e merge do mantenedor, e as seções novas foram conferidas em produção depois dos merges. A suíte completa fecha esta release com 687 testes.
