"""Título dinâmico por mês nos hubs de reajuste e correção monetária.

    python -m unittest tests.test_titulo_dinamico -v
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

import build_pages as bp  # noqa: E402


def titulo(pagina: str) -> str:
    html = (DOCS / pagina / "index.html").read_text(encoding="utf-8")
    return re.search(r"<title>(.*?)</title>", html).group(1)


class TestTituloDinamico(unittest.TestCase):
    def aniversario_esperado(self) -> str:
        refs = []
        for info in bp.INDICES.values():
            hist = bp.load_history(info["codigo"])
            if len(hist) >= 12:
                refs.append(hist[-1]["dt"])
        return bp.mes_ano(bp._vizinho(max(refs), 1))

    def test_hub_reajuste_traz_mes_de_aniversario_corrente(self):
        self.assertIn(f"Reajuste de aluguel em {self.aniversario_esperado()}", titulo("reajuste"))

    def test_hub_correcao_traz_mes_corrente(self):
        self.assertIn(f"Correção monetária em {self.aniversario_esperado()}", titulo("correcao"))


if __name__ == "__main__":
    unittest.main()
