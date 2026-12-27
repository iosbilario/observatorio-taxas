"""PTAX do ano, mês a mês (/ptax/ e /ptax/<ano>/).

A referência é calculada aqui, direto de data/1_history.json e de
data/ptax_historico.json, em forma parseada: o fechamento, a média, a máxima
e a mínima de dezembro de 2026 na página têm que bater com essa conta. E
1994, o primeiro ano, começa em julho e não tem euro.

    python -m unittest tests.test_ptax_anos -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_ptax_anos as anos  # noqa: E402


def stats(pontos: list[tuple[str, float]], mes: str) -> dict:
    vals = [v for d, v in pontos if d.startswith(mes)]
    return {"ultimo": vals[-1], "media": sum(vals) / len(vals),
            "maxima": max(vals), "minima": min(vals)}


class TestResumoMensal(unittest.TestCase):
    def test_conta_do_mes(self):
        pts = [["2026-12-21", "5.6759"], ["2026-12-22", "5.6635"],
               ["2026-12-23", "5.6568"], ["2026-12-24", "5.6779"],
               ["2026-11-30", "5.7000"]]
        r = anos.resumo_mensal(pts)
        self.assertEqual(set(r), {"2026-12", "2026-11"})
        dez = r["2026-12"]
        self.assertAlmostEqual(dez["ultimo"], 5.6779)
        self.assertAlmostEqual(dez["media"], (5.6759 + 5.6635 + 5.6568 + 5.6779) / 4)
        self.assertAlmostEqual(dez["maxima"], 5.6779)
        self.assertAlmostEqual(dez["minima"], 5.6568)
        self.assertEqual(dez["dias"], 4)


class TestPaginasGeradas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hub = (ROOT / "docs" / "ptax" / "index.html").read_text(encoding="utf-8")
        cls.p2026 = (ROOT / "docs" / "ptax" / "2026" / "index.html").read_text(encoding="utf-8")
        cls.p1994 = (ROOT / "docs" / "ptax" / "1994" / "index.html").read_text(encoding="utf-8")

    def _pontos_dolar(self) -> list[tuple[str, float]]:
        prof = json.loads((ROOT / "data" / "ptax_historico.json").read_text(encoding="utf-8"))
        pts = [(d, float(v)) for d, v in prof["series"]["1"]]
        for p in json.loads((ROOT / "data" / "1_history.json").read_text(encoding="utf-8")):
            d, m, a = p["data"].split("/")
            pts.append((f"{a}-{m}-{d}", float(p["valor"])))
        return sorted(set(pts))

    def test_dezembro_2026_bate_com_a_fonte(self):
        ref = stats(self._pontos_dolar(), "2026-12")
        for valor in (ref["ultimo"], ref["media"], ref["maxima"], ref["minima"]):
            txt = f"{valor:.4f}".replace(".", ",")
            self.assertIn(f"R$ {txt}", self.p2026)

    def test_1994_comeca_em_julho_e_sem_euro(self):
        self.assertNotIn("<td>junho</td>", self.p1994)
        self.assertIn("<td>julho</td>", self.p1994)
        self.assertIn('<td class="num">—</td>', self.p1994)

    def test_hub_lista_todos_os_anos(self):
        for ano in range(1994, 2027):
            self.assertIn(f'href="/ptax/{ano}/"', self.hub, ano)


if __name__ == "__main__":
    unittest.main()
