"""
build_correcao.py — Gerador de calculadora de correção monetária entre datas.

Lê os históricos mensais já coletados por fetch.py (data/<codigo>_history.json)
e gera, em docs/correcao/, uma calculadora estática que corrige um valor entre
DUAS datas quaisquer (não apenas a janela fixa de 12 meses da reajuste), por
índice de inflação:

  - hub docs/correcao/index.html (escolhe índice + mês inicial + mês final);
  - uma página por índice (docs/correcao/<indice>/) com a calculadora já
    pré-filtrada, explicação de uso e FAQ (JSON-LD) para SEO;
  - docs/embed-correcao.html: a versão incorporável da calculadora, página
    enxuta (sem menu, sem rodapé e SEM a trava anti-frame das demais), para
    parceiros embutirem por iframe, no padrão do docs/embed.html do gráfico
    (parâmetros ?indice= e ?tema=, CSP própria, marca e fonte dos dados);
  - fator de correção, percentual acumulado e memória do período;
  - links cruzados com as páginas de reajuste;
  - perguntas e respostas visíveis (mesmo texto do FAQPage) e BreadcrumbList.

A série mensal completa de cada índice é embutida no HTML (poucos KB), então a
página é 100% estática e não faz fetch. Idempotente, só stdlib.

O sitemap é escrito só por render_index.py, que roda depois deste script no
workflow.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import yaml

from build_pages import FAVICON, WEBSITE_ID, aplica_fator, fator_txt, jsonld_script, migalhas
from fontes import FONTES, LINHA_PROCEDENCIA

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yml"
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
OUT_DIR = DOCS_DIR / "correcao"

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

# Índices de inflação usados em correção monetária / atualização de valores.
INDICES = {
    "ipca": {"codigo": 433, "nome": "IPCA",
             "uso": "atualização de valores em geral, condenações judiciais recentes e contratos de serviços"},
    "igpm": {"codigo": 189, "nome": "IGP-M",
             "uso": "contratos de aluguel e reajustes atrelados ao índice do mercado imobiliário"},
    "inpc": {"codigo": 188, "nome": "INPC",
             "uso": "correção de salários, pensões e benefícios ligados à renda das famílias"},
    "igpdi": {"codigo": 190, "nome": "IGP-DI",
              "uso": "contratos públicos, de fornecimento e correções administrativas"},
}

MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]

# Identidade visual do site: sala-cofre (#0E1210), papel-moeda (#E9E6DC), carimbo
# dourado (#D9B54A); Fraunces (serifa de display), Archivo (texto), IBM Plex Mono
# (rótulos). Mesmos tokens de docs/index.html — esta página é uma extensão da
# landing, não um painel à parte. (Idêntico ao de build_pages.py.)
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
.faq h3{font-family:"Fraunces",Georgia,serif;font-weight:600;font-size:1rem;margin:1rem 0 .3rem}
.faq p{margin:0 0 .4rem;color:var(--papel-70)}
"""


def faq_ld(url: str, title: str, crumb_ld: dict, perguntas: list[tuple[str, str]]) -> str:
    """FAQPage com o MESMO texto que vai para a seção visível."""
    return jsonld_script({
        "@context": "https://schema.org", "@type": "FAQPage",
        "url": url, "name": title, "inLanguage": "pt-BR",
        "isPartOf": {"@id": WEBSITE_ID},
        "breadcrumb": crumb_ld,
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in perguntas
        ],
    })


def acordeao_html(perguntas: list[tuple[str, str]]) -> str:
    """Itens do acordeão de perguntas no contrato da família Accordion do
    Refy Design (especificação lida pelo MCP do Refy, @refy-design/web
    1.43.0): título em <button> com aria-expanded, painel em role="region"
    ligado por aria-controls/aria-labelledby, variante `plain` dentro do
    cartão (sem caixa própria, só divisórias) e tipo `multiple` com o
    primeiro item aberto, como a família orienta para partes que se
    comparam e para abrir o item mais lido de saída. Sem JavaScript,
    todos os painéis nascem visíveis e os botões com aria-expanded="true",
    que é o estado estático verdadeiro; o docs/acordeao.js aplica o
    estado inicial e o teclado (setas, Home/End, Enter/Espaço pelo clique
    nativo do botão). O estilo mora em docs/acordeao.css. Pergunta e
    resposta são o MESMO texto do FAQPage (faq_ld), sem mudar uma letra.
    """
    itens = []
    for i, (q, a) in enumerate(perguntas, 1):
        itens.append(
            f'<div class="acordeao-item">'
            f'<h3 class="acordeao-titulo"><button type="button" class="acordeao-botao" '
            f'id="faq-b{i}" aria-expanded="true" aria-controls="faq-p{i}">{q}'
            f'<span class="acordeao-icone" aria-hidden="true"></span></button></h3>'
            f'<div class="acordeao-painel" id="faq-p{i}" role="region" '
            f'aria-labelledby="faq-b{i}"><p>{a}</p></div>'
            f"</div>")
    return f'<div class="acordeao" data-acordeao>{"".join(itens)}</div>'


def faq_html(perguntas: list[tuple[str, str]]) -> str:
    return (f'<section class="card faq" aria-labelledby="faq-t"><h2 id="faq-t">Perguntas e respostas</h2>'
            f"{acordeao_html(perguntas)}</section>")


def com_vazio(html: str) -> str:
    """Liga docs/vazio.css (EmptyState do Refy, Mapa 2, item 4) numa
    página que usa o padrão .vazio: folha própria, ligada só onde o
    estado vazio existe, como a do acordeão."""
    if "vazio.css" in html:
        return html
    return html.replace("</head>", '<link rel="stylesheet" href="/vazio.css"/>\n</head>', 1)


def com_acordeao(html: str) -> str:
    """Liga docs/acordeao.css e docs/acordeao.js (defer) numa página que
    usa faq_html/acordeao_html: folha e script próprios, ligados só onde
    há acordeão, como citacao.css (PR #302) e serie.css (PR #306), para
    não mudar o hash de cache das páginas sem perguntas. Idempotente."""
    if "acordeao.css" in html:
        return html
    return (html.replace("</head>", '<link rel="stylesheet" href="/acordeao.css"/>\n</head>', 1)
                .replace("</body>", '<script src="/acordeao.js?v=1" defer></script>\n</body>', 1))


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


def fmt_num(v: float, dec: int = 2) -> str:
    return f"{v:,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def mes_ano(dt: datetime) -> str:
    return f"{MESES[dt.month - 1]} de {dt.year}"


def fator_periodo(pts: list[dict], i0: int, i1: int) -> float:
    """Fator de correção aplicando as variações dos meses (i0+1 .. i1)."""
    fator = 1.0
    for k in range(i0 + 1, i1 + 1):
        fator *= 1.0 + pts[k]["valor"] / 100.0
    return fator


def serie_js(pts: list[dict]) -> list[dict]:
    """Série compacta embutida no HTML: rótulo + variação mensal."""
    return [{"label": mes_ano(p["dt"]).capitalize(), "v": p["valor"]} for p in pts]


def head(title: str, desc: str, canonical: str, jsonld: str = "", crumb: str = "") -> str:
    crumb = crumb or (f'<nav class="crumb" aria-label="Você está em"><a href="{BASE_URL}/">Observatório de Taxas</a> › '
                      f'<a href="{BASE_URL}/correcao/">Correção monetária</a></nav>')
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'self'; object-src 'none'; img-src 'self' data: https://observatoriotaxas.goatcounter.com; style-src 'self' 'unsafe-inline'; font-src 'self'; script-src 'self' 'unsafe-inline' https://gc.zgo.at; connect-src 'self' https://observatoriotaxas.goatcounter.com"/>
<meta name="referrer" content="strict-origin-when-cross-origin"/>
<script>if (top !== self) {{ try {{ top.location = self.location; }} catch (e) {{ document.documentElement.style.display = "none"; }} }}</script>
<title>{title}</title>
<meta name="description" content="{desc}"/>
<meta name="robots" content="index, follow"/>
<meta name="theme-color" content="#0E1210"/>
<link rel="canonical" href="{canonical}"/>
{FAVICON}
<meta property="og:type" content="website"/>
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
convenção de correção previstos no seu contrato ou decisão.
</footer>
</div></body></html>
"""


# JavaScript da calculadora. Placeholders __SERIES_JSON__ / __DEFAULT_KEY__ são
# substituídos por texto (evita colisão com o '%' literal do JS).
CALC_JS = """
<script src="__PREFIXO__demonstrativo.js"></script>
<script>
const SERIES = __SERIES_JSON__;
const DEFAULT_KEY = __DEFAULT_KEY__;
function opt(sel,i,txt){var o=document.createElement('option');o.value=i;o.textContent=txt;sel.appendChild(o);}
function fillMeses(){
  var key = idxKey();
  var pts = SERIES[key].pts;
  var de = document.getElementById('de'), ate = document.getElementById('ate');
  var deVal = de.value, ateVal = ate.value;
  de.innerHTML=''; ate.innerHTML='';
  for(var i=0;i<pts.length;i++){opt(de,i,pts[i].label);opt(ate,i,pts[i].label);}
  // padrões: de = 12 meses antes do fim; ate = último mês disponível
  var last = pts.length-1, start = Math.max(0,last-12);
  de.value = (deVal!==''&&deVal<pts.length)?deVal:start;
  ate.value = (ateVal!==''&&ateVal<pts.length)?ateVal:last;
}
function idxKey(){
  var s=document.getElementById('indice');
  return s?s.value:DEFAULT_KEY;
}
function calc(){
  var key=idxKey(), pts=SERIES[key].pts;
  var i0=parseInt(document.getElementById('de').value,10);
  var i1=parseInt(document.getElementById('ate').value,10);
  // Mesmo leitor estrito das páginas de reajuste (docs/demonstrativo.js):
  // 1.000.000,00, 1000000 e 1000.50 são lidos certo; texto sobrando é recusado.
  var v=ObsDemo.parseValor(document.getElementById('valor').value);
  var res=document.getElementById('res');
  if(v===null){res.textContent=__TXT_VALOR__+ObsDemo.brl(ObsDemo.VALOR_MAX)+__TXT_VALOR2__;return;}
  if(i1<=i0){res.textContent=__TXT_MES__;return;}
  var fator=1.0;
  for(var k=i0+1;k<=i1;k++){fator*=1+pts[k].v/100;}
  // Mesma regra de docs/demonstrativo.js: fator com 10 casas e a conta feita
  // com o fator exibido, em centavos inteiros, meio centavo para cima.
  var fInt=BigInt(Math.round(fator*1e10)), esc=BigInt(1e10);
  var novo=Number((BigInt(Math.round(v*100))*fInt+esc/BigInt(2))/esc)/100, ac=(fator-1)*100;
  var f6=(Number(fInt)/1e10).toLocaleString(__LOCALE__,{minimumFractionDigits:10,maximumFractionDigits:10});
  res.innerHTML=__TXT_RESULTADO__+novo.toLocaleString(__LOCALE__,{minimumFractionDigits:2,maximumFractionDigits:2})+'</strong>'
    +'<br><span class="mut">'+SERIES[key].nome+__TXT_ACUMULADO__+ac.toLocaleString(__LOCALE__,{minimumFractionDigits:2,maximumFractionDigits:2})+'%'
    +__TXT_FATOR__+f6+__TXT_DE__+pts[i0].label+__TXT_ATE__+pts[i1].label+'</span>';
}
document.addEventListener('DOMContentLoaded',function(){
  fillMeses();
  document.getElementById('calc-form').addEventListener('submit',function(ev){ev.preventDefault();calc();});
  var is=document.getElementById('indice');
  if(is){is.addEventListener('change',fillMeses);}
});
</script>
"""


CALC_TXT = {
    "pt": dict(locale="pt-BR", valor="Informe um valor entre R$ 0,01 e ",
               valor2=", como 1.000,00 ou 1000.",
               mes="O mês final deve ser posterior ao inicial.",
               resultado="Valor corrigido: <strong>R$ ",
               acumulado=" acumulado no período: ",
               fator=" · fator ", de=" · de ", ate=" a "),
    "en": dict(locale="en-US", valor="Enter an amount between BRL 0.01 and ",
               valor2=", such as 1,000.00 or 1000.",
               mes="The final month must be after the initial month.",
               resultado="Adjusted amount: <strong>BRL ",
               acumulado=" accumulated over the period: ",
               fator=" · factor ", de=" · from ", ate=" to "),
}


def calc_js(series_json: str, default_key: str, prefixo: str, lang: str = "pt") -> str:
    """JS da calculadora de correção, mesmo código nos dois idiomas."""
    t = CALC_TXT[lang]
    return (CALC_JS.replace("__SERIES_JSON__", series_json)
            .replace("__DEFAULT_KEY__", json.dumps(default_key))
            .replace("__PREFIXO__", prefixo)
            .replace("__LOCALE__", json.dumps(t["locale"]))
            .replace("__TXT_VALOR2__", json.dumps(t["valor2"]))
            .replace("__TXT_VALOR__", json.dumps(t["valor"]))
            .replace("__TXT_MES__", json.dumps(t["mes"]))
            .replace("__TXT_RESULTADO__", json.dumps(t["resultado"]))
            .replace("__TXT_ACUMULADO__", json.dumps(t["acumulado"]))
            .replace("__TXT_FATOR__", json.dumps(t["fator"]))
            .replace("__TXT_DE__", json.dumps(t["de"]))
            .replace("__TXT_ATE__", json.dumps(t["ate"])))


def calc_card(default_key: str, com_seletor: bool) -> str:
    seletor = ""
    if com_seletor:
        opts = "".join(
            f'<option value="{k}">{info["nome"]}</option>' for k, info in INDICES.items()
        )
        seletor = f'<label for="indice">Índice</label><select id="indice">{opts}</select>'
    return f"""
<div class="card">
<h2>Calcule a correção</h2>
<form id="calc-form">
{seletor}
<label for="valor">Valor a corrigir (R$)</label>
<input id="valor" type="text" inputmode="decimal" placeholder="1.000,00"/>
<div class="grid">
<div><label for="de">Do mês</label><select id="de"></select></div>
<div><label for="ate">Até o mês</label><select id="ate"></select></div>
</div>
<button type="submit">Corrigir valor</button>
</form>
<p class="res" id="res" aria-live="polite"></p>
<p class="mut">A correção aplica, de forma composta, a variação mensal do índice dos meses posteriores ao inicial até o final.</p>
</div>"""


# ---------------------------------------------------------------------------
# Embed da calculadora (docs/embed-correcao.html)
#
# As páginas de /correcao/ são páginas completas do site: têm menu, rodapé e
# a trava anti-frame do head(). Um parceiro não consegue embuti-las — e a
# 99Contratos pediu justamente a calculadora dentro da plataforma dela
# (19/12/2026). Esta página é o produto de incorporação da calculadora, no
# mesmo padrão do embed do gráfico (docs/embed.html): enxuta, sem chrome do
# site, sem trava anti-frame, CSP própria sem frame-ancestors, fontes de
# sistema (a tipografia da marca vive no site, não no iframe de terceiros).
#
# Parâmetros: ?indice=ipca|igpm|inpc|igpdi (padrão igpm, o caso dos
# comunicados de reajuste de aluguel) e ?tema=claro|escuro (padrão escuro,
# como no embed do gráfico). O cálculo é o MESMO da calculadora do site:
# reaproveita calc_js()/CALC_JS com as quatro séries embutidas.
# ---------------------------------------------------------------------------

# Contraste conferido por teste (tests/test_embed_correcao.py), na régua da
# auditoria de acessibilidade de 19/12/2026: texto >= 4,5:1 (WCAG 1.4.3) e
# borda que identifica campo >= 3:1 contra fundo e campo (WCAG 1.4.11, o
# mesmo G2 corrigido no site: #62636A no escuro e #8E8E94 no claro).
EMBED_CSS = """
  :root {
    --bg: #0E1210; --tx: #E9E6DC; --mut: rgba(233,230,220,.55);
    --campo: #131416; --linha: #62636A;
    --foco: #D9B54A; --destaque: #D9B54A;
    --plaq-bg: rgba(233,230,220,.08);
  }
  body.claro {
    --bg: #FFFFFF; --tx: #1A1A1A; --mut: rgba(26,26,26,.66); /* 5,6:1 (WCAG AA) */
    --campo: #FFFFFF; --linha: #8E8E94;
    --foco: #8A6D1F; --destaque: #8A6D1F;
    --plaq-bg: rgba(26,26,26,.06);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; }
  body {
    background: var(--bg); color: var(--tx);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    padding: 12px 14px 10px; -webkit-font-smoothing: antialiased; line-height: 1.45;
  }
  :focus-visible { outline: 2px solid var(--foco); outline-offset: 1px; }
  .titulo { font-size: 15px; font-weight: 700; letter-spacing: -.01em; margin: 0 0 4px; line-height: 1.3; }
  label {
    display: block; margin: 10px 0 4px; font-size: 11px; font-weight: 600;
    letter-spacing: .08em; text-transform: uppercase; color: var(--mut);
  }
  input, select {
    background: var(--campo); border: 1px solid var(--linha); border-radius: 8px;
    color: var(--tx); padding: .55rem .6rem; font: inherit; font-size: 15px; width: 100%;
  }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  @media (max-width: 360px) { .grid { grid-template-columns: 1fr; } }
  button {
    background: #D9B54A; color: #0E1210; border: 0; border-radius: 8px;
    padding: .7rem 1rem; font: inherit; font-size: 15px; font-weight: 700;
    cursor: pointer; margin-top: 14px; width: 100%; transition: filter .15s;
  }
  button:hover { filter: brightness(1.06); }
  button:focus-visible { outline: 2px solid var(--foco); outline-offset: 2px; }
  .res { margin: 12px 0 0; font-size: 15px; min-height: 1.45em; }
  .res strong { color: var(--destaque); font-size: 19px; }
  .res .mut { color: var(--mut); font-size: 12.5px; }
  .foot { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-top: 10px; }
  .fonte { font-size: 10px; color: var(--mut); }
  /* A plaquinha: assinatura do produto, sempre visível (como no embed do gráfico). */
  .plaq {
    font-size: 10px; font-weight: 600; letter-spacing: .02em; text-decoration: none; color: var(--tx);
    background: var(--plaq-bg); border: 1px solid var(--linha); border-radius: 999px; padding: 3px 9px;
    white-space: nowrap; opacity: .9;
  }
  .plaq:hover { opacity: 1; }
  .plaq strong { font-weight: 700; }
  .nojs { padding: 16px; text-align: center; color: var(--mut); font-size: 13px; }
  .nojs a { color: inherit; }
"""

# Parâmetros da URL (?tema= e ?indice=) e a linha de fonte por índice.
# Registrado ANTES do script da calculadora para o DOMContentLoaded dele já
# encontrar o índice escolhido selecionado (a ordem de registro decide a
# ordem de execução dos ouvintes do mesmo evento).
EMBED_JS_PARAM = """
<script>
"use strict";
(function () {
  var qs = new URLSearchParams(location.search);
  var FONTES = __FONTES_JSON__;
  if (qs.get("tema") === "claro") document.body.classList.add("claro");
  function fonte(key) {
    var el = document.getElementById("fonte");
    if (el && FONTES[key]) el.textContent = "Fonte: " + FONTES[key] + ", via SGS/Banco Central do Brasil";
  }
  document.addEventListener("DOMContentLoaded", function () {
    var sel = document.getElementById("indice");
    if (!sel) return;
    var quer = qs.get("indice");
    if (quer && FONTES[quer]) sel.value = quer;
    fonte(sel.value);
    sel.addEventListener("change", function () { fonte(sel.value); });
  });
})();
</script>
"""


def build_embed(series_all: dict) -> str:
    """docs/embed-correcao.html: a calculadora enxuta para iframe de parceiro."""
    chaves = [k for k in INDICES if k in series_all]
    fontes = {k: FONTES[INDICES[k]["codigo"]]["produtor"]["sigla"] for k in chaves}
    opts = "".join(
        f'<option value="{k}"{" selected" if k == "igpm" else ""}>{INDICES[k]["nome"]}</option>'
        for k in chaves
    )
    js = calc_js(json.dumps(
        {k: {"nome": series_all[k]["nome"], "pts": series_all[k]["pts"]} for k in chaves},
        ensure_ascii=False), "igpm", "")
    params = EMBED_JS_PARAM.replace("__FONTES_JSON__", json.dumps(fontes, ensure_ascii=False))
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, follow" />

<!-- Segurança: SEM frame-ancestors e SEM guard anti-frame — ser embutível é o
     produto desta página, como no embed.html do gráfico. O CSP abaixo só
     tranca o resto (self + inline próprio, que o csp_hashes.py troca por
     hashes no pipeline). -->
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'self'; object-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'" />
<meta name="referrer" content="strict-origin-when-cross-origin" />

<title>Calculadora de correção monetária — Observatório de Taxas</title>
<style>{EMBED_CSS}</style>
</head>
<body>
  <p class="titulo">Calculadora de correção monetária</p>
  <form id="calc-form">
    <label for="indice">Índice</label>
    <select id="indice">{opts}</select>
    <label for="valor">Valor a corrigir (R$)</label>
    <input id="valor" type="text" inputmode="decimal" placeholder="1.000,00" />
    <div class="grid">
      <div><label for="de">Do mês</label><select id="de"></select></div>
      <div><label for="ate">Até o mês</label><select id="ate"></select></div>
    </div>
    <button type="submit">Corrigir valor</button>
  </form>
  <p class="res" id="res" aria-live="polite"></p>
  <div class="foot">
    <span class="fonte" id="fonte">Fonte: SGS/Banco Central do Brasil</span>
    <a class="plaq" href="https://observatoriodetaxas.tec.br/correcao/" target="_blank" rel="noopener noreferrer">dados: <strong>Observatório de Taxas</strong></a>
  </div>

  <noscript>
    <div class="nojs">
      Calculadora de correção monetária do Observatório de Taxas.<br />
      Ative o JavaScript ou use em
      <a href="https://observatoriodetaxas.tec.br/correcao/" target="_blank" rel="noopener noreferrer">observatoriodetaxas.tec.br/correcao</a>.
    </div>
  </noscript>
{params}
{js}
</body>
</html>
"""


def build_index_page(key: str, info: dict, pts: list[dict]) -> tuple[str, str]:
    slug = key
    url = f"{BASE_URL}/correcao/{slug}/"
    nome = info["nome"]
    fonte = FONTES[info["codigo"]]

    last = len(pts) - 1
    start = max(0, last - 12)
    fator = fator_periodo(pts, start, last)
    ac = (fator - 1.0) * 100.0
    ref_ini, ref_fim = mes_ano(pts[start]["dt"]), mes_ano(pts[last]["dt"])
    exemplo = aplica_fator(1000.0, fator)

    title = f"Correção monetária pelo {nome}: atualize valores entre datas"
    desc = (f"Calculadora de correção monetária pelo {nome}: atualize um valor entre duas datas com "
            f"o índice {fonte['produtor']['do']}, obtido no SGS do Banco Central. Nos 12 meses até {ref_fim}, "
            f"o {nome} acumulou {fmt_num(ac)}% (fator {fator_txt(fator)}).")

    perguntas = [
        (f"Como corrigir um valor pelo {nome} entre duas datas?",
         f"Multiplique o valor pelo fator de correção do período, que é o produto composto das variações "
         f"mensais do {nome} dos meses posteriores ao mês inicial até o mês final: fator = (1 + i₁ ÷ 100) × "
         f"(1 + i₂ ÷ 100) × … × (1 + iₙ ÷ 100). A calculadora acima faz a conta com a série {info['codigo']} "
         f"do SGS do Banco Central."),
        (f"Quanto o {nome} acumulou nos 12 meses até {ref_fim}?",
         f"Do mês seguinte a {ref_ini} até {ref_fim} (12 variações mensais), o {nome} acumulou "
         f"{fmt_num(ac)}% (fator {fator_txt(fator)}). Exemplo: R$ 1.000,00 corrigidos passam a "
         f"R$ {fmt_num(exemplo)}."),
        (f"Quem calcula o {nome}?",
         f"O {nome} ({fonte['nome_completo']}) é produzido {fonte['produtor']['pelo']}. O Banco Central "
         f"redistribui a série no SGS, de onde o Observatório coleta as variações mensais."),
    ]
    crumb, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Correção monetária", f"{BASE_URL}/correcao/"),
        (nome, url),
    ])
    faq = faq_ld(url, title, crumb_ld, perguntas)
    slug_reaj = f"{key}-{MESES[pts[last]['dt'].month - 1]}-{pts[last]['dt'].year}"

    js = calc_js(json.dumps({key: {"nome": nome, "pts": serie_js(pts)}}, ensure_ascii=False),
                 key, "../../")

    outros = "".join(
        f'<a class="pill" href="{BASE_URL}/correcao/{k}/">{i["nome"]}</a>'
        for k, i in INDICES.items() if k != key
    )

    html = head(title, desc, url, faq, crumb) + f"""
<h1>Correção monetária pelo {nome}</h1>
<div class="card">
<p class="mut">{nome} acumulado nos 12 meses até {ref_fim}</p>
<p class="big">{fmt_num(ac)}%</p>
<p>Fator: <strong>{fator_txt(fator)}</strong> · Exemplo: R$ 1.000,00 → <strong>R$ {fmt_num(exemplo)}</strong></p>
<p class="mut">Índice tipicamente usado em {info['uso']}. Memória de cálculo mês a mês na página do
<a href="{BASE_URL}/reajuste/{slug_reaj}/">{nome} de {ref_fim}</a>.</p>
</div>
{calc_card(key, com_seletor=False)}
{faq_html(perguntas)}
<!-- anuncio:correcao-indice:inicio --><!-- anuncio:correcao-indice:fim -->
<div class="card"><h2>Precisa reajustar um contrato de 12 meses?</h2>
<p class="mut">Para o reajuste anual fechado (aluguel, mensalidades), veja a
<a href="{BASE_URL}/reajuste/">calculadora de reajuste</a>. Esta página corrige entre datas livres.</p></div>
<div class="card"><h2>Outros índices</h2>{outros}</div>
{js}
""" + FOOTER
    return f"correcao/{slug}/index.html", com_acordeao(html)


def build_hub(series_all: dict) -> str:
    url = f"{BASE_URL}/correcao/"
    # Título dinâmico pelo mês mais recente dos índices, no mesmo padrão do
    # hub de reajuste: a busca traz o mês corrente.
    ultimos = [s["ultimo_dt"] for s in series_all.values() if s.get("ultimo_dt")]
    if ultimos:
        ref = max(ultimos)
        seguinte = datetime(ref.year + (ref.month == 12), ref.month % 12 + 1, 1)
        title = f"Correção monetária em {mes_ano(seguinte)} | Observatório de Taxas"
        desc = (f"Corrija (atualize) um valor entre duas datas pelo IPCA, IGP-M, INPC ou IGP-DI, com os índices "
                f"publicados até {mes_ano(ref)}, fator de correção, percentual acumulado e dados oficiais do "
                "IBGE e da FGV obtidos no SGS do Banco Central. Gratuito e sem cadastro.")
        h1 = f"Correção monetária em {mes_ano(seguinte)}"
    else:
        title = "Calculadora de correção monetária: IPCA, IGP-M, INPC e IGP-DI"
        desc = ("Corrija (atualize) um valor entre duas datas pelo IPCA, IGP-M, INPC ou IGP-DI, com fator de "
                "correção, percentual acumulado e dados oficiais do IBGE e da FGV obtidos no SGS do Banco Central. "
                "Gratuito e sem cadastro.")
        h1 = "Correção monetária entre datas"

    js = calc_js(json.dumps(
              {k: {"nome": s["nome"], "pts": s["pts"]} for k, s in series_all.items()},
              ensure_ascii=False),
              next(iter(INDICES)), "../")

    cards = "".join(
        f'<a class="pill" href="{BASE_URL}/correcao/{k}/">{i["nome"]}</a>' for k, i in INDICES.items()
    )

    perguntas = [
        ("O que é correção monetária?",
         "É a atualização de um valor ao longo do tempo pela variação de um índice de preços (como IPCA ou "
         "IGP-M), preservando o poder de compra entre a data original e a data atual."),
        ("Qual índice devo usar para corrigir um valor?",
         "O que estiver previsto no contrato, na lei ou na decisão aplicável. Como referência de uso: IPCA "
         "para atualização geral e muitas condenações judiciais, IGP-M em aluguéis, INPC para verbas ligadas "
         "a salário, e IGP-DI em contratos públicos e de fornecimento."),
        ("Como a calculadora faz a conta?",
         "Ela multiplica, de forma composta, (1 + variação mensal ÷ 100) de cada mês posterior ao mês inicial "
         "até o mês final, e aplica esse fator ao valor informado. As variações mensais são as publicadas pelo "
         "IBGE (IPCA, INPC) e pela FGV IBRE (IGP-M, IGP-DI), obtidas no SGS do Banco Central."),
    ]
    crumb, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Correção monetária", url),
    ])
    faq = faq_ld(url, title, crumb_ld, perguntas)

    html = head(title, desc, url, faq, crumb) + f"""
<h1>{h1}</h1>
<p>Atualize qualquer valor entre duas datas por um índice de inflação oficial, com fator de correção e
percentual acumulado. Dados coletados automaticamente do SGS do Banco Central e
<a href="https://github.com/iosbilario/observatorio-taxas">versionados em aberto</a>.</p>
{calc_card(next(iter(INDICES)), com_seletor=True)}
<div class="card"><h2>Páginas por índice</h2>{cards}</div>
{faq_html(perguntas)}
<!-- anuncio:correcao-hub:inicio --><!-- anuncio:correcao-hub:fim -->
<div class="card"><h2>Reajuste anual de contrato</h2>
<p class="mut">Para o reajuste fechado de 12 meses (aluguel, mensalidades), use a
<a href="{BASE_URL}/reajuste/">calculadora de reajuste</a>.</p></div>
{js}
""" + FOOTER
    return com_acordeao(html)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    series_all: dict = {}
    paths: list[str] = []
    for key, info in INDICES.items():
        pts = load_history(info["codigo"])
        if len(pts) < 2:
            continue
        series_all[key] = {"nome": info["nome"], "pts": serie_js(pts), "ultimo_dt": pts[-1]["dt"]}
        rel, html = build_index_page(key, info, pts)
        out = DOCS_DIR / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
        paths.append(rel)

    (OUT_DIR / "index.html").write_text(build_hub(series_all), encoding="utf-8")
    (DOCS_DIR / "embed-correcao.html").write_text(build_embed(series_all), encoding="utf-8")
    # O sitemap é escrito só por render_index.py (roda depois, no workflow).
    print(f"Geradas {len(paths)} páginas de correção + hub + embed.")


if __name__ == "__main__":
    main()
