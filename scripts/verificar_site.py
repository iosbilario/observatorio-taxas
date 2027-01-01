#!/usr/bin/env python3
"""Conferência estática do site gerado em docs/.

Roda depois do build_site.py, no PR (validate.yml) e antes de o deploy.yml
publicar. É a parte da QA manual de 31/12/2026 que não precisa de navegador:

- cada URL do sitemap.xml existe como arquivo em docs/;
- nenhum link interno, âncora, CSS, JS, fonte, imagem ou iframe que as
  páginas HTML usam aponta para arquivo que não existe;
- nenhum url(...) de CSS aponta para arquivo que não existe;
- todo caminho literal de /data/ citado nos JS existe em docs/data/.

O que depende de JavaScript rodando (fetch montado em tempo de execução,
erros de console, layout) fica para o scripts/smoke_navegador.py.

Só biblioteca padrão e sem rede. Sai com código 1 e lista os problemas
quando encontra algum.

    python scripts/verificar_site.py            # confere docs/
    python scripts/verificar_site.py --raiz X   # confere outra pasta
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
DOMINIO = "observatoriodetaxas.tec.br"
BASE = f"https://{DOMINIO}/"

# Atributos que carregam endereço, por tag. srcset é tratado à parte.
ATRIBUTOS = {
    "a": ("href",),
    "area": ("href",),
    "link": ("href",),
    "script": ("src",),
    "img": ("src",),
    "iframe": ("src",),
    "source": ("src",),
    "video": ("src", "poster"),
    "audio": ("src",),
    "track": ("src",),
    "embed": ("src",),
    "object": ("data",),
    "form": ("action",),
}
# <link rel> que apontam para fora do site ou não são arquivo nosso.
REL_IGNORADOS = {"preconnect", "dns-prefetch", "alternate-external"}
ESQUEMAS_EXTERNOS = ("mailto:", "tel:", "javascript:", "data:", "blob:", "sms:", "whatsapp:")

RE_CSS_URL = re.compile(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)")
RE_JS_DATA = re.compile(r"""["'`](/data/[A-Za-z0-9_.\-/]+\.(?:json|csv|xml|txt))["'`]""")


class Pagina(HTMLParser):
    """Coleta endereços e ids de uma página."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.enderecos: list[tuple[str, str]] = []  # (tag, endereço)
        self.ids: set[str] = set()
        self.base: str | None = None

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        for chave in ("id", "name") if tag == "a" else ("id",):
            if a.get(chave):
                self.ids.add(a[chave])
        if tag == "base" and a.get("href"):
            self.base = a["href"]
            return
        if tag == "link":
            rels = set(a.get("rel", "").lower().split())
            if rels & REL_IGNORADOS:
                return
        for atributo in ATRIBUTOS.get(tag, ()):
            valor = a.get(atributo, "").strip()
            if valor:
                self.enderecos.append((tag, valor))
        if a.get("srcset"):
            for parte in a["srcset"].split(","):
                url = parte.strip().split(" ")[0]
                if url:
                    self.enderecos.append((tag, url))

    handle_startendtag = handle_starttag


def url_para_arquivo(raiz: Path, caminho: str) -> Path | None:
    """Arquivo em docs/ que o GitHub Pages serviria para um caminho da URL."""
    caminho = unquote(caminho)
    if ".." in Path(caminho).parts:
        return None
    rel = caminho.lstrip("/")
    alvo = raiz / rel
    if caminho.endswith("/") or rel == "":
        alvo = alvo / "index.html"
    if alvo.is_file():
        return alvo
    # O Pages serve /x como /x.html e /x/ quando x é pasta.
    if not caminho.endswith("/"):
        if (raiz / (rel + ".html")).is_file():
            return raiz / (rel + ".html")
        if (raiz / rel / "index.html").is_file():
            return raiz / rel / "index.html"
    return None


def interno(url: str) -> bool:
    if url.startswith(ESQUEMAS_EXTERNOS) or url.startswith("{") or "${" in url:
        return False
    partes = urlsplit(url)
    if partes.scheme in ("http", "https"):
        return partes.netloc == DOMINIO
    if url.startswith("//"):
        return partes.netloc == DOMINIO
    return partes.scheme == ""


def pagina_url(raiz: Path, arquivo: Path) -> str:
    rel = arquivo.relative_to(raiz).as_posix()
    if rel == "index.html":
        return BASE
    if rel.endswith("/index.html"):
        return BASE + rel[: -len("index.html")]
    return BASE + rel


def conferir_sitemap(raiz: Path) -> tuple[int, list[str]]:
    problemas: list[str] = []
    sitemap = raiz / "sitemap.xml"
    if not sitemap.is_file():
        return 0, ["sitemap.xml não existe"]
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text.strip() for e in ET.parse(sitemap).getroot().findall("s:url/s:loc", ns) if e.text]
    vistos: set[str] = set()
    for loc in locs:
        if loc in vistos:
            problemas.append(f"sitemap: URL repetida {loc}")
        vistos.add(loc)
        partes = urlsplit(loc)
        if partes.netloc != DOMINIO:
            problemas.append(f"sitemap: URL fora do domínio {loc}")
            continue
        if url_para_arquivo(raiz, partes.path) is None:
            problemas.append(f"sitemap: {loc} não existe no build")
    return len(locs), problemas


def conferir_paginas(raiz: Path) -> tuple[int, list[str]]:
    problemas: list[str] = []
    paginas = sorted(raiz.rglob("*.html"))
    ids_cache: dict[Path, set[str]] = {}
    lidas: dict[Path, Pagina] = {}

    def ler(arquivo: Path) -> Pagina:
        if arquivo not in lidas:
            p = Pagina()
            p.feed(arquivo.read_text(encoding="utf-8", errors="replace"))
            lidas[arquivo] = p
            ids_cache[arquivo] = p.ids
        return lidas[arquivo]

    for arquivo in paginas:
        p = ler(arquivo)
        base = urljoin(pagina_url(raiz, arquivo), p.base) if p.base else pagina_url(raiz, arquivo)
        rel_pagina = arquivo.relative_to(raiz).as_posix()
        for tag, url in p.enderecos:
            if not interno(url):
                continue
            absoluta = urljoin(base, url)
            partes = urlsplit(absoluta)
            if partes.netloc != DOMINIO:
                continue
            alvo = url_para_arquivo(raiz, partes.path)
            if alvo is None:
                problemas.append(f"{rel_pagina}: <{tag}> aponta para {url}, que não existe")
                continue
            if partes.fragment and alvo.suffix == ".html":
                fragmento = unquote(partes.fragment)
                # #top e # vazio são tratados pelo navegador; ids dinâmicos
                # aparecem como data-* e não entram aqui.
                if fragmento in ("top", ""):
                    continue
                if fragmento not in ler(alvo).ids:
                    problemas.append(f"{rel_pagina}: âncora {url} não existe em {alvo.relative_to(raiz).as_posix()}")
    return len(paginas), problemas


def conferir_css(raiz: Path) -> list[str]:
    problemas: list[str] = []
    for css in sorted(raiz.rglob("*.css")):
        texto = css.read_text(encoding="utf-8", errors="replace")
        base = pagina_url(raiz, css)
        for _, url in RE_CSS_URL.findall(texto):
            url = url.strip()
            if not interno(url) or url.startswith("#"):
                continue
            partes = urlsplit(urljoin(base, url))
            if url_para_arquivo(raiz, partes.path) is None:
                problemas.append(f"{css.relative_to(raiz).as_posix()}: url({url}) não existe")
    return problemas


def conferir_js_data(raiz: Path) -> list[str]:
    problemas: list[str] = []
    fontes = list(raiz.rglob("*.js")) + list(raiz.rglob("*.html"))
    for arquivo in sorted(fontes):
        texto = arquivo.read_text(encoding="utf-8", errors="replace")
        for caminho in sorted(set(RE_JS_DATA.findall(texto))):
            if url_para_arquivo(raiz, caminho) is None:
                problemas.append(f"{arquivo.relative_to(raiz).as_posix()}: busca {caminho}, que não existe")
    return problemas


def conferir(raiz: Path) -> tuple[list[str], dict[str, int]]:
    n_sitemap, problemas = conferir_sitemap(raiz)
    n_paginas, p2 = conferir_paginas(raiz)
    problemas += p2 + conferir_css(raiz) + conferir_js_data(raiz)
    return problemas, {"sitemap": n_sitemap, "paginas": n_paginas}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Confere o site gerado em docs/.")
    ap.add_argument("--raiz", type=Path, default=ROOT / "docs")
    args = ap.parse_args(argv)
    if not (args.raiz / "index.html").is_file():
        print(f"verificar_site: {args.raiz} não tem index.html; rode scripts/build_site.py antes.")
        return 1
    problemas, contagem = conferir(args.raiz)
    print(f"verificar_site: {contagem['sitemap']} URLs no sitemap, {contagem['paginas']} páginas HTML.")
    if problemas:
        limite = 200
        for p in problemas[:limite]:
            print(f"::error::{p}" if "GITHUB_ACTIONS" in os.environ else f"  {p}")
        if len(problemas) > limite:
            print(f"  ... e mais {len(problemas) - limite}.")
        print(f"verificar_site: {len(problemas)} problema(s).")
        return 1
    print("verificar_site: nenhum link, âncora, asset ou arquivo de /data/ quebrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
