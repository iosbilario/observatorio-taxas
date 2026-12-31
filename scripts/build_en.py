#!/usr/bin/env python3
"""build_en.py — Núcleo em inglês do site, sob docs/en/.

Gera as páginas EN do núcleo (home, indicadores e as 49 séries, calculadoras
principais, MCP, dados abertos, Focus e Tesouro Direto) a partir dos mesmos
arquivos de dados e do mesmo catálogo das páginas PT. Nenhuma conta é
duplicada: valores vêm de data/*.json e das funções compartilhadas; aqui
mora só a apresentação em inglês (textos, formatos de número e data).

O cabeçalho e o rodapé EN são replicados por sync_nav.py a partir de
partials/nav-en.html e partials/rodape-en.html, como no PT. Este script é
chamado por render_index.py antes de reconstruir o sitemap, para as URLs EN
entrarem nele na mesma passada do pipeline.

    python scripts/build_en.py
"""

from __future__ import annotations

import html
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_correcao import CSS  # noqa: E402
from build_indicadores import PAGINAS  # noqa: E402
from revisoes import revisao_recente  # noqa: E402
from servidor_mcp import catalogo as cat  # noqa: E402

DATA = ROOT / "data"
DOCS = ROOT / "docs"
EN = DOCS / "en"
BASE = "https://observatoriodetaxas.tec.br"
KAGGLE_URL = "https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas"
HUGGINGFACE_URL = "https://huggingface.co/datasets/iosbilario/observatorio-de-taxas"
NOTEBOOK_URL = "https://www.kaggle.com/code/iosbilario/brazilian-indicators-explorando-o-dataset"
WRITEUP_URL = "https://www.kaggle.com/writeups/iosbilario/observatrio-de-taxas-an-open-dataset-of-brazilia"
ZENODO_DATASET_URL = "https://zenodo.org/records/25758474"
DOI_DATASET_ZENODO_URL = "https://doi.org/10.5281/zenodo.25758473"
FIGSHARE_DATASET_URL = "https://doi.org/10.6084/m9.figshare.35510752"
FIGSHARE_NOTEBOOKS_URL = "https://doi.org/10.6084/m9.figshare.35510770"
FIGSHARE_COLECAO_URL = "https://doi.org/10.6084/m9.figshare.c.8945494"
DOI_CONCEITO_URL = "https://doi.org/10.5281/zenodo.24151062"

MESES_EN = ["January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December"]

# Nome e descrição em inglês de cada série. O resto (produtor, unidade,
# licença, slug) vem do catálogo e de PAGINAS, as mesmas fontes do PT.
SERIES_EN: dict[int, dict] = {
    432: dict(name="Selic target rate", desc="Brazil's benchmark policy interest rate target, set by the central bank's Copom committee."),
    1178: dict(name="Effective Selic rate (annualized)", desc="Average overnight rate on repurchase operations backed by federal government securities, annualized on a 252-business-day basis and tracking the Selic target."),
    4390: dict(name="Selic accumulated in the month", desc="Effective Selic rate compounded over each calendar month."),
    226: dict(name="TR reference rate", desc="Reference rate calculated by the central bank from federal government security yields, with each daily value applying to the one-month period starting on that date."),
    25: dict(name="Savings yield (deposits through May 3, 2012)", desc="Yield on savings deposits made through May 3, 2012 under the old rule of 0.5% a month plus TR, for the one-month period starting on the reference date."),
    195: dict(name="Savings yield (deposits from May 4, 2012)", desc="Yield on savings deposits made from May 4, 2012 under the current rule linked to the Selic target plus TR, for the one-month period starting on the reference date."),
    4389: dict(name="CDI rate (annualized)", desc="Average overnight interbank deposit rate (DI) calculated by B3 and annualized on a 252-business-day basis, the main benchmark for Brazilian fixed income."),
    4391: dict(name="CDI accumulated in the month", desc="DI rate compounded over each calendar month, showing what an investment earning 100% of the CDI returned that month."),
    256: dict(name="TJLP long-term interest rate", desc="Long-term interest rate set by the National Monetary Council (CMN) and published by the central bank, still applied to older BNDES loan contracts."),
    433: dict(name="IPCA inflation (monthly)", desc="Brazil's official consumer inflation index, measured by IBGE for households earning 1 to 40 minimum wages."),
    13522: dict(name="IPCA inflation (12 months)", desc="Change in the IPCA consumer price index over the previous 12 months, the figure compared against the inflation target."),
    188: dict(name="INPC inflation (monthly)", desc="Consumer inflation index measured by IBGE for lower-income households earning 1 to 5 minimum wages."),
    189: dict(name="IGP-M inflation (monthly)", desc="Broad price index from FGV IBRE combining producer, consumer and construction prices, traditionally used to adjust rent contracts."),
    190: dict(name="IGP-DI inflation (monthly)", desc="Broad price index from FGV IBRE with the same composition as the IGP-M, but using prices collected over the full reference month."),
    7478: dict(name="IPCA-15 inflation preview (monthly)", desc="Early preview of official IPCA inflation, using prices collected from the middle of the previous month to the middle of the reference month."),
    1: dict(name="US dollar (USD/BRL, sell)", desc="Official PTAX selling rate for the US dollar in reais, published by the central bank each business day."),
    10813: dict(name="US dollar (USD/BRL, buy)", desc="Official PTAX buying rate for the US dollar in reais, published by the central bank each business day."),
    21619: dict(name="Euro (EUR/BRL, sell)", desc="Official selling rate for the euro in reais, published by the central bank each business day."),
    24363: dict(name="IBC-Br economic activity index", desc="Monthly index tracking Brazilian economic activity, often read as a preview of GDP, in its not seasonally adjusted version."),
    24369: dict(name="Unemployment rate", desc="Share of the labor force that is unemployed, measured by IBGE in the PNAD Contínua survey over moving quarters."),
    20539: dict(name="Total credit balance", desc="Outstanding balance at month-end of all credit operations in the Brazilian financial system, for households and businesses, with free and earmarked funds."),
    20714: dict(name="Average credit interest rate", desc="Volume-weighted average interest rate on new credit operations contracted in the month across the financial system."),
    21082: dict(name="Credit delinquency rate", desc="Share of the financial system's credit portfolio with at least one installment more than 90 days overdue."),
    13621: dict(name="International reserves (cash concept)", desc="Stock of Brazil's international reserves under the cash concept, managed by the central bank."),
    4513: dict(name="Public-sector net debt", desc="Consolidated net debt of the public sector, covering federal, state and municipal governments, the central bank and state-owned companies, as a share of GDP."),
    29543: dict(name="Legal interest rate (monthly)", desc="Statutory default interest rate for civil obligations when no other rate applies, equal to the Selic minus the previous month's IPCA-15, floored at zero."),
    1619: dict(name="National minimum wage", desc="Monthly national minimum wage in force, set by federal decree and distributed by the central bank through the SGS."),
    4449: dict(name="IPCA administered prices (monthly)", desc="Monthly change in administered prices within the IPCA, calculated by the central bank from IBGE data: regulated prices such as electricity tariffs, fuel, health plans and public transport."),
    11428: dict(name="IPCA market-set prices (monthly)", desc="Monthly change in market-set (non-administered) prices within the IPCA, calculated by the central bank from IBGE data."),
    10844: dict(name="IPCA services (monthly)", desc="Monthly change in services within the IPCA, calculated by the central bank from IBGE data, covering items such as rent, school fees and airfare."),
    21379: dict(name="IPCA diffusion index", desc="Share of IPCA subitems that became more expensive in the month, calculated by the central bank: it measures how widespread inflation is, not how large it is."),
    4466: dict(name="IPCA core inflation, trimmed mean (monthly)", desc="Core IPCA inflation using the smoothed trimmed mean, calculated by the central bank to strip out the most extreme price changes and reveal the underlying trend."),
    13521: dict(name="Inflation target (center)", desc="Center of the annual inflation target set by the National Monetary Council, one point per year, the benchmark against which 12-month IPCA is compared."),
    24364: dict(name="IBC-Br economic activity index (seasonally adjusted)", desc="Monthly index tracking Brazilian economic activity, seasonally adjusted version highlighted by the central bank, often read as a preview of GDP."),
    22109: dict(name="GDP volume index (quarterly, seasonally adjusted)", desc="Brazil's gross domestic product as a volume index (average of 1995 = 100), seasonally adjusted, from IBGE's Quarterly National Accounts, distributed by the central bank through the SGS."),
    28763: dict(name="Formal employment stock (CAGED)", desc="Total stock of formal employment contracts at month-end, from the Labor Ministry's Novo CAGED registry, distributed by the central bank."),
    29037: dict(name="Household indebtedness", desc="Household debt to the financial system as a share of income accumulated over the previous 12 months, including mortgage credit."),
    29034: dict(name="Household debt-service burden", desc="Seasonally adjusted share of monthly household income absorbed by debt service (interest and amortization) owed to the financial system."),
    20783: dict(name="Average credit spread", desc="Average spread on credit operations, in percentage points: the difference between the rate charged to borrowers and the rate banks pay to fund the loans."),
    20740: dict(name="Average free-market credit rate, households", desc="Volume-weighted average interest rate on new free-market credit operations taken by households in the month."),
    20772: dict(name="Average mortgage rate, market rates", desc="Volume-weighted average interest rate on new market-rate mortgage loans to households."),
    20612: dict(name="Mortgage credit balance, households", desc="Month-end outstanding balance of household mortgage credit with earmarked funds."),
    20579: dict(name="Payroll loan balance", desc="Month-end outstanding balance of household payroll-deducted loans (consignado), including INSS retirees, public servants and private-sector workers."),
    20587: dict(name="Revolving credit-card balance", desc="Month-end outstanding balance of households' revolving credit-card debt, the unpaid part of the bill that rolled over."),
    20573: dict(name="Overdraft balance", desc="Month-end outstanding balance of overdraft credit used by households."),
    21128: dict(name="Installment credit-card delinquency", desc="Share of households' installment credit-card portfolio with at least one installment more than 90 days overdue."),
    13762: dict(name="General government gross debt", desc="Gross debt of the general government (federal, state and municipal) as a share of GDP, under the methodology used since 2008."),
    5793: dict(name="Public-sector primary result (12 months)", desc="Consolidated public-sector primary result accumulated over 12 months as a share of GDP, in the central bank's NFSP statistics. Note the sign convention: a positive value is a financing need, that is, a primary deficit."),
    5727: dict(name="Public-sector nominal result (12 months)", desc="Consolidated public-sector nominal result accumulated over 12 months as a share of GDP, including debt interest, in the central bank's NFSP statistics. A positive value is a nominal deficit."),
}

PRODUTOR_EN = {
    "Banco Central do Brasil": "Central Bank of Brazil",
    "Instituto Brasileiro de Geografia e Estatística": "IBGE (Brazilian Institute of Geography and Statistics)",
    "IBGE": "IBGE (Brazilian Institute of Geography and Statistics)",
    "FGV IBRE": "FGV IBRE",
    "B3 S.A. — Brasil, Bolsa, Balcão": "B3 (Brazilian stock exchange)",
    "Instituto Brasileiro de Economia da Fundação Getulio Vargas": "FGV IBRE",
    "Ministério do Trabalho e Emprego (Novo CAGED)": "Ministry of Labor and Employment (Novo CAGED)",
}

UNIDADE_EN = {
    "% a.a.": "% per year", "% no mês": "% in the month", "% em 12 meses": "% in 12 months",
    "% no período": "% in the period", "R$ por US$": "BRL per USD", "R$ por €": "BRL per EUR",
    "número-índice": "index number", "% da força de trabalho": "% of the labor force",
    "R$ milhões": "BRL millions", "US$ milhões": "USD millions", "% do PIB": "% of GDP",
    "% da carteira": "% of the portfolio", "R$ por mês": "BRL per month",
    "% dos subitens": "% of subitems", "p.p.": "p.p.", "vínculos formais": "formal jobs",
    "% da renda acumulada em 12 meses": "% of income accumulated over 12 months",
    "% da renda": "% of household income",
}


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def fmt(valor: float, casas: int = 2) -> str:
    """Número em formato inglês: 1,234.56."""
    return f"{valor:,.{casas}f}"


def data_en(d: str) -> str:
    """dd/mm/aaaa -> December 11, 2026."""
    dt = datetime.strptime(d, "%d/%m/%Y")
    return f"{MESES_EN[dt.month - 1]} {dt.day}, {dt.year}"


def mes_ano_en(d: str) -> str:
    dt = datetime.strptime(d, "%d/%m/%Y")
    return f"{MESES_EN[dt.month - 1]} {dt.year}"


def atual(codigo: int) -> dict:
    return json.loads((DATA / f"{codigo}.json").read_text(encoding="utf-8"))


def historico(codigo: int) -> list[dict]:
    p = DATA / f"{codigo}_history.json"
    if not p.exists():
        return []
    pts = json.loads(p.read_text(encoding="utf-8"))
    pts.sort(key=lambda x: datetime.strptime(x["data"], "%d/%m/%Y"))
    return pts


def valor_fmt(codigo: int, valor: float) -> str:
    pagina = PAGINAS[codigo]
    casas = pagina.get("casas", 2)
    pre = pagina.get("pref", "")
    suf = pagina.get("suf", "")
    suf_en = {"% a.a.": "% per year", "%": "%", " milhões": " million"}.get(suf, suf)
    if pre == "R$ ":
        return "BRL " + fmt(valor, casas) + suf_en
    if pre == "US$ ":
        return "USD " + fmt(valor, casas) + suf_en
    return fmt(valor, casas) + (f" {suf_en}" if suf_en and not suf_en.startswith("%") else suf_en)


def valor_stat_en(codigo: int, valor: float) -> tuple[str, str | None]:
    """(valor, unidade) do Stat EN: o mesmo texto de `valor_fmt`, separado
    no ponto em que a unidade vira o sufixo menor do contrato da família
    Stat. Sem unidade separável, devolve (texto completo, None)."""
    pagina = PAGINAS[codigo]
    casas = pagina.get("casas", 2)
    pre = pagina.get("pref", "")
    suf = pagina.get("suf", "")
    suf_en = {"% a.a.": "% per year", "%": "%", " milhões": "million"}.get(suf, suf).strip()
    num = fmt(valor, casas)
    if pre == "R$ ":
        return f"BRL {num}", suf_en or None
    if pre == "US$ ":
        return f"USD {num}", suf_en or None
    return num, suf_en or None


def produtor_en(codigo: int) -> str:
    produtor = cat.SERIES[codigo]["produtor"]
    nome = produtor["nome"] if isinstance(produtor, dict) else produtor
    return PRODUTOR_EN.get(nome, nome)


CSP = ("default-src 'self'; base-uri 'self'; object-src 'none'; form-action 'none'; "
       "img-src 'self' data: https://observatoriotaxas.goatcounter.com; "
       "style-src 'self' 'unsafe-inline'; font-src 'self'; "
       "script-src 'self' https://gc.zgo.at; "
       "connect-src 'self' https://observatoriotaxas.goatcounter.com; frame-src 'self'")


def pagina(rel: str, titulo: str, descricao: str, corpo: str, ld: dict | None = None,
           extra_head: str = "") -> str:
    """Esqueleto de página EN. rel é o caminho sob en/ ('' = home EN)."""
    profundidade = 1 + rel.count("/") if rel else 1
    prefixo = "../" * profundidade
    url = f"{BASE}/en/{rel}"
    ld_html = ""
    if ld is not None:
        ld_html = ('<script type="application/ld+json">'
                   + json.dumps(ld, ensure_ascii=False) + "</script>\n")
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta http-equiv="Content-Security-Policy" content="{CSP}"/>
<meta name="referrer" content="strict-origin-when-cross-origin"/>
<title>{esc(titulo)}</title>
<meta name="description" content="{esc(descricao)}"/>
<meta name="robots" content="index, follow, max-snippet:-1"/>
<meta name="theme-color" content="#ffffff"/>
<link rel="canonical" href="{url}"/>
<meta property="og:type" content="website"/>
<meta property="og:locale" content="en_US"/>
<meta property="og:site_name" content="Observatório de Taxas"/>
<meta property="og:title" content="{esc(titulo)}"/>
<meta property="og:description" content="{esc(descricao)}"/>
<meta property="og:url" content="{url}"/>
<meta property="og:image" content="{BASE}/og-image.png"/>
{ld_html}{extra_head}<style>{CSS}</style>
<link rel="stylesheet" href="{prefixo}nav.css" />
</head>
<body>
<a class="skip-link" href="#conteudo">Skip to content</a>
<!-- nav:start -->
<!-- nav:end -->
<main class="wrap" id="conteudo">
{corpo}
</main>
<footer>
<div class="wrap">
<!-- rodape:start -->
<!-- rodape:end -->
</div>
</footer>
<script data-goatcounter="https://observatoriotaxas.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</body>
</html>
"""


def escreve(rel: str, conteudo: str) -> None:
    destino = EN / rel / "index.html" if rel else EN / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(conteudo, encoding="utf-8")


def dataset_ld(codigo: int, url: str) -> dict:
    meta = cat.SERIES[codigo]
    lic = cat.licenca(codigo)
    hist = historico(codigo)
    ld = {
        "@context": "https://schema.org", "@type": "Dataset",
        "@id": url + "#dataset",
        "name": f"{SERIES_EN[codigo]['name']} — historical series (SGS {codigo})",
        "description": (SERIES_EN[codigo]["desc"]
                        + f" SGS series {codigo} from the Central Bank of Brazil, "
                          "collected and versioned by Observatório de Taxas since 2015."),
        "url": url, "inLanguage": "en",
        "creator": {"@type": "Organization", "name": produtor_en(codigo)},
        "provider": {"@type": "Organization", "name": "Central Bank of Brazil"},
        "license": lic["licenca_url"],
        "spatialCoverage": "Brazil",
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": f"{BASE}/data/{codigo}_history.json"},
            {"@type": "DataDownload", "encodingFormat": "text/csv",
             "contentUrl": f"{BASE}/data/{codigo}_history.csv"},
        ],
    }
    if hist:
        ld["temporalCoverage"] = (
            f"{datetime.strptime(hist[0]['data'], '%d/%m/%Y').date().isoformat()}/..")
    return ld


def linha_serie(codigo: int) -> str:
    a = atual(codigo)
    slug = PAGINAS[codigo]["slug"]
    return (f'<tr><td><a href="{slug}/">{esc(SERIES_EN[codigo]["name"])}</a></td>'
            f'<td>{esc(valor_fmt(codigo, float(a["valor"])))}</td>'
            f'<td>{esc(data_en(a["data"]))}</td>'
            f'<td>SGS {codigo}</td></tr>')


def nota_revisao_en(codigo: int) -> str:
    """'Revised on' next to the number, from the same record as the PT page."""
    r = revisao_recente(codigo)
    if not r:
        return ""
    quando = data_en(datetime.fromisoformat(r["gerado_em"]).strftime("%d/%m/%Y"))
    ref = data_en(r["data"])
    return (f'<p class="mut"><strong>Revised on {esc(quando)}:</strong> the value for {esc(ref)} '
            f'changed from {esc(valor_fmt(codigo, r["antes"]))} to '
            f'{esc(valor_fmt(codigo, r["depois"]))} at the source. '
            f'<a href="{BASE}/mudancas/">What changed in each collection</a> (in Portuguese).</p>')


# "What to do with this number": next step for a visitor landing on an
# indicator page, linking only to pages that exist in English.
NEXT_EN: dict[int, list[tuple[str, str, str]]] = {
    432: [("Compare Selic, CDI and IPCA", "/en/comparador/", "The three rates over the period you choose."),
          ("Tesouro Direto", "/en/tesouro-direto/", "Government bond rates and prices."),
          ("Focus bulletin", "/en/focus/", "Market projections for the Selic.")],
    1178: [("Tesouro Direto", "/en/tesouro-direto/", "The Tesouro Selic bond earns this rate."),
           ("Compare Selic, CDI and IPCA", "/en/comparador/", "The three rates side by side.")],
    4390: [("Compare Selic, CDI and IPCA", "/en/comparador/", "Accumulated return over your period."),
           ("Monetary correction", "/en/correcao/", "Bring an old amount to today by an index.")],
    226: [("Savings yield", "/en/indicadores/poupanca/", "TR is part of the savings yield."),
          ("Compare Selic, CDI and IPCA", "/en/comparador/", "How savings compares with the main rates.")],
    25: [("Savings yield, current rule", "/en/indicadores/poupanca/", "Deposits from May 4, 2012."),
         ("Compare Selic, CDI and IPCA", "/en/comparador/", "How savings compares with the main rates.")],
    195: [("Compare Selic, CDI and IPCA", "/en/comparador/", "Savings against the main rates."),
          ("CDI simulator", "/en/simulador-cdi/", "What a percentage of the CDI returns.")],
    4389: [("CDI simulator", "/en/simulador-cdi/", "Your amount, percentage and term, with income tax."),
           ("Compare Selic, CDI and IPCA", "/en/comparador/", "Which rate returned more.")],
    4391: [("CDI simulator", "/en/simulador-cdi/", "Your amount, percentage and term, with income tax."),
           ("Compare Selic, CDI and IPCA", "/en/comparador/", "Which rate returned more.")],
    256: [("Selic target rate", "/en/indicadores/meta-selic/", "The benchmark rate, for comparison."),
          ("Focus bulletin", "/en/focus/", "Market projections for interest rates.")],
    433: [("Contract readjustment", "/en/reajuste/", "How much a contract rises by IPCA or IGP-M."),
          ("Monetary correction", "/en/correcao/", "Bring an old amount to today by the index."),
          ("Compare Selic, CDI and IPCA", "/en/comparador/", "Rates against inflation.")],
    13522: [("Contract readjustment", "/en/reajuste/", "How much a contract rises by IPCA or IGP-M."),
            ("Compare Selic, CDI and IPCA", "/en/comparador/", "Rates against inflation.")],
    188: [("Monetary correction", "/en/correcao/", "Bring an old amount to today by an index."),
          ("Contract readjustment", "/en/reajuste/", "IPCA and IGP-M readjustment, month by month.")],
    189: [("Contract readjustment", "/en/reajuste/", "IGP-M against IPCA in your anniversary month."),
          ("Monetary correction", "/en/correcao/", "Bring an old amount to today by the index.")],
    190: [("Monetary correction", "/en/correcao/", "Bring an old amount to today by an index."),
          ("Contract readjustment", "/en/reajuste/", "IPCA and IGP-M readjustment, month by month.")],
    7478: [("IPCA inflation, monthly", "/en/indicadores/ipca/", "The closed IPCA, once published."),
           ("Focus bulletin", "/en/focus/", "Market projections for inflation.")],
    1: [("Focus bulletin", "/en/focus/", "Market projections for the dollar."),
        ("Euro rate", "/en/indicadores/euro/", "The other PTAX currency.")],
    10813: [("US dollar, sell rate", "/en/indicadores/dolar/", "The selling side of the PTAX."),
            ("Focus bulletin", "/en/focus/", "Market projections for the dollar.")],
    21619: [("US dollar, sell rate", "/en/indicadores/dolar/", "The official PTAX dollar rate."),
            ("Focus bulletin", "/en/focus/", "Market projections for exchange rates.")],
    24363: [("Focus bulletin", "/en/focus/", "Market projections for GDP."),
            ("Unemployment rate", "/en/indicadores/desemprego/", "The labor-market side of activity.")],
    24369: [("Focus bulletin", "/en/focus/", "Market projections for unemployment."),
            ("IBC-Br activity index", "/en/indicadores/ibc-br/", "Economic activity, month by month.")],
    20539: [("Average credit interest rate", "/en/indicadores/juros-do-credito/", "What borrowing costs on average."),
            ("Credit delinquency rate", "/en/indicadores/inadimplencia/", "The overdue share of the portfolio.")],
    20714: [("Credit delinquency rate", "/en/indicadores/inadimplencia/", "The overdue share of the portfolio."),
            ("Total credit balance", "/en/indicadores/saldo-de-credito/", "The size of the credit portfolio.")],
    21082: [("Average credit interest rate", "/en/indicadores/juros-do-credito/", "What borrowing costs on average."),
            ("Total credit balance", "/en/indicadores/saldo-de-credito/", "The size of the credit portfolio.")],
    13621: [("US dollar, sell rate", "/en/indicadores/dolar/", "The official PTAX rate."),
            ("Focus bulletin", "/en/focus/", "Market projections for the dollar.")],
    4513: [("Tesouro Direto", "/en/tesouro-direto/", "The bonds that finance the debt."),
           ("Focus bulletin", "/en/focus/", "Market projections for net debt.")],
    29543: [("Monetary correction", "/en/correcao/", "Bring an old amount to today by an index."),
            ("Selic target rate", "/en/indicadores/meta-selic/", "The rate the legal rate derives from.")],
    1619: [("Monetary correction", "/en/correcao/", "Bring an old amount to today by an index."),
           ("Open data", "/en/dados/", "Every series in CSV and JSON.")],
    4449: [("IPCA, official inflation", "/en/indicadores/ipca/", "The full index, of which administered prices are one part."),
           ("IPCA market-set prices", "/en/indicadores/ipca-livres/", "The other side of the split, market prices."),
           ("Contract readjustment", "/en/reajuste/", "How much a contract rises by IPCA or IGP-M.")],
    11428: [("IPCA, official inflation", "/en/indicadores/ipca/", "The full index, of which market-set prices are one part."),
            ("IPCA administered prices", "/en/indicadores/ipca-administrados/", "The other side of the split, regulated prices.")],
    10844: [("IPCA, official inflation", "/en/indicadores/ipca/", "The full index, of which services are one part."),
            ("IPCA administered prices", "/en/indicadores/ipca-administrados/", "The regulated part of inflation, for comparison.")],
    21379: [("IPCA, official inflation", "/en/indicadores/ipca/", "The size of the rise, to read alongside its spread."),
            ("IPCA in 12 months", "/en/indicadores/ipca-12-meses/", "Inflation compared with the target.")],
    4466: [("IPCA, official inflation", "/en/indicadores/ipca/", "The full index, with nothing trimmed."),
           ("IPCA diffusion index", "/en/indicadores/ipca-difusao/", "How widespread inflation is.")],
    13521: [("IPCA in 12 months", "/en/indicadores/ipca-12-meses/", "The figure compared against this target."),
            ("Focus bulletin", "/en/focus/", "Market projections for inflation.")],
    24364: [("IBC-Br without seasonal adjustment", "/en/indicadores/ibc-br/", "The same GDP preview, unadjusted."),
            ("Unemployment rate", "/en/indicadores/desemprego/", "The labor-market side of activity.")],
    22109: [("IBC-Br, seasonally adjusted", "/en/indicadores/ibc-br-ajustado/", "The central bank's monthly preview of the same activity."),
            ("Focus bulletin", "/en/focus/", "Market projections for GDP."),
            ("Unemployment rate", "/en/indicadores/desemprego/", "The labor-market side of activity.")],
    28763: [("Unemployment rate", "/en/indicadores/desemprego/", "The formal-jobs stock next to unemployment."),
            ("National minimum wage", "/en/indicadores/salario-minimo/", "The floor for formal workers.")],
    29037: [("Household debt-service burden", "/en/indicadores/comprometimento-de-renda/", "How much of the salary is already committed."),
            ("Credit delinquency rate", "/en/indicadores/inadimplencia/", "The share of the portfolio overdue.")],
    29034: [("Household indebtedness", "/en/indicadores/endividamento-das-familias/", "The size of the debt relative to income."),
            ("Average credit interest rate", "/en/indicadores/juros-do-credito/", "What credit costs on average.")],
    20783: [("Average credit interest rate", "/en/indicadores/juros-do-credito/", "The final rate, of which the spread is one part."),
            ("Household free-market credit rate", "/en/indicadores/juros-credito-pf/", "The average rate households pay at the counter.")],
    20740: [("Average credit spread", "/en/indicadores/spread-do-credito/", "The part of the rate that is not funding cost."),
            ("Installment credit-card delinquency", "/en/indicadores/inadimplencia-cartao-parcelado/", "Delinquency in consumer credit.")],
    20772: [("Mortgage credit balance", "/en/indicadores/saldo-financiamento-imobiliario/", "The size of the portfolio paying rates like this."),
            ("Tesouro Direto", "/en/tesouro-direto/", "Government bond rates and prices.")],
    20612: [("Average mortgage rate", "/en/indicadores/juros-financiamento-imobiliario/", "What joining this portfolio costs today."),
            ("Household indebtedness", "/en/indicadores/endividamento-das-familias/", "Total household debt, where mortgages weigh most.")],
    20579: [("Household debt-service burden", "/en/indicadores/comprometimento-de-renda/", "Payroll loans are deducted before the salary lands."),
            ("Household indebtedness", "/en/indicadores/endividamento-das-familias/", "The size of the debt relative to income.")],
    20587: [("Installment credit-card delinquency", "/en/indicadores/inadimplencia-cartao-parcelado/", "Delinquency in the other part of the card."),
            ("Household debt-service burden", "/en/indicadores/comprometimento-de-renda/", "How much of the salary is already committed.")],
    20573: [("Household free-market credit rate", "/en/indicadores/juros-credito-pf/", "The average rate where overdraft weighs in."),
            ("Household debt-service burden", "/en/indicadores/comprometimento-de-renda/", "How much of the salary is already committed.")],
    21128: [("Credit delinquency rate", "/en/indicadores/inadimplencia/", "Delinquency across the whole portfolio, for comparison."),
            ("Revolving credit-card balance", "/en/indicadores/saldo-cartao-rotativo/", "The most expensive part of card debt.")],
    13762: [("Public-sector net debt", "/en/indicadores/divida-liquida/", "The same debt net of government assets."),
            ("Tesouro Direto", "/en/tesouro-direto/", "Rates and prices of the bonds that fund the debt.")],
    5793: [("Public-sector nominal result", "/en/indicadores/resultado-nominal/", "The result with debt interest included."),
           ("General government gross debt", "/en/indicadores/divida-bruta/", "The stock that the result pushes up or down.")],
    5727: [("Public-sector primary result", "/en/indicadores/resultado-primario/", "The result before interest, to separate the two."),
           ("General government gross debt", "/en/indicadores/divida-bruta/", "The stock that the result pushes up or down.")],
}


def bloco_next_en(codigo: int) -> str:
    itens = NEXT_EN.get(codigo) or []
    if not itens:
        return ""
    lis = "".join(
        f'<li><a href="{BASE}{caminho}">{esc(rotulo)}</a><p>{esc(desc)}</p></li>'
        for rotulo, caminho, desc in itens)
    return ('<section class="card"><h2>What to do with this number</h2>'
            f'<ul>{lis}</ul></section>')


def pagina_indicador(codigo: int) -> None:
    slug = PAGINAS[codigo]["slug"]
    rel = f"indicadores/{slug}/"
    a = atual(codigo)
    valor = float(a["valor"])
    nome = SERIES_EN[codigo]["name"]
    desc = SERIES_EN[codigo]["desc"]
    unidade = UNIDADE_EN.get(cat.SERIES[codigo]["unidade"], cat.SERIES[codigo]["unidade"])
    lic = cat.licenca(codigo)
    licenca_txt = ("ODbL 1.0" if lic["licenca"].startswith("ODbL")
                   else "Producer's terms, not relicensed")
    hist = historico(codigo)
    recentes = hist[-13:][::-1]
    linhas = "".join(
        f'<tr><td>{esc(data_en(p["data"]))}</td>'
        f'<td>{esc(valor_fmt(codigo, float(p["valor"])))}</td></tr>'
        for p in recentes)
    v_stat, u_stat = valor_stat_en(codigo, valor)
    if u_stat:
        unidade_html = (f'<span class="stat-unidade">{esc(u_stat)}</span>' if u_stat.startswith("%")
                        else f' <span class="stat-unidade">{esc(u_stat)}</span>')
    else:
        unidade_html = ""
    titulo = f"{nome} today: {valor_fmt(codigo, valor)} ({data_en(a['data'])})"
    descricao = (f"{nome}: {valor_fmt(codigo, valor)} as of {data_en(a['data'])}, "
                 f"according to {produtor_en(codigo)} (SGS series {codigo}). "
                 "What it measures, history since 2015 and open data in JSON and CSV.")
    if len(titulo) > 70:
        titulo = f"{nome}: {valor_fmt(codigo, valor)}"
    if len(titulo) > 70:
        titulo = nome
    corpo = f"""
<p class="crumb"><a href="../../index.html">Dashboard</a> / <a href="../">Indicators</a> / {esc(nome)}</p>
<h1>{esc(nome)}</h1>
<p class="lead">{esc(desc)}</p>
<section class="card" aria-label="Latest value">
<div class="stat">
<span class="stat-rotulo">Latest value</span>
<p class="stat-valor"><strong>{esc(v_stat)}</strong>{unidade_html}</p>
<p class="stat-desc">Reference date: <strong>{esc(data_en(a['data']))}</strong> · Producer: {esc(produtor_en(codigo))} ·
Source: SGS series {codigo} from the Central Bank of Brazil.</p>
</div>
{nota_revisao_en(codigo)}<p class="mut">Collection is attempted every hour and versioned in Git since 2015. Every change is an auditable commit.</p>
</section>
{bloco_next_en(codigo)}
<section class="card">
<h2>Recent observations</h2>
<div style="overflow-x:auto"><table>
<caption>Recent observations of {esc(nome)}</caption>
<thead><tr><th scope="col">Reference date</th><th scope="col">Value ({esc(unidade)})</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
</section>
<section class="card">
<h2>Technical sheet</h2>
<dl class="kv kv-cols">
<div class="kv-item"><dt>Producer</dt><dd>{esc(produtor_en(codigo))}</dd></div>
<div class="kv-item"><dt>Source series</dt><dd>SGS {codigo} (Central Bank of Brazil)</dd></div>
<div class="kv-item"><dt>Unit</dt><dd>{esc(unidade)}</dd></div>
<div class="kv-item"><dt>License</dt><dd><a href="{esc(lic['licenca_url'])}">{esc(licenca_txt)}</a></dd></div>
<div class="kv-item"><dt>Open data</dt><dd><a href="{BASE}/data/{codigo}_history.json">JSON</a> ·
<a href="{BASE}/data/{codigo}_history.csv">CSV</a></dd></div>
</dl>
</section>
<p class="mut">Portuguese version with chart and full history:
<a href="{BASE}/indicadores/{slug}/">observatoriodetaxas.tec.br/indicadores/{slug}/</a></p>
"""
    # O CSS do contrato Stat/KeyValueList é o mesmo das páginas PT
    # (docs/serie.css), ligado com o prefixo de profundidade da página,
    # como o nav.css.
    prefixo = "../" * (1 + rel.count("/"))
    escreve(rel, pagina(rel, titulo, descricao, corpo, dataset_ld(codigo, f"{BASE}/en/{rel}"),
                        extra_head=f'<link rel="stylesheet" href="{prefixo}serie.css"/>'))


GRUPOS_EN = {"Juros": "Interest rates", "Inflação": "Inflation", "Câmbio": "Exchange rates",
             "Atividade & Emprego": "Activity & employment", "Crédito": "Credit",
             "Setor externo e fiscal": "External sector & public finances"}


def pagina_indice_indicadores() -> None:
    rel = "indicadores/"
    # Mesma estrutura do hub PT: uma tabela só, na ordem e nos grupos do
    # config.yml, com linhas de cabeçalho por grupo e larguras de coluna
    # definidas uma vez. Antes o EN era uma lista corrida sem grupos.
    import build_indicadores as _bi
    partes, grupo_atual = [], None
    for item in _bi.series_config():
        if item["grupo"] != grupo_atual:
            grupo_atual = item["grupo"]
            nome_en = GRUPOS_EN.get(grupo_atual, grupo_atual)
            partes.append(f'<tr class="grupo-linha"><th colspan="4" scope="colgroup">{esc(nome_en)}</th></tr>')
        partes.append(linha_serie(item["codigo"]))
    linhas = "".join(partes)
    estilo = """<style>
.tabela-indicadores-en{table-layout:fixed;width:100%;min-width:680px}
.tabela-indicadores-en .c-ind{width:auto}
.tabela-indicadores-en .c-val{width:24%}
.tabela-indicadores-en .c-ref{width:18%}
.tabela-indicadores-en .c-sgs{width:12%}
.tabela-indicadores-en tr.grupo-linha th{font-family:"Fraunces",Georgia,serif;font-size:1.02rem;font-weight:600;
color:var(--papel);background:var(--campo);border-top:2px solid var(--carimbo);padding-top:.65rem;padding-bottom:.65rem}
</style>"""
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / Indicators</p>
<h1>Brazilian economic indicators</h1>
<p class="lead">Official series from the Central Bank of Brazil, IBGE, FGV IBRE, B3 and the
Ministry of Labour and Employment (Novo CAGED), each with its source, reference date and
history since 2015.</p>
<section class="card">
<div style="overflow-x:auto"><table class="tabela-indicadores-en">
<caption>Latest value of each indicator, with reference date and source</caption><colgroup><col class="c-ind"><col class="c-val"><col class="c-ref"><col class="c-sgs"></colgroup><thead><tr><th scope="col">Indicator</th><th scope="col">Latest value</th><th scope="col">Reference date</th><th scope="col">Source</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
</section>
"""
    escreve(rel, pagina(rel, "Brazilian economic indicators | Observatório de Taxas",
                        f"Selic, IPCA, CDI, USD/BRL and {len(SERIES_EN) - 4} more official Brazilian series with source, reference date and history since 2015.",
                        corpo, extra_head=estilo))


def pagina_home() -> None:
    destaques = [432, 13522, 433, 1, 4389, 24369]
    linhas = "".join(linha_serie(c).replace('href="', 'href="indicadores/') for c in destaques)
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))
    coletado = meta.get("gerado_em_fmt", "")
    corpo = f"""
<div class="bento-en">
<div class="bento-hero">
<h1>Brazil's indicators and prices, today.</h1>
<p class="lead">Selic, IPCA, the dollar and {len(SERIES_EN) - 3} more official series straight from the
Central Bank of Brazil, with the source of every number and history since 2015.
The full site, in Portuguese, also publishes bank credit rates averaged by the
Central Bank and weekly fuel price averages surveyed by the ANP.
Free, no sign-up, open code.</p>
</div>
<section class="card bento-numeros">
<h2>Today's numbers</h2>
<div style="overflow-x:auto"><table>
<caption>Latest value of each indicator, with reference date and source</caption><thead><tr><th scope="col">Indicator</th><th scope="col">Latest value</th><th scope="col">Reference date</th><th scope="col">Source</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
<p class="mut">All {len(SERIES_EN)} series: <a href="indicadores/">indicators index</a>.
Collection attempted every hour; each change becomes an auditable Git commit.</p>
</section>
<section class="card bento-ferramentas">
<h2>Tools</h2>
<p><a class="pill" href="reajuste/">Contract adjustment</a>
<a class="pill" href="correcao/">Monetary correction</a>
<a class="pill" href="comparador/">Selic, CDI and IPCA comparator</a>
<a class="pill" href="simulador-cdi/">CDI simulator</a>
<a class="pill" href="focus/">Focus survey</a>
<a class="pill" href="tesouro-direto/">Tesouro Direto bonds</a>
<a class="pill" href="dados/">Open data</a>
<a class="pill" href="mcp/">MCP server</a></p>
<p class="mut">Guides, the time machine and embeds are still in Portuguese:
<a href="{BASE}/">see the full site</a>.</p>
</section>
</div>
"""
    ld = {
        "@context": "https://schema.org", "@type": "WebSite",
        "@id": f"{BASE}/en/#website", "url": f"{BASE}/en/",
        "name": "Observatório de Taxas", "inLanguage": "en",
        "description": "Official Brazilian economic indicators with source and history since 2015.",
        "publisher": {"@type": "Organization", "name": "LBP Tecnologia",
                      "sameAs": ["https://www.instagram.com/observatorio.de.taxas/",
                                 "https://www.linkedin.com/company/observatorio-de-taxas/",
                                 "https://www.facebook.com/profile.php?id=61597567529227",
                                 "https://github.com/iosbilario/observatorio-taxas"]},
    }
    estilo_bento = """<style>
/* Home EN em bento de vidro Refy, acompanhando a home em português.
   Mesmas seções e links, só a apresentação muda. */
html[data-theme] .bento-en{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:18px}
html[data-theme] .bento-en .bento-hero,
html[data-theme] .bento-en .card{
  background:color-mix(in srgb,var(--surface,#fff) 68%,transparent);
  border:1px solid color-mix(in srgb,var(--surface,#fff) 72%,var(--line,#e4e4e7));
  border-radius:28px;box-shadow:inset 0 1px 0 rgba(255,255,255,.6),0 4px 12px rgba(14,14,16,.05);
  padding:clamp(1.6rem,3.6vw,2.6rem);margin:0;min-width:0}
html[data-theme="dark"] .bento-en .bento-hero,
html[data-theme="dark"] .bento-en .card{box-shadow:inset 0 1px 0 rgba(255,255,255,.09),0 4px 12px rgba(0,0,0,.25)}
html[data-theme] .bento-en .bento-hero{grid-column:span 12;
  -webkit-backdrop-filter:blur(16px) saturate(1.5);backdrop-filter:blur(16px) saturate(1.5)}
html[data-theme] .bento-en .bento-hero h1{font-size:clamp(2.2rem,5vw,3.4rem);margin-top:0}
html[data-theme] .bento-en .bento-numeros{grid-column:span 8}
html[data-theme] .bento-en .bento-ferramentas{grid-column:span 4}
@supports not ((backdrop-filter:blur(1px)) or (-webkit-backdrop-filter:blur(1px))){
  html[data-theme] .bento-en .bento-hero,
  html[data-theme] .bento-en .card{background:var(--surface,#fff)}}
@media (prefers-reduced-transparency: reduce){
  html[data-theme] .bento-en .bento-hero,
  html[data-theme] .bento-en .card{background:var(--surface,#fff);
    -webkit-backdrop-filter:none;backdrop-filter:none}}
@media(max-width:900px){
  html[data-theme] .bento-en{gap:14px}
  html[data-theme] .bento-en .bento-numeros,
  html[data-theme] .bento-en .bento-ferramentas{grid-column:span 12}}
</style>
"""
    escreve("", pagina("", "Brazil indicators today: Selic, IPCA, dollar",
                       f"Selic, IPCA, USD/BRL, CDI and {len(SERIES_EN) - 4} more official Brazilian series, with the source of every number and history since 2015. Bank credit rates and fuel prices on the full Portuguese site. Free and open.",
                       corpo, ld, extra_head=estilo_bento))


def pagina_dados() -> None:
    rel = "dados/"
    linhas = ""
    for codigo in SERIES_EN:
        a = atual(codigo)
        lic = cat.licenca(codigo)
        licenca_txt = "ODbL 1.0" if lic["licenca"].startswith("ODbL") else "Producer's terms"
        linhas += (f'<tr><td><a href="../indicadores/{PAGINAS[codigo]["slug"]}/">'
                   f'{esc(SERIES_EN[codigo]["name"])}</a></td>'
                   f'<td>SGS {codigo}</td><td>{esc(produtor_en(codigo))}</td>'
                   f'<td>{esc(data_en(a["data"]))}</td><td>{esc(licenca_txt)}</td>'
                   f'<td><a href="{BASE}/data/{codigo}_history.csv">CSV</a> · '
                   f'<a href="{BASE}/data/{codigo}_history.json">JSON</a></td></tr>')
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / Open data</p>
<h1>Open data</h1>
<p class="lead">Every series as CSV and JSON, with producer, license and latest
reference date. History since 2015, with collection attempted every hour from the Central
Bank of Brazil's SGS and versioned in Git.</p>
<section class="card">
<div style="overflow-x:auto"><table>
<caption>Every series as CSV and JSON, with producer, license and latest reference date</caption>
<thead><tr><th scope="col">Series</th><th scope="col">Code</th><th scope="col">Producer</th><th scope="col">Latest data</th><th scope="col">License</th><th scope="col">Download</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
<p class="mut">Central Bank series are ODbL 1.0. IBGE, FGV IBRE and B3 series keep
their producers' terms and are not relicensed. Full terms in
<a href="https://github.com/iosbilario/observatorio-taxas/blob/main/LICENSE-DADOS.md">LICENSE-DADOS.md</a>.</p>
</section>
<section class="card">
<h2>The series as a dataset</h2>
<p>The full collection on this page, the {len(SERIES_EN)} Central Bank series, bank credit
rates by institution and ANP fuel prices, is republished every month as a single open dataset,
with every series history in JSON and CSV, the series catalog and each source's terms of use.
Republication is automatic, by the repository's own pipeline, on the 5th of each month. In the
December 2026 round, the package held 105 data files and about 3.7 MB.</p>
<p><a href="{KAGGLE_URL}">Dataset on Kaggle</a>: the dataset page on the platform, with a
description of every file and of the table fields.</p>
<p><a href="{HUGGINGFACE_URL}">Dataset on Hugging Face</a>: the same package, with the dataset
card and the files to download or read from code.</p>
<p><a href="{NOTEBOOK_URL}">Public notebook on Kaggle</a>: a Python notebook that opens the
dataset and explores the Selic rate, the IPCA, the PTAX exchange rate and fuel prices, ready to
run and adapt.</p>
<p><a href="{WRITEUP_URL}">Writeup on Kaggle</a>: an article that presents the dataset and
reads it through ten notebooks, each one answering a question with the package alone, from what
R$ 100 from January 2015 buy today to the median overdraft and revolving credit card rates
across institutions.</p>
<p><a href="{ZENODO_DATASET_URL}">Dataset on Zenodo</a>: the same package archived under the
concept DOI <a href="{DOI_DATASET_ZENODO_URL}">10.5281/zenodo.25758473</a>, which always
resolves to the latest monthly version of the dataset.</p>
<p><a href="{FIGSHARE_DATASET_URL}">Dataset on Figshare</a>: the same package under CC BY 4.0,
with the <a href="{FIGSHARE_NOTEBOOKS_URL}">analysis notebooks</a> as a companion item and both
gathered in a <a href="{FIGSHARE_COLECAO_URL}">collection</a>, each record with its own DOI.</p>
<p>Licenses follow each producer, as on the rest of this page: the SGS series and the credit
rates are under the Central Bank of Brazil's ODbL 1.0, with attribution, and fuel prices are free
to use with attribution to ANP under Decree 8,777/2016. Full terms are in LICENSE-DADOS.md,
linked above. To cite the project, the repository carries CITATION.cff (GitHub's Cite this
repository button) and the concept DOI
<a href="{DOI_CONCEITO_URL}">10.5281/zenodo.24151062</a>, which always resolves to the latest
version, alongside attribution to each producer.</p>
</section>
"""
    escreve(rel, pagina(rel, "Open data: Brazilian series in CSV and JSON | Observatório de Taxas",
                        f"Download Selic, IPCA, CDI, USD/BRL and {len(SERIES_EN) - 4} more official Brazilian series in CSV and JSON, with producer, license and history since 2015.",
                        corpo))


FOCUS_EN = {
    "Câmbio": ("USD/BRL exchange rate (year-end)", "BRL per USD"),
    "Dívida líquida do setor público": ("Public-sector net debt", "% of GDP"),
    "IGP-M": ("IGP-M inflation", "%"),
    "IPCA": ("IPCA inflation", "%"),
    "PIB Total": ("GDP growth", "%"),
    "Selic": ("Selic target (year-end)", "% per year"),
    "Taxa de desocupação": ("Unemployment rate", "%"),
}


def pagina_focus() -> None:
    rel = "focus/"
    dados = json.loads((DATA / "focus.json").read_text(encoding="utf-8"))
    estatistica = dados["data_estatistica"]
    dt = datetime.strptime(estatistica, "%Y-%m-%d")
    linhas = ""
    for indicador, (nome, unidade) in FOCUS_EN.items():
        regs = {r["DataReferencia"]: r for r in dados["registros"]
                if r["Indicador"] == indicador}
        if not regs:
            continue
        anos = sorted(regs)[:4]
        celulas = "".join(f'<td>{fmt(float(regs[a]["Mediana"]), 2)}</td>' for a in anos)
        linhas += (f'<tr><td>{esc(nome)} <span class="mut">({esc(unidade)})</span></td>'
                   f'{celulas}</tr>')
    anos_cab = sorted({r["DataReferencia"] for r in dados["registros"]})[:4]
    cab = "".join(f'<th scope="col">{a}</th>' for a in anos_cab)
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / Focus survey</p>
<h1>Focus survey: market expectations</h1>
<p class="lead">Median projections from the Central Bank of Brazil's Focus survey,
statistic of {MESES_EN[dt.month - 1]} {dt.day}, {dt.year}. Institutions surveyed
by the central bank project IPCA, Selic, GDP and the dollar for this year and the next three.</p>
<section class="card">
<div style="overflow-x:auto"><table>
<caption>Median projections of the Focus survey</caption>
<thead><tr><th scope="col">Indicator (median)</th>{cab}</tr></thead>
<tbody>{linhas}</tbody>
</table></div>
<p class="mut">Source: Central Bank of Brazil, Olinda API, Expectativas service.
Projections are market expectations, not official forecasts or investment advice.</p>
</section>
"""
    escreve(rel, pagina(rel, "Focus survey: Brazil market expectations | Observatório de Taxas",
                        "Median Focus survey projections for IPCA, Selic, GDP and USD/BRL, straight from the Central Bank of Brazil.",
                        corpo))


def pagina_tesouro() -> None:
    rel = "tesouro-direto/"
    dados = json.loads((DATA / "tesouro.json").read_text(encoding="utf-8"))
    linhas = ""
    for t in dados["titulos"]:
        linhas += (f'<tr><td>{esc(t["titulo"])}</td><td>{esc(data_en(t["vencimento"]))}</td>'
                   f'<td>{fmt(float(t["taxa_compra"]), 2)}%</td>'
                   f'<td>{fmt(float(t["taxa_venda"]), 2)}%</td>'
                   f'<td>BRL {fmt(float(t["pu_compra"]), 2)}</td>'
                   f'<td>BRL {fmt(float(t["pu_venda"]), 2)}</td></tr>')
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / Tesouro Direto</p>
<h1>Tesouro Direto bonds</h1>
<p class="lead">Rates and prices of the {len(dados['titulos'])} federal bonds sold to
individuals through Tesouro Direto, base date {esc(data_en(dados['data_base']))},
from the official Tesouro Transparente file.</p>
<section class="card">
<div style="overflow-x:auto"><table>
<caption>Tesouro Direto bonds: rates and prices on the base date</caption>
<thead><tr><th scope="col">Bond</th><th scope="col">Maturity</th><th scope="col">Buy rate</th><th scope="col">Sell rate</th><th scope="col">Buy price</th><th scope="col">Sell price</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
<p class="mut">Source: National Treasury, Tesouro Transparente (ODbL 1.0).
Rates and prices change every business day. This page is information, not investment advice.</p>
</section>
"""
    escreve(rel, pagina(rel, "Tesouro Direto bond rates and prices | Observatório de Taxas",
                        "Rates and prices of Tesouro Selic, Tesouro IPCA+ and Tesouro Prefixado bonds, from the official Tesouro Transparente file.",
                        corpo))


def pagina_mcp() -> None:
    rel = "mcp/"
    corpo = """
<p class="crumb"><a href="../index.html">Dashboard</a> / MCP server</p>
<h1>MCP server for ChatGPT and Claude</h1>
<p class="lead">Observatório de Taxas runs a public, free, read-only MCP
(Model Context Protocol) server. Assistants such as ChatGPT and Claude can use it
to look up Brazilian indicators, read historical series and run adjustment
calculations with the same formula as the website.</p>
<section class="card">
<h2>Address and status</h2>
<p>Status: <strong>available</strong>. Server address:</p>
<div class="codeblock">
  <div class="codeblock-topo">
    <span class="codeblock-rotulo">Server address</span>
    <button type="button" class="codeblock-copiar" data-copiar-alvo="cb-endereco" data-copiar-fiel data-copiar-sucesso="Address copied." aria-label="Copy the server address">Copy</button>
  </div>
  <pre class="codeblock-pre"><code id="cb-endereco">https://observatorio-taxas-mcp.onrender.com/mcp</code></pre>
</div>
<p>Transport: Streamable HTTP, no login and no access key.</p>
<p>Data is the same the website publishes, collected from the Central Bank of
Brazil's SGS, with collection attempts every hour. It is not real-time data.</p>
<p>Registry: listed in the <a href="https://registry.modelcontextprotocol.io/">official
MCP registry</a> as <code>io.github.iosbilario/observatorio-de-taxas</code>, verified by
<a href="https://mcptry.com/servers/io.github.iosbilario/observatorio-de-taxas">mcptry</a>
and by <a href="https://glama.ai/mcp/connectors/io.github.iosbilario/observatorio-de-taxas">Glama</a>,
which test the endpoint independently. Both listings were claimed by the maintainer.</p>
</section>
<section class="card">
<h2>How to connect</h2>
<h3>ChatGPT</h3>
<p>Install the <a href="https://chatgpt.com/plugins/plugin_asdk_app_6af615624cb08191ae41993bad0b6279">official
plugin</a> from the ChatGPT directory, then type <strong>@</strong> in a conversation and
choose Observatório de Taxas. Or add it manually as a custom MCP server with the
address above and no authentication.</p>
<h3>Claude</h3>
<p>Observatório de Taxas was approved as a community connector in the Claude
directory: <a href="https://claude.ai/directory/connectors/observatorio-de-taxas">install the connector</a>
and enable it in the conversation's tool menu. Or add it manually: open
<a href="https://claude.ai/customize/connectors">Customize, then Connectors</a>,
add a custom connector named Observatório de Taxas with the address above.</p>
<p>A community connector is not the same as a connector verified by Anthropic.
Both services warn that custom connectors are not verified by them. This server
only reads public data.</p>
</section>
<section class="card">
<h2>Tools</h2>
<ul>
<li><strong>get_latest_indicator</strong>: latest published value of an indicator, with unit, reference date, collection date, producer, SGS code and links.</li>
<li><strong>get_indicator_history</strong>: series between two dates, up to 500 points per call, with pagination.</li>
<li><strong>calculate_adjustment</strong>: adjusts an amount by a monthly index between two months, with formula and calculation breakdown.</li>
<li><strong>compare_indicators</strong>: compares two indicators, aligning point by point only series of the same nature, unit and frequency.</li>
</ul>
</section>
"""
    escreve(rel, pagina(rel, "MCP server for Brazilian indicators | Observatório de Taxas",
                        "Public read-only MCP server with Selic, IPCA, USD/BRL and Focus data for ChatGPT and Claude. No login, no key.",
                        corpo))


def acumulado_12m(codigo: int, meses: int = 12) -> tuple[float, str, str]:
    """Composição dos últimos N meses da série mensal, mesma conta do site."""
    hist = historico(codigo)[-meses:]
    fator = 1.0
    for p in hist:
        fator *= 1 + float(p["valor"]) / 100
    return (fator - 1) * 100, hist[0]["data"], hist[-1]["data"]


def pagina_correcao() -> None:
    from build_correcao import INDICES, acordeao_html, calc_js, com_acordeao
    rel = "correcao/"
    series = {}
    for chave, info in INDICES.items():
        hist = historico(info["codigo"])
        series[chave] = {"nome": info["nome"], "pts": [
            {"label": mes_ano_en(p["data"]), "v": float(p["valor"])} for p in hist]}
    js = calc_js(json.dumps(series, ensure_ascii=False), "ipca", "../../", lang="en")
    # Mesmo acordeão das páginas em português (família Accordion do Refy,
    # PR 6): as respostas são as mesmas de antes, só muda a estrutura.
    faq_en = acordeao_html([
        ("What is monetary correction?",
         "Updating an amount over time by a price index such as IPCA or IGP-M, preserving\n"
         "purchasing power between the original date and today."),
        ("Which index should I use?",
         "The one named in the contract, the law or the applicable decision. As a rule of\n"
         "thumb: IPCA for general updating, IGP-M in rent contracts, INPC for wage-linked\n"
         "amounts and IGP-DI in public and supply contracts."),
    ])
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / Monetary correction</p>
<h1>Monetary correction calculator</h1>
<p class="lead">Adjust any amount between two months by an official Brazilian
inflation index, with the correction factor and accumulated percentage shown.
Data from IBGE and FGV IBRE via the Central Bank of Brazil's SGS.</p>
<section class="card">
<h2>Calculate the adjustment</h2>
<form id="calc-form">
<label for="indice">Index</label><select id="indice"><option value="ipca">IPCA</option><option value="igpm">IGP-M</option><option value="inpc">INPC</option><option value="igpdi">IGP-DI</option></select>
<label for="valor">Amount to adjust (BRL)</label>
<input id="valor" type="text" inputmode="decimal" placeholder="1,000.00"/>
<div class="grid">
<div><label for="de">From month</label><select id="de"></select></div>
<div><label for="ate">To month</label><select id="ate"></select></div>
</div>
<button type="submit">Adjust amount</button>
</form>
<p class="res" id="res" aria-live="polite"></p>
<p class="mut">The adjustment compounds the monthly variation of each month after
the initial one through the final month, the same rule as the Portuguese calculator.</p>
</section>
<section class="card faq">
<h2>Questions and answers</h2>
{faq_en}
</section>
{js}
"""
    escreve(rel, com_acordeao(pagina(rel, "Monetary correction calculator: IPCA, IGP-M, INPC, IGP-DI",
                        "Adjust an amount between two months by IPCA, IGP-M, INPC or IGP-DI, with factor and accumulated percentage from official IBGE and FGV data.",
                        corpo)))


def pagina_reajuste() -> None:
    rel = "reajuste/"
    linhas = ""
    for codigo, nome in [(433, "IPCA"), (189, "IGP-M"), (188, "INPC"), (190, "IGP-DI")]:
        ac, de, ate = acumulado_12m(codigo)
        linhas += (f'<tr><td>{nome}</td><td>{fmt(ac, 2)}%</td>'
                   f'<td>{esc(mes_ano_en(de))} to {esc(mes_ano_en(ate))}</td>'
                   f'<td>BRL {fmt(2000 * (1 + ac / 100), 2)}</td></tr>')
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / Contract adjustment</p>
<h1>Contract adjustment in Brazil</h1>
<p class="lead">Brazilian contracts, rent above all, are usually adjusted once a year
by an inflation index. The table shows the accumulated 12-month variation of the
main indexes and what it does to a BRL 2,000.00 monthly payment.</p>
<section class="card">
<div style="overflow-x:auto"><table>
<caption>Accumulated 12-month variation of the main indexes and the effect on a BRL 2,000.00 payment</caption>
<thead><tr><th scope="col">Index</th><th scope="col">Accumulated 12 months</th><th scope="col">Period</th><th scope="col">BRL 2,000.00 becomes</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
<p class="mut">Compounded from the monthly series published by IBGE (IPCA, INPC) and
FGV IBRE (IGP-M, IGP-DI), via the Central Bank of Brazil's SGS. For any other amount
or period, use the <a href="../correcao/">monetary correction calculator</a>.</p>
</section>
<section class="card">
<h2>Other calculators</h2>
<p><a class="pill" href="../correcao/">Monetary correction</a>
<a class="pill" href="../comparador/">Selic, CDI and IPCA comparator</a>
<a class="pill" href="../simulador-cdi/">CDI simulator</a></p>
</section>
"""
    escreve(rel, pagina(rel, "Contract adjustment in Brazil: IPCA, IGP-M, INPC, IGP-DI",
                        "Accumulated 12-month IPCA, IGP-M, INPC and IGP-DI for annual contract adjustment in Brazil, with a worked example.",
                        corpo))


def pagina_comparador() -> None:
    rel = "comparador/"
    linhas = ""
    for meses in (12, 24, 60):
        celulas = ""
        for codigo in (4390, 4391, 433):
            ac, de, ate = acumulado_12m(codigo, meses)
            celulas += f"<td>{fmt(ac, 2)}%</td>"
        linhas += f"<tr><td>Last {meses} months</td>{celulas}</tr>"
    ac_cdi, de, ate = acumulado_12m(4391)
    ac_ipca, _, _ = acumulado_12m(433)
    real = ((1 + ac_cdi / 100) / (1 + ac_ipca / 100) - 1) * 100
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / Comparator</p>
<h1>Selic, CDI and IPCA compared</h1>
<p class="lead">Accumulated returns of the Selic and the CDI against IPCA inflation,
compounded month by month from the official series, through {esc(mes_ano_en(ate))}.</p>
<section class="card">
<div style="overflow-x:auto"><table>
<caption>Selic, CDI and IPCA accumulated by period</caption>
<thead><tr><th scope="col">Period</th><th scope="col">Selic</th><th scope="col">CDI</th><th scope="col">IPCA</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
<p>Over the last 12 months the CDI returned {fmt(ac_cdi, 2)}% against
{fmt(ac_ipca, 2)}% of IPCA inflation, a real gain of {fmt(real, 2)}% before taxes and fees.</p>
<p class="mut">Selic accumulated in the month (SGS 4390, Central Bank of Brazil),
CDI accumulated in the month (SGS 4391, B3) and IPCA monthly variation (SGS 433, IBGE).
The interactive comparator with custom periods is in Portuguese:
<a href="{BASE}/comparador/">observatoriodetaxas.tec.br/comparador/</a></p>
</section>
"""
    escreve(rel, pagina(rel, "Selic, CDI and IPCA compared | Observatório de Taxas",
                        "Accumulated Selic and CDI returns against IPCA inflation over 12, 24 and 60 months, from official Brazilian series.",
                        corpo))


def pagina_simulador() -> None:
    rel = "simulador-cdi/"
    ac, de, ate = acumulado_12m(4391)
    linhas = ""
    for pct in (80, 90, 100, 110):
        # Aproximação declarada: percentual do CDI aplicado ao acumulado do período.
        ganho = 10000 * ac / 100 * pct / 100
        linhas += (f"<tr><td>{pct}% of CDI</td><td>BRL {fmt(ganho, 2)}</td>"
                   f"<td>BRL {fmt(10000 + ganho, 2)}</td></tr>")
    corpo = f"""
<p class="crumb"><a href="../index.html">Dashboard</a> / CDI simulator</p>
<h1>CDI simulator</h1>
<p class="lead">What BRL 10,000.00 would have earned over the last 12 months
({esc(mes_ano_en(de))} to {esc(mes_ano_en(ate))}) at different percentages of the CDI,
which accumulated {fmt(ac, 2)}% in the period.</p>
<section class="card">
<div style="overflow-x:auto"><table>
<caption>What BRL 10,000.00 earned at different percentages of the CDI</caption>
<thead><tr><th scope="col">Rate</th><th scope="col">Earnings</th><th scope="col">Final amount</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
<p class="mut">Before income tax and fees, applying the percentage to the accumulated
CDI of the period (SGS 4391, B3 via the Central Bank of Brazil). The interactive
simulator with custom amounts and dates is in Portuguese:
<a href="{BASE}/simulador-cdi/">observatoriodetaxas.tec.br/simulador-cdi/</a></p>
</section>
"""
    escreve(rel, pagina(rel, "CDI simulator | Observatório de Taxas",
                        "What an investment earning a percentage of the CDI returned over the last 12 months in Brazil, before taxes and fees.",
                        corpo))


def main() -> None:
    # SERIES_EN é a tradução manual dos nomes; se uma série do config.yml não
    # tiver tradução, ela some do índice EN em silêncio. Quebrar aqui, como o
    # PT faz com PAGINAS, nomeando os códigos que faltam ou sobram.
    import build_indicadores as _bi
    _cfg = {item["codigo"] for item in _bi.series_config()}
    if set(SERIES_EN) != _cfg:
        raise SystemExit(
            f"SERIES_EN diverge de config.yml: faltam {sorted(_cfg - set(SERIES_EN))}; "
            f"sobram {sorted(set(SERIES_EN) - _cfg)}")
    pagina_home()
    pagina_indice_indicadores()
    for codigo in SERIES_EN:
        pagina_indicador(codigo)
    pagina_correcao()
    pagina_reajuste()
    pagina_comparador()
    pagina_simulador()
    pagina_mcp()
    pagina_dados()
    pagina_focus()
    pagina_tesouro()
    total = len(list(EN.rglob("index.html")))
    print(f"núcleo EN: {total} páginas em docs/en/.")


if __name__ == "__main__":
    main()
