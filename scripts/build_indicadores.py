#!/usr/bin/env python3
"""
build_indicadores.py — Vitrine de indicadores: /indicadores/ e uma página por série.

Para cada série de config.yml, gera docs/indicadores/<slug>/index.html com:
  - a resposta primeiro: valor atual, unidade, data de referência e produtor,
    numa frase que um buscador ou um assistente de IA pode citar como está;
  - o que o indicador mede e para que serve;
  - números de contexto calculados a partir de data/ (acumulado em 12 meses
    para variações mensais; mudança desde a observação anterior e em 12 meses
    para níveis, taxas, cotações e estoques);
  - tabela das últimas observações (fim de cada mês, nas séries diárias);
  - ficha técnica (produtor, série SGS, unidade, periodicidade, licença);
  - perguntas e respostas visíveis + FAQPage, Dataset e BreadcrumbList em JSON-LD;
  - gráfico (iframe do /embed.html, carregado sob demanda) e links para os dados.

E o hub docs/indicadores/index.html, com todas as séries agrupadas numa tabela
estática. Tudo legível sem JavaScript. Sem data/hora da coleta no conteúdo: a
página só muda quando o dado da própria série muda, o que mantém o lastmod do
sitemap honesto.

Metadados de cada série (nome, produtor, unidade, periodicidade, natureza,
licença) vêm de servidor_mcp/catalogo.py, a mesma fonte do servidor MCP. Este
arquivo acrescenta só o que é da página: slug, formatação e textos.

O sitemap é escrito por render_index.py, que roda depois deste script.

    python scripts/build_indicadores.py
"""

from __future__ import annotations

import html
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from build_correcao import CSS, com_acordeao, faq_html, faq_ld  # noqa: E402
from build_pages import (FAVICON, INDICES as REAJUSTE, WEBSITE_ID, acumulado, fmt_num,  # noqa: E402
                         goatcounter_beacon, jsonld_script, migalhas, slug_mes)
from revisoes import revisao_recente  # noqa: E402
from servidor_mcp import catalogo as cat  # noqa: E402

DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
OUT_DIR = DOCS_DIR / "indicadores"
BASE_URL = "https://observatoriodetaxas.tec.br"
HUB_URL = f"{BASE_URL}/indicadores/"
LICENCA_DADOS_URL = "https://github.com/iosbilario/observatorio-taxas/blob/main/LICENSE-DADOS.md"
ODBL_URL = "https://opendatacommons.org/licenses/odbl/1-0/"

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

# Acumulados no mês cujo último ponto pode ser o mês corrente, ainda parcial.
# Parcial = a série diária correspondente já tem dias nesse mesmo mês.
PARCIAL_SE = {4390: 1178, 4391: 4389}

# Séries que o VAR aceita (docs/var.html) e que têm reajuste/correção.
NO_VAR = {433, 13522, 189, 432, 1, 24369, 25, 4390, 4391, 7478, 256, 20714, 21082, 4513}
# Séries que alimentam o comparador e o simulador (links nas páginas).
COM_FERRAMENTAS = {4389, 4391, 4390, 1178, 432, 433, 13522}
REAJUSTE_POR_CODIGO = {v["codigo"]: k for k, v in REAJUSTE.items()}

# slug, título curto, casas, prefixo, sufixo, o que é, para que serve, outros nomes.
PAGINAS: dict[int, dict] = {
    432: dict(slug="meta-selic", curto="Taxa Selic (meta)", casas=2, suf="% a.a.",
              o_que="A meta da taxa Selic é a taxa básica de juros da economia brasileira, definida pelo Comitê de "
                    "Política Monetária (Copom) do Banco Central em reuniões realizadas a cada seis semanas, aproximadamente.",
              uso="É a referência para os juros de empréstimos, financiamentos e aplicações de renda fixa, e o principal "
                  "instrumento do Banco Central para controlar a inflação.",
              outros=["taxa Selic hoje", "juros básicos", "taxa básica de juros", "decisão do Copom"]),
    1178: dict(slug="selic-efetiva", curto="Selic efetiva (anualizada)", casas=2, suf="% a.a.",
               o_que="Taxa média das operações compromissadas de um dia com títulos públicos federais registradas no "
                     "sistema Selic, expressa em % ao ano na base de 252 dias úteis. Fica próxima da meta definida pelo Copom.",
               uso="Mostra a taxa praticada no mercado em cada dia útil e é a base da remuneração de títulos como o Tesouro Selic.",
               outros=["Selic over", "Selic diária", "taxa Selic efetiva"]),
    4390: dict(slug="selic-acumulada-no-mes", curto="Selic acumulada no mês", casas=2, suf="%",
               o_que="Taxa Selic efetiva acumulada em cada mês, em %.",
               uso="É usada na atualização de tributos federais pagos em atraso e de restituições do Imposto de Renda, "
                   "entre outros cálculos.",
               outros=["Selic mensal", "Selic do mês"]),
    226: dict(slug="tr", curto="TR (Taxa Referencial)", casas=4, suf="%",
              o_que="Taxa calculada pelo Banco Central a partir dos juros de títulos públicos federais. Cada valor vale "
                    "para o período de um mês que começa na data de referência.",
              uso="Compõe a remuneração da poupança e do FGTS e corrige contratos do Sistema Financeiro da Habitação.",
              outros=["Taxa Referencial hoje", "TR do mês"]),
    25: dict(slug="poupanca-regra-antiga", curto="Poupança (depósitos até 03/05/2012)", casas=4, suf="%",
             o_que="Rentabilidade dos depósitos de poupança feitos até 03/05/2012, pela regra antiga: 0,5% ao mês "
                   "mais a TR. Cada valor vale para o período de um mês que começa na data de referência.",
             uso="Vale para os saldos depositados até aquela data.",
             outros=["poupança antiga", "rendimento da poupança antiga"]),
    195: dict(slug="poupanca", curto="Rendimento da poupança", casas=4, suf="%",
              o_que="Rentabilidade dos depósitos de poupança feitos a partir de 04/05/2012. Pela regra atual, quando a "
                    "meta Selic está acima de 8,5% ao ano, a poupança rende 0,5% ao mês mais a TR; com a meta Selic em "
                    "8,5% ou menos, rende 70% da Selic mais a TR. Cada valor vale para o período de um mês que começa "
                    "na data de referência.",
              uso="Mostra quanto rende a poupança no mês, para comparar com outras aplicações.",
              outros=["rendimento da poupança hoje", "quanto rende a poupança", "poupança regra nova"]),
    4389: dict(slug="cdi", curto="CDI (taxa DI)", casas=2, suf="% a.a.",
               o_que="Taxa média dos empréstimos de um dia entre instituições financeiras (taxa DI), calculada pela B3, "
                     "em % ao ano na base de 252 dias úteis.",
               uso="É a referência da renda fixa: CDBs, LCIs, LCAs e fundos costumam render um percentual do CDI.",
               outros=["CDI hoje", "taxa DI", "taxa CDI"]),
    4391: dict(slug="cdi-acumulado-no-mes", curto="CDI acumulado no mês", casas=2, suf="%",
               o_que="Taxa DI acumulada em cada mês, em %, calculada pela B3.",
               uso="Permite calcular quanto uma aplicação que rende 100% do CDI teria rendido em cada mês.",
               outros=["CDI mensal", "CDI do mês"]),
    256: dict(slug="tjlp", curto="TJLP", casas=2, suf="% a.a.",
              o_que="Taxa de Juros de Longo Prazo, fixada pelo Conselho Monetário Nacional e divulgada pelo Banco "
                    "Central, em % ao ano.",
              uso="Corrige contratos de financiamento do BNDES firmados antes de 2018 e parte dos recursos do FAT. "
                  "Os contratos novos do BNDES usam a TLP.",
              outros=["Taxa de Juros de Longo Prazo", "TJLP hoje"]),
    433: dict(slug="ipca", curto="IPCA (inflação oficial)", casas=2, suf="%",
              o_que="Índice Nacional de Preços ao Consumidor Amplo, a inflação oficial do Brasil, calculada pelo IBGE "
                    "para famílias com renda de 1 a 40 salários mínimos.",
              uso="É a referência do sistema de metas de inflação e corrige contratos, títulos públicos (Tesouro IPCA+) "
                  "e valores em geral.",
              outros=["inflação do mês", "IPCA hoje", "inflação oficial"]),
    13522: dict(slug="ipca-12-meses", curto="IPCA acumulado em 12 meses", casas=2, suf="%",
                o_que="Variação do IPCA nos últimos 12 meses, calculada pelo IBGE.",
                uso="É o número comparado com a meta de inflação definida pelo Conselho Monetário Nacional.",
                outros=["inflação em 12 meses", "inflação acumulada", "IPCA anual"]),
    188: dict(slug="inpc", curto="INPC", casas=2, suf="%",
              o_que="Índice Nacional de Preços ao Consumidor, calculado pelo IBGE para famílias com renda de 1 a 5 "
                    "salários mínimos.",
              uso="Corrige salários em negociações coletivas e os benefícios do INSS acima do salário mínimo.",
              outros=["INPC hoje", "inflação das famílias de menor renda"]),
    189: dict(slug="igp-m", curto="IGP-M", casas=2, suf="%",
              o_que="Índice Geral de Preços – Mercado, calculado pela FGV IBRE. Combina preços ao produtor, ao "
                    "consumidor e da construção civil.",
              uso="É o índice tradicional de reajuste de contratos de aluguel e de algumas tarifas.",
              outros=["IGP-M hoje", "índice do aluguel", "inflação do aluguel"]),
    190: dict(slug="igp-di", curto="IGP-DI", casas=2, suf="%",
              o_que="Índice Geral de Preços – Disponibilidade Interna, calculado pela FGV IBRE com a mesma composição "
                    "do IGP-M, mas com preços coletados no mês de referência inteiro.",
              uso="Corrige contratos públicos e de fornecimento e é usado em séries históricas de preços.",
              outros=["IGP-DI hoje"]),
    7478: dict(slug="ipca-15", curto="IPCA-15 (prévia da inflação)", casas=2, suf="%",
               o_que="Prévia da inflação oficial, calculada pelo IBGE com a mesma metodologia do IPCA, mas com preços "
                     "coletados da metade do mês anterior até a metade do mês de referência.",
               uso="Antecipa a tendência do IPCA do mês.",
               outros=["prévia da inflação", "IPCA-15 hoje"]),
    1: dict(slug="dolar", curto="Dólar", casas=4, pref="R$ ",
            o_que="Taxa de câmbio do dólar americano em reais, na ponta de venda, divulgada pelo Banco Central em cada "
                  "dia útil (PTAX).",
            uso="É a referência oficial para contratos em dólar, declarações e conversões.",
            outros=["cotação do dólar hoje", "dólar PTAX", "dólar oficial"]),
    10813: dict(slug="dolar-compra", curto="Dólar (compra)", casas=4, pref="R$ ",
                o_que="Taxa de câmbio do dólar americano em reais, na ponta de compra, divulgada pelo Banco Central em "
                      "cada dia útil (PTAX).",
                uso="Complementa a taxa de venda; a diferença entre as duas é o spread da PTAX.",
                outros=["dólar compra PTAX"]),
    21619: dict(slug="euro", curto="Euro", casas=4, pref="R$ ",
                o_que="Taxa de câmbio do euro em reais, na ponta de venda, divulgada pelo Banco Central em cada dia útil.",
                uso="É a referência oficial para conversões e contratos em euro.",
                outros=["cotação do euro hoje", "euro PTAX"]),
    24363: dict(slug="ibc-br", curto="IBC-Br (prévia do PIB)", casas=2,
                o_que="Índice de Atividade Econômica do Banco Central, número-índice mensal que acompanha a atividade "
                      "da economia (série sem ajuste sazonal).",
                uso="É chamado de prévia do PIB porque sai antes e costuma andar junto com ele, mas não é o PIB "
                    "oficial: o PIB é calculado e divulgado pelo IBGE a cada trimestre. O Observatório usa a série "
                    "sem ajuste sazonal (SGS 24363); o Banco Central costuma destacar a série com ajuste sazonal, "
                    "por isso a variação de um mês para o outro pode ser diferente nas duas.",
                outros=["prévia do PIB", "atividade econômica"]),
    24369: dict(slug="desemprego", curto="Taxa de desemprego", casas=1, suf="%",
                o_que="Taxa de desocupação medida pelo IBGE na PNAD Contínua, em % da força de trabalho, para "
                      "trimestres móveis.",
                uso="É o principal indicador do mercado de trabalho no Brasil.",
                outros=["desemprego hoje", "taxa de desocupação", "PNAD Contínua"]),
    20539: dict(slug="saldo-de-credito", curto="Saldo do crédito", casas=0, pref="R$ ", suf=" milhões",
                o_que="Saldo, no fim de cada mês, das operações de crédito do Sistema Financeiro Nacional, com recursos "
                      "livres e direcionados, para pessoas físicas e jurídicas, em R$ milhões.",
                uso="Mede o tamanho do crédito na economia.",
                outros=["carteira de crédito", "volume de crédito"]),
    20714: dict(slug="juros-do-credito", curto="Juros médios do crédito", casas=2, suf="% a.a.",
                o_que="Taxa média de juros das novas operações de crédito contratadas no mês no Sistema Financeiro "
                      "Nacional, ponderada pelo valor das operações, em % ao ano.",
                uso="Mostra quanto custa, em média, tomar crédito no país.",
                outros=["taxa média de juros", "juros dos empréstimos"]),
    21082: dict(slug="inadimplencia", curto="Inadimplência do crédito", casas=2, suf="%",
                o_que="Percentual da carteira de crédito do Sistema Financeiro Nacional com pelo menos uma parcela em "
                      "atraso há mais de 90 dias.",
                uso="Mede o risco de calote nas operações de crédito.",
                outros=["inadimplência hoje", "calote", "atraso acima de 90 dias"]),
    13621: dict(slug="reservas-internacionais", curto="Reservas internacionais", casas=0, pref="US$ ", suf=" milhões",
                o_que="Estoque de reservas internacionais do Brasil no conceito caixa, em US$ milhões, administrado "
                      "pelo Banco Central.",
                uso="Protege o país contra choques externos; o Banco Central as usa em intervenções no câmbio.",
                outros=["reservas do Brasil", "reservas cambiais"]),
    4513: dict(slug="divida-liquida", curto="Dívida líquida do setor público", casas=2, suf="% do PIB",
               o_que="Dívida líquida do setor público consolidado (governos federal, estaduais e municipais, Banco "
                     "Central e empresas estatais), em % do PIB.",
               uso="É um dos principais indicadores da situação fiscal do país.",
               outros=["dívida pública", "DLSP"]),
    29543: dict(slug="taxa-legal", curto="Taxa Legal", casas=4, suf="%",
                o_que="Taxa dos juros de mora quando o contrato ou a lei não fixam outra, prevista no artigo 406 "
                      "do Código Civil na redação da Lei 14.905/2024. Corresponde à Selic deduzida do IPCA-15 do "
                      "mês anterior, com piso zero, apurada e divulgada pelo Banco Central conforme a Resolução "
                      "CMN 5.171/2024.",
                uso="É a parcela de juros que se soma à correção monetária pelo IPCA nas obrigações civis em atraso "
                    "desde 30/08/2024, quando não há taxa convencionada. Como a apuração usa o IPCA-15 do mês "
                    "anterior, o valor oficial não é a subtração simples da Selic e do IPCA do mesmo mês.",
                outros=["taxa legal hoje", "juros legais", "artigo 406", "Lei 14.905"]),
    1619: dict(slug="salario-minimo", curto="Salário mínimo", casas=2, pref="R$ ",
               o_que="Valor mensal do salário mínimo nacional vigente em cada mês, fixado por decreto do governo "
                     "federal e distribuído pelo Banco Central na série 1619 do SGS.",
               uso="É o piso da remuneração do trabalho formal e a referência de benefícios como aposentadorias "
                   "do INSS, BPC e seguro-desemprego, além de reajustes e contratos atrelados ao mínimo.",
               outros=["salário mínimo hoje", "valor do salário mínimo", "piso nacional"]),
    # --- Lote de 18/12/2026 (códigos conferidos no SGS; curadoria inicial do
    # catálogo MIT do mcp-brasil-macro, de Thaís Schavarski) ---
    4449: dict(slug="ipca-administrados", curto="IPCA de preços administrados", casas=2, suf="%",
               o_que="Variação mensal dos preços administrados dentro do IPCA, calculada pelo Banco Central a "
                     "partir dos dados do IBGE. São os preços regulados ou definidos por contrato, como tarifa "
                     "de energia elétrica, combustíveis, plano de saúde e transporte público.",
               uso="Explica a parte da inflação que não responde direto à Selic, porque depende de reajuste "
                   "regulado e de contrato. É a série por trás de notícias de conta de luz, gasolina e plano "
                   "de saúde.",
               outros=["preços monitorados", "preços regulados", "inflação administrada"]),
    11428: dict(slug="ipca-livres", curto="IPCA de itens livres", casas=2, suf="%",
                o_que="Variação mensal dos itens livres dentro do IPCA, calculada pelo Banco Central a partir "
                      "dos dados do IBGE. São os preços formados no mercado, sem regulação direta, como "
                      "alimentos, vestuário e serviços em geral.",
                uso="Mostra a inflação que responde ao ritmo da economia e à política de juros, sem o ruído "
                    "dos reajustes regulados.",
                outros=["preços livres", "inflação de livres"]),
    10844: dict(slug="ipca-servicos", curto="IPCA de serviços", casas=2, suf="%",
                o_que="Variação mensal dos serviços dentro do IPCA, calculada pelo Banco Central a partir dos "
                      "dados do IBGE. Inclui itens como aluguel, mensalidade escolar, salão, streaming e "
                      "passagem aérea.",
                uso="É a inflação que o Copom mais cita nas atas, porque serviço costuma cair devagar e segura "
                    "o IPCA mesmo quando os bens desaceleram. Aluguel e mensalidades moram aqui.",
                outros=["inflação de serviços", "serviços do IPCA"]),
    21379: dict(slug="ipca-difusao", curto="Índice de difusão do IPCA", casas=2, suf="%",
                o_que="Percentual dos subitens do IPCA que ficaram mais caros em cada mês, calculado pelo "
                      "Banco Central. Mede o quanto a inflação está espalhada pela cesta, e não o tamanho "
                      "da alta.",
                uso="Difusão alta com IPCA baixo mostra alta espalhada em item pequeno; difusão baixa com "
                    "IPCA alto mostra poucos itens puxando o índice. Ajuda a separar susto de tendência.",
                outros=["difusão da inflação", "inflação espalhada"]),
    4466: dict(slug="ipca-nucleo-medias-aparadas", curto="Núcleo do IPCA (médias aparadas)", casas=2, suf="%",
               o_que="Núcleo de inflação do IPCA pela média aparada com suavização, calculado pelo Banco "
                     "Central. A conta tira os itens com as maiores e as menores variações do mês para "
                     "enxergar a tendência por baixo do ruído.",
               uso="É um dos núcleos que o Copom acompanha para decidir a Selic sem reagir a choque pontual "
                   "de um item só.",
               outros=["núcleo de inflação", "inflação subjacente", "médias aparadas"]),
    13521: dict(slug="meta-de-inflacao", curto="Meta de inflação (centro)", casas=2, suf="% a.a.",
                o_que="Centro da meta de inflação de cada ano, definido pelo Conselho Monetário Nacional. "
                      "A série é anual, com um ponto em janeiro de cada ano. Desde 2025 a meta é contínua, "
                      "apurada mês a mês sobre o IPCA acumulado em 12 meses.",
                uso="É a régua contra a qual o IPCA em 12 meses é comparado. Com centro de 3%, o intervalo "
                    "de tolerância vai de 1,5% a 4,5%.",
                outros=["meta de inflação", "centro da meta", "alvo de inflação"]),
    24364: dict(slug="ibc-br-ajustado", curto="IBC-Br com ajuste sazonal (prévia do PIB)", casas=2,
                o_que="Índice de Atividade Econômica do Banco Central com ajuste sazonal, número-índice "
                      "mensal que acompanha a atividade da economia já descontados os efeitos típicos de "
                      "cada época do ano.",
                uso="É a versão que o Banco Central destaca nas divulgações, porque o ajuste permite "
                    "comparar um mês com o anterior. Segue sendo uma prévia, o PIB oficial é o do IBGE, "
                    "trimestral.",
                outros=["IBC-Br ajustado", "prévia do PIB ajustada"]),
    22109: dict(slug="pib", curto="PIB (índice trimestral)", casas=2,
                o_que="Produto Interno Bruto do Brasil em número-índice de volume (média de 1995 = 100), com "
                      "ajuste sazonal, calculado pelo IBGE nas Contas Nacionais Trimestrais e distribuído pelo "
                      "Banco Central no SGS.",
                uso="É a medida oficial do ritmo da economia brasileira. A variação do índice sobre o trimestre "
                    "anterior mostra se a economia cresceu ou encolheu no trimestre, e a variação em 12 meses, "
                    "o crescimento frente ao mesmo trimestre do ano anterior.",
                outros=["PIB do Brasil", "PIB trimestral", "crescimento do PIB", "produto interno bruto"]),
    28763: dict(slug="empregos-formais", curto="Empregos formais (estoque do CAGED)", casas=0, suf=" vínculos",
                o_que="Estoque de vínculos de emprego formal no fim de cada mês, do Novo CAGED do Ministério "
                      "do Trabalho e Emprego, distribuído pelo Banco Central. É o total de empregos com "
                      "carteira assinada ativos no país.",
                uso="Mostra o tamanho do emprego formal. A diferença de um mês para o outro é o saldo de "
                    "vagas que sai nas notícias de emprego.",
                outros=["estoque do CAGED", "empregos com carteira assinada", "vagas formais"]),
    29037: dict(slug="endividamento-das-familias", curto="Endividamento das famílias", casas=2, suf="%",
                o_que="Quanto as famílias devem ao sistema financeiro em relação à renda que acumularam nos "
                      "últimos 12 meses, em %. Inclui o financiamento imobiliário.",
                uso="É o termômetro do aperto das famílias. Quando a dívida cresce mais rápido que a renda, "
                    "sobra menos para consumo e o risco de atraso aumenta.",
                outros=["dívida das famílias", "endividamento familiar"]),
    29034: dict(slug="comprometimento-de-renda", curto="Comprometimento de renda das famílias", casas=2, suf="%",
                o_que="Parcela da renda mensal das famílias que vai para o serviço da dívida com o sistema "
                      "financeiro, isto é, juros e amortizações do mês, em %, com ajuste sazonal.",
                uso="Mostra quanto do salário já nasce comprometido com prestação. É o número que liga o "
                    "crédito ao orçamento de casa.",
                outros=["serviço da dívida das famílias", "renda comprometida"]),
    20783: dict(slug="spread-do-credito", curto="Spread médio do crédito", casas=2, suf=" p.p.",
                o_que="Spread médio das operações de crédito, em pontos percentuais. É a diferença entre a "
                      "taxa que o banco cobra de quem toma o empréstimo e a taxa que ele paga para captar "
                      "o dinheiro.",
                uso="Explica por que o juro do empréstimo cai menos que a Selic. No spread moram o risco de "
                    "calote, os custos do banco e o lucro da operação.",
                outros=["spread bancário", "spread médio"]),
    20740: dict(slug="juros-credito-pf", curto="Juros do crédito livre (pessoa física)", casas=2, suf="% a.a.",
                o_que="Taxa média de juros das novas operações de crédito com recursos livres contratadas "
                      "por pessoas físicas no mês, ponderada pelo valor, em % ao ano. Recursos livres são "
                      "os de taxa negociada no balcão, sem regra de direcionamento.",
                uso="É o custo médio do crédito que a pessoa física toma fora das linhas direcionadas, como "
                    "crédito pessoal, cartão e cheque especial.",
                outros=["juros pessoa física", "taxa média PF"]),
    20772: dict(slug="juros-financiamento-imobiliario", curto="Juros do financiamento imobiliário", casas=2, suf="% a.a.",
                o_que="Taxa média de juros das novas operações de financiamento imobiliário com taxas de "
                      "mercado para pessoas físicas, ponderada pelo valor, em % ao ano.",
                uso="É a referência de quanto custa financiar um imóvel fora das faixas subsidiadas. Mexe "
                    "direto na prestação de quem está comprando a casa.",
                outros=["juros do imobiliário", "taxa do financiamento imobiliário"]),
    20612: dict(slug="saldo-financiamento-imobiliario", curto="Saldo do financiamento imobiliário", casas=0, pref="R$ ", suf=" milhões",
                o_que="Saldo, no fim de cada mês, dos financiamentos imobiliários de pessoas físicas com "
                      "recursos direcionados, em R$ milhões.",
                uso="Mede o tamanho da dívida das famílias com a casa própria, a maior dívida individual "
                    "que a maioria das pessoas assume.",
                outros=["carteira imobiliária PF", "crédito imobiliário"]),
    20579: dict(slug="saldo-consignado", curto="Saldo do crédito consignado", casas=0, pref="R$ ", suf=" milhões",
                o_que="Saldo, no fim de cada mês, do crédito pessoal consignado de pessoas físicas, com "
                      "recursos livres, em R$ milhões. Inclui consignado de aposentados e pensionistas do "
                      "INSS, de servidores e de trabalhadores do setor privado.",
                uso="O consignado é descontado direto do salário ou do benefício, por isso tem o juro mais "
                    "baixo do crédito pessoal e o maior alcance entre aposentados.",
                outros=["carteira do consignado", "empréstimo consignado"]),
    20587: dict(slug="saldo-cartao-rotativo", curto="Saldo do cartão rotativo", casas=0, pref="R$ ", suf=" milhões",
                o_que="Saldo, no fim de cada mês, do crédito rotativo do cartão de crédito de pessoas "
                      "físicas, em R$ milhões. É a parte da fatura que não foi paga e entrou no rotativo.",
                uso="O rotativo tem um dos juros mais altos do país. O tamanho dele mostra quanta gente "
                    "está rolando a fatura do cartão.",
                outros=["rotativo do cartão", "dívida do rotativo"]),
    20573: dict(slug="saldo-cheque-especial", curto="Saldo do cheque especial", casas=0, pref="R$ ", suf=" milhões",
                o_que="Saldo, no fim de cada mês, do cheque especial usado por pessoas físicas, em "
                      "R$ milhões.",
                uso="O cheque especial é crédito caro e de emergência. O saldo dele funciona como sinal de "
                    "aperto no fim do mês.",
                outros=["carteira do cheque especial", "uso do cheque especial"]),
    21128: dict(slug="inadimplencia-cartao-parcelado", curto="Inadimplência do cartão parcelado", casas=2, suf="%",
                o_que="Percentual da carteira de cartão de crédito parcelado de pessoas físicas com pelo "
                      "menos uma parcela em atraso há mais de 90 dias.",
                uso="O parcelado do cartão é onde a compra grande vira prestação. A inadimplência dele "
                    "mostra o atraso justamente no crédito do consumo do dia a dia.",
                outros=["inadimplência do cartão", "atraso no cartão parcelado"]),
    13762: dict(slug="divida-bruta", curto="Dívida bruta do governo geral", casas=2, suf="% do PIB",
                o_que="Dívida bruta do governo geral (União, estados e municípios) em % do PIB, na "
                      "metodologia usada a partir de 2008. É o total devido, sem descontar os ativos do "
                      "governo.",
                uso="É a dívida que sai nas manchetes e na comparação com outros países. Crescendo, ela "
                    "pressiona os juros que o Tesouro paga e, por tabela, os juros de todo mundo.",
                outros=["DBGG", "dívida bruta", "dívida do governo"]),
    5793: dict(slug="resultado-primario", curto="Resultado primário do setor público", casas=2, suf="% do PIB",
               o_que="Resultado primário do setor público consolidado acumulado em 12 meses, em % do PIB, "
                     "na estatística NFSP do Banco Central. Atenção à convenção do Banco Central nesta "
                     "série, valor positivo é necessidade de financiamento, ou seja, déficit primário, e "
                     "valor negativo é superávit.",
               uso="Mostra se o governo arrecada mais do que gasta antes dos juros da dívida. É o número "
                   "que o arcabouço fiscal persegue e que o mercado cobra mês a mês.",
               outros=["primário consolidado", "NFSP primário", "déficit primário"]),
    5727: dict(slug="resultado-nominal", curto="Resultado nominal do setor público", casas=2, suf="% do PIB",
               o_que="Resultado nominal do setor público consolidado acumulado em 12 meses, em % do PIB, "
                     "na estatística NFSP do Banco Central. Inclui os juros da dívida. Vale a mesma "
                     "convenção da série primária, valor positivo é déficit nominal e valor negativo é "
                     "superávit.",
               uso="É o buraco completo das contas públicas, com juros. A diferença entre o nominal e o "
                   "primário é o peso dos juros da dívida no orçamento.",
               outros=["nominal consolidado", "NFSP nominal", "déficit nominal"]),
}

EXTRA_CSS = """
.lead{font-size:1.12rem;color:var(--papel)}
.lead strong{color:var(--carimbo)}
.resposta-rapida{border:1px solid var(--linha);border-left:3px solid var(--carimbo);border-radius:10px;padding:.9rem 1.1rem;margin:1rem 0}
.resposta-rapida .rotulo{display:block;font-family:"IBM Plex Mono",monospace;font-size:.64rem;letter-spacing:.1em;text-transform:uppercase;color:var(--papel-45);margin-bottom:.35rem}
.resposta-rapida .lead{margin:0}
.resposta-rapida .revisado{margin:.5rem 0 0;font-size:.92rem;color:var(--papel-70,var(--papel))}
main{overflow-wrap:anywhere}
.rolagem{overflow-x:auto}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(150px,100%),1fr));gap:10px;margin:1rem 0}
.kpi{border:1px solid var(--linha);border-radius:10px;padding:.8rem 1rem}
.kpi span{display:block;font-family:"IBM Plex Mono",monospace;font-size:.64rem;letter-spacing:.1em;text-transform:uppercase;color:var(--papel-45)}
.kpi strong{font-family:"Fraunces",Georgia,serif;font-size:1.25rem;font-variant-numeric:tabular-nums}
dl.ficha{display:grid;grid-template-columns:minmax(140px,30%) 1fr;gap:.4rem 1rem;margin:0}
dl.ficha dt{font-family:"IBM Plex Mono",monospace;font-size:.66rem;letter-spacing:.1em;text-transform:uppercase;color:var(--papel-45);padding-top:.2rem}
dl.ficha dd{margin:0}
.grafico iframe{width:100%;height:320px;border:0;border-radius:8px;background:var(--campo)}
.tabela-hub td:nth-child(2){white-space:nowrap}
.tabela-hub th,.tabela-hub td{text-align:left}
.tabela-hub td.num{text-align:right}
h2.grupo{margin-top:1.6rem}
@media(max-width:520px){dl.ficha{grid-template-columns:1fr}}
.tabela-rolagem{overflow-x:auto;margin:.4rem 0 1rem}
.tabela-rolagem:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.tabela-rolagem table{min-width:560px}
.tabela-rolagem caption{caption-side:bottom;text-align:left;padding-top:.5rem}
span.estado{font-family:"IBM Plex Mono",monospace;font-size:.72rem;letter-spacing:.06em;text-transform:uppercase;border:1px solid var(--linha);border-radius:999px;padding:1px 8px;margin-left:.4rem;white-space:nowrap}
.proximos ul{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(230px,100%),1fr));gap:10px}
.proximos li{border:1px solid var(--linha);border-radius:10px;padding:.8rem 1rem}
.proximos a{font-weight:600}
.proximos p{margin:.3rem 0 0;font-size:.92rem}
"""

CSP = ("default-src 'self'; base-uri 'self'; object-src 'none'; "
       "img-src 'self' data: https://observatoriotaxas.goatcounter.com; style-src 'self' 'unsafe-inline'; "
       "font-src 'self'; script-src 'self' https://gc.zgo.at; "
       "connect-src 'self' https://observatoriotaxas.goatcounter.com; frame-src 'self'")


# --------------------------------------------------------------------------- dados
def parse_date(d: str) -> datetime:
    return datetime.strptime(d, "%d/%m/%Y")


def load_history(codigo: int) -> list[dict]:
    path = DATA_DIR / f"{codigo}_history.json"
    if not path.exists():
        return []
    pts = [{"dt": parse_date(p["data"]), "valor": float(p["valor"]), "bruto": p["valor"]}
           for p in json.loads(path.read_text(encoding="utf-8"))]
    pts.sort(key=lambda p: p["dt"])
    return pts


def series_config() -> list[dict]:
    return yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))["series"]


def validar_fontes() -> None:
    """config.yml, o catálogo do MCP e PAGINAS precisam listar as mesmas séries.

    As páginas de navegação (hub PT e EN, home, dados abertos) derivam dessas
    fontes. Se uma série nova entrar numa delas e faltar noutra, ela ganha
    página própria mas some de um índice, como quase aconteceu em 18/12/2026.
    Aqui o build quebra na hora, nomeando os códigos divergentes.
    """
    cfg = {item["codigo"] for item in series_config()}
    for nome, fonte in (("servidor_mcp/catalogo.py", set(cat.SERIES)), ("PAGINAS", set(PAGINAS))):
        if fonte != cfg:
            raise SystemExit(
                f"listas de séries divergentes: config.yml tem {sorted(cfg)}; {nome} tem {sorted(fonte)}; "
                f"faltam em {nome}: {sorted(cfg - fonte)}; sobram em {nome}: {sorted(fonte - cfg)}")


def mensal(codigo: int) -> bool:
    return cat.SERIES[codigo]["periodicidade"].startswith("mensal")


def fim_de_cada_mes(pts: list[dict]) -> list[dict]:
    """Última observação de cada mês (séries diárias)."""
    por_mes: dict = {}
    for p in pts:
        por_mes[(p["dt"].year, p["dt"].month)] = p
    return [por_mes[k] for k in sorted(por_mes)]


def ultima_mudanca(pts: list[dict]) -> tuple[dict, dict] | None:
    """(ponto anterior, ponto novo) da mudança de valor mais recente."""
    for i in range(len(pts) - 1, 0, -1):
        if float(pts[i]["valor"]) != float(pts[i - 1]["valor"]):
            return pts[i - 1], pts[i]
    return None


BRT = timezone(timedelta(hours=-3))
_MANIFESTO: dict | None = None


def manifesto_series() -> dict:
    """Manifesto data/series.json por código ({} se ausente ou ilegível)."""
    global _MANIFESTO
    if _MANIFESTO is None:
        try:
            lista = json.loads((DATA_DIR / "series.json").read_text(encoding="utf-8"))
            _MANIFESTO = {item["codigo"]: item for item in lista}
        except (OSError, ValueError, KeyError, TypeError):
            _MANIFESTO = {}
    return _MANIFESTO


def hora_ultima_mudanca(codigo: int, nov: dict) -> str | None:
    """'às 14h17' da coleta que observou a mudança exibida, ou None.

    O carimbo (ultima_mudanca_em do manifesto, gravado pelo fetch.py) só
    vale para a mudança que a página está mostrando: a data da última
    mudança do manifesto precisa ser a do ponto novo. Sem carimbo, com
    carimbo de outra mudança ou em série mensal (cuja referência é o
    mês, não o dia), a página mostra só a data, como sempre mostrou.
    A Referência nunca ganha hora: ela é o dia a que o valor se refere
    na fonte."""
    if mensal(codigo):
        return None
    entrada = manifesto_series().get(codigo) or {}
    if entrada.get("ultima_mudanca") != nov["dt"].strftime("%d/%m/%Y"):
        return None
    bruto = entrada.get("ultima_mudanca_em")
    if not bruto:
        return None
    try:
        instante = datetime.fromisoformat(str(bruto))
    except ValueError:
        return None
    if instante.tzinfo is not None:
        instante = instante.astimezone(BRT)
    return f"às {instante:%H:%M}"


def ponto_ha_um_ano(pts: list[dict]) -> dict | None:
    ref = pts[-1]["dt"]
    alvo = ref.replace(year=ref.year - 1)
    antes = [p for p in pts if p["dt"] <= alvo]
    return antes[-1] if antes else None


# ------------------------------------------------------------------- formatação
def valor(codigo: int, v: float) -> str:
    p = PAGINAS[codigo]
    return f"{p.get('pref', '')}{fmt_num(v, p['casas'])}{p.get('suf', '')}"


def data_ref(codigo: int, dt: datetime) -> str:
    return f"{MESES[dt.month - 1]} de {dt.year}" if mensal(codigo) else dt.strftime("%d/%m/%Y")


def em_pontos_percentuais(codigo: int) -> bool:
    return cat.SERIES[codigo]["natureza"] not in ("cotacao", "estoque", "indice")


def variacao(codigo: int, de: float, ate: float) -> str:
    if em_pontos_percentuais(codigo):
        d = ate - de
        sinal = "+" if d > 0 else ("−" if d < 0 else "")
        return f"{sinal}{fmt_num(abs(d), 2)} p.p."
    if de == 0:
        return "—"
    d = (ate / de - 1) * 100
    sinal = "+" if d > 0 else ("−" if d < 0 else "")
    return f"{sinal}{fmt_num(abs(d), 2)}%"


def titulo_curto(base: str, sufixos: list[str], limite: int = 70) -> str:
    """O maior título que cabe no limite (buscadores cortam títulos longos)."""
    for s in sufixos:
        if len(base + s) <= limite:
            return base + s
    return base[:limite]


def url_pagina(codigo: int) -> str:
    return f"{HUB_URL}{PAGINAS[codigo]['slug']}/"


def e(s: str) -> str:
    return html.escape(s, quote=True)


# ---------------------------------------------------------------------- páginas
CSS_CONVITE = ('<style>.convite{margin:.2rem 0 1.2rem}.convite-a{display:inline-block;background:var(--carimbo);'
               'color:var(--cofre);border:0;border-radius:8px;padding:.6rem 1rem;font-weight:600}'
               '.convite-a:hover{border:0;filter:brightness(1.08)}</style>\n')


HUB_CSS = """<style>
.tabela-indicadores{table-layout:fixed;width:100%;min-width:720px}
.tabela-indicadores .c-ind{width:auto}
.tabela-indicadores .c-val{width:22%}
.tabela-indicadores .c-ref{width:16%}
.tabela-indicadores .c-prod{width:10%}
.tabela-indicadores .c-sgs{width:8%}
.tabela-indicadores th.num{text-align:right}
.tabela-indicadores tr.grupo-linha th{font-family:"Fraunces",Georgia,serif;font-size:1.02rem;font-weight:600;
color:var(--papel);background:var(--campo);border-top:2px solid var(--carimbo);padding-top:.65rem;padding-bottom:.65rem}
.tabela-indicadores tr.grupo-linha .grupo-n{font-family:"IBM Plex Mono",monospace;font-size:.68rem;font-weight:400;
letter-spacing:.08em;text-transform:uppercase;color:var(--papel-45);margin-left:.5rem;white-space:nowrap}
.hub-temas{display:flex;flex-wrap:wrap;gap:8px;margin:1rem 0 .4rem}
@media(max-width:520px){.tabela-indicadores{min-width:680px}}
</style>
"""


def head(title: str, desc: str, canonical: str, jsonld: str, crumb: str, extra: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta http-equiv="Content-Security-Policy" content="{CSP}"/>
<meta name="referrer" content="strict-origin-when-cross-origin"/>
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}"/>
<meta name="robots" content="index, follow, max-snippet:-1"/>
<meta name="theme-color" content="#0E1210"/>
<link rel="canonical" href="{canonical}"/>
{FAVICON}
<meta property="og:type" content="website"/>
<meta property="og:locale" content="pt_BR"/>
<meta property="og:site_name" content="Observatório de Taxas"/>
<meta property="og:title" content="{e(title)}"/>
<meta property="og:description" content="{e(desc)}"/>
<meta property="og:url" content="{canonical}"/>
<meta property="og:image" content="{BASE_URL}/og-image.png"/>
{jsonld}
<style>{CSS}{EXTRA_CSS}</style>
{extra}{goatcounter_beacon()}
</head>
<body><a class="skip-link" href="#conteudo">Pular para o conteúdo</a>
<!-- nav:start -->
<!-- nav:end -->
<div class="wrap">
{crumb}
<main id="conteudo">
"""


def rodape(produtores: str) -> str:
    return f"""
</main>
<footer>Dados: {produtores}. O Observatório obtém as séries na <a href="https://www3.bcb.gov.br/sgspub/">API pública do SGS</a>
do Banco Central do Brasil e não altera os valores. Série histórica versionada e auditável no
<a href="https://github.com/iosbilario/observatorio-taxas">GitHub</a>. Conteúdo informativo, sem caráter de recomendação financeira.
</footer>
</div></body></html>
"""


def mes_parcial(codigo: int, pts: list[dict]) -> bool:
    diaria = PARCIAL_SE.get(codigo)
    if not diaria or not pts:
        return False
    d = load_history(diaria)
    return bool(d) and (d[-1]["dt"].year, d[-1]["dt"].month) == (pts[-1]["dt"].year, pts[-1]["dt"].month)


def completos(codigo: int, pts: list[dict]) -> tuple[list[dict], dict | None]:
    """Separa o mês corrente ainda parcial (se houver) dos meses fechados."""
    if mes_parcial(codigo, pts) and len(pts) > 1:
        return pts[:-1], pts[-1]
    return pts, None


def contexto(codigo: int, pts: list[dict]) -> tuple[list[tuple[str, str, str | None]], list[str], dict | None]:
    """KPIs (rótulo, valor, dica), frases de contexto e o delta do Stat.

    O KPI que mede a mudança de manchete (acumulado ou variação em 12
    meses) sai da lista e vira o `delta` do Stat (família Stat do Refy);
    os demais pares alimentam a KeyValueList da resposta rápida. A dica é
    a condição do par (o `hint` da família KeyValueList), quando há uma.
    """
    m = cat.SERIES[codigo]
    ult = pts[-1]
    kpis: list[tuple[str, str, str | None]] = [("Valor atual", valor(codigo, ult["valor"]), None),
                                              ("Referência", data_ref(codigo, ult["dt"]), None)]
    frases: list[str] = []
    delta: dict | None = None
    if m["natureza"] == "variacao_mensal" and mensal(codigo) and len(pts) >= 12:
        ac12 = acumulado(pts[-12:])
        if ac12 != 0:
            delta = {"texto": f"{fmt_num(ac12, 2)}%", "direcao": "alta" if ac12 > 0 else "queda",
                     "base": "acumulado em 12 meses"}
        else:
            kpis.append(("Acumulado em 12 meses", f"{fmt_num(ac12, 2)}%", None))
        do_ano = [p for p in pts if p["dt"].year == ult["dt"].year]
        ac_ano = acumulado(do_ano)
        dica_ano = "ano em andamento" if ult["dt"].month != 12 else None
        kpis.append((f"Acumulado em {ult['dt'].year}", f"{fmt_num(ac_ano, 2)}%", dica_ano))
        frases.append(f"Nos 12 meses até {data_ref(codigo, ult['dt'])}, a variação acumulada foi de "
                      f"{fmt_num(ac12, 2)}% (produto de 1 + variação mensal ÷ 100, menos 1). Em {ult['dt'].year}, "
                      f"até {MESES[ult['dt'].month - 1]}, o acumulado é de {fmt_num(ac_ano, 2)}%.")
    else:
        mud = ultima_mudanca(pts)
        if mud:
            ant, nov = mud
            quando = data_ref(codigo, nov["dt"])
            hora = hora_ultima_mudanca(codigo, nov)
            if hora:
                quando = f"{quando} {hora}"
            kpis.append(("Última mudança", quando, None))
            frases.append(f"A última mudança foi em {quando}: de {valor(codigo, ant['valor'])} "
                          f"para {valor(codigo, nov['valor'])} ({variacao(codigo, ant['valor'], nov['valor'])}).")
        um_ano = ponto_ha_um_ano(pts)
        if um_ano:
            var12 = variacao(codigo, um_ano["valor"], ult["valor"])
            dif = float(ult["valor"]) - float(um_ano["valor"])
            if dif != 0:
                delta = {"texto": var12, "direcao": "alta" if dif > 0 else "queda", "base": "em 12 meses"}
            else:
                kpis.append(("Em 12 meses", var12, None))
            frases.append(f"Há um ano, em {data_ref(codigo, um_ano['dt'])}, o valor era {valor(codigo, um_ano['valor'])} "
                          f"({variacao(codigo, um_ano['valor'], ult['valor'])} até agora).")
        janela = [p for p in pts if p["dt"] > ult["dt"].replace(year=ult["dt"].year - 1)]
        if len(janela) > 2:
            mx = max(janela, key=lambda p: p["valor"])
            mn = min(janela, key=lambda p: p["valor"])
            frases.append(f"Nos últimos 12 meses, o maior valor foi {valor(codigo, mx['valor'])} "
                          f"({data_ref(codigo, mx['dt'])}) e o menor, {valor(codigo, mn['valor'])} "
                          f"({data_ref(codigo, mn['dt'])}).")
    return kpis, frases, delta


def stat_serie(codigo: int, pts: list[dict], delta: dict | None) -> str:
    """Valor atual no contrato da família Stat do Refy Design: rótulo mono
    em caixa alta, valor grande tabular com a unidade em corpo menor, o
    delta com seta e a mini tendência dos últimos 12 meses (o mesmo
    minigráfico do catálogo da home). O sentimento do delta é sempre
    neutro, como a família manda quando subir não é bom nem ruim por si:
    o Observatório mostra a direção e o número, sem julgar a alta ou a
    queda. Sem mudança no período (delta None), o cartão sai sem delta,
    porque a família só tem seta de alta e de queda."""
    import catalogo_home as CH   # aqui: catalogo_home importa este módulo
    p = PAGINAS[codigo]
    ult = pts[-1]
    numero = f"{p.get('pref', '')}{fmt_num(ult['valor'], p['casas'])}"
    unidade = f'<span class="stat-unidade">{e(p["suf"])}</span>' if p.get("suf") else ""
    delta_html = ""
    if delta:
        seta = "▲" if delta["direcao"] == "alta" else "▼"
        delta_html = (f'<p class="stat-delta"><span class="stat-seta" aria-hidden="true">{seta}</span> '
                      f'<strong>{e(delta["texto"])}</strong> '
                      f'<span class="stat-delta-base">{e(delta["base"])}</span></p>')
    return (f'<div class="stat"><span class="stat-rotulo">Valor atual</span>'
            f'<p class="stat-valor"><strong>{e(numero)}</strong>{unidade}</p>'
            f'{delta_html}{CH.minigrafico(codigo, pts, w=176, h=40)}</div>')


def kv_lista(itens: list[dict], classe: str) -> str:
    """Lista chave e valor no contrato da família KeyValueList do Refy
    Design: pares rótulo/valor com divisória entre eles e, quando o par
    tem condição, a dica (`hint` da família) sob o valor. `valor` entra
    como HTML pronto (o chamador escapa o texto); `rotulo` e `dica` são
    texto puro, escapados aqui."""
    linhas = []
    for it in itens:
        dica = f'<span class="kv-dica">{e(it["dica"])}</span>' if it.get("dica") else ""
        linhas.append(f'<div class="kv-item"><dt>{e(it["rotulo"])}</dt><dd>{it["valor"]}{dica}</dd></div>')
    return f'<dl class="kv {classe}">{"".join(linhas)}</dl>'


def tabela(codigo: int, pts: list[dict]) -> str:
    base = pts if mensal(codigo) else fim_de_cada_mes(pts)
    linhas = base[-12:][::-1]
    titulo = "Últimos 12 meses" if mensal(codigo) else "Último valor de cada mês (12 meses)"
    corpo = "".join(f"<tr><td>{data_ref(codigo, p['dt']) if mensal(codigo) else p['dt'].strftime('%d/%m/%Y')}</td>"
                    f"<td>{valor(codigo, p['valor'])}</td></tr>" for p in linhas)
    return (f'<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">{titulo}</h2>'
            f'<table><caption>{titulo} da série</caption><thead><tr><th scope="col">Referência</th><th scope="col">Valor</th></tr></thead>'
            f"<tbody>{corpo}</tbody></table>"
            f'<p class="mut">Histórico completo desde {pts[0]["dt"].strftime("%d/%m/%Y")} em '
            f'<a href="{BASE_URL}/data/{codigo}_history.json">{codigo}_history.json</a>.</p></section>')


def licenca_url(codigo: int) -> str:
    return ODBL_URL if cat.SERIES[codigo]["produtor"] is cat.BCB else LICENCA_DADOS_URL


def bloco_leitura(codigo: int, pts: list[dict]) -> str:
    """Leitura da competência mais recente (scripts/leituras.py), com a conta e
    o link para a divulgação permanente (build_divulgacoes.py). Só para as
    séries com divulgação."""
    import build_divulgacoes as D   # aqui: build_divulgacoes importa build_ferramentas, que importa este módulo
    chave = D.FICHA_POR_CODIGO.get(codigo)
    if not chave:
        return ""
    hist = {c: load_history(c) for c in D.SERIES[chave]["series"]}
    versao = D.ler(D.VERSAO, {})
    lt = D.leitura_de(chave, hist, hoje=D.hoje_da_versao(versao) if versao.get("data") else None)
    pubs = D.ler(D.ARQUIVO, {}).get("publicacoes", [])
    reg = D.registro_da_leitura(pubs, chave, lt)
    kpis = "".join(f'<div class="kpi"><span>{e(r)}</span><strong>{e(x)}</strong></div>' for r, x in D.kpis_de(lt))
    if reg:
        perm = (f'<p>Divulgação permanente desta leitura: <a href="{reg["url"]}">{e(D.titulo(reg))}</a> '
                f'(versão dos dados {reg["versao_dados"]["curto"]}).</p>')
    else:
        perm = ('<p class="mut">A divulgação permanente desta competência ainda não foi registrada: ela é criada '
                'quando a coleta grava a versão dos dados.</p>')
    perm += D.bloco_acoes(reg, f"{url_pagina(codigo)}#leitura", h="h3")
    da_serie = D.ordenadas([p for p in pubs if p["serie"] == chave])
    lista = "".join(f'<li><a href="{p["url"]}">{e(D.titulo(p))}</a></li>' for p in da_serie[:12])
    anteriores = (f'<h3>Divulgações do {e(D.SERIES[chave]["nome"])}</h3><ul>{lista}</ul>'
                  f'<p><a class="pill" href="{BASE_URL}/divulgacoes/">Todas as divulgações</a>'
                  f'<a class="pill" href="{D.FEED_URL}">RSS</a></p>') if da_serie else ""
    nota = f'<p class="mut">{e(lt["nota"])}</p>' if lt.get("nota") else ""
    return (f'<section class="card" id="leitura" aria-labelledby="leitura-t">'
            f'<h2 id="leitura-t">Leitura: {e(D.periodo(lt))}</h2>'
            f'<div class="kpis">{kpis}</div>{"".join(f"<p>{e(f)}</p>" for f in lt["frases"])}{nota}'
            f'{D.conta_de(lt, chave, "../../", "leitura-conta-t", h="h3")}{perm}{anteriores}</section>')


def bloco_regiao_grupo(codigo: int) -> str:
    """Na página do IPCA nacional (mês e 12 meses), o caminho para o mesmo
    índice aberto por área de coleta e por grupo de despesas
    (build_ipca_regiao_grupo.py, IBGE SIDRA tabela 7060)."""
    if codigo not in (433, 13522):
        return ""
    import build_ipca_regiao_grupo as R
    return R.bloco_na_pagina_nacional()


CALENDARIO_POR_CODIGO = {433: "ipca", 7478: "ipca15", 432: "copom"}


def bloco_proximo_evento(codigo: int) -> str:
    """Próximo evento do calendário (build_calendario.py) para IPCA, IPCA-15 e
    Meta Selic."""
    fam = CALENDARIO_POR_CODIGO.get(codigo)
    if not fam:
        return ""
    import build_calendario as K
    evs, cob, hoje, _, _ = K.carregar()
    ev = K.proximo_da_familia(evs, fam, hoje)
    if not ev:
        fim = cob.get(fam)
        return ('<section class="card" aria-labelledby="agenda-t"><h2 id="agenda-t">Próxima divulgação</h2>'
                f'<p>A agenda verificada termina em {e(K.dia_txt(fim))}; ainda não há próximo evento na fonte consultada. '
                f'<a href="{BASE_URL}/calendario/">Calendário</a>.</p></section>')
    return ('<section class="card" aria-labelledby="agenda-t"><h2 id="agenda-t">Próxima divulgação</h2>'
            f'<p><a href="{BASE_URL}/calendario/{ev["id"]}/">{K.resumo_evento(ev)}</a></p>'
            f'<p class="mut">Data prevista na agenda oficial ({e(ev["fonte"]["nome"])}, conferida em '
            f'{e(K.dia_txt(ev["fonte"]["conferido_em"]))}). <a href="{BASE_URL}/calendario/">Calendário completo</a>.</p>'
            '</section>')


def bloco_mudancas(codigo: int, n: int = 5) -> str:
    """As últimas mudanças desta série registradas em mudancas.json, com a
    mesma classificação de /mudancas/ (tempo_series.classificar)."""
    from tempo_series import classificar, referencia, rotulo_tipo
    try:
        coletas = json.loads((DATA_DIR / "mudancas.json").read_text(encoding="utf-8")).get("coletas", [])
    except (OSError, ValueError):
        return ""
    itens = []
    for c in coletas:
        for tipo, lista in (("revisao", c.get("revisoes", [])), ("nova", c.get("novas", []))):
            for r in lista:
                if int(r.get("codigo", 0)) == codigo:
                    itens.append((c["gerado_em"], tipo, r))
    if not itens:
        return ""
    linhas = []
    for quando, tipo, r in itens[:n]:
        t = classificar(tipo, codigo, r["data"], quando)
        dia = datetime.fromisoformat(quando).strftime("%d/%m/%Y às %H:%M")
        antes = valor(codigo, float(r["antes"])) if tipo == "revisao" else "—"
        depois = valor(codigo, float(r["depois"] if tipo == "revisao" else r["valor"]))
        linhas.append(f"<tr><td>{e(referencia(codigo, parse_date(r['data'])))}</td><td>{e(rotulo_tipo(t))}</td>"
                      f"<td>{e(antes)}</td><td>{e(depois)}</td><td>{e(dia)}</td></tr>")
    return ('<section class="card" aria-labelledby="mud-t"><h2 id="mud-t">Mudanças recentes registradas</h2>'
            '<div class="tabela-rolagem" role="region" aria-label="Tabela de mudanças recentes" tabindex="0"><table><caption>Mudanças recentes registradas nesta série</caption><thead><tr>'
            '<th scope="col">Referência</th><th scope="col">O que mudou</th><th scope="col">Valor anterior</th>'
            '<th scope="col">Valor novo</th><th scope="col">Registrado em (Brasília)</th></tr></thead>'
            f'<tbody>{"".join(linhas)}</tbody></table></div>'
            f'<p class="mut">Das coletas mais recentes guardadas pelo site. <a href="{BASE_URL}/mudancas/">O que mudou '
            'em cada coleta</a>.</p></section>')

# "O que fazer com este número": próximo passo de quem chega pelo buscador
# numa página de indicador, sem depender do menu. Mapa série -> (rótulo,
# caminho, o que a pessoa resolve lá). Série sem ferramenta natural aponta
# para o que existe de honesto, sem link forçado.
PROXIMOS: dict[int, list[tuple[str, str, str]]] = {
    432: [("Qual a Selic hoje", "/qual-a-selic-hoje/", "Meta e Selic efetiva lado a lado, com a última decisão."),
          ("Copom", "/copom/", "Próxima reunião, decisão anterior e expectativa do Focus."),
          ("Quanto rende o Tesouro Selic", "/quanto-rende-o-tesouro-selic/", "A conta com taxa, imposto e custódia."),
          ("Guia da Selic", "/guias/selic/", "O que a taxa básica move na economia.")],
    1178: [("Quanto rende o Tesouro Selic", "/quanto-rende-o-tesouro-selic/", "O título rende esta taxa, mais o ágio ou deságio."),
           ("Qual a Selic hoje", "/qual-a-selic-hoje/", "Meta e efetiva, e por que as duas diferem."),
           ("Comparar Selic, CDI e IPCA", "/comparador/", "As três taxas no mesmo período, com a conta.")],
    4390: [("Correção com multa e juros", "/correcao-monetaria-com-multa-e-juros/", "A Selic acumulada entra na conta de atraso."),
           ("Qual a Selic hoje", "/qual-a-selic-hoje/", "A meta vigente e a última decisão do Copom."),
           ("Comparar Selic, CDI e IPCA", "/comparador/", "Rendimento acumulado no período que você escolher.")],
    226: [("Quanto rende a poupança", "/quanto-rende-a-poupanca/", "A TR compõe o rendimento da poupança."),
          ("Rendimento da poupança", "/indicadores/poupanca/", "A taxa do mês, com histórico e fonte.")],
    25: [("Quanto rende a poupança", "/quanto-rende-a-poupanca/", "A regra atual, para comparar com a antiga."),
         ("Rendimento da poupança", "/indicadores/poupanca/", "Depósitos a partir de 04/05/2012.")],
    195: [("Poupança mês a mês", "/poupanca-mes-a-mes/", "Os últimos 24 meses, com a TR e o CDI do mesmo mês."),
          ("Quanto rende a poupança", "/quanto-rende-a-poupanca/", "Quanto rendem R$ 1.000, R$ 10.000 e R$ 100.000."),
          ("Em quanto tempo o dinheiro dobra", "/em-quanto-tempo-o-dinheiro-dobra/", "Conta exata e regra de 72."),
          ("Comparar Selic, CDI e IPCA", "/comparador/", "A poupança contra as outras taxas.")],
    4389: [("Simular rendimento do CDI", "/simulador-cdi/", "Seu valor, percentual e prazo, já com o IR."),
           ("Quanto rende o CDI", "/quanto-rende-o-cdi/", "100% do CDI em valores e prazos."),
           ("Comparar Selic, CDI e IPCA", "/comparador/", "Quem rendeu mais no período.")],
    4391: [("Simular rendimento do CDI", "/simulador-cdi/", "Seu valor, percentual e prazo, já com o IR."),
           ("Quanto rende o CDI", "/quanto-rende-o-cdi/", "100% do CDI em valores e prazos."),
           ("Comparar Selic, CDI e IPCA", "/comparador/", "Quem rendeu mais no período.")],
    256: [("Qual a Selic hoje", "/qual-a-selic-hoje/", "A taxa básica, para comparar com a TJLP."),
          ("Boletim Focus", "/focus/", "O que o mercado espera de Selic, IPCA e dólar.")],
    433: [("Qual o IPCA acumulado", "/qual-o-ipca-acumulado/", "Mês, ano e 12 meses, com a tabela."),
          ("Reajuste de contrato", "/reajuste/", "Quanto um contrato sobe pelo IPCA ou pelo IGP-M."),
          ("Correção monetária", "/correcao/", "Um valor antigo trazido para hoje pelo índice."),
          ("IPCA por região", "/indicadores/ipca-por-regiao/", "A inflação de cada área de coleta do IBGE.")],
    13522: [("Qual o IPCA acumulado", "/qual-o-ipca-acumulado/", "Mês, ano e 12 meses, com a tabela."),
            ("Juro real hoje", "/juro-real-hoje/", "Selic e CDI descontados desta inflação."),
            ("Reajuste de contrato", "/reajuste/", "Quanto um contrato sobe pelo IPCA ou pelo IGP-M.")],
    188: [("Reajuste de contrato", "/reajuste/", "IPCA e IGP-M lado a lado no seu mês de aniversário."),
          ("Correção pelo INPC", "/correcao/inpc/", "Um valor antigo corrigido pelo INPC."),
          ("IPCA, IGP-M, INPC ou IGP-DI", "/guias/ipca-igpm-inpc-igpdi/", "Qual índice serve para cada contrato.")],
    189: [("Reajuste de contrato", "/reajuste/", "O IGP-M contra o IPCA no seu mês de aniversário."),
          ("Correção pelo IGP-M", "/correcao/igpm/", "Um valor antigo corrigido pelo IGP-M."),
          ("Guia do reajuste de aluguel", "/guias/reajuste-de-aluguel/", "Como a conta do reajuste funciona.")],
    190: [("Correção pelo IGP-DI", "/correcao/igpdi/", "Um valor antigo corrigido pelo IGP-DI."),
          ("IPCA, IGP-M, INPC ou IGP-DI", "/guias/ipca-igpm-inpc-igpdi/", "Qual índice serve para cada contrato.")],
    7478: [("IPCA-E, o acumulado no trimestre", "/ipca-e/", "O IPCA-15 dos três meses do trimestre, composto."),
           ("Qual o IPCA acumulado", "/qual-o-ipca-acumulado/", "O IPCA fechado, mês, ano e 12 meses."),
           ("Calendário de divulgações", "/calendario/", "Quando sai o próximo IPCA e o próximo IPCA-15.")],
    1: [("Quanto vale o dólar hoje", "/quanto-vale-o-dolar-hoje/", "PTAX de compra e venda e a conversão."),
        ("PTAX por data", "/ptax-por-data/", "O boletim de qualquer dia desde 1994."),
        ("Guia do dólar PTAX", "/guias/dolar-ptax/", "Como a taxa oficial é calculada."),
        ("Quanto valia o dólar em 2015", "/quanto-valia-o-dolar-em-2015/", "O ano inteiro, com mínimo, máximo e fechamento."),
        ("Boletim Focus", "/focus/", "O que o mercado espera do dólar.")],
    10813: [("Quanto vale o dólar hoje", "/quanto-vale-o-dolar-hoje/", "PTAX de compra e venda e a conversão."),
            ("PTAX por data", "/ptax-por-data/", "O boletim de qualquer dia desde 1994."),
            ("Guia do dólar PTAX", "/guias/dolar-ptax/", "Como a taxa oficial é calculada.")],
    21619: [("Quanto vale o dólar hoje", "/quanto-vale-o-dolar-hoje/", "A outra moeda da PTAX, com conversão."),
            ("PTAX por data", "/ptax-por-data/", "O boletim do euro em qualquer dia desde 1998."),
            ("Boletim Focus", "/focus/", "O que o mercado espera do câmbio.")],
    24363: [("Boletim Focus", "/focus/", "A projeção do mercado para o PIB."),
            ("Taxa de desemprego", "/indicadores/desemprego/", "O outro lado da atividade, o mercado de trabalho."),
            ("Calendário de divulgações", "/calendario/", "Quando sai o próximo IBC-Br.")],
    24369: [("Boletim Focus", "/focus/", "A projeção do mercado para a desocupação."),
            ("IBC-Br, a prévia do PIB", "/indicadores/ibc-br/", "A atividade econômica mês a mês."),
            ("Calendário de divulgações", "/calendario/", "Quando sai a próxima PNAD Contínua.")],
    20539: [("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média e a conta de uma dívida."),
            ("Juros médios do crédito", "/indicadores/juros-do-credito/", "Quanto custa tomar crédito, em média."),
            ("Inadimplência do crédito", "/indicadores/inadimplencia/", "A parcela da carteira em atraso.")],
    20714: [("Quanto custa o crédito", "/quanto-custa-o-credito/", "A conta de rolar uma dívida a esta taxa média."),
            ("Inadimplência do crédito", "/indicadores/inadimplencia/", "A parcela da carteira em atraso há mais de 90 dias."),
            ("Saldo do crédito", "/indicadores/saldo-de-credito/", "O tamanho da carteira de crédito do país.")],
    21082: [("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média e a conta de uma dívida."),
            ("Juros médios do crédito", "/indicadores/juros-do-credito/", "Quanto custa tomar crédito, em média."),
            ("Saldo do crédito", "/indicadores/saldo-de-credito/", "O tamanho da carteira de crédito do país.")],
    13621: [("Quanto vale o dólar hoje", "/quanto-vale-o-dolar-hoje/", "A PTAX oficial de compra e venda."),
            ("Boletim Focus", "/focus/", "O que o mercado espera do dólar e das contas externas.")],
    4513: [("Tesouro Direto", "/tesouro-direto/", "Taxas e preços dos títulos que financiam a dívida."),
           ("Boletim Focus", "/focus/", "A projeção do mercado para a dívida líquida."),
           ("Copom", "/copom/", "A decisão de juros que pesa no custo da dívida.")],
    29543: [("Correção com multa e juros", "/correcao-monetaria-com-multa-e-juros/", "Onde a Taxa Legal entra na conta de atraso."),
            ("Correção monetária", "/correcao/", "Um valor antigo trazido para hoje pelo índice."),
            ("Qual a Selic hoje", "/qual-a-selic-hoje/", "A Selic é a base de onde a Taxa Legal parte.")],
    1619: [("Qual o salário mínimo hoje", "/qual-o-salario-minimo-hoje/", "Valor vigente, por dia e por hora, e a tabela histórica."),
           ("Quanto era o salário mínimo em 2015", "/quanto-era-o-salario-minimo-em-2015/", "O ano inteiro e a comparação com hoje."),
           ("Correção monetária", "/correcao/", "Um valor antigo trazido para hoje pelo índice.")],
    4449: [("IPCA, a inflação oficial", "/indicadores/ipca/", "A inflação cheia, da qual os administrados são uma parte."),
           ("Qual o IPCA acumulado", "/qual-o-ipca-acumulado/", "Mês, ano e 12 meses, com a tabela."),
           ("IPCA de itens livres", "/indicadores/ipca-livres/", "O outro lado da abertura, os preços de mercado.")],
    11428: [("IPCA, a inflação oficial", "/indicadores/ipca/", "A inflação cheia, da qual os livres são uma parte."),
            ("IPCA de preços administrados", "/indicadores/ipca-administrados/", "O outro lado da abertura, os preços regulados."),
            ("Copom", "/copom/", "A decisão de juros que mira esta parte da inflação.")],
    10844: [("IPCA, a inflação oficial", "/indicadores/ipca/", "A inflação cheia, da qual os serviços são uma parte."),
            ("Copom", "/copom/", "Por que o Copom cita a inflação de serviços nas atas."),
            ("IPCA de preços administrados", "/indicadores/ipca-administrados/", "A parte regulada da inflação, para comparar.")],
    21379: [("IPCA, a inflação oficial", "/indicadores/ipca/", "O tamanho da alta, para ler junto com o espalhamento."),
            ("IPCA acumulado em 12 meses", "/indicadores/ipca-12-meses/", "A inflação comparada com a meta."),
            ("Núcleo do IPCA", "/indicadores/ipca-nucleo-medias-aparadas/", "A tendência por baixo do ruído do mês.")],
    4466: [("IPCA, a inflação oficial", "/indicadores/ipca/", "O índice cheio, sem aparar nada."),
           ("Copom", "/copom/", "A decisão de juros que acompanha os núcleos."),
           ("Índice de difusão do IPCA", "/indicadores/ipca-difusao/", "O quanto a inflação está espalhada.")],
    13521: [("IPCA acumulado em 12 meses", "/indicadores/ipca-12-meses/", "O número que é comparado com esta meta."),
            ("Copom", "/copom/", "A decisão de juros que persegue a meta."),
            ("Boletim Focus", "/focus/", "O que o mercado espera da inflação.")],
    24364: [("IBC-Br sem ajuste sazonal", "/indicadores/ibc-br/", "A mesma prévia do PIB, sem o ajuste."),
            ("Taxa de desemprego", "/indicadores/desemprego/", "O outro lado da atividade, o mercado de trabalho."),
            ("Boletim Focus", "/focus/", "A projeção do mercado para o PIB.")],
    22109: [("IBC-Br com ajuste sazonal", "/indicadores/ibc-br-ajustado/", "A prévia mensal do Banco Central para a mesma atividade."),
            ("IBC-Br sem ajuste sazonal", "/indicadores/ibc-br/", "A prévia mensal, sem o ajuste."),
            ("Boletim Focus", "/focus/", "A projeção do mercado para o PIB."),
            ("Taxa de desemprego", "/indicadores/desemprego/", "O outro lado da atividade, o mercado de trabalho.")],
    28763: [("Taxa de desemprego", "/indicadores/desemprego/", "O estoque de vagas formais ao lado da desocupação."),
            ("Salário mínimo", "/indicadores/salario-minimo/", "O piso de quem tem carteira assinada."),
            ("Calendário de divulgações", "/calendario/", "Quando sai o próximo CAGED.")],
    29037: [("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média e a conta de uma dívida."),
            ("Comprometimento de renda das famílias", "/indicadores/comprometimento-de-renda/", "Quanto do salário já nasce comprometido."),
            ("Inadimplência do crédito", "/indicadores/inadimplencia/", "A parcela da carteira em atraso.")],
    29034: [("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média e a conta de uma dívida."),
            ("Endividamento das famílias", "/indicadores/endividamento-das-familias/", "O tamanho da dívida em relação à renda."),
            ("Juros médios do crédito", "/indicadores/juros-do-credito/", "Quanto custa tomar crédito, em média.")],
    20783: [("Quanto custa o crédito", "/quanto-custa-o-credito/", "Onde o spread aparece na conta de uma dívida."),
            ("Juros médios do crédito", "/indicadores/juros-do-credito/", "A taxa final, da qual o spread é uma parte."),
            ("Juros do crédito livre (pessoa física)", "/indicadores/juros-credito-pf/", "A taxa média de quem toma no balcão.")],
    20740: [("Quanto custa o crédito", "/quanto-custa-o-credito/", "A conta de rolar uma dívida a uma taxa como esta."),
            ("Spread médio do crédito", "/indicadores/spread-do-credito/", "A parte da taxa que não é custo de captação."),
            ("Inadimplência do cartão parcelado", "/indicadores/inadimplencia-cartao-parcelado/", "O atraso no crédito do consumo.")],
    20772: [("Saldo do financiamento imobiliário", "/indicadores/saldo-financiamento-imobiliario/", "O tamanho da carteira que paga taxas como esta."),
            ("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média de todo o crédito, para comparar."),
            ("Tesouro Direto", "/tesouro-direto/", "A alternativa de aplicar em vez de financiar.")],
    20612: [("Juros do financiamento imobiliário", "/indicadores/juros-financiamento-imobiliario/", "Quanto custa entrar nesta carteira hoje."),
            ("Endividamento das famílias", "/indicadores/endividamento-das-familias/", "A dívida total das famílias, onde o imobiliário pesa."),
            ("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média e a conta de uma dívida.")],
    20579: [("Comprometimento de renda das famílias", "/indicadores/comprometimento-de-renda/", "O consignado é descontado antes de o salário cair."),
            ("Endividamento das famílias", "/indicadores/endividamento-das-familias/", "O tamanho da dívida em relação à renda."),
            ("Juros do crédito livre (pessoa física)", "/indicadores/juros-credito-pf/", "A taxa média do crédito livre da pessoa física.")],
    20587: [("Inadimplência do cartão parcelado", "/indicadores/inadimplencia-cartao-parcelado/", "O atraso no outro pedaço do cartão."),
            ("Comprometimento de renda das famílias", "/indicadores/comprometimento-de-renda/", "Quanto do salário já nasce comprometido."),
            ("Quanto custa o crédito", "/quanto-custa-o-credito/", "A conta de rolar uma dívida no rotativo.")],
    20573: [("Juros do crédito livre (pessoa física)", "/indicadores/juros-credito-pf/", "A taxa média onde o cheque especial pesa."),
            ("Comprometimento de renda das famílias", "/indicadores/comprometimento-de-renda/", "Quanto do salário já nasce comprometido."),
            ("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média e a conta de uma dívida.")],
    21128: [("Inadimplência do crédito", "/indicadores/inadimplencia/", "O atraso de toda a carteira, para comparar."),
            ("Saldo do cartão rotativo", "/indicadores/saldo-cartao-rotativo/", "O pedaço mais caro da dívida do cartão."),
            ("Quanto custa o crédito", "/quanto-custa-o-credito/", "A taxa média e a conta de uma dívida.")],
    13762: [("Dívida líquida do setor público", "/indicadores/divida-liquida/", "A mesma dívida descontando os ativos do governo."),
            ("Resultado primário do setor público", "/indicadores/resultado-primario/", "O esforço que faz a dívida subir ou cair."),
            ("Tesouro Direto", "/tesouro-direto/", "Taxas e preços dos títulos que financiam a dívida.")],
    5793: [("Resultado nominal do setor público", "/indicadores/resultado-nominal/", "O resultado com os juros da dívida incluídos."),
           ("Dívida bruta do governo geral", "/indicadores/divida-bruta/", "O estoque que o resultado empurra."),
           ("Boletim Focus", "/focus/", "A projeção do mercado para o primário e a dívida.")],
    5727: [("Resultado primário do setor público", "/indicadores/resultado-primario/", "O resultado antes dos juros, para separar os dois."),
           ("Dívida bruta do governo geral", "/indicadores/divida-bruta/", "O estoque que o resultado empurra."),
           ("Copom", "/copom/", "A decisão de juros que pesa na conta de juros da dívida.")],
}


def bloco_proximos(codigo: int) -> str:
    itens = PROXIMOS.get(codigo) or []
    if not itens:
        return ""
    lis = "".join(
        f'<li><a href="{BASE_URL}{caminho}">{e(rotulo)}</a><p>{e(desc)}</p></li>'
        for rotulo, caminho, desc in itens)
    return ('<section class="card proximos" aria-labelledby="prox-t">'
            '<h2 id="prox-t">O que fazer com este número</h2>'
            f'<ul>{lis}</ul></section>\n')


def nota_revisao(codigo: int) -> str:
    """'Revisado em' ao lado do número: a revisão mais recente registrada
    nas coletas guardadas (data/mudancas.json), com a referência revisada
    e o valor anterior. Sem revisão, nada aparece."""
    from tempo_series import referencia
    r = revisao_recente(codigo)
    if not r:
        return ""
    quando = datetime.fromisoformat(r["gerado_em"]).strftime("%d/%m/%Y")
    ref = referencia(codigo, parse_date(r["data"]))
    return (f'<p class="revisado"><strong>Revisado em {quando}:</strong> o valor de {e(ref)} '
            f'passou de {e(valor(codigo, r["antes"]))} para {e(valor(codigo, r["depois"]))}, '
            f'na fonte. <a href="{BASE_URL}/mudancas/">O que mudou em cada coleta</a>.</p>\n')


# ---------------------------------------------------------------------------
# ReferenceRange (Mapa 2, item 2): o valor lido contra a sua faixa de
# referência oficial, no padrão da família do Refy (@refy-design/web
# 1.51.0): barra com a faixa marcada, o ponto do valor, o selo de status
# com palavra e a faixa escrita por extenso; o conjunto é um role="meter"
# único para o leitor de tela. A escala corre uma largura de faixa para
# cada lado dos limites, sem descer de zero com limites positivos, como a
# família manda; valor além das pontas encosta na ponta.
#
# A faixa mora nos dados do catálogo (faixa_referencia da série 13522, em
# servidor_mcp/catalogo.py): a banda da meta de inflação do CMN. Ela vale
# para o IPCA acumulado em 12 meses (13522), para o acumulado de 12 meses
# calculado na página do IPCA mensal (433) e para o centro da meta
# (13521). NENHUMA outra série ganha faixa: sem referência oficial, faixa
# seria invenção. A Selic não tem banda oficial (a meta é um ponto, não
# um intervalo), então a página dela fica sem o componente, de propósito.
FAIXA_SERIES = {13522, 433, 13521}


def faixa_html(codigo: int, pts: list[dict]) -> str:
    if codigo not in FAIXA_SERIES:
        return ""
    cfg = cat.SERIES[13522].get("faixa_referencia")
    if not cfg:
        return ""
    baixa, alta = float(cfg["baixa"]), float(cfg["alta"])
    if codigo == 433:
        if len(pts) < 12:
            return ""
        v = acumulado(pts[-12:])
        nome_valor = "IPCA acumulado em 12 meses"
        titulo = "O IPCA em 12 meses contra a banda da meta"
    elif codigo == 13521:
        v = float(pts[-1]["valor"])
        nome_valor = "Centro da meta de inflação"
        titulo = "A meta e a banda de tolerância"
    else:
        v = float(pts[-1]["valor"])
        nome_valor = "IPCA acumulado em 12 meses"
        titulo = "O IPCA em 12 meses contra a banda da meta"
    largura = alta - baixa
    minimo = max(0.0, baixa - largura)
    maximo = alta + largura
    escala = maximo - minimo

    def pos(x: float) -> float:
        return max(0.0, min(100.0, (x - minimo) / escala * 100.0))

    if v < baixa:
        status, classe = "Abaixo da banda", "faixa-abaixo"
    elif v > alta:
        status, classe = "Acima da banda", "faixa-acima"
    else:
        status, classe = "Dentro da banda", "faixa-dentro"
    v_txt = fmt_num(v, 2) + "%"
    faixa_txt = f"{fmt_num(baixa, 1)}% a {fmt_num(alta, 1)}%"
    # Cada rótulo fica no mesmo pos() da banda e do ponto: espaçados por
    # igual, eles apontariam para o lugar errado da barra.
    rotulos = "".join(f'<span style="left:{pos(x):.1f}%">{fmt_num(x, 1)}%</span>'
                      for x in (minimo, baixa, alta, maximo))
    rotulo_meter = (f"{nome_valor}: {v_txt}, {status.lower()}, "
                    f"banda de {faixa_txt} (meta de {fmt_num(float(cfg['centro']), 1)}% "
                    f"definida pelo {cfg['fonte']})")
    return f'''
<section class="card faixa-ref" aria-labelledby="faixa-t"><h2 id="faixa-t">{titulo}</h2>
<div class="faixa" role="meter" aria-label="{e(rotulo_meter)}" aria-valuemin="{'%g' % minimo}" aria-valuemax="{'%g' % maximo}" aria-valuenow="{'%g' % v}" aria-valuetext="{e(v_txt + ', ' + status.lower() + ', banda de ' + faixa_txt)}">
<div class="faixa-trilha"><div class="faixa-banda" style="left:{pos(baixa):.1f}%;width:{pos(alta) - pos(baixa):.1f}%"></div><div class="faixa-ponto" style="left:{pos(v):.1f}%"></div></div>
<div class="faixa-escala">{rotulos}</div>
</div>
<p><span class="faixa-selo {classe}">{status}</span> {e(nome_valor)} em <strong>{v_txt}</strong>, contra a banda de {faixa_txt}: a meta de inflação é de {fmt_num(float(cfg["centro"]), 1)}%, definida pelo {e(cfg["fonte"])}, com intervalo de tolerância de 1,5 ponto percentual para cada lado.</p>
</section>
'''

def pagina(codigo: int, pts: list[dict], grupo: str) -> str:
    m = cat.SERIES[codigo]
    p = PAGINAS[codigo]
    prod = m["produtor"]
    pts, parcial = completos(codigo, pts)
    ult = pts[-1]
    url = url_pagina(codigo)
    v_txt = valor(codigo, ult["valor"])
    ref_txt = data_ref(codigo, ult["dt"])
    nome_curto = p["curto"]

    title = titulo_curto(f"{nome_curto} hoje: {v_txt}", [f" ({ref_txt}) | Observatório de Taxas",
                                                         f" ({ref_txt})", " | Observatório de Taxas", ""])
    desc = (f"{m['nome']}: {v_txt} na referência de {ref_txt}, segundo o {prod['nome']} (série SGS {codigo}). "
            f"O que é, histórico desde {pts[0]['dt'].year}, últimos 12 meses, gráfico e dados abertos em JSON.")
    resposta = (f"{m['nome']}: <strong>{v_txt}</strong>, referência {ref_txt}. Fonte: {prod['nome']} ({prod['sigla']}), "
                f"série {codigo} do SGS do Banco Central.")
    resposta_txt = (f"{m['nome']}: {v_txt}, referência {ref_txt}. Fonte: {prod['nome']} ({prod['sigla']}), "
                    f"série {codigo} do SGS do Banco Central.")
    kpis, frases, delta = contexto(codigo, pts)

    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("Indicadores", HUB_URL),
                                     (nome_curto, url)])
    perguntas = [
        (f"Qual é o valor de {m['nome']} hoje?",
         f"O último valor publicado é {v_txt}, com referência em {ref_txt}. O dado é do {prod['nome']} e vem da "
         f"série {codigo} do SGS do Banco Central."),
        (f"O que é {m['nome']}?", f"{p['o_que']} {p['uso']}"),
        (f"Quem calcula {m['nome']}?",
         f"{prod['nome']} ({prod['sigla']}). O Banco Central distribui a série no SGS com o código {codigo}, "
         "e o Observatório de Taxas confere os valores em tentativas de hora em hora, sem alterá-los."),
        ("Com que frequência o dado é atualizado?",
         f"A periodicidade da série é {m['periodicidade']}. O Observatório tenta conferir o SGS de hora em hora e "
         "atualiza esta página quando sai um valor novo ou revisado."),
        ("Onde baixar a série histórica?",
         f"Em {BASE_URL}/data/{codigo}_history.json (JSON aberto, desde {pts[0]['dt'].strftime('%d/%m/%Y')}) "
         f"ou direto na API do SGS: {cat.SGS_API.format(codigo=codigo)}."),
    ]
    if frases:
        perguntas.insert(1, ("Como o valor mudou recentemente?", " ".join(frases)))

    dataset = {
        "@context": "https://schema.org", "@type": "Dataset",
        "@id": f"{url}#dataset", "name": f"{m['nome']} — série histórica (SGS {codigo})",
        "description": f"{p['o_que']} {p['uso']} Série {codigo} do SGS do Banco Central, coletada e versionada "
                       f"pelo Observatório de Taxas desde {pts[0]['dt'].strftime('%d/%m/%Y')}.",
        "url": url, "inLanguage": "pt-BR", "isAccessibleForFree": True,
        "keywords": [m["nome"], nome_curto, *p["outros"], f"SGS {codigo}", grupo],
        "creator": {"@type": "Organization", "name": prod["nome"], "url": prod["url"]},
        "provider": {"@type": "Organization", "name": "Banco Central do Brasil",
                     "url": "https://www.bcb.gov.br/"},
        "spatialCoverage": {"@type": "Place", "name": "Brasil"},
        "publisher": {"@type": "Organization", "name": "Observatório de Taxas", "url": f"{BASE_URL}/"},
        "license": licenca_url(codigo),
        "temporalCoverage": f"{pts[0]['dt']:%Y-%m-%d}/{ult['dt']:%Y-%m-%d}",
        "dateModified": f"{ult['dt']:%Y-%m-%d}",
        "variableMeasured": {"@type": "PropertyValue", "name": m["nome"], "unitText": m["unidade"],
                             "value": ult["valor"]},
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "text/csv",
             "contentUrl": f"{BASE_URL}/data/{codigo}_history.csv"},
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": f"{BASE_URL}/data/{codigo}_history.json"},
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": cat.SGS_API.format(codigo=codigo)},
        ],
        "isPartOf": {"@id": WEBSITE_ID},
    }
    jsonld = (jsonld_script(dataset) + "\n" + faq_ld(url, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))

    # Resposta rápida no contrato Refy (PR 4): o valor atual vira o Stat e
    # os demais pares viram a KeyValueList em linhas. O primeiro KPI é o
    # "Valor atual", consumido pelo Stat; o restante vai para a lista.
    kpi_html = (stat_serie(codigo, pts, delta)
                + kv_lista([{"rotulo": r, "valor": f"<strong>{e(v)}</strong>", "dica": d}
                            for r, v, d in kpis[1:]], "kv-linhas"))
    lic = ("ODbL 1.0, com atribuição ao Banco Central do Brasil" if prod is cat.BCB
           else f"termos do produtor ({prod['sigla']}); o Observatório não relicencia a série")
    # Ficha técnica na mesma KeyValueList, em linhas de duas colunas
    # (rótulo à esquerda, valor à direita), porque vários valores são
    # longos (o "Como citar" é uma frase inteira).
    ficha_html = kv_lista([
        {"rotulo": "Indicador", "valor": e(m["nome"])},
        {"rotulo": "Produzido por", "valor": f'<a href="{prod["url"]}">{e(prod["nome"])}</a>'},
        {"rotulo": "Obtido em", "valor": f'SGS do Banco Central do Brasil, '
                                         f'<a href="{cat.SGS_API.format(codigo=codigo)}">série {codigo}</a>'},
        {"rotulo": "Unidade", "valor": e(m["unidade"])},
        {"rotulo": "Periodicidade", "valor": e(m["periodicidade"])},
        {"rotulo": "Grupo", "valor": e(grupo)},
        {"rotulo": "Histórico", "valor": f"{pts[0]['dt']:%d/%m/%Y} a {ult['dt']:%d/%m/%Y} "
                                         f"({len(pts)} observações)"},
        {"rotulo": "Licença dos dados", "valor": f'{e(lic)} (<a href="{licenca_url(codigo)}">termos</a>)'},
        {"rotulo": "Como citar", "valor": f"{e(resposta_txt)} Dados via Observatório de Taxas ({url})."},
    ], "kv-ficha")
    relacionados = [f'<a class="pill" href="{BASE_URL}/embed.html?s={codigo}">Gráfico para incorporar</a>',
                    f'<a class="pill" href="{BASE_URL}/retransmissora.html">Retransmissora</a>']
    if codigo in COM_FERRAMENTAS:
        relacionados.insert(0, f'<a class="pill" href="{BASE_URL}/comparador/">Comparar Selic, CDI e IPCA</a>')
        if codigo in (4389, 4391):
            relacionados.insert(0, f'<a class="pill" href="{BASE_URL}/simulador-cdi/">Simular rendimento do CDI</a>')
    if codigo in NO_VAR:
        relacionados.insert(0, f'<a class="pill" href="{BASE_URL}/var.html?s={codigo}">Conferir uma afirmação (VAR)</a>')
    if codigo in REAJUSTE_POR_CODIGO and mensal(codigo):
        k = REAJUSTE_POR_CODIGO[codigo]
        relacionados.insert(0, f'<a class="pill" href="{BASE_URL}/correcao/{k}/">Correção monetária pelo {REAJUSTE[k]["nome"]}</a>')
        relacionados.insert(0, f'<a class="pill" href="{BASE_URL}/reajuste/{k}-{slug_mes(ult["dt"])}/">'
                               f'Reajuste pelo {REAJUSTE[k]["nome"]} ({MESES[ult["dt"].month - 1]})</a>')
    outros_nomes = ", ".join(p["outros"])
    nota_parcial = ""
    if parcial:
        nota_parcial = (f'<p class="mut">{MESES[parcial["dt"].month - 1].capitalize()} de {parcial["dt"].year} ainda está '
                        f'em andamento: {valor(codigo, parcial["valor"])} acumulado até a última coleta. Os números '
                        f'abaixo usam só meses fechados.</p>\n')

    # Convite logo abaixo da taxa, medido no GoatCounter (clique no link e,
    # na ferramenta, o cálculo feito pela pessoa): ver FUNIS em fetch_stats.py.
    convite = ""
    if codigo == 4389:
        convite = ('<p class="convite"><a class="convite-a" href="/simulador-cdi/?valor=1000&amp;percentual=100&amp;periodo=12m" '
                   'data-goatcounter-click="cta-simulador-cdi" data-goatcounter-title="Convite do CDI para o simulador">'
                   'Simule quanto R$ 1.000 rende a 100% do CDI</a></p>\n')
    elif codigo == 189:
        convite = (f'<p class="convite"><a class="convite-a" href="{BASE_URL}/reajuste/igpm-{slug_mes(ult["dt"])}/" '
                   'data-goatcounter-click="cta-reajuste-igpm" data-goatcounter-title="Convite do IGP-M para o reajuste">'
                   'Calcule o reajuste do aluguel pelo IGP-M</a></p>\n')

    corpo = f"""<article>
<h1>{e(nome_curto)} hoje</h1>
<section class="resposta-rapida" aria-label="Resposta rápida">
<span class="rotulo">Resposta rápida</span>
<p class="lead">{resposta}</p>
{nota_revisao(codigo)}</section>
{nota_parcial}<div class="kpis">{kpi_html}</div>
{convite}{"".join(f"<p>{e(f)}</p>" for f in frases)}{faixa_html(codigo, pts)}
{bloco_proximos(codigo)}{bloco_proximo_evento(codigo)}
{bloco_leitura(codigo, pts)}
{bloco_regiao_grupo(codigo)}
{bloco_mudancas(codigo)}
<section class="card" aria-labelledby="oque-t"><h2 id="oque-t">O que é</h2>
<p>{e(p['o_que'])}</p><p>{e(p['uso'])}</p>
<p class="mut">Também procurado como: {e(outros_nomes)}.</p></section>
<section class="card grafico" aria-labelledby="graf-t"><h2 id="graf-t">Gráfico</h2>
<div class="graf-moldura"><div class="graf-esq" aria-hidden="true"></div><iframe data-segue-tema src="/embed.html?s={codigo}&amp;tema=claro&amp;h=320" title="{e(m['nome'])}: gráfico dos últimos 24 meses" loading="lazy"></iframe></div>
</section>
{tabela(codigo, pts)}
<section class="card" aria-labelledby="hist-t"><h2 id="hist-t">Versões anteriores</h2>
<p>O que o Observatório tinha registrado desta série numa data passada, comparado com o valor atual de cada observação.</p>
<p><a class="pill" href="{BASE_URL}/historico/?serie={codigo}">Consultar versão histórica</a></p></section>
<section class="card" aria-labelledby="ficha-t"><h2 id="ficha-t">Ficha técnica</h2>
{ficha_html}</section>
{faq_html(perguntas)}
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Ferramentas e dados</h2>
<p>{"".join(relacionados)}<a class="pill" href="{BASE_URL}/data/{codigo}_history.csv" download>Série em CSV (Excel)</a><a class="pill" href="{BASE_URL}/data/{codigo}_history.json">Série em JSON</a><a class="pill" href="{BASE_URL}/dados/">Dados abertos</a><a class="pill" href="{HUB_URL}">Todos os indicadores</a></p>
</section>
</article>"""
    produtores = f"{m['nome']} produzido por {prod['nome']} ({prod['sigla']})"
    if convite:   # CSS do convite só nas fichas que o têm, para não mexer nas outras páginas
        corpo = CSS_CONVITE + corpo
    # O CSS do contrato Stat/KeyValueList mora em docs/serie.css, ligado só
    # nas páginas de série, para não mudar a folha compartilhada das
    # demais (mesma decisão dos PRs #302 e #305).
    return com_acordeao(head(title, desc, url, jsonld, crumb_html,
                             extra='<link rel="stylesheet" href="/serie.css"/>\n')
                        + corpo + rodape(produtores))


def hub(linhas: list[dict]) -> str:
    ultimo_ipca = load_history(433)[-1]["dt"]
    title = "Indicadores econômicos do Brasil hoje | Observatório de Taxas"
    desc = (f"Os {len(linhas)} indicadores acompanhados pelo Observatório de Taxas, com valor atual, data de referência "
            "e produtor: juros, inflação, câmbio, atividade, crédito, setor externo e fiscal. Dados oficiais, a maioria "
            "via SGS do Banco Central e o estoque de empregos formais via Novo CAGED (MTE), conferidos em tentativas de "
            "hora em hora.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("Indicadores", HUB_URL)])
    lista = {
        "@context": "https://schema.org", "@type": "ItemList", "name": "Indicadores econômicos do Brasil",
        "url": HUB_URL, "numberOfItems": len(linhas),
        "itemListElement": [{"@type": "ListItem", "position": i, "url": l["url"], "name": l["nome"]}
                            for i, l in enumerate(linhas, 1)],
    }
    catalogo = {
        "@context": "https://schema.org", "@type": "DataCatalog", "@id": f"{HUB_URL}#catalogo",
        "name": "Observatório de Taxas — indicadores econômicos do Brasil", "url": HUB_URL, "inLanguage": "pt-BR",
        "publisher": {"@type": "Organization", "name": "Observatório de Taxas", "url": f"{BASE_URL}/"},
        "dataset": [{"@id": f"{l['url']}#dataset"} for l in linhas],
    }
    jsonld = (jsonld_script(lista) + "\n" + jsonld_script(catalogo) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    # Uma tabela só para os grupos todos, com as larguras de coluna definidas
    # uma vez no colgroup: Valor, Referência, Produtor e SGS alinham do
    # primeiro ao último grupo. Antes cada grupo era uma tabela separada e as
    # colunas nasciam tortas de um grupo para o outro (apontado em 18/12/2026).
    # Os grupos viram linhas de cabeçalho dentro da mesma tabela, e o índice
    # de temas acima leva a cada uma.
    contagem: dict[str, int] = {}
    for l in linhas:
        contagem[l["grupo"]] = contagem.get(l["grupo"], 0) + 1

    def gid(grupo: str) -> str:
        return "g-" + "".join(c if c.isalnum() else "-" for c in grupo.lower())

    temas = "".join(
        f'<a class="pill" href="#{gid(g)}">{e(g)} · {n}</a>' for g, n in contagem.items())
    blocos = [f'<nav class="hub-temas" aria-label="Temas dos indicadores">{temas}</nav>',
              '<div class="rolagem"><table class="tabela-hub tabela-indicadores">'
              '<caption>Os indicadores acompanhados, com o último valor de cada um</caption>'
              '<colgroup><col class="c-ind"><col class="c-val"><col class="c-ref">'
              '<col class="c-prod"><col class="c-sgs"></colgroup>'
              '<thead><tr><th scope="col">Indicador</th><th scope="col" class="num">Valor</th>'
              '<th scope="col">Referência</th><th scope="col">Produtor</th>'
              '<th scope="col">SGS</th></tr></thead><tbody>']
    grupo_atual = None
    for l in linhas:
        if l["grupo"] != grupo_atual:
            grupo_atual = l["grupo"]
            n = contagem[grupo_atual]
            blocos.append(f'<tr class="grupo-linha"><th colspan="5" id="{gid(grupo_atual)}" '
                          f'scope="colgroup">{e(grupo_atual)} '
                          f'<span class="grupo-n">{n} {"série" if n == 1 else "séries"}</span></th></tr>')
        blocos.append(f'<tr><td><a href="{l["url"]}">{e(l["curto"])}</a></td><td class="num">{e(l["valor"])}</td>'
                      f'<td>{e(l["ref"])}</td><td>{e(l["produtor"])}</td><td>{l["codigo"]}</td></tr>')
    blocos.append("</tbody></table></div>")
    corpo = f"""<article>
<h1>Indicadores econômicos do Brasil hoje</h1>
<p class="lead">Os {len(linhas)} indicadores acompanhados pelo Observatório de Taxas, com o último valor publicado,
a data de referência e quem produz cada número. A maioria vem da API pública do SGS do Banco Central do Brasil, e o
estoque de empregos formais vem do Novo CAGED, do Ministério do Trabalho e Emprego. Todas são conferidas em
tentativas de hora em hora.</p>
<p class="mut">Cada indicador tem uma página com o que ele mede, os últimos 12 meses, gráfico, ficha técnica e a
série completa em JSON. Os números fechados de cada mês e de cada ano ficam lado a lado nas páginas de
<a href="{HUB_URL}{MESES[ultimo_ipca.month - 1]}-{ultimo_ipca.year}/">índices de {MESES[ultimo_ipca.month - 1]} de {ultimo_ipca.year}</a>
e de <a href="{HUB_URL}{ultimo_ipca.year}/">índices do ano de {ultimo_ipca.year}</a>, com navegação para os
períodos anteriores. O IPCA também está aberto por
<a href="{HUB_URL}ipca-por-regiao/">área de coleta</a>, com ranking das regiões e uma página para cada
cidade, e por <a href="{HUB_URL}ipca-por-grupo/">grupo de despesas</a>, com peso e contribuição de
cada grupo. Para baixar tudo em CSV pronto para o Excel ou em JSON, veja
<a href="{BASE_URL}/dados/">dados abertos</a>. A lista em formato de máquina está em <a href="{BASE_URL}/data/series.json">series.json</a>,
e assistentes de IA podem consultar as séries do Banco Central pelo <a href="{BASE_URL}/mcp/">servidor MCP</a>.</p>
{"".join(blocos)}
</article>"""
    return head(title, desc, HUB_URL, jsonld, crumb_html, extra=HUB_CSS) + corpo + rodape(
        "IPCA, IPCA-15, INPC e desocupação produzidos pelo IBGE; IGP-M e IGP-DI pela FGV IBRE; CDI pela B3; "
        "estoque de empregos formais pelo MTE (Novo CAGED); as demais séries pelo Banco Central do Brasil")


def main() -> None:
    validar_fontes()
    linhas = []
    gerados = 0
    for item in series_config():
        cod = item["codigo"]
        if cod not in PAGINAS:
            raise SystemExit(f"série {cod} sem entrada em PAGINAS (scripts/build_indicadores.py)")
        pts = load_history(cod)
        fechados, _ = completos(cod, pts)
        if not pts:
            print(f"[aviso] série {cod} sem histórico; página não gerada.")
            continue
        out = OUT_DIR / PAGINAS[cod]["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina(cod, pts, item.get("grupo", "Outros")), encoding="utf-8")
        gerados += 1
        linhas.append({"codigo": cod, "url": url_pagina(cod), "nome": cat.SERIES[cod]["nome"],
                       "curto": PAGINAS[cod]["curto"], "grupo": item.get("grupo", "Outros"),
                       "valor": valor(cod, fechados[-1]["valor"]), "ref": data_ref(cod, fechados[-1]["dt"]),
                       "produtor": cat.SERIES[cod]["produtor"]["sigla"]})
    (OUT_DIR / "index.html").write_text(hub(linhas), encoding="utf-8")
    print(f"Geradas {gerados} páginas de indicador + hub em docs/indicadores/.")
    # As páginas por mês e por ano, os CSV com a página /dados/, a página
    # do Focus, as páginas-pergunta de rendimento, o resumo do mês e a
    # página do Tesouro Direto derivam das mesmas séries e entram aqui para
    # rodarem junto em toda coleta, sem um passo a mais no pipeline. Se a
    # API do Focus não responder, a página usa o último retrato guardado em
    # data/focus.json.
    import build_periodos
    build_periodos.main()
    import build_dados
    build_dados.main()
    import build_focus
    build_focus.main()
    import build_perguntas
    build_perguntas.main()
    import build_resumo
    build_resumo.main()
    import build_tesouro
    build_tesouro.main()
    # IPCA por região e por grupo (IBGE SIDRA 7060): gera só do retrato
    # guardado em data/ipca_regiao_grupo.json, sem rede. Quem coleta é o
    # fetch.py na coleta do monitor (build_ipca_regiao_grupo.coletar()),
    # para a regeneração do CI de PR não depender da API do IBGE.
    import build_ipca_regiao_grupo
    build_ipca_regiao_grupo.main([])
    import build_multa_juros
    build_multa_juros.main()
    # IPCA-E: derivado do IPCA-15 (7478) já coletado, sem série nova.
    import build_ipcae
    build_ipcae.main([])
    # Poupança mês a mês: 195, 226 e 4391 já coletados, sem série nova.
    import build_poupanca
    build_poupanca.main([])
    # Taxas de juros por banco: gera do retrato de data/taxas_juros.json,
    # coletado semanalmente por fetch_juros.py (Olinda taxaJuros v2), sem
    # rede aqui, como o IPCA por região.
    import build_juros
    build_juros.main([])
    # Preços de combustíveis: gera do retrato de data/combustiveis.json,
    # coletado semanalmente por fetch_combustiveis.py (LPC da ANP), sem
    # rede aqui, como os juros e o IPCA por região. Sem retrato (ambiente
    # sem a coleta), a seção não é gerada e o restante segue.
    if (DATA_DIR / "combustiveis.json").exists():
        import build_combustiveis
        build_combustiveis.main([])


if __name__ == "__main__":
    main()
