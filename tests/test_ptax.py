"""Consulta da PTAX por data (/ptax-por-data/, docs/ptax.js).

Três frentes:
  - o núcleo JS em node, com um histórico de mentira de poucos dias úteis:
    dia exato, fim de semana caindo no dia útil anterior, data depois do
    último boletim, data antes do primeiro boletim da moeda;
  - o arquivo profundo data/ptax_historico.json: dólar desde 01/07/1994
    (primeiro dia do real, R$ 1,0000) e euro desde 31/12/1998;
  - a página e o asset gerados: controles com os limites certos e o asset
    docs/data/ptax.json cobrindo do início do real ao último boletim vivo,
    com valores iguais aos das séries em forma parseada.

    python -m unittest tests.test_ptax -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "docs" / "ptax.js"
NODE = shutil.which("node")


def js(expr: str, **dados) -> object:
    prog = (f"const P=require({json.dumps(str(JS))});"
            + "".join(f"const {k}={json.dumps(v)};" for k, v in dados.items())
            + f"process.stdout.write(JSON.stringify(({expr})));")
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


ASSET_MINI = {"series": {
    "1": [["2026-12-21", "5.6759"], ["2026-12-22", "5.6635"], ["2026-12-23", "5.6568"],
          ["2026-12-24", "5.6779"]],
    "21619": [["1998-12-31", "1.4160954"], ["1999-01-04", "1.4028473"]],
}}


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestNucleoJS(unittest.TestCase):
    def busca(self, cod, iso):
        return js("P.buscar(P.montar(asset), cod, iso)", asset=ASSET_MINI, cod=cod, iso=iso)

    def test_dia_exato(self):
        r = self.busca("1", "2026-12-23")
        self.assertEqual(r["estado"], "exata")
        self.assertEqual(r["data"], "2026-12-23")
        self.assertAlmostEqual(r["valor"], 5.6568, places=6)
        self.assertAlmostEqual(r["variacao"], (5.6568 / 5.6635 - 1) * 100, places=6)

    def test_fim_de_semana_cai_no_dia_util_anterior(self):
        # 26/12/2026 é sábado e 25/12 é feriado: vale o boletim de 24/12.
        r = self.busca("1", "2026-12-26")
        self.assertEqual(r["estado"], "anterior")
        self.assertEqual(r["data"], "2026-12-24")
        self.assertAlmostEqual(r["valor"], 5.6779, places=6)

    def test_depois_do_ultimo_boletim(self):
        r = self.busca("1", "2027-01-15")
        self.assertEqual(r["estado"], "ultima")
        self.assertEqual(r["data"], "2026-12-24")

    def test_antes_do_primeiro_boletim_da_moeda(self):
        r = self.busca("21619", "1998-06-01")
        self.assertEqual(r["estado"], "antes")
        self.assertEqual(r["primeira"], "1998-12-31")

    def test_primeiro_dia_sem_anterior(self):
        r = self.busca("21619", "1998-12-31")
        self.assertEqual(r["estado"], "exata")
        self.assertIsNone(r["anterior"])


class TestArquivoProfundo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prof = json.loads((ROOT / "data" / "ptax_historico.json").read_text(encoding="utf-8"))

    def test_dolar_comeca_no_primeiro_dia_do_real(self):
        dolar = self.prof["series"]["1"]
        self.assertEqual(dolar[0], ["1994-07-01", "1.0000"])
        self.assertEqual(dolar[-1][0], "2014-12-31")

    def test_euro_comeca_na_vespera_do_lancamento(self):
        euro = self.prof["series"]["21619"]
        self.assertEqual(euro[0][0], "1998-12-31")
        self.assertEqual(euro[-1][0], "2014-12-31")

    def test_sem_valores_em_cruzeiros_reais(self):
        # Nada antes de 01/07/1994: é onde a série muda de moeda.
        for cod, pts in self.prof["series"].items():
            self.assertGreaterEqual(pts[0][0], "1994-07-01", cod)


class TestPaginaEAsset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "docs" / "ptax-por-data" / "index.html").read_text(encoding="utf-8")
        cls.asset = json.loads((ROOT / "docs" / "data" / "ptax.json").read_text(encoding="utf-8"))

    def test_controles_com_limites(self):
        self.assertIn('id="form-ptax"', self.html)
        self.assertIn('id="moeda"', self.html)
        self.assertIn('min="1994-07-01"', self.html)
        for cod in ("1", "10813", "21619"):
            self.assertIn(f'<option value="{cod}"', self.html)

    def test_asset_cobre_do_real_ao_ultimo_boletim(self):
        dolar = self.asset["series"]["1"]
        self.assertEqual(dolar[0], ["1994-07-01", "1.0000"])
        vivo = json.loads((ROOT / "data" / "1.json").read_text(encoding="utf-8"))
        d, m, a = vivo["data"].split("/")
        self.assertEqual(dolar[-1], [f"{a}-{m}-{d}", vivo["valor"]])

    def test_asset_bate_com_o_historico_vivo(self):
        por_data = dict(self.asset["series"]["1"])
        for p in json.loads((ROOT / "data" / "1_history.json").read_text(encoding="utf-8")):
            d, m, a = p["data"].split("/")
            self.assertEqual(float(por_data[f"{a}-{m}-{d}"]), float(p["valor"]), p["data"])


if __name__ == "__main__":
    unittest.main()
