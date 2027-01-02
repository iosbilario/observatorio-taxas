#!/usr/bin/env python3
"""
build_links.py — Página de links do Observatório (/links/).

É a página de bio própria do site, feita para abrir de dentro do app do
Instagram no celular: leve, sem JavaScript próprio, com alvos de toque
grandes e a lista de destinos em cartões de navegação.

Componentes, pelo sistema de desenho do site:

  - cada destino é um NavCard do Refy Design (família NavCard,
    @refy-design/web 1.59.0, especificação lida pelo MCP do Refy em
    02/01/2027): destino com título, uma linha de descrição e a seta de
    avanço à direita, o cartão inteiro como link. A portagem estática
    mora em site/navcard.css e só usa tokens do Refy e do Tema Vidro,
    como as demais portagens do site (callout.css, codeblock.css);
  - o slot da última notícia usa a variante de destaque da família
    (o `current` do NavCard: borda e fundo na cor primária), porque ele
    é o destino em evidência da página;
  - cada cartão usa o slot `leading` da família, com um ícone por
    destino em ICONES: jornal para a última notícia, globo para o
    Site e calculadora para as Calculadoras, em traço, e as marcas
    do Flipboard, do LinkedIn e do Kaggle (o K), em preenchimento.
    Os caminhos do Flipboard e do LinkedIn são os mesmos que o
    conjunto social do rodapé já usa (partials/rodape.html);
  - a página é limpa, sem o chrome do site: ela entra em SEM_CHROME
    de scripts/sync_nav.py, então o sincronizador não replica nela
    nem o bloco do cabeçalho (menu de navegação e controles) nem o
    bloco de links do rodapé. Ficam só o bloco próprio da página
    (marca, nome e descrição), os cartões e o rodapé próprio, com a
    linha informativa curta;
  - o cabeçalho da página usa a marca do site (o mesmo traço do header
    de navegação) e a tipografia que o tema.css entrega a todas as
    páginas (IBM Plex Serif nos títulos, Source Sans 3 no texto, via
    os nomes Fraunces e Archivo das folhas das páginas).

O que o Refy não tem para esta página, registrado aqui e no PR: não há
família de "página de links de bio" nem template dela no catálogo
(a busca devolveu NavCard, LinkCard e EntityCard como peças, sem tela
pronta), e não há slot de logotipo empilhado com nome e descrição numa
linha; o topo é a marca do próprio site, sem componente novo.

A lista fixa de destinos mora só aqui, em LINKS_FIXOS, na ordem em que
aparece na página depois do slot da notícia. Repriorizar (na temporada
do Imposto de Renda, por exemplo) é trocar a ordem desta lista. O slot
da última notícia é sempre o primeiro e nunca entra na lista fixa: ele
vem de build_noticias.ARTIGOS a cada geração, então a página nunca
aponta para uma matéria velha.

Cada destino leva UTM própria da bio: utm_source=instagram,
utm_medium=bio, utm_campaign=links e um utm_content por destino.

No build_site.py este gerador roda antes do render_index.py, para o
sitemap (que só lista URL com arquivo em disco) enxergar a página.

    python scripts/build_links.py     # gera docs/links/index.html
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

import build_dados  # noqa: E402
import build_noticias as bn  # noqa: E402

BASE_URL = "https://observatoriodetaxas.tec.br"
URL = f"{BASE_URL}/links/"
DESCRICAO = "Indicadores econômicos e preços de fontes oficiais brasileiras."
UTM_BASE = "utm_source=instagram&utm_medium=bio&utm_campaign=links"

# A lista fixa, na ordem da página (o slot da notícia vem antes dela).
# "href" interno é caminho a partir da raiz; externo é a URL completa,
# vinda da fonte que o site já usa para o mesmo destino (o rodapé, para
# LinkedIn e Flipboard; build_dados.KAGGLE_URL, para o Kaggle).
LINKS_FIXOS = [
    {"chave": "site", "titulo": "Site",
     "descricao": "O painel com os indicadores de hoje",
     "href": "/", "externo": False},
    {"chave": "calculadoras", "titulo": "Calculadoras",
     "descricao": "Ferramentas gratuitas, sem cadastro",
     "href": "/calculadoras/", "externo": False},
    {"chave": "flipboard", "titulo": "Revista no Flipboard",
     "descricao": "As notícias do Observatório na revista do Flipboard",
     "href": "https://flipboard.com/@obsdetaxas", "externo": True},
    {"chave": "linkedin", "titulo": "LinkedIn",
     "descricao": "A página do Observatório no LinkedIn",
     "href": "https://www.linkedin.com/company/observatorio-de-taxas/",
     "externo": True},
    {"chave": "kaggle", "titulo": "Dataset no Kaggle",
     "descricao": "Os dados abertos do site, com notebooks públicos",
     "href": build_dados.KAGGLE_URL, "externo": True},
]

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")

# Ícone de cada destino, no slot `leading` do NavCard. Um por chave de
# destino (a notícia usa a chave "ultima-noticia"). Traço para os
# genéricos (jornal, globo e calculadora, no mesmo desenho de traço
# dos ícones do site) e preenchimento para as marcas: os caminhos do
# Flipboard e do LinkedIn são os do conjunto social do rodapé
# (partials/rodape.html) e o do Kaggle é a letra K da marca.
_TRACO = ('fill="none" stroke="currentColor" stroke-width="2" '
          'stroke-linecap="round" stroke-linejoin="round"')
ICONES = {
    "ultima-noticia": (
        f'<svg viewBox="0 0 24 24" width="22" height="22" {_TRACO} '
        'aria-hidden="true" focusable="false"><path d="M4 22h16a2 2 0 0 0 '
        '2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-4 0V9"/><path '
        'd="M18 14h-8"/><path d="M15 18h-5"/><path d="M10 6h8v4h-8V6Z"/></svg>'),
    "site": (
        f'<svg viewBox="0 0 24 24" width="22" height="22" {_TRACO} '
        'aria-hidden="true" focusable="false"><circle cx="12" cy="12" '
        'r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 '
        '0-20"/><path d="M2 12h20"/></svg>'),
    "calculadoras": (
        f'<svg viewBox="0 0 24 24" width="22" height="22" {_TRACO} '
        'aria-hidden="true" focusable="false"><rect width="16" '
        'height="20" x="4" y="2" rx="2"/><path d="M8 6h8"/><path '
        'd="M16 14v4"/><path d="M16 10h.01"/><path d="M12 10h.01"/>'
        '<path d="M8 10h.01"/><path d="M12 14h.01"/><path d="M8 14h.01"/>'
        '<path d="M12 18h.01"/><path d="M8 18h.01"/></svg>'),
    "flipboard": (
        '<svg viewBox="0 0 24 24" width="22" height="22" '
        'fill="currentColor" aria-hidden="true" focusable="false">'
        '<path d="M0 0v24h24V0zm19.2 9.6h-4.8v4.8H9.6v4.8H4.8V4.8h14.4z"/></svg>'),
    "linkedin": (
        '<svg viewBox="0 0 24 24" width="22" height="22" '
        'fill="currentColor" aria-hidden="true" focusable="false">'
        '<path d="M20.45 20.45h-3.55v-5.57c0-1.33-.03-3.04-1.85-3.04-1.86 '
        '0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.47-.9 1.63-1.85 '
        '3.36-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 '
        '1 1 0-4.12 2.06 2.06 0 0 1 0 4.12zM7.12 20.45H3.56V9h3.56v11.45z"/></svg>'),
    "kaggle": (
        '<svg viewBox="0 0 24 24" width="22" height="22" '
        'fill="currentColor" aria-hidden="true" focusable="false">'
        '<path d="M3.5 3h3.4v6.9L13.6 3h4.1l-6.8 8.6 7.5 9.4h-4l-5.3-7.4'
        '-2.2 2.8V21H3.5z"/></svg>'),
}


def e(s: str) -> str:
    return html.escape(str(s), quote=True)


def utm(chave: str) -> str:
    return f"{UTM_BASE}&utm_content={chave}"


def com_utm(href: str, chave: str) -> str:
    sep = "&" if "?" in href else "?"
    return f"{href}{sep}{utm(chave)}"


def ultima_noticia() -> dict:
    """A matéria mais recente de build_noticias.ARTIGOS.

    ARTIGOS já vem da mais nova para a mais antiga; em empate de data,
    vale a primeira da lista, que é a ordem que o hub de notícias usa.
    """
    recente = max(a["publicado"] for a in bn.ARTIGOS)
    return next(a for a in bn.ARTIGOS if a["publicado"] == recente)


def navcard(titulo: str, descricao: str, href: str, chave: str,
            externo: bool, eyebrow: str = "", destaque: bool = False) -> str:
    """Um NavCard do Refy, na portagem estática de site/navcard.css."""
    classes = "navcard navcard-atual" if destaque else "navcard"
    alvo = ' target="_blank" rel="noopener noreferrer"' if externo else ""
    olho = (f'<span class="navcard-eyebrow">{e(eyebrow)}</span>'
            if eyebrow else "")
    icone = (f'<span class="navcard-leading" aria-hidden="true">'
             f'{ICONES[chave]}</span>')
    return (f'<li><a class="{classes}" href="{e(com_utm(href, chave))}"{alvo}>'
            f'{icone}'
            f'<span class="navcard-texto">{olho}'
            f'<span class="navcard-titulo">{e(titulo)}</span>'
            f'<span class="navcard-desc">{e(descricao)}</span></span>'
            f'<span class="navcard-seta" aria-hidden="true">›</span></a></li>')


def cartoes() -> str:
    noticia = ultima_noticia()
    d = noticia["publicado"]
    itens = [navcard(
        noticia["titulo"],
        f"Publicada em {d.day} de {MESES[d.month - 1]} de {d.year}",
        f"/noticias/{noticia['slug']}/", "ultima-noticia", False,
        eyebrow="Última notícia", destaque=True)]
    itens += [navcard(x["titulo"], x["descricao"], x["href"], x["chave"],
                      x["externo"]) for x in LINKS_FIXOS]
    return "\n".join(itens)


CSS = """
:root{--cofre:#0E1210;--papel:#E9E6DC;--carimbo:#D9B54A;--papel-70:color-mix(in srgb,var(--papel) 70%,transparent);--papel-45:color-mix(in srgb,var(--papel) 55%,transparent);--linha:color-mix(in srgb,var(--papel) 14%,transparent);color-scheme:dark}
*{box-sizing:border-box}
:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.skip-link{position:absolute;left:-9999px;top:0;z-index:100;font-family:"IBM Plex Mono",monospace;font-size:.82rem;font-weight:600;color:var(--cofre);background:var(--carimbo);padding:.6rem 1rem;border-radius:0 0 8px 0;text-decoration:none}
.skip-link:focus{left:0;outline:2px solid var(--papel);outline-offset:-4px}
body{margin:0;background:var(--cofre);color:var(--papel);font-family:"Archivo",system-ui,-apple-system,Segoe UI,Roboto,sans-serif;line-height:1.6;-webkit-font-smoothing:antialiased}
.wrap{max-width:640px;margin:0 auto;padding:24px clamp(1rem,4vw,2rem) 64px}
.marca{text-align:center;margin:1.6rem 0 1.8rem}
.marca-logo{display:block;margin:0 auto .7rem}
.marca h1{font-family:"Fraunces",Georgia,serif;font-optical-sizing:auto;font-weight:600;font-size:clamp(1.7rem,6vw,2.2rem);line-height:1.1;letter-spacing:-.015em;margin:0 0 .45rem}
.marca .lead{font-size:1.02rem;color:var(--papel-70);margin:0 auto;max-width:38ch}
ul.links-lista{list-style:none;margin:0;padding:0;display:grid;gap:.8rem}
footer{margin-top:32px;color:var(--papel-45);font-size:.8rem;border-top:1px solid var(--linha);padding-top:1.2rem}
footer a{color:var(--papel-70)}
"""

FONTES = """
/* fontes self-hosted (subset latin, SIL OFL) — ver /fonts/LICENSE.txt */
@font-face{font-family:'Fraunces';font-style:normal;font-weight:500 700;font-display:swap;src:url(/fonts/fraunces.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'Archivo';font-style:normal;font-weight:400 600;font-display:swap;src:url(/fonts/archivo.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:'IBM Plex Mono';font-style:normal;font-weight:400;font-display:swap;src:url(/fonts/ibmplexmono-400.woff2) format('woff2');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
"""

LOGO = ('<svg class="marca-logo" viewBox="0 0 32 32" width="64" height="64" '
        'aria-hidden="true" focusable="false"><rect width="32" height="32" '
        'rx="7" fill="#161B18" stroke="#2C3833"/><polyline '
        'points="6,21 12.5,14.5 18,18 26,8" fill="none" stroke="#D9B54A" '
        'stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
        '<circle cx="26" cy="8" r="2.1" fill="#D9B54A"/></svg>')


def pagina() -> str:
    titulo = "Links | Observatório de Taxas"
    desc = ("Os links do Observatório de Taxas: a última notícia, o site, "
            "as calculadoras, a revista no Flipboard, o LinkedIn e o "
            "dataset no Kaggle.")
    return f"""<!DOCTYPE html>
<html lang="pt-BR" data-theme="light">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'self'; object-src 'none'; form-action 'none'; img-src 'self' data: https://observatoriotaxas.goatcounter.com; style-src 'self' 'unsafe-inline'; font-src 'self'; script-src 'self' https://gc.zgo.at; connect-src 'self' https://observatoriotaxas.goatcounter.com"/>
<meta name="referrer" content="strict-origin-when-cross-origin"/>
<title>{e(titulo)}</title>
<meta name="description" content="{e(desc)}"/>
<meta name="robots" content="index, follow"/>
<meta name="theme-color" content="#ffffff"/>
<link rel="canonical" href="{URL}"/>
<meta property="og:type" content="website"/>
<meta property="og:locale" content="pt_BR"/>
<meta property="og:site_name" content="Observatório de Taxas"/>
<meta property="og:title" content="{e(titulo)}"/>
<meta property="og:description" content="{e(desc)}"/>
<meta property="og:url" content="{URL}"/>
<meta property="og:image" content="{BASE_URL}/og-image.png"/>
<style>{FONTES}{CSS}</style>
<script data-goatcounter="https://observatoriotaxas.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body><a class="skip-link" href="#conteudo">Pular para o conteúdo</a>
<!-- nav:start -->
<!-- nav:end -->
<div class="wrap">
<main id="conteudo">
<header class="marca">
{LOGO}
<h1>Observatório de Taxas</h1>
<p class="lead">{DESCRICAO}</p>
</header>
<nav aria-label="Links do Observatório de Taxas">
<ul class="links-lista">
{cartoes()}
</ul>
</nav>
</main>
<footer>Conteúdo informativo, sem caráter de recomendação financeira.</footer>
</div></body></html>
"""


def main() -> None:
    destino = DOCS / "links" / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(pagina(), encoding="utf-8")
    noticia = ultima_noticia()
    print(f"página de links gerada: {len(LINKS_FIXOS) + 1} destinos "
          f"(última notícia: {noticia['slug']}) em docs/links/index.html.")


if __name__ == "__main__":
    main()
