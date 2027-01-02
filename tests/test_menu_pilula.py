"""Barra de menu em pílula de vidro flutuante no site todo (16/12/2026).

A pílula é a do protótipo bento Refy, aplicada pelo cabeçalho
compartilhado: partials/nav.html e nav-en.html replicados por
scripts/sync_nav.py, desenho em docs/nav.css. Nenhum item cortado,
nenhum link alterado. Aqui ficam travadas a cobertura, o inventário de
itens e controles e as regras que fazem a pílula sem quebrar o menu
compacto.

    python -m unittest tests.test_menu_pilula -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
NAV_CSS = (DOCS / "nav.css").read_text(encoding="utf-8")
TEMA_CSS = (DOCS / "tema.css").read_text(encoding="utf-8")
PARTIAL = (ROOT / "partials" / "nav.html").read_text(encoding="utf-8")
PARTIAL_EN = (ROOT / "partials" / "nav-en.html").read_text(encoding="utf-8")


def itens(partial: str) -> list[tuple[str, str]]:
    return re.findall(r'<a href="([^"]+)" data-nav="[^"]+"[^>]*>([^<]+)</a>', partial)


class Cobertura(unittest.TestCase):

    def test_toda_pagina_com_header_carrega_o_nav_css_versionado(self):
        com_header, sem = [], []
        for p in DOCS.rglob("*.html"):
            html = p.read_text(encoding="utf-8")
            rel = p.relative_to(DOCS).as_posix()
            if rel == "links/index.html":
                # Página de bio sem chrome (SEM_CHROME do sync_nav):
                # os marcadores existem, mas o bloco fica vazio.
                sem.append(rel)
            elif "<!-- nav:start -->" in html:
                com_header.append(rel)
                self.assertRegex(html, r'nav\.css\?v=[0-9a-f]{10}"', rel)
                self.assertIn('class="nav-site"', html, rel)
            else:
                sem.append(rel)
        # Fora de propósito: os embeds (o header vazaria para o site de
        # terceiros) e a admin antiga (só redirecionamento).
        self.assertEqual(sorted(sem), ["admin/index.html", "embed-correcao.html", "embed-indice.html", "embed.html", "links/index.html"])
        self.assertGreaterEqual(len(com_header), 900)
        self.assertTrue(any(r.startswith("en/") for r in com_header))


class Inventario(unittest.TestCase):
    """Itens e controles da pílula. O inventário de itens foi atualizado
    pelo estudo de navegação de 28/12/2026 (ver test_itens_pt)."""

    def test_itens_pt(self):
        # Ordem do estudo de navegação de 28/12/2026: o que traz visita ou é
        # aposta declarada nos 6 lugares; Rebobinador e VAR ficam no bloco
        # Explore da home e no rodapé.
        self.assertEqual(itens(PARTIAL), [
            ("{{P}}indicadores/", "Indicadores"),
            ("{{P}}calculadoras/", "Calculadoras"),
            ("{{P}}noticias/", "Notícias"),
            ("{{P}}taxas-de-juros/", "Juros por banco"),
            ("{{P}}combustiveis/", "Combustíveis"),
            ("{{P}}index.html", "Painel"),
        ])

    def test_itens_en(self):
        self.assertEqual(itens(PARTIAL_EN), [
            ("{{P}}en/index.html", "Dashboard"),
            ("{{P}}en/indicadores/", "Indicators"),
            ("{{P}}calculadoras/", "Calculators"),
            ("{{P}}en/focus/", "Focus survey"),
            ("{{P}}en/dados/", "Open data"),
            ("{{P}}en/mcp/", "MCP"),
        ])

    def test_controles_nos_dois_idiomas(self):
        for partial in (PARTIAL, PARTIAL_EN):
            self.assertIn('class="nav-marca"', partial)
            self.assertIn('class="nav-github"', partial)
            self.assertIn("https://github.com/iosbilario/observatorio-taxas", partial)
            self.assertIn('class="nav-idioma"', partial)
            self.assertIn('class="nav-tema"', partial)
            self.assertIn('data-nav-menu', partial)


class Pilula(unittest.TestCase):

    def test_barra_flutuante_em_vidro(self):
        regra = re.search(r"\.nav-site \{([^}]*)\}", NAV_CSS).group(1)
        for trecho in (
            "position: sticky",
            "top: clamp(.5rem, 1.5vw, 1rem)",
            "width: min(1120px, calc(100% - 2 * clamp(1rem, 4vw, 2rem)))",
            "margin: clamp(.5rem, 1.5vw, 1rem) auto 0",
            "background: color-mix(in srgb, var(--nav-fundo) 82%, transparent)",
            "backdrop-filter: blur(18px) saturate(1.6)",
            "border: 1px solid var(--nav-linha)",
            "border-radius: var(--radius-pill, 9999px)",
        ):
            self.assertIn(trecho, regra)
        # A regra do vidro mora num lugar só: tema.css não sobrescreve.
        self.assertNotIn(".nav-site{", TEMA_CSS)
        self.assertNotIn("html[data-theme] .nav-site {", NAV_CSS)

    def test_degradacao_solida(self):
        self.assertIn(
            "@supports not ((backdrop-filter: blur(1px)) or "
            "(-webkit-backdrop-filter: blur(1px)))", NAV_CSS)
        self.assertIn("@media (prefers-reduced-transparency: reduce)", NAV_CSS)
        bloco = NAV_CSS.split("@media (prefers-reduced-transparency: reduce)")[1]
        self.assertIn("background: var(--nav-fundo)", bloco)
        self.assertIn("backdrop-filter: none", bloco)

    def test_menu_compacto_nao_vira_pilula_alta(self):
        compacto = NAV_CSS.split("@media (max-width: 1239px) {", 1)[1]
        self.assertIn(".nav-site { border-radius: 28px; }", compacto)
        self.assertIn(
            ".nav-site.nav-js:not(.nav-aberto) "
            "{ border-radius: var(--radius-pill, 9999px); }", compacto)

    def test_itens_e_marca_no_desenho_do_prototipo(self):
        self.assertIn('font-family: "IBM Plex Serif", Georgia, serif', NAV_CSS)
        self.assertRegex(NAV_CSS, r"\.nav-itens a \{[^}]*border-radius: var\(--radius-pill")
        self.assertRegex(
            NAV_CSS,
            r'\.nav-itens a\[aria-current="page"\] \{[^}]*background: color-mix')
        # Foco visível continua.
        self.assertIn(".nav-site a:focus-visible", NAV_CSS)


class ConsistenciaEntrePaginas(unittest.TestCase):
    """Ajustes de 16/12/2026: GitHub sobre Notícias, caixa pesada nos
    itens e fonte do menu parecendo mudar ao sair do painel.

    Causas: .nav-itens podia encolher abaixo do conteúdo e o último
    item vazava sob o GitHub; as páginas internas declaram
    a { border-bottom: ... } e a borda vazava para os itens; a barra
    usava var(--maxw), maior no painel que nas internas, e os tamanhos
    em rem/herança variavam com o CSS de cada tipo de página.
    """

    def test_itens_texto_limpo_sem_borda_vazada(self):
        regra = re.search(r"\.nav-itens a \{([^}]*)\}", NAV_CSS).group(1)
        self.assertIn("border: 0", regra)
        self.assertIn("font-size: 15px", regra)
        self.assertIn("letter-spacing: 0", regra)
        self.assertIn("flex: none", regra)

    def test_sem_sobreposicao_com_controles(self):
        itens = re.search(r"\.nav-itens \{([^}]*)\}", NAV_CSS).group(1)
        self.assertIn("flex: none", itens)
        self.assertNotIn("min-width: 0", itens)
        github = re.findall(r"\.nav-github \{([^}]*)\}", NAV_CSS)[-1]
        self.assertIn("flex: none", github)
        self.assertIn("margin-left: auto", github)

    def test_barra_igual_em_toda_pagina(self):
        regra = re.search(r"\.nav-site \{([^}]*)\}", NAV_CSS).group(1)
        regra = re.sub(r"/\*.*?\*/", "", regra, flags=re.S)
        self.assertNotIn("var(--maxw", regra)
        self.assertIn('font-family: "Source Sans 3"', regra)
        self.assertIn("font-size: 16px", regra)
        marca = re.search(r"\.nav-marca \{([^}]*)\}", NAV_CSS).group(1)
        self.assertIn("font-size: 19px", marca)

    def test_item_ativo_nao_muda_tamanho(self):
        # Com qualquer item ativo (Notícias, Indicadores, VAR...), só cor
        # e fundo mudam: padding e fonte iguais aos demais, sem pílula
        # pesada empurrando o GitHub.
        regra = re.search(
            r'\.nav-itens a\[aria-current="page"\] \{([^}]*)\}', NAV_CSS
        ).group(1)
        self.assertNotIn("padding", regra)
        self.assertNotIn("font-size", regra)
        self.assertNotIn("border", regra)

    def test_cabecalho_identico_entre_tipos_de_pagina(self):
        # Mesmo bloco de header (itens e controles) no painel, notícias,
        # indicador, reajuste, guia, Indicadores, VAR e EN, a menos de
        # item atual e destino do seletor de idioma.
        amostras = [
            "index.html",
            "noticias/index.html",
            "indicadores/meta-selic/index.html",
            "reajuste/index.html",
            "guias/dolar-ptax/index.html",
            "indicadores/index.html",
            "var.html",
        ]
        blocos = []
        for rel in amostras:
            html = (DOCS / rel).read_text(encoding="utf-8")
            bloco = re.search(
                r"<!-- nav:start -->(.*?)<!-- nav:end -->", html, re.S
            ).group(1)
            bloco = re.sub(r'((?:href|data-meta-url)=")(?:\.\./)+', r"\1", bloco)
            bloco = bloco.replace(' aria-current="page"', "")
            bloco = re.sub(r'href="[^"]*" hreflang="en"', 'href="EN" hreflang="en"', bloco)
            blocos.append(bloco)
            self.assertRegex(html, r'nav\.css\?v=[0-9a-f]{10}"', rel)
        for bloco in blocos[1:]:
            self.assertEqual(bloco, blocos[0])
        en = (DOCS / "en/index.html").read_text(encoding="utf-8")
        self.assertIn('class="nav-site"', en)
        self.assertRegex(en, r'nav\.css\?v=[0-9a-f]{10}"')



class BotaoTemaInteiro(unittest.TestCase):
    """Botão de tema cortado na borda direita da pílula (16/12/2026).

    Causa: a conta de largura anterior somava marca, itens e controles,
    mas esquecia os gaps do flex, as margens de idioma e tema e o
    padding da caixa. Faltavam 46px e o último controle, o botão de
    tema, vazava metade para fora da barra.
    """

    def test_conta_de_largura_fecha_com_respiro_a_direita(self):
        caixa = re.search(r"\.nav-caixa \{([^}]*)\}", NAV_CSS).group(1)
        gap = float(re.search(r"gap: ([\d.]+)px", caixa).group(1))
        padding = float(re.search(r"padding: 0 ([\d.]+)px", caixa).group(1))
        # Medido com as fontes reais do site: marca 246,3px, itens
        # 604,1px (texto 476,1 + padding 108 + gaps internos 20) e
        # controles 162,8px (GitHub 44 + idioma 74,8 + tema 44).
        necessario = 246.3 + 604.1 + 162.8 + 4 * gap
        util = 1120 - 2 - 2 * padding  # barra menos borda e padding
        self.assertLessEqual(necessario, util)
        self.assertGreaterEqual(util - necessario, 20)  # folga real
        self.assertGreaterEqual(padding, 14)  # respiro à direita do tema

    def test_controles_sem_margem_extra_nem_estouro_de_caixa(self):
        # O gap do flex já espaça os controles; margem extra era parte
        # dos 46px que faltavam. Border-box trava os 44px declarados
        # mesmo nas páginas sem * { box-sizing: border-box }.
        idioma = [b for b in re.findall(r"\.nav-idioma \{([^}]*)\}", NAV_CSS)
                  if "flex: none" in b][0]
        self.assertIn("margin-left: 0", idioma)
        self.assertIn("box-sizing: border-box", idioma)
        tema = [b for b in re.findall(r"\.nav-site \.nav-tema \{([^}]*)\}", NAV_CSS)
                if "width: 44px" in b][0]
        self.assertIn("margin: 0;", tema)
        self.assertIn("box-sizing: border-box", tema)
        self.assertIn("width: 44px", tema)
        github = re.findall(r"\.nav-github \{([^}]*)\}", NAV_CSS)[-1]
        self.assertIn("box-sizing: border-box", github)
        self.assertIn("margin-left: auto", github)

    def test_compacto_tema_inteiro_na_grade(self):
        compacto = NAV_CSS.split("@media (max-width: 1239px) {", 1)[1]
        self.assertIn(
            "grid-template-columns: minmax(0, 1fr) auto auto auto auto",
            compacto)
        self.assertIn(".nav-site .nav-tema { grid-column: 4;", compacto)
        pequeno = NAV_CSS.split("@media (max-width: 480px) {", 1)[1]
        self.assertIn("padding: 0 .7rem", pequeno)

if __name__ == "__main__":
    unittest.main()
