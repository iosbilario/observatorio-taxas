"""
juros_modalidades.py — As modalidades das páginas de taxas de juros por banco.

A fonte é o conjunto "Taxas de juros de operações de crédito por instituição
financeira" do Portal de Dados Abertos do Banco Central, servido pelo serviço
Olinda taxaJuros v2 (OData). Licença do conjunto: ODbL (Open Data Commons
Open Database License), confirmada no campo de licença da página do conjunto
em 27/12/2026 (license_id "odc-odbl" na API do portal).

Esta tabela é a fonte única das modalidades publicadas: as combinações de
segmento e modalidade que ParametrosConsulta da fonte lista (29 em
27/12/2026: 23 de janelas diárias de cinco dias úteis e 6 mensais de
financiamento imobiliário), cada uma com o slug estável da página. O coletor
(scripts/fetch_juros.py) confere esta tabela contra o ParametrosConsulta a
cada coleta e falha se a fonte ganhar ou perder uma combinação, para a
divergência ser decisão editorial, não surpresa.

serie_media: código de série do SGS que o site já coleta com a média de
mercado da família da modalidade, quando existe uma correspondência honesta.
20772 é a taxa média do financiamento imobiliário com taxas de mercado para
pessoas físicas (todas as indexações juntas); ela entra nas três modalidades
mensais de mercado com esse rótulo exato, nunca como "a média da modalidade".
As demais modalidades não têm série correspondente no catálogo atual e ficam
sem o campo.
"""

from __future__ import annotations

# (codigo_segmento, segmento, codigo_modalidade, tipo, slug, serie_media)
# tipo: "diaria" (janela de cinco dias úteis, ConsultaUnificada) ou
#       "mensal" (média do mês, TaxasJurosMensalPorMes, só imobiliário).
MODALIDADES: list[dict] = [
    # Pessoa Física, janelas diárias
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="204101",
         tipo="diaria", slug="cartao-de-credito-rotativo-pessoa-fisica", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="215101",
         tipo="diaria", slug="cartao-de-credito-parcelado-pessoa-fisica", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="216101",
         tipo="diaria", slug="cheque-especial-pessoa-fisica", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="218101",
         tipo="diaria", slug="credito-consignado-inss", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="219101",
         tipo="diaria", slug="credito-consignado-privado", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="220101",
         tipo="diaria", slug="credito-consignado-publico", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="221101",
         tipo="diaria", slug="credito-pessoal-nao-consignado", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="302101",
         tipo="diaria", slug="desconto-de-cheques-pessoa-fisica", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="401101",
         tipo="diaria", slug="financiamento-de-veiculos", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="402101",
         tipo="diaria", slug="aquisicao-de-outros-bens", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="1205101",
         tipo="diaria", slug="arrendamento-mercantil-de-veiculos", serie_media=None),
    # Pessoa Jurídica, janelas diárias
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="210101",
         tipo="diaria", slug="capital-de-giro-ate-365-dias-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="210204",
         tipo="diaria", slug="capital-de-giro-ate-365-dias-pos-fixado-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="211101",
         tipo="diaria", slug="capital-de-giro-acima-de-365-dias-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="211204",
         tipo="diaria", slug="capital-de-giro-acima-de-365-dias-pos-fixado-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="216101",
         tipo="diaria", slug="cheque-especial-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="217101",
         tipo="diaria", slug="conta-garantida-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="217204",
         tipo="diaria", slug="conta-garantida-pos-fixado-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="301101",
         tipo="diaria", slug="desconto-de-duplicatas", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="302101",
         tipo="diaria", slug="desconto-de-cheques-pessoa-juridica", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="303101",
         tipo="diaria", slug="antecipacao-de-faturas-de-cartao", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="404101",
         tipo="diaria", slug="vendor", serie_media=None),
    dict(codigo_segmento="2", segmento="Pessoa Jurídica", codigo_modalidade="502205",
         tipo="diaria", slug="adiantamento-sobre-contratos-de-cambio", serie_media=None),
    # Pessoa Física, médias mensais (financiamento imobiliário)
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="903101",
         tipo="mensal", slug="financiamento-imobiliario-taxas-de-mercado-prefixado", serie_media=20772),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="903201",
         tipo="mensal", slug="financiamento-imobiliario-taxas-de-mercado-tr", serie_media=20772),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="903203",
         tipo="mensal", slug="financiamento-imobiliario-taxas-de-mercado-ipca", serie_media=20772),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="905101",
         tipo="mensal", slug="financiamento-imobiliario-taxas-reguladas-prefixado", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="905201",
         tipo="mensal", slug="financiamento-imobiliario-taxas-reguladas-tr", serie_media=None),
    dict(codigo_segmento="1", segmento="Pessoa Física", codigo_modalidade="905203",
         tipo="mensal", slug="financiamento-imobiliario-taxas-reguladas-ipca", serie_media=None),
]

POR_CHAVE = {(m["codigo_segmento"], m["codigo_modalidade"]): m for m in MODALIDADES}
POR_SLUG = {m["slug"]: m for m in MODALIDADES}
