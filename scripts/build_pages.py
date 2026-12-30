"""
build_pages.py — Gerador de páginas programáticas de reajuste contratual.

Lê os históricos mensais já coletados por fetch.py (data/<codigo>_history.json)
e gera, em docs/reajuste/, uma página estática por índice+mês com:

  - acumulado 12 meses (composto) e fator de reajuste;
  - memória de cálculo (tabela dos 12 meses, com fonte BACEN/SGS);
  - leitura do mês: análise escrita a partir dos números daquele mês
    (mudança do acumulado e o motivo, posição no histórico, extremos da
    janela, comparação com os outros índices);
  - calculadora embutida (valor atual -> valor reajustado);
  - resposta direta, ficha técnica com a procedência (produtor do índice +
    série do SGS) e perguntas e respostas visíveis;
  - JSON-LD (FAQPage + BreadcrumbList) com o MESMO texto do conteúdo visível;
  - links cruzados entre índices e meses (incluindo mês anterior/seguinte).

Também gera o hub docs/reajuste/index.html (calculadora geral). O sitemap é
de render_index.py.

Idempotente e sem dependência externa além do stdlib. Roda depois do fetch
no workflow (ver .github/workflows/monitor.yml).
"""

from __future__ import annotations

import json
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import yaml

from fontes import FONTES, LINHA_PROCEDENCIA, UNIDADE_MENSAL, sgs_api_url

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yml"
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
OUT_DIR = DOCS_DIR / "reajuste"

BASE_URL = "https://observatoriodetaxas.tec.br"


def goatcounter_beacon() -> str:
    """Beacon do GoatCounter a partir de `goatcounter_code` em config.yml.

    Devolve "" (nada injetado) se o código não estiver configurado ou se o
    config não puder ser lido — nunca quebra a geração das páginas.
    """
    try:
        cfg = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
        code = str(cfg.get("goatcounter_code", "")).strip()
    except Exception:
        return ""
    if not code:
        return ""
    return (f'<script data-goatcounter="https://{code}.goatcounter.com/count" '
            f'async src="https://gc.zgo.at/count.js"></script>')


GOATCOUNTER_BEACON = goatcounter_beacon()

# Formulário de captura de e-mail ("me avise quando o índice sair").
# Deixe vazio para ocultar o bloco. Ex.: "https://formsubmit.co/SEU_ID"
EMAIL_FORM_ACTION = ""

# Índices usados em reajuste de contratos (aluguel, serviços, mensalidades).
INDICES = {
    "ipca": {"codigo": 433, "nome": "IPCA", "uso": "contratos de serviços, mensalidades e aluguéis mais recentes"},
    "igpm": {"codigo": 189, "nome": "IGP-M", "uso": "contratos de aluguel (historicamente o índice mais adotado nesses contratos, por escolha das partes)"},
    "inpc": {"codigo": 188, "nome": "INPC", "uso": "dissídios, pensões e contratos atrelados à renda de famílias de menor faixa"},
    "igpdi": {"codigo": 190, "nome": "IGP-DI", "uso": "contratos públicos e de fornecimento"},
}

MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]
MES_CURTO = ["jan", "fev", "mar", "abr", "mai", "jun",
             "jul", "ago", "set", "out", "nov", "dez"]

# Identidade visual do site: sala-cofre (#0E1210), papel-moeda (#E9E6DC), carimbo
# dourado (#D9B54A); Fraunces (serifa de display), Archivo (texto), IBM Plex Mono
# (rótulos). Mesmos tokens de docs/index.html — a página de reajuste é uma
# extensão da landing, não um painel à parte.
CSS = """
/* fontes self-hosted (subset latin, SIL OFL) — ver /fonts/LICENSE.txt */
@font-face{font-family:'Fraunces';font-style:normal;font-weight:500 700;font-display:swap;src:url(/fonts/fraunces.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Archivo';font-style:normal;font-weight:400 600;font-display:swap;src:url(/fonts/archivo.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'IBM Plex Mono';font-style:normal;font-weight:400;font-display:swap;src:url(/fonts/ibmplexmono-400.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'IBM Plex Mono';font-style:normal;font-weight:500;font-display:swap;src:url(/fonts/ibmplexmono-500.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'IBM Plex Mono';font-style:normal;font-weight:600;font-display:swap;src:url(/fonts/ibmplexmono-600.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
:root{--cofre:#0E1210;--papel:#E9E6DC;--carimbo:#D9B54A;--alta:#3FD68F;--queda:#E4574F;--neutro:#5A625D;--papel-70:color-mix(in srgb,var(--papel) 70%,transparent);--papel-45:color-mix(in srgb,var(--papel) 55%,transparent);--linha:color-mix(in srgb,var(--papel) 14%,transparent);--campo:#0d1210;--maxw:860px;color-scheme:dark}
*{box-sizing:border-box}
/* Foco visível e consistente (WCAG 2.4.7) + link "pular para o conteúdo" */
:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.skip-link{position:absolute;left:-9999px;top:0;z-index:100;font-family:"IBM Plex Mono",monospace;font-size:.82rem;font-weight:600;color:var(--cofre);background:var(--carimbo);padding:.6rem 1rem;border-radius:0 0 8px 0;text-decoration:none;border-bottom:0}
.skip-link:focus{left:0;outline:2px solid var(--papel);outline-offset:-4px}
body{margin:0;background:var(--cofre);color:var(--papel);font-family:"Archivo",system-ui,-apple-system,Segoe UI,Roboto,sans-serif;line-height:1.6;-webkit-font-smoothing:antialiased}
.wrap{max-width:var(--maxw);margin:0 auto;padding:24px clamp(1rem,4vw,2rem) 64px}
a{color:var(--carimbo);text-decoration:none;border-bottom:1px solid color-mix(in srgb,var(--carimbo) 40%,transparent)}a:hover{border-bottom-color:var(--carimbo)}
::selection{background:color-mix(in srgb,var(--carimbo) 28%,transparent)}
.crumb{font-family:"IBM Plex Mono",monospace;color:var(--papel-45);font-size:.78rem;letter-spacing:.02em;border-bottom:0}
.crumb a{color:var(--papel-70);border-bottom:0}.crumb a:hover{color:var(--papel)}
h1{font-family:"Fraunces",Georgia,serif;font-optical-sizing:auto;font-weight:600;font-size:clamp(1.7rem,4.6vw,2.4rem);line-height:1.08;letter-spacing:-.015em;margin:.5em 0 .35em}
h2{font-family:"Fraunces",Georgia,serif;font-weight:600;font-size:1.2rem;letter-spacing:-.01em;margin:0 0 .7rem}
.card{background:color-mix(in srgb,var(--papel) 2%,transparent);border:1px solid var(--linha);border-radius:10px;padding:1.1rem 1.2rem 1.3rem;margin:1rem 0}
.big{font-family:"Fraunces",Georgia,serif;font-weight:700;font-size:clamp(2rem,5.5vw,2.7rem);color:var(--carimbo);letter-spacing:-.02em;font-variant-numeric:tabular-nums;line-height:1}.big.neg{color:var(--queda)}
table{width:100%;border-collapse:collapse;font-size:.9rem;font-variant-numeric:tabular-nums}
th,td{padding:8px 10px;text-align:right;border-bottom:1px solid var(--linha)}
th:first-child,td:first-child{text-align:left}
thead th{color:var(--papel-45);font-weight:600;font-family:"IBM Plex Mono",monospace;font-size:.66rem;letter-spacing:.1em;text-transform:uppercase}
tfoot th{color:var(--papel);border-bottom:0;padding-top:12px}
input,select{background:var(--campo);border:1px solid var(--linha);border-radius:8px;color:var(--papel);padding:.6rem .7rem;font:inherit;font-size:1rem;width:100%}
input:focus-visible,select:focus-visible{outline:2px solid var(--carimbo);outline-offset:1px}
label{display:block;margin:12px 0 4px;color:var(--papel-45);font-family:"IBM Plex Mono",monospace;font-size:.64rem;letter-spacing:.1em;text-transform:uppercase}
button{font-family:"IBM Plex Mono",monospace;background:var(--carimbo);color:var(--cofre);border:0;border-radius:8px;padding:.72rem 1rem;font-size:.95rem;font-weight:600;letter-spacing:.02em;cursor:pointer;margin-top:14px;width:100%;transition:filter .15s}
button:hover{filter:brightness(1.06)}
button:focus-visible{outline:2px solid var(--papel);outline-offset:2px}
.res{margin-top:14px;font-size:1.1rem;color:var(--papel-70)}.res strong{color:var(--papel);font-family:"Fraunces",Georgia,serif;font-weight:700}
.mut{color:var(--papel-45);font-size:.84rem}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.pill{display:inline-block;background:transparent;border:1px solid var(--linha);border-radius:999px;padding:5px 13px;margin:3px;font-size:.8rem;font-family:"IBM Plex Mono",monospace;color:var(--papel-70)}
a.pill{border-bottom:1px solid var(--linha)}a.pill:hover{border-color:color-mix(in srgb,var(--carimbo) 50%,transparent);color:var(--papel)}
footer{margin-top:32px;color:var(--papel-45);font-size:.8rem;border-top:1px solid var(--linha);padding-top:1.2rem}
footer a{color:var(--papel-70)}
@media(max-width:520px){.grid{grid-template-columns:1fr}}
/* --- hub e navegação de meses (menos paredão de links, mais destino) --- */
a.destaque{display:block;border:1px solid color-mix(in srgb,var(--carimbo) 35%,transparent);background:color-mix(in srgb,var(--carimbo) 5%,transparent);border-radius:10px;padding:.8rem 1rem;margin:.3rem 0 .9rem;border-bottom:1px solid color-mix(in srgb,var(--carimbo) 35%,transparent)}
a.destaque:hover{border-color:var(--carimbo)}
.destaque .d-num{display:block;font-family:"Fraunces",Georgia,serif;font-weight:700;font-size:1.55rem;letter-spacing:-.02em;color:var(--carimbo);font-variant-numeric:tabular-nums;line-height:1.15}
.destaque .d-num.neg{color:var(--queda)}
.destaque .d-leg{display:block;color:var(--papel-70);font-size:.84rem;margin-top:2px}
.grupo-rot{font-family:"IBM Plex Mono",monospace;font-size:.62rem;letter-spacing:.1em;text-transform:uppercase;color:var(--papel-45);margin:.9rem 0 .25rem}
.pills{margin:.2rem 0}
.pill.mini{padding:3px 9px;font-size:.72rem;margin:2px}
.pill[aria-current="page"]{border-color:var(--carimbo);color:var(--carimbo);cursor:default}
details.meses{margin-top:.55rem}
details.meses summary{cursor:pointer;font-family:"IBM Plex Mono",monospace;font-size:.76rem;color:var(--papel-70);padding:.4rem .1rem;list-style:none}
details.meses summary::-webkit-details-marker{display:none}
details.meses summary::before{content:"▸ ";color:var(--carimbo)}
details.meses[open] summary::before{content:"▾ "}
details.meses summary:hover{color:var(--papel)}
.ano-grp{display:flex;align-items:baseline;gap:4px;flex-wrap:wrap;margin:.3rem 0}
.ano-grp .ano{font-family:"IBM Plex Mono",monospace;font-size:.74rem;color:var(--papel-45);min-width:3.4ch}
.ir-form{display:grid;grid-template-columns:1fr 1fr auto;gap:10px;align-items:end}
.ir-form button{width:auto;margin-top:0;padding:.62rem 1.1rem}
@media(max-width:640px){.ir-form{grid-template-columns:1fr}.ir-form button{width:100%}}
/* --- resposta direta, ficha técnica, FAQ visível e meses vizinhos --- */
.resposta{font-size:1.05rem;color:var(--papel);margin:.2rem 0 1rem}
.resposta strong{font-variant-numeric:tabular-nums}
dl.ficha{display:grid;grid-template-columns:minmax(9rem,14rem) 1fr;gap:.35rem 1rem;margin:0;font-size:.9rem}
dl.ficha dt{color:var(--papel-45);font-family:"IBM Plex Mono",monospace;font-size:.7rem;letter-spacing:.06em;text-transform:uppercase;padding-top:.2rem}
dl.ficha dd{margin:0;color:var(--papel-70)}
@media(max-width:520px){dl.ficha{grid-template-columns:1fr}dl.ficha dd{margin-bottom:.4rem}}
caption{caption-side:top;text-align:left;color:var(--papel-45);font-size:.84rem;padding:0 0 .5rem}
.faq h3{font-family:"Fraunces",Georgia,serif;font-weight:600;font-size:1rem;margin:1rem 0 .3rem}
.faq p{margin:0 0 .4rem;color:var(--papel-70)}
.copiar-demo{margin-top:10px;background:transparent;color:var(--papel);border:1px solid var(--linha)}
.copiar-demo:hover{border-color:var(--carimbo)}
.demo-texto{width:100%;margin-top:8px;background:var(--campo);color:var(--papel);border:1px solid var(--linha);border-radius:8px;padding:.6rem .7rem;font:inherit;font-size:.88rem}
.conferencia{border-left:3px solid var(--carimbo);padding:.4rem .7rem;margin:.2rem 0 .8rem}
nav.vizinhos{display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap;margin:.2rem 0 .8rem;font-family:"IBM Plex Mono",monospace;font-size:.82rem}
"""

# Ícone embutido (o mesmo de docs/index.html): sem ele o navegador pede
# /favicon.ico, que não existe, e registra um 404 em cada página gerada.
# Os ícones (favicon.ico/.svg, PNG, manifest) entram em todas as páginas por
# scripts/sync_nav.py, com o prefixo relativo certo. Antes ia aqui um favicon
# embutido em data:, que o Google não usa no resultado da busca.
FAVICON = ""

WEBSITE_ID = f"{BASE_URL}/#website"


def parse_date(d: str) -> datetime:
    return datetime.strptime(d, "%d/%m/%Y")


def load_history(codigo: int) -> list[dict]:
    path = DATA_DIR / f"{codigo}_history.json"
    if not path.exists():
        return []
    pts = json.loads(path.read_text(encoding="utf-8"))
    pts = [{"dt": parse_date(p["data"]), "valor": float(p["valor"])} for p in pts]
    pts.sort(key=lambda p: p["dt"])
    return pts


def acumulado(janela: list[dict]) -> float:
    """Acumulado composto (%) de uma janela de variações mensais (%)."""
    fator = 1.0
    for p in janela:
        fator *= 1.0 + p["valor"] / 100.0
    return (fator - 1.0) * 100.0


def fmt_num(v: float, dec: int = 2) -> str:
    return f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# Fator de reajuste/correção: SEMPRE com estas casas e a conta feita com o
# fator exibido, igual a docs/demonstrativo.js (CASAS_FATOR e calcula). Quem
# copia o fator de qualquer trecho do site e multiplica à mão chega ao mesmo
# centavo do demonstrativo e da calculadora.
CASAS_FATOR = 10


def fator_exibido(fator: float) -> Decimal:
    return Decimal(repr(fator)).quantize(Decimal(1).scaleb(-CASAS_FATOR), ROUND_HALF_UP)


def fator_txt(fator: float) -> str:
    return fmt_num(float(fator_exibido(fator)), CASAS_FATOR)


def aplica_fator(valor: float, fator: float) -> float:
    """valor × fator exibido, arredondado ao centavo (meio centavo para cima)."""
    return float((Decimal(repr(valor)) * fator_exibido(fator)).quantize(Decimal("0.01"), ROUND_HALF_UP))


def mes_ano(dt: datetime) -> str:
    return f"{MESES[dt.month - 1]} de {dt.year}"


def slug_mes(dt: datetime) -> str:
    return f"{MESES[dt.month - 1]}-{dt.year}"


def mes_iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m")


def migalhas(itens: list[tuple[str, str]]) -> tuple[str, dict]:
    """Breadcrumb visível + BreadcrumbList equivalente (mesmos nomes e URLs).

    `itens` = [(nome, url_absoluta), ...]; o último é a página atual e não
    vira link (aria-current), mas entra no JSON-LD com a própria URL.
    """
    partes = [f'<a href="{u}">{n}</a>' for n, u in itens[:-1]]
    partes.append(f'<span aria-current="page">{itens[-1][0]}</span>')
    html = '<nav class="crumb" aria-label="Você está em">' + " › ".join(partes) + "</nav>"
    ld = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": n, "item": u}
            for i, (n, u) in enumerate(itens, start=1)
        ],
    }
    return html, ld


def jsonld_script(obj: dict) -> str:
    # "</" escapado: o texto nunca fecha o <script> antes da hora.
    corpo = json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")
    return f'<script type="application/ld+json">{corpo}</script>'


def head(title: str, desc: str, canonical: str, jsonld: str = "", crumb: str = "") -> str:
    crumb = crumb or (f'<nav class="crumb" aria-label="Você está em"><a href="{BASE_URL}/">Observatório de Taxas</a> › '
                      f'<a href="{BASE_URL}/reajuste/">Reajuste de contratos</a></nav>')
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'self'; object-src 'none'; img-src 'self' data: https://observatoriotaxas.goatcounter.com; style-src 'self' 'unsafe-inline'; font-src 'self'; script-src 'self' 'unsafe-inline' https://gc.zgo.at; connect-src 'self' https://observatoriotaxas.goatcounter.com https://raw.githubusercontent.com"/>
<meta name="referrer" content="strict-origin-when-cross-origin"/>
<script>if (top !== self) {{ try {{ top.location = self.location; }} catch (e) {{ document.documentElement.style.display = "none"; }} }}</script>
<title>{title}</title>
<meta name="description" content="{desc}"/>
<meta name="robots" content="index, follow"/>
<meta name="theme-color" content="#0E1210"/>
<link rel="canonical" href="{canonical}"/>
{FAVICON}
<meta property="og:type" content="article"/>
<meta property="og:locale" content="pt_BR"/>
<meta property="og:site_name" content="Observatório de Taxas"/>
<meta property="og:title" content="{title}"/>
<meta property="og:description" content="{desc}"/>
<meta property="og:url" content="{canonical}"/>
{jsonld}
<style>{CSS}</style>
{GOATCOUNTER_BEACON}
</head>
<body><a class="skip-link" href="#conteudo">Pular para o conteúdo</a>
<!-- nav:start -->
<!-- nav:end -->
<div class="wrap">
{crumb}
<main id="conteudo">
"""


FOOTER = f"""
</main>
<footer>{LINHA_PROCEDENCIA} Série histórica versionada e auditável no
<a href="https://github.com/iosbilario/observatorio-taxas">GitHub</a>. Conteúdo informativo; confira o índice e a
convenção de defasagem previstos no seu contrato.
</footer>
</div></body></html>
"""


def email_block() -> str:
    if not EMAIL_FORM_ACTION:
        return ""
    return f"""
<div class="card">
<h2>Me avise quando o índice do mês sair</h2>
<form action="{EMAIL_FORM_ACTION}" method="POST">
<label for="email-alerta">Seu e-mail</label><input id="email-alerta" type="email" name="email" required placeholder="voce@exemplo.com"/>
<button type="submit">Quero o alerta mensal</button>
</form>
<p class="mut">Um e-mail por mês, quando o BACEN publica. Sem spam.</p>
</div>"""


def _pill(slug: str, rotulo: str, titulo: str, base: str = "",
          atual: bool = False, mini: bool = False) -> str:
    """Link-pílula. `base` é o prefixo relativo até /reajuste/ ("" no hub,
    "../" numa página de mês) — links relativos funcionam no Pages, no
    localhost e via file://, e pesam menos que a URL absoluta."""
    cls = "pill mini" if mini else "pill"
    if atual:
        return f'<span class="{cls}" aria-current="page">{rotulo}</span>'
    return f'<a class="{cls}" href="{base}{slug}/" title="{titulo}">{rotulo}</a>'


def _paginas_do_indice(paginas: dict, key: str) -> list[tuple[str, dict]]:
    return sorted(((s, p) for s, p in paginas.items() if p["key"] == key),
                  key=lambda kv: kv[1]["dt"])


def bloco_meses(key: str, nome: str, paginas: dict, base: str = "",
                slug_atual: str = None, completo: bool = True) -> str:
    """Navegação de meses de UM índice: últimos 12 como pills + <details>
    com todos os anos (agrupados, um pill curto por mês). Substitui o antigo
    paredão de um link por página — os links continuam todos no DOM (SEO),
    mas colapsados e legíveis.

    Com completo=False (página de mês) mostra o mesmo mês em outros anos e
    manda para o hub, que guarda a lista completa. Assim a navegação deixa de
    ser o mesmo bloco de texto repetido nas 500+ páginas."""
    ordenadas = _paginas_do_indice(paginas, key)
    if not ordenadas:
        return ""

    if not completo and slug_atual in paginas:
        mes = paginas[slug_atual]["dt"].month
        mesmos = [kv for kv in ordenadas if kv[1]["dt"].month == mes and kv[0] != slug_atual][::-1]
        pills = "".join(
            _pill(s, f"{MES_CURTO[mes - 1]}/{p['dt'].year}", f"{nome} · {p['ref']}", base)
            for s, p in mesmos
        )
        return (
            f'<p class="grupo-rot">{nome} em {MESES[mes - 1]} de outros anos</p><p class="pills">{pills}</p>'
            f'<p class="mut"><a href="{base}">Todos os meses do {nome} na página de reajuste</a></p>'
        )

    recentes = [kv for kv in ordenadas if kv[0] != slug_atual][-12:][::-1]
    pills = "".join(
        _pill(s, f"{MES_CURTO[p['dt'].month - 1]}/{p['dt'].year}",
              f"{nome} · {p['ref']}", base)
        for s, p in recentes
    )

    por_ano: dict[int, list] = {}
    for s, p in ordenadas:
        por_ano.setdefault(p["dt"].year, []).append((s, p))
    linhas = "".join(
        '<p class="ano-grp"><span class="ano">' + str(ano) + "</span>"
        + "".join(_pill(s, MES_CURTO[p["dt"].month - 1],
                        f"{nome} · {MES_CURTO[p['dt'].month - 1]}/{ano}", base,
                        atual=(s == slug_atual), mini=True)
                  for s, p in por_ano[ano])
        + "</p>"
        for ano in sorted(por_ano, reverse=True)
    )
    ini, fim = ordenadas[0][1]["dt"].year, ordenadas[-1][1]["dt"].year
    return (
        f'<p class="grupo-rot">Últimos 12 meses</p><p class="pills">{pills}</p>'
        f'<details class="meses"><summary>Todos os meses ({ini}–{fim})</summary>'
        f"{linhas}</details>"
    )


def _vizinho(dt: datetime, passo: int) -> datetime:
    n = dt.year * 12 + (dt.month - 1) + passo
    return datetime(n // 12, n % 12 + 1, 1)


def frase_troca_da_janela(ac: float, ac_ant: float, ref: datetime, mensal: float, saiu: float) -> tuple[str, bool | None]:
    """Como o acumulado de 12 meses mudou de um mês para o seguinte, e por quê:
    a janela nova ganha o mês `ref` (variação `mensal`) e perde o mês de um ano
    antes (variação `saiu`). Devolve (frase, subiu?), com None quando estável.
    Usada pela leitura das páginas de reajuste e pelas divulgações."""
    ant, saiu_dt = _vizinho(ref, -1), _vizinho(ref, -12)
    dif = ac - ac_ant
    entrou_txt = f"{fmt_num(mensal)}% em {mes_ano(ref)}"
    saiu_txt = f"{fmt_num(saiu)}% em {mes_ano(saiu_dt)}"
    if abs(dif) < 0.005:
        return (f"O acumulado em 12 meses ficou praticamente estável em {fmt_num(ac)}% na passagem de "
                f"{mes_ano(ant)} para {mes_ano(ref)}. A variação que entrou na conta, {entrou_txt}, foi quase "
                f"igual à que saiu, {saiu_txt}."), None
    sobe = dif > 0
    return (f"O acumulado em 12 meses {'subiu' if sobe else 'caiu'} de {fmt_num(ac_ant)}% em "
            f"{mes_ano(ant)} para {fmt_num(ac)}% em {mes_ano(ref)}, {'uma alta' if sobe else 'uma queda'} "
            f"de {_pp(dif)}. A conta muda porque a variação que entrou na janela, {entrou_txt}, foi "
            f"{'maior' if sobe else 'menor'} do que a que saiu, {saiu_txt}."), sobe


def faq_month(nome: str, fonte: dict, codigo: int, ref: datetime, ini: datetime,
              mensal: float, ac: float, fator: float, exemplo: float) -> list[tuple[str, str]]:
    """Perguntas e respostas da página do mês. O MESMO texto vai para a seção
    visível e para o FAQPage do JSON-LD (dado estruturado = conteúdo visível)."""
    ref_txt, ini_txt = mes_ano(ref), mes_ano(ini)
    prox_txt = MESES[_vizinho(ref, 1).month - 1]
    reaj = (f"Multiplique o valor atual pelo fator {fator_txt(fator)}. Exemplo: um aluguel de "
            f"R$ 2.000,00 passa a R$ {fmt_num(exemplo)}.")
    if ac < 0:
        reaj += (" Como o acumulado é negativo, o efeito depende do contrato: há contratos que aplicam a "
                 "redução e outros que preveem apenas a manutenção do valor.")
    return [
        (f"Qual foi o {nome} de {ref_txt}?",
         f"O {nome} de {ref_txt} foi de {fmt_num(mensal)}% no mês. O índice é produzido {fonte['produtor']['pelo']}; "
         f"o Observatório obtém o valor na série {codigo} do SGS do Banco Central do Brasil."),
        (f"Qual o {nome} acumulado em 12 meses até {ref_txt}?",
         f"O {nome} acumulou {fmt_num(ac)}% nos 12 meses de {ini_txt} a {ref_txt}. O acumulado é o "
         f"produto de (1 + variação mensal ÷ 100) dos 12 meses, menos 1, calculado pelo Observatório "
         f"a partir das variações mensais publicadas."),
        (f"Como calcular o reajuste de aluguel pelo {nome} acumulado até {ref_txt}?", reaj),
        ("Qual mês do índice devo usar no reajuste do meu contrato?",
         f"Depende da cláusula do contrato. É comum usar o acumulado de 12 meses mais recente já "
         f"divulgado na data do aniversário, em geral o do mês anterior: para um contrato com aniversário "
         f"em {prox_txt}, isso corresponde ao acumulado até {ref_txt}. Confira a defasagem prevista no "
         f"seu contrato."),
    ]


def _ym(dt: datetime) -> tuple[int, int]:
    return (dt.year, dt.month)


def _pp(v: float) -> str:
    """Diferença em pontos percentuais, com singular/plural."""
    a = abs(v)
    return f"{fmt_num(a)} ponto percentual" if round(a, 2) == 1.0 else f"{fmt_num(a)} pontos percentuais"


def montar_contexto(janelas: dict[str, list[list[dict]]]) -> dict:
    """Por índice: acumulado 12m e variação mensal indexados por (ano, mês).
    É a base da leitura do mês, que compara o mês com o anterior, com o mesmo
    mês de outros anos e com os outros índices."""
    ctx: dict[str, dict] = {}
    for key, js in janelas.items():
        ac, mensal = {}, {}
        for j in js:
            ac[_ym(j[-1]["dt"])] = acumulado(j)
            for p in j:
                mensal[_ym(p["dt"])] = p["valor"]
        ctx[key] = {"ac": ac, "mensal": mensal}
    return ctx


def leitura_do_mes(key: str, info: dict, janela: list[dict], ctx: dict) -> tuple[str, list[tuple[str, str]]]:
    """Análise escrita a partir dos números do próprio mês.

    Cada frase só entra quando o dado existe e diz algo: a mudança do
    acumulado e o motivo (o mês que entrou x o que saiu da janela), a
    sequência de altas ou quedas, a comparação com um ano antes, a posição
    entre os mesmos meses de outros anos, recordes da variação mensal, os
    extremos da janela e a comparação com os outros índices no mesmo mês.
    Devolve (html, perguntas extras para o FAQ visível e o JSON-LD)."""
    nome = info["nome"]
    ref, ini = janela[-1]["dt"], janela[0]["dt"]
    ref_txt = mes_ano(ref)
    c = ctx[key]
    ac = c["ac"][_ym(ref)]
    mensal = janela[-1]["valor"]
    paragrafos: list[str] = []
    extras: list[tuple[str, str]] = []

    # 1. O que mudou em relação ao mês anterior, e por quê.
    ant = _vizinho(ref, -1)
    saiu_dt = _vizinho(ref, -12)
    if _ym(ant) in c["ac"] and _ym(saiu_dt) in c["mensal"]:
        ac_ant = c["ac"][_ym(ant)]
        saiu = c["mensal"][_ym(saiu_dt)]
        frase, sobe = frase_troca_da_janela(ac, ac_ant, ref, mensal, saiu)
        if sobe is None:
            pergunta = f"O {nome} acumulado mudou em {ref_txt}?"
        else:
            pergunta = f"Por que o {nome} acumulado {'subiu' if sobe else 'caiu'} em {ref_txt}?"
            # Sequência de meses na mesma direção.
            seq, cur = 1, ant
            while True:
                prev = _vizinho(cur, -1)
                if _ym(prev) not in c["ac"] or _ym(cur) not in c["ac"]:
                    break
                d = c["ac"][_ym(cur)] - c["ac"][_ym(prev)]
                if (d > 0.005) if sobe else (d < -0.005):
                    seq += 1
                    cur = prev
                else:
                    break
            if seq >= 2:
                frase += f" É o {seq}º mês seguido de {'alta' if sobe else 'queda'} do acumulado."
        paragrafos.append(frase)
        extras.append((pergunta, frase))

    # 2. Um ano antes.
    if _ym(saiu_dt) in c["ac"]:
        ac_ano = c["ac"][_ym(saiu_dt)]
        dif_ano = ac - ac_ano
        if abs(dif_ano) < 0.005:
            comp = "praticamente o mesmo nível de hoje"
        else:
            comp = f"{_pp(dif_ano)} {'abaixo' if dif_ano > 0 else 'acima'} do nível atual"
        paragrafos.append(f"Um ano antes, em {mes_ano(saiu_dt)}, o acumulado em 12 meses era de "
                          f"{fmt_num(ac_ano)}%, {comp}.")

    # 3. Posição entre os mesmos meses de outros anos.
    mesmos = sorted(((a, m), v) for (a, m), v in c["ac"].items() if m == ref.month)
    if len(mesmos) >= 3:
        valores = sorted((v for _, v in mesmos), reverse=True)
        pos = valores.index(ac) + 1
        n, ano0 = len(valores), mesmos[0][0][0]
        mes_nome = MESES[ref.month - 1]
        if pos == 1:
            txt = f"É o maior acumulado para um mês de {mes_nome} entre os {n} anos com dados desde {ano0}."
        elif pos == n:
            txt = f"É o menor acumulado para um mês de {mes_nome} entre os {n} anos com dados desde {ano0}."
        else:
            txt = (f"Entre os {n} meses de {mes_nome} com dados desde {ano0}, é o {pos}º maior acumulado "
                   f"em 12 meses.")
        paragrafos.append(txt)

    # 4. Recorde da variação mensal (só quando passa de 6 meses).
    for maior in (True, False):
        k, cur, achou = 0, ref, None
        while True:
            cur = _vizinho(cur, -1)
            v = c["mensal"].get(_ym(cur))
            if v is None:
                break
            if (v >= mensal) if maior else (v <= mensal):
                achou = cur
                break
            k += 1
        if k >= 6:
            if achou:
                paragrafos.append(f"A variação de {fmt_num(mensal)}% no mês é a {'maior' if maior else 'menor'} "
                                  f"desde {mes_ano(achou)}, quando o {nome} marcou "
                                  f"{fmt_num(c['mensal'][_ym(achou)])}%.")
            else:
                paragrafos.append(f"A variação de {fmt_num(mensal)}% no mês é a {'maior' if maior else 'menor'} "
                                  f"de todo o histórico guardado pelo Observatório.")
            break

    # 5. Extremos da janela.
    vmax = max(janela, key=lambda p: p["valor"])
    vmin = min(janela, key=lambda p: p["valor"])
    negs = sum(1 for p in janela if p["valor"] < 0)
    txt = (f"Na janela de {mes_ano(ini)} a {ref_txt}, o mês de maior variação foi {mes_ano(vmax['dt'])} "
           f"({fmt_num(vmax['valor'])}%) e o de menor foi {mes_ano(vmin['dt'])} ({fmt_num(vmin['valor'])}%). ")
    if negs == 0:
        txt += "Nenhum dos 12 meses teve variação negativa."
    elif negs == 1:
        txt += "Só um dos 12 meses teve variação negativa."
    else:
        txt += f"{negs} dos 12 meses tiveram variação negativa."
    paragrafos.append(txt)

    # 6. Os outros índices no mesmo mês.
    outros = [(INDICES[k2]["nome"], ctx[k2]["ac"][_ym(ref)]) for k2 in INDICES
              if k2 != key and k2 in ctx and _ym(ref) in ctx[k2]["ac"]]
    if outros:
        lista = ", ".join(f"{n2} {fmt_num(v)}%" for n2, v in outros)
        txt = f"No mesmo mês, o acumulado em 12 meses dos outros índices foi: {lista}."
        base_nome, base_ac = next(((n2, v) for n2, v in outros if n2 == "IPCA"), outros[0])
        novo, novo_base = 2000.0 * (1 + ac / 100), 2000.0 * (1 + base_ac / 100)
        d = novo - novo_base
        if abs(d) >= 0.005:
            txt += (f" Num aluguel de R$ 2.000,00, o reajuste pelo {nome} leva a R$ {fmt_num(novo)}, "
                    f"R$ {fmt_num(abs(d))} {'a mais' if d > 0 else 'a menos'} do que pelo {base_nome} "
                    f"(R$ {fmt_num(novo_base)}).")
        paragrafos.append(txt)

    corpo = "".join(f"<p>{p}</p>" for p in paragrafos)
    html = (f'<section class="card leitura" aria-labelledby="leitura-t">'
            f'<h2 id="leitura-t">Leitura do mês</h2>{corpo}'
            f'<p class="mut">Texto gerado a partir das variações mensais da série {info["codigo"]} do SGS. '
            f'Os números mudam se o produtor revisar algum mês.</p></section>')
    return html, extras


def build_month_page(key: str, info: dict, janela: list[dict], todas_paginas: dict,
                     ctx: dict | None = None) -> tuple[str, str]:
    """Gera a página de um índice+mês. Retorna (caminho relativo, html)."""
    ref = janela[-1]["dt"]
    ini = janela[0]["dt"]
    slug = f"{key}-{slug_mes(ref)}"
    url = f"{BASE_URL}/reajuste/{slug}/"
    ac = acumulado(janela)
    fator = 1.0 + ac / 100.0
    mensal = janela[-1]["valor"]
    nome, ref_txt, ini_txt = info["nome"], mes_ano(ref), mes_ano(ini)
    fonte = FONTES[info["codigo"]]
    produtor = fonte["produtor"]["sigla"]

    title = f"{nome} de {ref_txt}: {fmt_num(mensal)}% no mês e {fmt_num(ac)}% em 12 meses"
    desc = (f"O {nome} ({produtor}) variou {fmt_num(mensal)}% em {ref_txt} e acumulou {fmt_num(ac)}% "
            f"nos 12 meses até {ref_txt} (fator {fator_txt(fator)}). Memória de cálculo e calculadora "
            f"de reajuste de aluguel e contratos.")

    linhas = "".join(
        f"<tr><td>{mes_ano(p['dt']).capitalize()}</td><td>{fmt_num(p['valor'])}%</td></tr>"
        for p in janela
    )

    exemplo = aplica_fator(2000.0, fator)
    perguntas = faq_month(nome, fonte, info["codigo"], ref, ini, mensal, ac, fator, exemplo)
    leitura, extras = leitura_do_mes(key, info, janela, ctx) if ctx else ("", [])
    perguntas = perguntas[:2] + extras + perguntas[2:]
    crumb, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Reajuste de contratos", f"{BASE_URL}/reajuste/"),
        (f"{nome} · {ref_txt}", url),
    ])
    faq = {
        "@context": "https://schema.org", "@type": "FAQPage",
        "url": url, "name": title, "inLanguage": "pt-BR",
        "isPartOf": {"@id": WEBSITE_ID},
        "breadcrumb": crumb_ld,
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in perguntas
        ],
    }
    # O acordeão de perguntas é o padrão único de build_correcao (família
    # Accordion do Refy, PR 6). Import preguiçoso: build_correcao importa
    # este módulo, então importar no topo criaria um ciclo.
    from build_correcao import acordeao_html, com_acordeao
    faq_html = acordeao_html(perguntas)

    # Meses vizinhos do mesmo índice (só os que têm página).
    viz = []
    for passo, rotulo in ((-1, "← "), (1, "")):
        s_v = f"{key}-{slug_mes(_vizinho(ref, passo))}"
        if s_v in todas_paginas:
            txt = f"{nome} de {todas_paginas[s_v]['ref']}"
            viz.append(f'<a href="../{s_v}/">{rotulo}{txt}{" →" if passo > 0 else ""}</a>')
        else:
            viz.append("<span></span>")
    vizinhos = f'<nav class="vizinhos" aria-label="Meses vizinhos do {nome}">{"".join(viz)}</nav>'

    # Navegação enxuta: o mesmo mês nos outros índices + os meses do próprio
    # índice (12 recentes visíveis, resto agrupado por ano num <details>).
    mesmo_mes = "".join(
        _pill(s2, todas_paginas[s2]["nome"], f"{todas_paginas[s2]['nome']} · {ref_txt}", "../")
        for k2 in INDICES if k2 != key
        and (s2 := f"{k2}-{slug_mes(ref)}") in todas_paginas
    )
    outros = (
        (f'<p class="grupo-rot">{ref_txt.capitalize()} em outros índices</p>'
         f'<p class="pills">{mesmo_mes}</p>' if mesmo_mes else "")
        + bloco_meses(key, nome, todas_paginas, "../", slug_atual=slug, completo=False)
    )

    neg = " neg" if ac < 0 else ""
    aviso_neg = ("<p class='mut'>Acumulado negativo: o efeito depende do contrato. Há contratos que aplicam "
                 "a redução e outros que preveem apenas a manutenção do valor. Verifique a cláusula do seu "
                 "contrato.</p>" if ac < 0 else "")

    html = head(title, desc, url, jsonld_script(faq), crumb) + f"""
<!-- conteudo:inicio -->
<article>
<header>
<h1>{nome} de {ref_txt}: acumulado em 12 meses e reajuste</h1>
<p class="resposta">O {nome} de <time datetime="{mes_iso(ref)}">{ref_txt}</time> variou
<strong>{fmt_num(mensal)}%</strong> no mês. Nos 12 meses de <time datetime="{mes_iso(ini)}">{ini_txt}</time>
a <time datetime="{mes_iso(ref)}">{ref_txt}</time>, acumulou <strong>{fmt_num(ac)}%</strong>, o que corresponde
ao fator de reajuste <strong>{fator_txt(fator)}</strong>.</p>
{vizinhos}
</header>
<div class="card">
<p class="mut">{nome} acumulado 12 meses (até {ref_txt})</p>
<p class="big{neg}">{fmt_num(ac)}%</p>
<p>Fator de reajuste: <strong>{fator_txt(fator)}</strong> · Exemplo: aluguel de R$ 2.000,00 → <strong>R$ {fmt_num(exemplo)}</strong></p>
{aviso_neg}
<p class="mut">Índice tipicamente usado em {info['uso']}.</p>
</div>
{leitura}

<div class="card" id="calcule">
<h2>Calcule o seu reajuste</h2>
<p class="mut conferencia" data-demo-conferencia role="status" hidden></p>
<form id="calc-form" data-demonstrativo data-chave="{key}" data-ref="{mes_iso(ref)}" data-indice="{nome}"
 data-produtor="{fonte['produtor']['sigla']}" data-codigo="{info['codigo']}" data-fator="{fator!r}" data-base="../../">
<label for="valor">Valor atual do contrato (R$)</label>
<input id="valor" type="text" inputmode="decimal" autocomplete="off" placeholder="2.000,00"/>
<button type="submit">Calcular reajuste</button>
</form>
<p class="res" id="res" data-demo-res aria-live="polite"></p>
<button type="button" class="copiar-demo" data-demo-copiar hidden>Copiar demonstrativo</button>
<p><a class="pill" data-demo-comparar hidden href="../evolucao/">Comparar com outro índice</a>
<a class="pill" href="../evolucao/?indice={key}&amp;inicio={mes_iso(ini)}&amp;regra=1">Ver evolução desde o início do contrato</a></p>
<p class="mut" data-demo-status role="status" aria-live="polite"></p>
<textarea class="demo-texto" data-demo-texto rows="9" readonly hidden aria-label="Texto do demonstrativo"></textarea>
<p class="mut">O demonstrativo traz o link desta página com a versão dos dados, sem o valor do contrato: quem
recebe digita o valor e confere os centavos.</p>
<p class="mut">Precisa atualizar um valor entre duas datas quaisquer? Use a
<a href="../../correcao/{key}/">correção monetária pelo {nome}</a>.</p>
</div>

<section class="card" aria-labelledby="ficha-t">
<h2 id="ficha-t">Ficha técnica</h2>
<dl class="ficha">
<dt>Indicador</dt><dd>{nome} ({fonte['nome_completo']})</dd>
<dt>Produzido por</dt><dd><a href="{fonte['produtor_url']}">{fonte['produtor']['nome']}</a></dd>
<dt>Obtido em</dt><dd>Banco Central do Brasil, SGS, <a href="{sgs_api_url(info['codigo'])}">série {info['codigo']}</a></dd>
<dt>Competência</dt><dd><time datetime="{mes_iso(ref)}">{ref_txt}</time></dd>
<dt>Variação no mês</dt><dd>{fmt_num(mensal)}%</dd>
<dt>Acumulado em 12 meses</dt><dd>{fmt_num(ac)}% ({ini_txt} a {ref_txt})</dd>
<dt>Unidade</dt><dd>{UNIDADE_MENSAL}; o acumulado e o fator são calculados pelo Observatório</dd>
<dt>Critério de acumulação</dt><dd>Composto: produto de (1 + variação mensal ÷ 100) nos 12 meses, menos 1. Pode diferir em centésimos do acumulado divulgado {fonte['produtor']['pelo']}; veja <a href="../../guias/como-calcular-acumulado/">como o acumulado é calculado</a></dd>
<dt>Data de divulgação</dt><dd>Não registrada pelo Observatório; consulte o calendário {fonte['produtor']['do']}</dd>
</dl>
</section>

<section class="card" aria-labelledby="memoria-t">
<h2 id="memoria-t">Memória de cálculo (12 meses)</h2>
<table><caption>Variação mensal do {nome} de {ini_txt} a {ref_txt} e acumulado composto</caption>
<thead><tr><th scope="col">Mês</th><th scope="col">{nome} mensal</th></tr></thead>
<tbody>{linhas}</tbody>
<tfoot><tr><th scope="row">Acumulado composto</th><th>{fmt_num(ac)}%</th></tr></tfoot></table>
<p class="mut">Acumulado = produto de (1 + variação mensal), não a soma simples. Dados: {produtor}, via SGS/BACEN, série {info['codigo']}.</p>
</section>

<section class="card faq" aria-labelledby="faq-t">
<h2 id="faq-t">Perguntas e respostas</h2>
{faq_html}
</section>
</article>
<!-- conteudo:fim -->
<!-- anuncio:reajuste-mes:inicio --><!-- anuncio:reajuste-mes:fim -->
{email_block()}
<div class="card"><h2>Outros índices e meses</h2>{outros}</div>
<script src="../../demonstrativo.js"></script>
""" + FOOTER
    return f"reajuste/{slug}/index.html", com_acordeao(html)


def _mapa_meses_js(paginas: dict) -> str:
    """{indice: {ano: [meses...]}} para o seletor 'vá direto ao mês'."""
    mapa: dict[str, dict[str, list[int]]] = {}
    for _, p in paginas.items():
        mapa.setdefault(p["key"], {}).setdefault(str(p["dt"].year), []).append(p["dt"].month)
    for k in mapa:
        for a in mapa[k]:
            mapa[k][a] = sorted(mapa[k][a])
    return json.dumps(mapa, ensure_ascii=False, sort_keys=True)


def _destinos_js(paginas: dict) -> str:
    """{chave do seletor: destino} para o seletor 'vá direto ao mês'.

    A chave é a mesma que o script monta nas opções (índice-mês-ano) e o
    destino é o caminho da página do mês, emitido aqui a partir do catálogo:
    quem navega é o valor deste mapa, nunca o texto do seletor.
    """
    destinos: dict[str, str] = {}
    for _, p in paginas.items():
        chave = f"{p['key']}-{MESES[p['dt'].month - 1]}-{p['dt'].year}"
        destinos[chave] = chave + "/"
    return json.dumps(destinos, ensure_ascii=False, sort_keys=True)


def build_hub(paginas: dict, resumo: dict) -> str:
    url = f"{BASE_URL}/reajuste/"
    # Título dinâmico pelo mês de aniversário corrente: quem reajusta neste mês
    # usa o acumulado até o mês anterior, que é a referência mais recente dos
    # índices. É como a busca acontece e como os concorrentes intitulam.
    refs = [r["dt"] for r in resumo.values() if r.get("dt")]
    aniversario = _vizinho(max(refs), 1) if refs else None
    if aniversario:
        title = (f"Reajuste de aluguel em {mes_ano(aniversario)} | Observatório de Taxas")
        partes = []
        for key in ("igpm", "ipca"):
            r = resumo.get(key)
            if r:
                partes.append(f"{fmt_num(r['ac'])}% pelo {INDICES[key]['nome']} "
                              f"(12 meses até {r['refTxt']})")
        desc = (f"Contrato com aniversário em {mes_ano(aniversario)}: reajuste de "
                + " e ".join(partes)
                + ". Calcule o novo aluguel ou contrato com acumulado de 12 meses, memória de cálculo e "
                  "dados oficiais do IBGE e da FGV obtidos no SGS do Banco Central.")
    else:
        title = "Calculadora de reajuste de contrato: IPCA, IGP-M, INPC e IGP-DI"
        desc = ("Calcule o reajuste anual do seu aluguel ou contrato pelo IPCA, IGP-M, INPC ou IGP-DI, "
                "com acumulado de 12 meses, memória de cálculo e dados oficiais do IBGE e da FGV obtidos no SGS do Banco Central.")

    opcoes_indice = "".join(
        f'<option value="{key}">{info["nome"]}</option>' for key, info in INDICES.items()
    )
    seletor = f"""
<div class="card">
<h2>Vá direto ao mês do seu contrato</h2>
<p class="mut">Escolha o índice e o mês de aniversário do contrato: a página do mês traz
o acumulado de 12 meses, o fator e a calculadora daquela referência.</p>
<form class="ir-form" id="ir-form">
<div><label for="ir-indice">Índice</label><select id="ir-indice">{opcoes_indice}</select></div>
<div><label for="ir-mes">Mês do reajuste</label><select id="ir-mes"></select></div>
<button type="submit">Abrir o mês</button>
</form>
</div>"""

    cards = ""
    for key, info in INDICES.items():
        r = resumo.get(key)
        if not r:
            continue
        neg = " neg" if r["ac"] < 0 else ""
        cards += f"""
<div class="card">
<h2>{info["nome"]}</h2>
<p class="mut">Usado em {info["uso"]}.</p>
<a class="destaque" href="{r["slug"]}/">
<span class="d-num{neg}">{fmt_num(r["ac"])}%</span>
<span class="d-leg">acumulado de 12 meses até {r["refTxt"]} · abrir cálculo completo →</span>
</a>
{bloco_meses(key, info["nome"], paginas)}
</div>"""

    crumb, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Reajuste de contratos", url),
    ])
    ld = jsonld_script({"@context": "https://schema.org", **crumb_ld})
    produtores = "".join(
        f'<li><strong>{info["nome"]}</strong> ({FONTES[info["codigo"]]["nome_completo"]}): produzido '
        f'{FONTES[info["codigo"]]["produtor"]["pelo"].split()[0]} '
        f'<a href="{FONTES[info["codigo"]]["produtor_url"]}">{FONTES[info["codigo"]]["produtor"]["sigla"]}</a>, '
        f'série {info["codigo"]} do SGS.</li>'
        for info in INDICES.values()
    )
    qual_indice = f"""
<section class="card" aria-labelledby="qual-t">
<h2 id="qual-t">Qual índice usar no reajuste do aluguel?</h2>
<p>O índice é o que o contrato definir: nenhuma lei fixa um índice obrigatório para o reajuste do
aluguel. A Lei do Inquilinato (Lei 8.245/1991, art. 17) deixa livre a convenção do aluguel, mas proíbe
vinculá-lo à variação cambial ou ao salário mínimo; o art. 18 permite que as partes, de comum acordo,
fixem novo valor ou insiram e modifiquem a cláusula de reajuste. A Lei 10.192/2001 (art. 2º) considera
nula a cláusula de reajuste com periodicidade inferior a um ano.</p>
<p>Na prática, o IGP-M foi por muito tempo o índice mais adotado nesses contratos, e o IPCA, medida oficial
da inflação usada no regime de metas, aparece com frequência em contratos mais recentes. São escolhas das
partes, não exigências legais. Os dois podem divergir bastante no mesmo período, por isso vale conferir o
acumulado de cada um nas páginas acima.</p>
<p>O Banco Central não define o índice do aluguel nem calcula esses índices: ele os redistribui no SGS,
de onde o Observatório coleta os dados. Conteúdo informativo, não é orientação jurídica.</p>
<ul>{produtores}</ul>
</section>"""

    h1 = (f"Reajuste de aluguel em {mes_ano(aniversario)}" if aniversario
          else "Reajuste de contratos e aluguel")
    html = head(title, desc, url, ld, crumb) + f"""
<h1>{h1}</h1>
<p>Acumulado de 12 meses, fator de reajuste e calculadora para cada índice, mês a mês, com dados
oficiais coletados automaticamente do SGS do Banco Central e <a href="https://github.com/iosbilario/observatorio-taxas">versionados em aberto</a>.</p>
<p class="mut">Precisa corrigir um valor entre duas datas, e não reajustar um contrato?
Use a <a href="{BASE_URL}/correcao/">correção monetária</a>.</p>
<p class="mut">Quer os reajustes anuais desde o primeiro aniversário, com a memória de cada ano e a
comparação com outro índice?</p>
<p class="pills"><a class="pill" href="{BASE_URL}/reajuste/evolucao/">Ver evolução desde o início do contrato</a></p>
{seletor}
{email_block()}
{cards}
{qual_indice}
<!-- anuncio:reajuste-hub:inicio --><!-- anuncio:reajuste-hub:fim -->
<script>
"use strict";
(function () {{
  var MESES = {json.dumps(MESES, ensure_ascii=False)};
  var PAG = {_mapa_meses_js(paginas)};
  var selI = document.getElementById("ir-indice");
  var selM = document.getElementById("ir-mes");
  // Mapa canônico chave -> destino, emitido pelo gerador a partir do
  // catálogo (só combinações de índice, mês e ano com página gerada).
  // O envio navega pro valor do mapa, nunca pro texto do seletor.
  var DESTINOS = {_destinos_js(paginas)};
  function popula() {{
    var anos = PAG[selI.value] || {{}};
    selM.innerHTML = "";
    Object.keys(anos).sort().reverse().forEach(function (ano) {{
      anos[ano].slice().reverse().forEach(function (m) {{
        var o = document.createElement("option");
        o.value = selI.value + "-" + MESES[m - 1] + "-" + ano;
        o.textContent = MESES[m - 1] + " de " + ano;
        selM.appendChild(o);
      }});
    }});
  }}
  selI.addEventListener("change", popula);
  document.getElementById("ir-form").addEventListener("submit", function (ev) {{
    ev.preventDefault();
    var destino = DESTINOS[selM.value];
    if (destino) window.location.href = destino;
  }});
  popula();
}})();
</script>
""" + FOOTER
    return html


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1ª passada: descobrir todas as janelas de 12 meses disponíveis por índice.
    janelas: dict[str, list[list[dict]]] = {}
    paginas: dict[str, dict] = {}  # slug -> {nome, ref} p/ cross-links
    for key, info in INDICES.items():
        hist = load_history(info["codigo"])
        janelas[key] = []
        for fim in range(11, len(hist)):
            j = hist[fim - 11 : fim + 1]
            janelas[key].append(j)
            ref = j[-1]["dt"]
            paginas[f"{key}-{slug_mes(ref)}"] = {
                "nome": info["nome"], "ref": mes_ano(ref), "key": key, "dt": ref,
            }

    # Resumo do mês mais recente de cada índice, para o destaque do hub.
    resumo: dict[str, dict] = {}
    for key, info in INDICES.items():
        if janelas[key]:
            j = janelas[key][-1]
            ac = acumulado(j)
            ref = j[-1]["dt"]
            resumo[key] = {"slug": f"{key}-{slug_mes(ref)}", "ac": ac, "dt": ref,
                           "fator": 1.0 + ac / 100.0, "refTxt": mes_ano(ref)}

    # 2ª passada: gerar páginas.
    ctx = montar_contexto(janelas)
    paths: list[str] = []
    for key, info in INDICES.items():
        for j in janelas[key]:
            rel, html = build_month_page(key, info, j, paginas, ctx)
            out = DOCS_DIR / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(html, encoding="utf-8")
            paths.append(rel)

    (OUT_DIR / "index.html").write_text(build_hub(paginas, resumo), encoding="utf-8")
    # O sitemap é escrito só por render_index.py (único dono, com lastmod
    # por conteúdo), que roda depois deste script no workflow.
    print(f"Geradas {len(paths)} páginas de reajuste + hub.")


if __name__ == "__main__":
    main()
