"""Regressão do header compacto e das margens da home (bug de responsividade).

Reproduzido em 01/12/2026, Chrome, zoom 100%:
- 1100 px: "Calculadoras" e o último item do menu por baixo do botão do GitHub (o <nav>
  tinha min-width:0 e white-space:nowrap nos links, então encolhia e os links
  vazavam sobre os controles);
- 768 px: links fora da tela e rolagem horizontal (scrollWidth 925), e o
  conteúdo da home encostado na borda (o shorthand de padding de .principal
  zerava o padding lateral do .wrap).

O repositório não tem teste de navegador; aqui ficam travadas as regras que
corrigem cada causa. A checagem visual foi feita em Chrome headless (ver PR).

    python -m unittest tests.test_nav_responsivo -v
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PARTIAL = (ROOT / "partials" / "nav.html").read_text(encoding="utf-8")
NAV_CSS = (DOCS / "nav.css").read_text(encoding="utf-8")
NAV_JS = (DOCS / "nav.js").read_text(encoding="utf-8")
HOME = (DOCS / "index.html").read_text(encoding="utf-8")


class HeaderCompacto(unittest.TestCase):

    def test_botao_menu_acessivel_no_partial(self):
        b = re.search(r'<button class="nav-menu"[^>]*>', PARTIAL).group(0)
        for attr in ('type="button"', 'aria-expanded="false"', 'aria-controls="nav-principal"', " hidden"):
            self.assertIn(attr, b)
        self.assertIn('<nav class="nav-itens" id="nav-principal"', PARTIAL)
        # Os 6 links continuam no HTML (nenhum some para caber).
        self.assertEqual(len(re.findall(r'<a href="\{\{P\}\}[^"]*" data-nav=', PARTIAL)), 6)

    def test_breakpoint_igual_no_css_e_no_js(self):
        self.assertIn("@media (max-width: 1239px)", NAV_CSS)
        self.assertIn('matchMedia("(max-width: 1239px)")', NAV_JS)

    def test_sem_rolagem_escondida_no_header(self):
        # O padrão antigo (≤480px) rolava os links na horizontal atrás de um fade.
        self.assertNotIn("overflow-x: auto", NAV_CSS)
        self.assertNotIn("linear-gradient(90deg, transparent, var(--nav-fundo))", NAV_CSS)

    def test_toda_pagina_com_header_carrega_nav_js(self):
        faltando = []
        for p in DOCS.rglob("*.html"):
            html = p.read_text(encoding="utf-8")
            if "<!-- nav:start -->" not in html:
                continue
            if p.relative_to(DOCS).as_posix() == "links/index.html":
                continue  # SEM_CHROME do sync_nav: marcadores vazios, sem header
            prefixo = "../" * p.relative_to(DOCS).as_posix().count("/")
            if not re.search(rf'<script src="{re.escape(prefixo)}nav\.js\?v=[0-9a-f]{{10}}" defer></script>', html) \
                    or "data-nav-menu" not in html:
                faltando.append(p.relative_to(DOCS).as_posix())
        self.assertEqual(faltando, [])

    @unittest.skipUnless(shutil.which("node"), "node não encontrado")
    def test_escape_fecha_e_devolve_o_foco(self):
        prog = r"""
const fs = require("fs");
function el(attrs) { return { attrs: Object.assign({}, attrs), hidden: true, focado: false, ouvintes: {},
  getAttribute(k) { return this.attrs[k] === undefined ? null : this.attrs[k]; }, setAttribute(k, v) { this.attrs[k] = String(v); },
  addEventListener(t, f) { this.ouvintes[t] = f; }, focus() { this.focado = true; }, contains() { return false; } }; }
const botao = el({"aria-expanded": "false"}), nav = el({}), classes = new Set();
const site = { classList: { add: c => classes.add(c), toggle: (c, v) => v ? classes.add(c) : classes.delete(c) },
  querySelector: s => s === "[data-nav-menu]" ? botao : nav, contains: () => true };
const doc = { ouvintes: {}, querySelector: () => site, addEventListener(t, f) { this.ouvintes[t] = f; } };
global.document = doc; global.window = { matchMedia: () => ({ matches: true, addEventListener() {} }) };
eval(fs.readFileSync(process.argv[1], "utf8"));
const r = { visivel: !botao.hidden, js: classes.has("nav-js") };
botao.ouvintes.click(); r.aberto = botao.getAttribute("aria-expanded"); r.classe = classes.has("nav-aberto");
let prevenido = false; doc.ouvintes.keydown({ key: "Escape", preventDefault() { prevenido = true; } });
r.depoisEsc = botao.getAttribute("aria-expanded"); r.foco = botao.focado; r.prevenido = prevenido; r.label = botao.getAttribute("aria-label");
process.stdout.write(JSON.stringify(r));
"""
        out = subprocess.run(["node", "-e", prog, str(DOCS / "nav.js")], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        import json
        r = json.loads(out.stdout)
        self.assertEqual(r, {"visivel": True, "js": True, "aberto": "true", "classe": True,
                             "depoisEsc": "false", "foco": True, "prevenido": True, "label": "Abrir menu"})


class CabecalhoNoCelularEstreito(unittest.TestCase):
    """Print do Leandro de 30/12/2026 (iPhone de 430px, tema escuro):
    "Observatório de Taxas" quebrava espremido sob o botão do GitHub e
    a pílula ficava alta demais com o campo "Buscar..." em largura
    cheia. Causas: o Menu só virava ícone até 400px (o rótulo comia a
    folga da marca entre 401 e 480px) e a linha da busca somava 44px
    de altura com 18px de margens. As regras abaixo travam o conserto.
    """

    def test_menu_so_icone_em_toda_a_faixa_do_celular(self):
        self.assertNotIn("@media (max-width: 400px)", NAV_CSS)
        self.assertIn(
            "@media (max-width: 480px) {\n"
            "  .nav-menu-rotulo { display: none; }", NAV_CSS)

    def test_marca_menor_e_idioma_mais_justo_ate_480(self):
        self.assertIn(".nav-marca { font-size: 14px; gap: .4rem; }", NAV_CSS)
        self.assertIn("min-width: 1.45rem", NAV_CSS)

    def test_linha_da_busca_mais_baixa(self):
        m = re.search(
            r"\.nav-site \.nav-busca:not\(\[hidden\]\) \{([^}]*)\}", NAV_CSS)
        self.assertIsNotNone(m)
        self.assertIn("height: 40px", m.group(1))
        self.assertIn("margin: .4rem 0 .5rem", m.group(1))
        # A geometria da grade segue a do desenho: campo em linha
        # própria, links na terceira.
        self.assertIn("grid-column: 1 / -1", m.group(1))
        self.assertIn("grid-row: 2", m.group(1))

    def test_ate_380_github_sai_do_cabecalho_e_marca_encolhe(self):
        m = re.search(
            r"@media \(max-width: 380px\) \{(.*?)\n\}", NAV_CSS, re.S)
        self.assertIsNotNone(m)
        self.assertIn(".nav-site .nav-github { display: none; }", m.group(1))
        self.assertIn(".nav-marca { font-size: 13px; }", m.group(1))
        # O repositório não some do site: o rodapé de toda página tem o
        # link, na fileira social do partial.
        rodape = (ROOT / "partials" / "rodape.html").read_text(
            encoding="utf-8")
        self.assertIn(
            'href="https://github.com/iosbilario/observatorio-taxas"',
            rodape)


class MargensDaHome(unittest.TestCase):

    def test_principal_nao_zera_o_padding_lateral(self):
        regra = re.search(r"\.principal\{[^}]*\}", HOME).group(0)
        self.assertNotRegex(regra, r"padding:")          # shorthand zerava o lateral do .wrap
        self.assertIn("padding-top:", regra)

    def test_catalogo_decide_pela_largura_da_lista(self):
        self.assertIn("container:catlinhas/inline-size", HOME)
        self.assertIn("@container catlinhas (max-width:719px)", HOME)
        self.assertNotIn("@media(max-width:759px){\n  a.cat-linha", HOME)

    def test_grades_de_duas_colunas_encolhem(self):
        self.assertNotIn("grid-template-columns:1fr 1fr", HOME)


if __name__ == "__main__":
    unittest.main()
