"""Busca global: paleta de comando no padrão do Refy Design.

Aprovada pelo dono em 29/12/2026 a partir de protótipo validado: um
gatilho na navegação compartilhada abre uma paleta sobre a página
(Ctrl+K ou clique), com resultados ao vivo de um índice estático
gerado pelo pipeline. Este teste trava as três camadas:

  - o gerador (scripts/build_busca.py): o índice commitado em
    docs/data/busca.json é exatamente o que a regeneração produz das
    fontes (catálogo de séries, hub de calculadoras, notícias), com
    as 49 séries, os destinos existindo em docs/ e as intenções
    conhecidas cobertas (aluguel → IGP-M, gasolina → Combustíveis,
    cambio → Dólar);
  - a fonte única (partials/nav.html e nav-en.html): gatilho e paleta
    com os papéis de acessibilidade do padrão (dialog, combobox,
    listbox), textos em inglês no partial em inglês;
  - a propagação (scripts/sync_nav.py): toda página sincronizada
    carrega o gatilho, a paleta, o data-busca-url e o busca.js
    versionado; as páginas fora da sincronização (embeds e admin)
    ficam sem nada disso.

O comportamento do script em si (abrir, filtrar, navegar por setas,
Esc, Ctrl+K, índice buscado uma vez só) é exercitado de verdade pela
bancada de Node, tests/busca_harness.js, com o índice real.

    python -m unittest tests.test_busca -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

import build_busca  # noqa: E402
import build_indicadores as bi  # noqa: E402

INDICE = json.loads((DOCS / "data" / "busca.json").read_text(encoding="utf-8"))
ITENS = INDICE["itens"]
FORA = {"embed.html", "embed-correcao.html", "embed-indice.html", "admin/index.html"}


def normaliza(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if not 0x300 <= ord(c) <= 0x36F)


def feno(item: dict) -> str:
    return normaliza(" ".join([item.get("n", ""), item.get("e", ""),
                               item.get("k", ""), item.get("g", "")]))


def por_tipo(tipo: str) -> list[dict]:
    return [i for i in ITENS if i["t"] == tipo]


def paginas() -> list[Path]:
    return sorted(DOCS.rglob("*.html"))


class TestGerador(unittest.TestCase):

    def test_indice_commitado_e_o_gerado(self):
        self.assertEqual(build_busca.gerar(), INDICE,
                         "docs/data/busca.json diverge da regeneração: "
                         "rode python scripts/build_busca.py e commite")

    def test_series_sao_as_49_do_catalogo(self):
        series = por_tipo("serie")
        self.assertEqual(len(series), len(bi.series_config()))
        slugs_indice = {i["u"].split("/")[1] for i in series}
        slugs_catalogo = {bi.PAGINAS[c]["slug"] for c in bi.PAGINAS}
        self.assertEqual(slugs_indice, slugs_catalogo)

    def test_series_com_valor_referencia_e_ingles(self):
        for i in por_tipo("serie"):
            self.assertTrue(i["x"], i["u"])          # valor atual (PT)
            self.assertTrue(i["r"], i["u"])          # competência (PT)
            self.assertTrue(i["e"], i["u"])          # nome em inglês
            self.assertTrue(i["y"], i["u"])          # valor em inglês
            self.assertTrue(i["s"], i["u"])          # competência em inglês

    def test_destinos_existem(self):
        faltando = []
        for i in ITENS:
            for chave in ("u", "u2"):
                if chave not in i:
                    continue
                destino = DOCS / i[chave]
                alvo = destino / "index.html" if i[chave].endswith("/") else destino
                if not alvo.is_file():
                    faltando.append(f"{i['n']}: {i[chave]}")
            if i["t"] == "serie":  # a página em inglês da série
                if not (DOCS / "en" / i["u"] / "index.html").is_file():
                    faltando.append(f"{i['n']}: en/{i['u']}")
        self.assertEqual(faltando, [])

    def test_sugestoes_da_paleta_vazia(self):
        destaques = sorted((i for i in ITENS if "d" in i), key=lambda i: i["d"])
        self.assertEqual([i["d"] for i in destaques], [1, 2, 3, 4, 5])
        urls = [i["u"] for i in destaques]
        self.assertEqual(urls, ["indicadores/meta-selic/", "indicadores/ipca-12-meses/",
                                "indicadores/dolar/", "indicadores/salario-minimo/",
                                "comparador-renda-fixa/"])

    def test_intencoes_conhecidas(self):
        def acha(consulta: str) -> set[str]:
            tokens = normaliza(consulta).split()
            return {i["n"] for i in ITENS
                    if all(t in feno(i) for t in tokens)}
        self.assertTrue(any(n.startswith("IGP-M") for n in acha("aluguel")))
        self.assertIn("Combustíveis", acha("gasolina"))
        self.assertTrue(any("USD/BRL" in n for n in acha("cambio")))
        self.assertIn("DARF em atraso", acha("darf"))
        self.assertIn("Juros por banco", acha("cheque especial"))


class TestFonteUnica(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.pt = (ROOT / "partials" / "nav.html").read_text(encoding="utf-8")
        cls.en = (ROOT / "partials" / "nav-en.html").read_text(encoding="utf-8")

    def test_gatilho_nos_dois_partials(self):
        for parcial, rotulo in ((self.pt, "Buscar no site (Ctrl+K)"),
                                (self.en, "Search the site (Ctrl+K)")):
            m = re.search(r'<button class="nav-busca"[^>]*>', parcial)
            self.assertIsNotNone(m)
            for attr in ('type="button"', "data-busca-botao", " hidden",
                         'aria-haspopup="dialog"', f'aria-label="{rotulo}"',
                         'aria-keyshortcuts="Control+K Meta+K"'):
                self.assertIn(attr, m.group(0))

    def test_paleta_nos_dois_partials(self):
        for parcial in (self.pt, self.en):
            self.assertIn('<div class="busca-fundo" data-busca-fundo hidden>', parcial)
            self.assertIn('role="dialog" aria-modal="true"', parcial)
            m = re.search(r'<input class="busca-entrada"[^>]*>', parcial)
            self.assertIsNotNone(m)
            for attr in ("data-busca-entrada", 'role="combobox"',
                         'aria-controls="busca-resultados"',
                         'aria-autocomplete="list"'):
                self.assertIn(attr, m.group(0))
            self.assertIn('id="busca-resultados" role="listbox"', parcial)
            self.assertIn("data-busca-resultados", parcial)
            self.assertIn("data-busca-vazio", parcial)
            self.assertIn("data-busca-fechar", parcial)

    def test_textos_da_paleta_por_idioma(self):
        self.assertIn("Nenhum resultado.", self.pt)
        self.assertIn("Tente outro termo.", self.pt)
        self.assertIn("Buscar indicadores, calculadoras, páginas…", self.pt)
        self.assertIn("No results.", self.en)
        self.assertIn("Try another term.", self.en)
        self.assertIn("Search indicators, calculators, pages…", self.en)

    def test_header_aponta_o_indice(self):
        for parcial in (self.pt, self.en):
            self.assertIn('data-busca-url="/data/busca.json"', parcial)


class TestPropagacao(unittest.TestCase):

    def test_toda_pagina_sincronizada_tem_a_busca(self):
        faltando = []
        for caminho in paginas():
            rel = caminho.relative_to(DOCS).as_posix()
            # /links/ fora: página de bio sem chrome (SEM_CHROME do
            # sync_nav), sem gatilho nem paleta, que moram no cabeçalho.
            if rel in FORA or rel == "links/index.html":
                continue
            html = caminho.read_text(encoding="utf-8")
            for marco in ("data-busca-botao", "data-busca-fundo",
                          'data-busca-url="/data/busca.json"',
                          "data-busca-entrada"):
                if marco not in html:
                    faltando.append(f"{rel}: falta {marco}")
            if not re.search(r'src="(?:\.\./)*busca\.js\?v=[0-9a-f]{10}"', html):
                faltando.append(f"{rel}: falta o busca.js versionado")
        self.assertEqual(faltando[:12], [],
                         f"{len(faltando)} problema(s) de propagação da busca")

    def test_paginas_fora_da_sincronizacao_sem_busca(self):
        for rel in FORA:
            html = (DOCS / rel).read_text(encoding="utf-8")
            self.assertNotIn("data-busca-botao", html, rel)
            self.assertNotIn("busca.js", html, rel)


class TestCss(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.css = (DOCS / "nav.css").read_text(encoding="utf-8")

    def test_gatilho_e_paleta_estilizados(self):
        for seletor in (".nav-site .nav-busca", ".nav-site .nav-busca[hidden]",
                        ".busca-fundo .busca-paleta", ".busca-fundo .busca-item",
                        ".busca-fundo .busca-grupo", ".busca-fundo .busca-rodape"):
            self.assertIn(seletor, self.css)

    def test_campo_com_16px_contra_o_zoom_do_ios(self):
        m = re.search(r"\.busca-fundo \.busca-entrada \{([^}]*)\}", self.css)
        self.assertIsNotNone(m)
        self.assertIn("font-size: 16px", m.group(1))

    def test_paleta_ancorada_no_topo(self):
        m = re.search(r"\.busca-fundo \{([^}]*)\}", self.css)
        self.assertIn("position: fixed", m.group(1))
        m = re.search(r"\.busca-fundo \.busca-paleta \{([^}]*)\}", self.css)
        self.assertIn("margin: clamp(.75rem, 8vh, 5rem) auto 0", m.group(1))

    def test_movimento_reduzido_sem_animacao_da_paleta(self):
        m = re.search(r"@media \(prefers-reduced-motion: reduce\) \{\s*"
                      r"\.busca-fundo \.busca-paleta \{ animation: none; \}", self.css)
        self.assertIsNotNone(m)

    def test_grade_compacta_e_campo_no_celular(self):
        # No header compacto a lupa é a segunda coluna da primeira linha.
        self.assertIn(".nav-site .nav-busca { grid-column: 2; grid-row: 1; }", self.css)
        # Até 480px o gatilho vira campo, em linha própria acima dos links.
        m = re.search(r"\.nav-site \.nav-busca:not\(\[hidden\]\) \{([^}]*)\}", self.css)
        self.assertIsNotNone(m)
        self.assertIn("grid-column: 1 / -1", m.group(1))
        self.assertIn("grid-row: 2", m.group(1))
        self.assertIn(".nav-site .nav-itens { grid-row: 3; }", self.css)


class TestComportamento(unittest.TestCase):

    @unittest.skipUnless(shutil.which("node"),
                         "node não disponível para a bancada da busca")
    def test_bancada_da_busca(self):
        # Bancada executável (tests/busca_harness.js): monta o header e
        # a paleta dos partials num DOM mínimo, carrega o docs/busca.js
        # e o índice real e exercita abrir, sugerir, filtrar (com as
        # intenções conhecidas), navegar por setas e Enter, fechar com
        # Esc e com clique no fundo, e o Ctrl+K que não refaz a busca
        # do índice.
        bancada = ROOT / "tests" / "busca_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "busca.js"),
             str(DOCS / "data" / "busca.json")],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
