# Dados e textos: termos de uso

O Observatório de Taxas **não é dono** da maior parte dos números que publica.
Ele coleta as séries na API pública do SGS (Sistema Gerenciador de Séries
Temporais) do Banco Central do Brasil, e o SGS redistribui séries que outros
órgãos produzem. As taxas de juros de crédito por instituição financeira vêm
do serviço Olinda taxaJuros v2, do mesmo Banco Central (item 1.1 abaixo). Por isso não existe uma licença única para os dados: cada
série segue os termos de quem a publica e de quem a produz.

O código do repositório (scripts/, tests/, .github/, partials/ e o código HTML,
CSS e JavaScript das páginas em site/) está sob a licença MIT (arquivo
`LICENSE`). A MIT não cobre os dados nem os textos descritos abaixo.

## 1. Séries do Banco Central do Brasil

| Série SGS | Conteúdo |
| --- | --- |
| 432 | Meta Selic |
| 1178 | Selic anualizada |
| 4390 | Selic acumulada no mês |
| 226 | TR |
| 25 | Poupança, rentabilidade dos depósitos até 03/05/2012 (regra antiga) |
| 1, 10813, 21619 | Câmbio USD/BRL venda e compra, EUR/BRL venda |
| 24363 | IBC-Br |
| 195 | Poupança, rentabilidade dos depósitos a partir de 04/05/2012 (regra atual) |
| 256 | TJLP |
| 20539, 20714, 21082 | Crédito: saldo da carteira, taxa média de juros e inadimplência (totais) |
| 13621 | Reservas internacionais, conceito caixa |
| 4513 | Dívida líquida do setor público (% do PIB) |
| 29543 | Taxa Legal (Lei 14.905/2024) |
| 1619 | Salário mínimo |
| 4449, 11428, 10844, 21379, 4466 | Aberturas do IPCA calculadas pelo BCB: preços administrados, itens livres, serviços, índice de difusão e núcleo de médias aparadas com suavização |
| 13521 | Meta para a inflação (centro, série anual) |
| 24364 | IBC-Br com ajuste sazonal |
| 29037, 29034 | Crédito das famílias: endividamento em relação à renda e comprometimento de renda com o serviço da dívida |
| 20783, 20740, 20772 | Crédito: spread médio, taxa média de juros do crédito livre de pessoas físicas e taxa média do financiamento imobiliário com taxas de mercado |
| 20612, 20579, 20587, 20573 | Crédito: saldos do financiamento imobiliário, do consignado, do cartão rotativo e do cheque especial de pessoas físicas |
| 21128 | Crédito: inadimplência do cartão de crédito parcelado de pessoas físicas |
| 13762 | Dívida bruta do governo geral (% do PIB) |
| 5793, 5727 | NFSP: resultado primário e resultado nominal do setor público consolidado, acumulados em 12 meses (% do PIB) |

O Banco Central publica essas séries no
[Portal de Dados Abertos do BCB](https://dadosabertos.bcb.gov.br/) sob a
**Open Data Commons Open Database License (ODbL) 1.0**
([texto](https://opendatacommons.org/licenses/odbl/1-0/)). Conferido em
11/11/2026 pela API do portal (`license_id: odc-odbl`) nas séries 432, 1178,
4390, 25, 1, 10813 e 24363. As séries 226 (TR) e 21619 (EUR) não foram
localizadas na busca do portal; são produzidas pelo BCB e o Observatório as
trata nos mesmos termos, com atribuição. Em 13/11/2026, a mesma consulta
confirmou `odc-odbl` nas séries 195, 20539, 20714, 21082, 13621 e 4513. A TJLP
(256) é fixada pelo CMN e publicada pelo BCB; não foi localizada no portal e
segue os mesmos termos, com atribuição. As séries do lote de 18/12/2026
(4449, 11428, 10844, 21379, 4466, 13521, 24364, 29037, 29034, 20783, 20740,
20772, 20612, 20579, 20587, 20573, 21128, 13762, 5793 e 5727) foram
conferidas como ativas no SGS na data da inclusão, com nome oficial e
periodicidade, e são produzidas pelo BCB; o Observatório as trata nos
mesmos termos ODbL, com atribuição, como as demais séries do Banco Central.

A cópia dessas séries em `data/` e no site, em `/data/`, é redistribuída nos mesmos
termos: **ODbL 1.0, com atribuição "Fonte: Banco Central do Brasil (SGS)"**.
A ODbL exige atribuição e que bases derivadas publicadas fiquem sob a mesma
licença.

### 1.1 Taxas de juros por instituição (serviço Olinda taxaJuros v2)

O conjunto "Taxas de juros de operações de crédito por instituição
financeira", que alimenta a seção /taxas-de-juros/, não é uma série do SGS:
ele é servido pelo serviço Olinda taxaJuros v2 do Banco Central. O campo de
licença do conjunto no Portal de Dados Abertos do BCB é a ODbL
(`license_id: odc-odbl`), conferido pela API do portal em 27/12/2026. A
cópia em `data/taxas_juros.json` e, no site, em `/data/taxas-juros.json` e
`/data/taxas-juros.csv` é redistribuída nos mesmos termos:
**ODbL 1.0, com atribuição "Fonte: Banco Central do Brasil"**.

### 1.2 Preços de combustíveis (Levantamento de Preços de Combustíveis da ANP)

O conjunto de preços médios de revenda de combustíveis, que alimenta a
seção /combustiveis/, não é do Banco Central: é o Levantamento de Preços de
Combustíveis (LPC) da Agência Nacional do Petróleo, Gás Natural e
Biocombustíveis (ANP). A ANP não nomeia uma licença fechada para a série nas
páginas oficiais do levantamento. A verificação feita em 27/12/2026
encontrou o seguinte: o Plano de Dados Abertos da ANP 2026-2028 declara
como objetivo ampliar a transparência, o acesso à informação e a
reutilização (reúso) dos dados públicos, e registra que a agência já
disponibiliza a totalidade dos seus dados públicos em formato aberto; a
página de dados abertos da agência diz que os dados podem ser
visualizados, estudados e trabalhados; e o Decreto nº 8.777/2016, que
institui a Política de Dados Abertos do Poder Executivo federal, define
dado aberto como o disponibilizado sob licença aberta que permita a livre
utilização, o consumo ou o cruzamento, limitando-se a creditar a autoria
ou a fonte (art. 2º, III), e declara que os dados disponibilizados pelo
Poder Executivo federal são de livre utilização pela sociedade (art. 4º).
A cópia em `data/combustiveis.json` e, no site, em `/data/combustiveis.json` e
`/data/combustiveis.csv` é redistribuída nesses termos:
**livre utilização, com atribuição "Fonte: Agência Nacional do Petróleo,
Gás Natural e Biocombustíveis (ANP), Levantamento de Preços de
Combustíveis"**.

## 2. Séries de outros produtores, redistribuídas pelo SGS

| Série SGS | Índice | Produtor |
| --- | --- | --- |
| 433, 13522 | IPCA (mensal e 12 meses) | IBGE |
| 188 | INPC | IBGE |
| 24369 | Taxa de desocupação (PNAD Contínua) | IBGE |
| 189 | IGP-M | FGV IBRE |
| 190 | IGP-DI | FGV IBRE |
| 7478 | IPCA-15 | IBGE |
| 22109 | PIB, índice de volume trimestral com ajuste sazonal | IBGE |
| 4389, 4391 | CDI (anualizado e acumulado no mês) | B3 |
| 28763 | Estoque de empregos formais (Novo CAGED) | MTE |

Essas séries **não** aparecem com licença no Portal de Dados Abertos do BCB
(busca pelos códigos em 11/11/2026 sem resultado). O Observatório **não as
relicencia**: o uso segue os termos de cada produtor, e qualquer reutilização
deve citar o produtor (IBGE, FGV IBRE ou B3) e o canal (SGS do Banco Central).

Os termos de uso do portal da FGV IBRE restringem a reprodução do conteúdo do
portal sem autorização. O Observatório não copia conteúdo desse portal; obtém
os valores agregados mensais pelo SGS, onde são públicos. Quem pretende
redistribuir IGP-M ou IGP-DI em escala ou com fins comerciais deve consultar
a FGV IBRE.

## 2.1 Taxas do Tesouro Direto

As taxas e os preços dos títulos do Tesouro Direto vêm do conjunto
"Taxas dos Títulos Ofertados pelo Tesouro Direto", do Tesouro Transparente
(Secretaria do Tesouro Nacional), sob **ODbL 1.0**, com atribuição. O recorte
publicado em `data/tesouro.json` e na página do Tesouro Direto segue os mesmos
termos.

## 2.2 IPCA por região e por grupo (IBGE SIDRA)

O recorte do IPCA por área de coleta e por grupo de despesas vem direto do
IBGE, da tabela 7060 do SIDRA pela API de agregados, e fica em
`data/ipca_regiao_grupo.json` e, no site, em `/data/ipca_regiao_grupo.json`. Vale o
mesmo da seção 2: o Observatório não relicencia a série, o uso segue os
termos do IBGE e qualquer reutilização deve citar o produtor (IBGE) e o
canal (SIDRA, tabela 7060). Essas séries não entram no servidor MCP.

## 3. Valores calculados pelo Observatório

Acumulados de 12 meses, fatores de reajuste e de correção e tabelas de
memória de cálculo são derivados das séries acima por fórmula documentada
(produto de 1 + variação mensal ÷ 100, menos 1). Valem para eles os mesmos
termos da série de origem: ODbL para as séries do BCB; termos do produtor,
com citação, para IBGE e FGV IBRE. O Observatório não reivindica direito
exclusivo sobre esses cálculos.

## 4. Textos e páginas do site

Os textos explicativos das páginas de observatoriodetaxas.tec.br (ficha
técnica, perguntas e respostas, metodologia), excluídos os dados das seções
1 a 3, estão sob **Creative Commons Atribuição 4.0 (CC BY 4.0)**
([texto](https://creativecommons.org/licenses/by/4.0/deed.pt-br)), com
atribuição "Observatório de Taxas (LBP Tecnologia)" e link para a página.
A marca "Observatório de Taxas" e a identidade visual não estão incluídas.

## Como atribuir

> Fonte: IBGE (IPCA), via SGS/Banco Central do Brasil, série 433. Cálculo do
> acumulado: Observatório de Taxas, observatoriodetaxas.tec.br, versão v1.4.0.

---

Este documento descreve a procedência e os termos aplicáveis conforme
verificados em 11/11/2026. Não é parecer jurídico.
