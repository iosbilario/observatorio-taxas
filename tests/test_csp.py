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

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
RE_CSP = re.compile(r'Content-Security-Policy" content="([^"]*)"')
RE_ON = re.compile(r'\son[a-z]+\s*=', re.I)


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


if __name__ == "__main__":
    unittest.main()
