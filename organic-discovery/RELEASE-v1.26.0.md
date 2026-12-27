# v1.26.0: a Rodada 1 de páginas novas

Desde a v1.25.0, de 22/12/2026, o Observatório ganhou uma série nova no catálogo, quatro páginas e ferramentas novas, um selo novo e uma varredura que atualizou as contagens e as listas do site inteiro. A rodada partiu de um levantamento de lacunas contra sites parecidos e ficou só no que sai do catálogo e dos dados que o site já coleta, mais a ampliação de catálogo que coube no desenho atual.

## Série nova: PIB trimestral (PR #235)

O catálogo passou de 48 para 49 séries com o PIB trimestral, série 22109 do SGS, índice de volume com ajuste sazonal e base na média de 1995 igual a 100, desde 1996. As variações calculadas da série conferem com as divulgações do IBGE, como o avanço de 1,0% no primeiro trimestre de 2026 e a queda de 0,4% no terceiro. Como o PIB é produzido pelo IBGE e não pelo Banco Central, ele entra na lista de séries suspensas por padrão no servidor MCP, igual ao IPCA e ao INPC. A página da série saiu em português e em inglês, com dados abertos, sitemap e índices atualizados pelo mecanismo derivado do catálogo.

## PTAX por data e PTAX ano a ano (PRs #236 e #241)

A consulta da PTAX por data, em /ptax-por-data/, responde a cotação de fechamento do dólar e do euro em qualquer dia desde 1º de julho de 1994, o primeiro dia do real. O histórico completo não estava nos dados do repositório, então um backfill buscou as séries 1 e 21619 inteiras no SGS e o ativo publicado juntou 23.329 boletins. Dia sem boletim mostra o último dia útil anterior, e a página avisa que antes do real as cotações eram em cruzeiros reais, fora do alcance da ferramenta.

A PTAX ano a ano, em /ptax/, traz uma página por ano, de 1994 a 2026, com o último dia útil, a média, a máxima e a mínima de cada mês, para dólar e euro. As duas ferramentas usam só as moedas que o site já coleta, sem série nova.

## IPCA-E (PR #238)

A página /ipca-e/ publica o IPCA-E, o IPCA acumulado no trimestre que o IBGE divulga a cada três meses e que entra em contratos e índices de referência. Ele é derivado do IPCA-15 que o site já coleta, compondo os meses de cada trimestre, sem série nova no catálogo. A derivação foi conferida contra as divulgações do IBGE antes de publicar, com 0,36% no terceiro trimestre de 2026 e 1,21% no quarto.

## Poupança mês a mês (PR #242)

A página /poupanca-mes-a-mes/ traz a tabela dos últimos 24 meses do rendimento da poupança, com a TR e o CDI do mesmo mês ao lado, para a comparação que o leitor faz na hora. Tudo sai das séries que o catálogo já coleta.

## Agenda da semana (PR #240)

O calendário de divulgações ganhou a visão da semana em /calendario/semana/, com os eventos dos próximos sete dias a partir da data da versão dos dados, gerada do catálogo de eventos que o site já mantém. A página entrou no sitemap pelo mesmo caminho das demais páginas do calendário.

## Selo do BOTERNITY MCP Index (PR #243)

O servidor MCP do Observatório marcou 96 de 100, grau A, na checagem de 27 de dezembro de 2026 do BOTERNITY MCP Index, com 40 de 40 nas definições das ferramentas, 20 de 20 em conformidade de protocolo, 10 de 10 em custo de contexto e 26 de 30 em confiabilidade, e grau A separado em segurança, com 100 de 100. O selo oficial, que se atualiza a cada checagem, entrou na página /selos/ e na página /mcp, linkando para a página pública da medição. O texto junto do selo registra a data da checagem citada e avisa que a medição se repete, então a nota que vale é a mais recente.

## Varredura de atualização (PR #244)

Com as novidades no ar, uma varredura atualizou o que ainda falava em 48 séries ou não citava as páginas novas: rodapé dos dois idiomas, barra lateral da home, llms.txt, tabelas dos READMEs em português e em inglês e a lista de séries suspensas da página /mcp. Os lugares que derivam do catálogo, como a página de dados abertos e o hub de indicadores, já mostravam 49 e ficaram como estavam. A descrição pública da página do Facebook segue com a contagem antiga e fica para uma atualização separada, porque é superfície externa ao site.

## Verificação

Cada PR entrou com CI verde e merge do mantenedor. As páginas novas foram conferidas em produção depois dos merges, e a suíte completa fecha esta release acima de 630 testes. O sitemap público passou de mil endereços e está em 1.006.
