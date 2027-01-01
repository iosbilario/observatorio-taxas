"""CSP das páginas: nenhum script inline liberado por 'unsafe-inline'.

scripts/csp_hashes.py calcula o sha256 de cada <script> inline e lista o hash
na diretiva script-src. Este teste confere todas as páginas de docs/, para uma
página nova ou regenerada não voltar a depender de 'unsafe-inline'.

    python -m unittest tests.test_csp -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
RE_CSP = re.compile(r'Content-Security-Policy" content="([^"]*)"')
RE_ON = re.compile(r'\son[a-z]+\s*=', re.I)
RE_IMG = re.compile(r'<img\b[^>]*\bsrc="([^"]+)"', re.I)
RE_SRCSET = re.compile(r'\bsrcset="([^"]+)"', re.I)


class CspEstrita(unittest.TestCase):

    def test_nenhuma_pagina_libera_script_inline(self):
        for p in DOCS.rglob("*.html"):
            html = p.read_text(encoding="utf-8")
            m = RE_CSP.search(html)
            self.assertIsNotNone(m, p.relative_to(DOCS).as_posix())
            d = {x.split()[0]: x.split()[1:] for x in (y.strip() for y in m.group(1).split(";")) if x}
            ss = d.get("script-src", [])
            self.assertNotIn("'unsafe-inline'", ss, p.relative_to(DOCS).as_posix())
            self.assertNotIn("'unsafe-eval'", ss, p.relative_to(DOCS).as_posix())
            for h in (x for x in ss if x.startswith("'sha256-")):
                self.assertRegex(h, r"^'sha256-[A-Za-z0-9+/]+=?'$")

    def test_sem_handler_inline_que_o_hash_nao_cobre(self):
        for p in DOCS.rglob("*.html"):
            html = p.read_text(encoding="utf-8")
            self.assertIsNone(RE_ON.search(html), p.relative_to(DOCS).as_posix())
            self.assertNotRegex(html, r'href="javascript:', p.relative_to(DOCS).as_posix())

    def test_hashes_conferem_com_os_scripts_das_paginas(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        from csp_hashes import hashes_inline, reescreve_csp
        for rel in ("index.html", "embed.html", "embed-correcao.html", "reajuste/igpm-julho-2026/index.html",
                    "correcao/ipca/index.html", "var.html", "admin/index.html"):
            p = DOCS / rel
            if not p.is_file():
                continue
            html = p.read_text(encoding="utf-8")
            self.assertEqual(reescreve_csp(html, hashes_inline(html), rel), html, rel)

class CspVlibras(unittest.TestCase):
    """Fase 3 do painel: páginas PT com painel liberam as origens do VLibras.

    O tradutor de Libras só carrega sob demanda, no toque do botão, mas
    a CSP precisa liberar de antemão as origens do serviço, e só elas:
    código de vlibras.gov.br via jsDelivr, tradução e dicionário nos
    subdomínios do VLibras, player em iframe dessas origens e o serviço
    de métricas do próprio widget (PostHog). Quem aplica é o
    garante_csp_vlibras do sync_nav; EN, Radar e embeds ficam de fora.
    """

    def _csp(self, rel):
        html = (DOCS / rel).read_text(encoding="utf-8")
        m = RE_CSP.search(html)
        self.assertIsNotNone(m, rel)
        return {x.split()[0]: x.split()[1:]
                for x in (y.strip() for y in m.group(1).split(";")) if x}

    def test_pagina_pt_libera_as_origens_do_vlibras(self):
        for rel in ("index.html", "acessibilidade/index.html",
                    "privacidade/index.html", "correcao/ipca/index.html",
                    "noticias/focus-ipca-2027-5-38-pib-0-60/index.html"):
            d = self._csp(rel)
            for origem in ("https://vlibras.gov.br", "https://cdn.jsdelivr.net"):
                for diretiva in ("script-src", "img-src", "connect-src", "frame-src"):
                    self.assertIn(origem, d[diretiva], (rel, diretiva))
            self.assertIn("'self'", d["frame-src"], rel)
            for origem in ("https://traducao2.vlibras.gov.br",
                           "https://dicionario2.vlibras.gov.br",
                           "https://repositorio.vlibras.gov.br",
                           "https://us.i.posthog.com"):
                self.assertIn(origem, d["connect-src"], (rel, origem))

    def test_script_src_pt_so_tem_as_origens_esperadas(self):
        # Além do GoatCounter, que já estava lá, só entram as duas
        # origens do VLibras: nenhuma origem externa nova a mais.
        for rel in ("index.html", "correcao/ipca/index.html"):
            d = self._csp(rel)
            externas = {s for s in d["script-src"] if s.startswith("https://")}
            self.assertLessEqual(externas, {"https://gc.zgo.at",
                                            "https://vlibras.gov.br",
                                            "https://cdn.jsdelivr.net"}, rel)
            self.assertIn("https://vlibras.gov.br", externas, rel)
            self.assertIn("https://cdn.jsdelivr.net", externas, rel)

    def test_en_e_embeds_sem_origem_do_vlibras(self):
        for rel in ("en/index.html", "embed.html", "embed-correcao.html"):
            html = (DOCS / rel).read_text(encoding="utf-8")
            self.assertNotIn("vlibras.gov.br", html, rel)
            self.assertNotIn("cdn.jsdelivr.net", html, rel)
            self.assertNotIn("posthog", html, rel)

    def test_todas_as_paginas_pt_com_painel_tem_as_origens(self):
        n = 0
        for p in DOCS.rglob("*.html"):
            rel = p.relative_to(DOCS).as_posix()
            if rel.startswith(("en/", "radar/")):
                continue
            if rel in ("embed.html", "embed-correcao.html", "embed-indice.html", "admin/index.html"):
                continue
            n += 1
            d = self._csp(rel)
            self.assertIn("https://vlibras.gov.br", d.get("script-src", []), rel)
            self.assertIn("https://cdn.jsdelivr.net", d.get("script-src", []), rel)
            self.assertIn("https://vlibras.gov.br", d.get("frame-src", []), rel)
        self.assertGreater(n, 500)


class CspImagensExternas(unittest.TestCase):
    """Toda imagem externa de uma página precisa constar do img-src dela.

    O caso que ensinou: o selo de conformidade do Refy entrou no site
    pelo PR #328 sem a origem refy.design no img-src de página
    nenhuma, e o navegador bloqueava a imagem em silêncio (os selos do
    Carimbo e da ODI aparecem porque as origens deles já estavam na
    lista da home). A conferência é sobre o docs/ gerado, página a
    página: a origem de cada <img> externo (src e srcset) tem que
    estar no img-src da CSP da própria página. A origem do próprio
    site conta como 'self', e um img-src com o curinga https: cobre
    qualquer origem.
    """

    PROPRIA = "https://observatoriodetaxas.tec.br"

    def _img_src(self, rel, html):
        m = RE_CSP.search(html)
        self.assertIsNotNone(m, rel)
        d = {x.split()[0]: x.split()[1:]
             for x in (y.strip() for y in m.group(1).split(";")) if x}
        self.assertIn("img-src", d, rel)
        return d["img-src"]

    def _origens(self, html):
        urls = list(RE_IMG.findall(html))
        for srcset in RE_SRCSET.findall(html):
            urls += [p.strip().split(" ")[0] for p in srcset.split(",")]
        return {"https://" + urlparse(u).netloc
                for u in urls if u.startswith("https://")}

    def test_toda_imagem_externa_esta_no_img_src_da_pagina(self):
        n = 0
        for p in DOCS.rglob("*.html"):
            rel = p.relative_to(DOCS).as_posix()
            html = p.read_text(encoding="utf-8")
            img_src = self._img_src(rel, html)
            for origem in self._origens(html):
                if origem == self.PROPRIA:
                    continue
                self.assertTrue(
                    origem in img_src or "https:" in img_src,
                    f"{rel}: {origem} fora do img-src")
            n += 1
        self.assertGreater(n, 500)

    def test_selos_da_home_liberados_no_img_src(self):
        # Os três selos em imagem da seção "Selos e auditorias
        # públicas" da home: Carimbo, ODI e Refy.
        html = (DOCS / "index.html").read_text(encoding="utf-8")
        img_src = self._img_src("index.html", html)
        for origem in ("https://carimbo.tec.br",
                       "https://certificates.theodi.org",
                       "https://refy.design"):
            self.assertIn(origem, img_src, origem)


if __name__ == "__main__":
    unittest.main()
