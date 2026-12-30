"""
combustiveis_catalogo.py — O catálogo de preços de combustíveis (seção /combustiveis/).

Segundo catálogo do site, ao lado do catálogo de séries do SGS: combustível
não tem código de série, tem produto, abrangência geográfica e semana de
referência. A fonte é o Levantamento de Preços de Combustíveis (LPC) da
Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP), pesquisa
semanal de preços de revenda publicada como dados abertos sob o Decreto
nº 8.777/2016.

Recorte aprovado pelo Leandro em 27/12/2026 (Rodada 2, item A, corte
mínimo): página nacional com cinco produtos e uma página por estado só com
gasolina comum e botijão. Nada de página por município. A fonte também
publica gasolina aditivada e óleo diesel S10; os dois ficam fora deste
recorte de propósito, e o "óleo diesel" aqui é o produto ÓLEO DIESEL da
pesquisa, que a própria ANP anota ser o diesel B S500 comum.

Termos de uso, conferidos em 27/12/2026: o Plano de Dados Abertos da ANP
2026-2028 não nomeia uma licença fechada para a série, mas tem por objetivo
geral ampliar "a reutilização de dados públicos (reúso)" e a série é
publicada como dados abertos sob o Decreto nº 8.777/2016, que institui a
livre utilização dos dados abertos do Executivo federal. Nenhum termo
oficial consultado proíbe ou restringe a republicação; a exigência prática
é a atribuição, e cada página da seção cita a ANP como fonte.

Esta tabela é a fonte única dos produtos e estados publicados: o coletor
(scripts/fetch_combustiveis.py) valida o retrato contra ela e o gerador
(scripts/build_combustiveis.py) deriva páginas, navegação e sitemap dela.
"""

from __future__ import annotations

PAGINA_SEMANAS = ("https://www.gov.br/anp/pt-br/assuntos/precos-e-defesa-da-concorrencia/"
                  "precos/levantamento-de-precos-de-combustiveis-ultimas-semanas-pesquisadas")
PAGINA_HISTORICA = ("https://www.gov.br/anp/pt-br/assuntos/precos-e-defesa-da-concorrencia/"
                    "precos/precos-revenda-e-de-distribuicao-combustiveis/"
                    "serie-historica-do-levantamento-de-precos")
BASE_SHLP = ("https://www.gov.br/anp/pt-br/assuntos/precos-e-defesa-da-concorrencia/"
             "precos/precos-revenda-e-de-distribuicao-combustiveis/shlp")
ARQUIVOS_MENSAIS = {
    "brasil_2001_2012": f"{BASE_SHLP}/2001-2012/mensal-brasil-2001-a-2012.xlsx",
    "brasil_desde_2013": f"{BASE_SHLP}/mensal/mensal-brasil-desde-jan2013.xlsx",
    "estados_2001_2012": f"{BASE_SHLP}/2001-2012/mensal-estados-2001-a-2012.xlsx",
    "estados_desde_2013": f"{BASE_SHLP}/mensal/mensal-estados-desde-jan2013.xlsx",
}

# Os cinco produtos do recorte, na ordem de leitura da página nacional.
# nome_fonte é o nome exato do produto nas planilhas da ANP.
PRODUTOS: list[dict] = [
    dict(chave="gasolina-comum", nome_fonte="GASOLINA COMUM", nome="Gasolina comum",
         unidade="R$/l", unidade_extensa="reais por litro"),
    dict(chave="etanol", nome_fonte="ETANOL HIDRATADO", nome="Etanol hidratado",
         unidade="R$/l", unidade_extensa="reais por litro"),
    dict(chave="diesel", nome_fonte="OLEO DIESEL", nome="Óleo diesel",
         unidade="R$/l", unidade_extensa="reais por litro"),
    dict(chave="gnv", nome_fonte="GNV", nome="GNV",
         unidade="R$/m³", unidade_extensa="reais por metro cúbico"),
    dict(chave="glp", nome_fonte="GLP", nome="Botijão de gás (GLP P13)",
         unidade="R$/13 kg", unidade_extensa="reais por botijão de 13 kg"),
]
POR_CHAVE = {p["chave"]: p for p in PRODUTOS}
POR_NOME_FONTE = {p["nome_fonte"]: p for p in PRODUTOS}

# Produtos das páginas de estado, no recorte aprovado.
PRODUTOS_ESTADO = ["gasolina-comum", "glp"]

# Os 27 entes: nome como a ANP grava na planilha (sem acento), nome de
# exibição, sigla e região. A ordem é a alfabética do nome de exibição.
ESTADOS: list[dict] = [
    dict(nome_fonte="ACRE", nome="Acre", uf="AC", regiao="Norte"),
    dict(nome_fonte="ALAGOAS", nome="Alagoas", uf="AL", regiao="Nordeste"),
    dict(nome_fonte="AMAPA", nome="Amapá", uf="AP", regiao="Norte"),
    dict(nome_fonte="AMAZONAS", nome="Amazonas", uf="AM", regiao="Norte"),
    dict(nome_fonte="BAHIA", nome="Bahia", uf="BA", regiao="Nordeste"),
    dict(nome_fonte="CEARA", nome="Ceará", uf="CE", regiao="Nordeste"),
    dict(nome_fonte="DISTRITO FEDERAL", nome="Distrito Federal", uf="DF", regiao="Centro-Oeste"),
    dict(nome_fonte="ESPIRITO SANTO", nome="Espírito Santo", uf="ES", regiao="Sudeste"),
    dict(nome_fonte="GOIAS", nome="Goiás", uf="GO", regiao="Centro-Oeste"),
    dict(nome_fonte="MARANHAO", nome="Maranhão", uf="MA", regiao="Nordeste"),
    dict(nome_fonte="MATO GROSSO", nome="Mato Grosso", uf="MT", regiao="Centro-Oeste"),
    dict(nome_fonte="MATO GROSSO DO SUL", nome="Mato Grosso do Sul", uf="MS", regiao="Centro-Oeste"),
    dict(nome_fonte="MINAS GERAIS", nome="Minas Gerais", uf="MG", regiao="Sudeste"),
    dict(nome_fonte="PARA", nome="Pará", uf="PA", regiao="Norte"),
    dict(nome_fonte="PARAIBA", nome="Paraíba", uf="PB", regiao="Nordeste"),
    dict(nome_fonte="PARANA", nome="Paraná", uf="PR", regiao="Sul"),
    dict(nome_fonte="PERNAMBUCO", nome="Pernambuco", uf="PE", regiao="Nordeste"),
    dict(nome_fonte="PIAUI", nome="Piauí", uf="PI", regiao="Nordeste"),
    dict(nome_fonte="RIO DE JANEIRO", nome="Rio de Janeiro", uf="RJ", regiao="Sudeste"),
    dict(nome_fonte="RIO GRANDE DO NORTE", nome="Rio Grande do Norte", uf="RN", regiao="Nordeste"),
    dict(nome_fonte="RIO GRANDE DO SUL", nome="Rio Grande do Sul", uf="RS", regiao="Sul"),
    dict(nome_fonte="RONDONIA", nome="Rondônia", uf="RO", regiao="Norte"),
    dict(nome_fonte="RORAIMA", nome="Roraima", uf="RR", regiao="Norte"),
    dict(nome_fonte="SANTA CATARINA", nome="Santa Catarina", uf="SC", regiao="Sul"),
    dict(nome_fonte="SAO PAULO", nome="São Paulo", uf="SP", regiao="Sudeste"),
    dict(nome_fonte="SERGIPE", nome="Sergipe", uf="SE", regiao="Nordeste"),
    dict(nome_fonte="TOCANTINS", nome="Tocantins", uf="TO", regiao="Norte"),
]
POR_UF = {e["uf"]: e for e in ESTADOS}
POR_NOME_FONTE_ESTADO = {e["nome_fonte"]: e for e in ESTADOS}

# A página do índice da seção (ICE-UF, desenho aprovado pelo Leandro em
# 30/12/2026): nasce neste catálogo, como as páginas de estado nascem de
# ESTADOS. O gerador deriva dela a página atual, uma página por edição
# arquivada e os links da seção; o sitemap recolhe as páginas do disco,
# pelo glob de render_index.py. A conta do índice mora em
# scripts/indice_combustiveis.py e o dado, em data/indices-uf.json.
PAGINA_INDICE = dict(slug="indice", nome="Índice de Combustíveis por Estado (ICE-UF)")


def slug_estado(uf: str) -> str:
    return uf.lower()
