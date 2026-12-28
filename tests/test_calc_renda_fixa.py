"""Motor do Comparador de renda fixa (docs/calc-renda-fixa.js + calc-nucleo.js).

O código testado roda em node, os mesmos arquivos servidos ao navegador.
As referências são uma reimplementação em Decimal a partir das regras de
regras/renda-fixa.json, e os casos T1 a T4 do plano de calculadoras, com os
valores esperados calculados em Decimal a partir das fontes oficiais:
tabela regressiva da Lei 11.033/2004, IOF do Decreto 6.306/2007 e o regime
de LCI e LCA da Lei 15.588/2026 (arts. 36 e 38).

    python -m unittest tests.test_calc_renda_fixa -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from decimal import ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path

getcontext().prec = 50
ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
REGRAS = json.loads((ROOT / "regras" / "renda-fixa.json").read_text(encoding="utf-8"))


def js(expr: str, **dados) -> object:
    prog = (f"const RF=require({json.dumps(str(ROOT / 'docs' / 'calc-renda-fixa.js'))});"
            + "".join(f"const {k}={json.dumps(v)};" for k, v in dados.items())
            + f"process.stdout.write(JSON.stringify(({expr})));")
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def comparar(**entrada):
    return js("RF.comparar(R, E)", R=REGRAS, E=entrada)


def cent(x: Decimal) -> int:
    return int((x * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def ref_bruto(valor_cent: int, taxa: str, dias: int) -> int:
    valor = Decimal(valor_cent) / 100
    return cent(valor * ((1 + Decimal(taxa)) ** (Decimal(dias) / 365) - 1))


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestCasosDoPlano(unittest.TestCase):
    def test_t1_cdb_200_dias(self):
        r = comparar(produto="cdb", valorCentavos=1_000_000, dias=200, taxaAnual=0.12,
                     dataAplicacao="2026-12-28")
        self.assertEqual(r["rendimentoBrutoCentavos"], 64067)
        self.assertEqual(r["rendimentoBrutoCentavos"], ref_bruto(1_000_000, "0.12", 200))
        self.assertEqual(r["iofCentavos"], 0)
        self.assertEqual(r["irCentavos"], 12813)
        self.assertEqual(r["valorLiquidoCentavos"], 1051254)

    def test_t2_cdb_10_dias_com_iof(self):
        r = comparar(produto="cdb", valorCentavos=1_000_000, dias=10, taxaAnual=0.12,
                     dataAplicacao="2026-12-28")
        self.assertEqual(r["rendimentoBrutoCentavos"], 3110)
        self.assertEqual(r["aliquotaIOF"], 66)
        self.assertEqual(r["iofCentavos"], 2053)
        self.assertEqual(r["irCentavos"], 238)
        self.assertEqual(r["valorLiquidoCentavos"], 1000819)

    def test_t3_lci_dois_regimes_pela_emissao(self):
        base = dict(produto="lci", valorCentavos=1_000_000, dias=400, taxaAnual=0.11)
        isenta = comparar(**base, dataAplicacao="2026-06-01", dataEmissao="2026-06-01")
        self.assertEqual(isenta["rendimentoBrutoCentavos"], 121164)
        self.assertEqual(isenta["irCentavos"], 0)
        self.assertEqual(isenta["valorLiquidoCentavos"], 1121164)
        nova = comparar(**base, dataAplicacao="2027-06-01", dataEmissao="2027-06-01")
        self.assertEqual(nova["irCentavos"], 6058)
        self.assertEqual(nova["valorLiquidoCentavos"], 1115106)

    def test_t3_regime_e_da_emissao_nao_do_resgate(self):
        # Emitida em 2026 e aplicada de novo em 2028 no papel: segue isenta.
        r = comparar(produto="lca", valorCentavos=1_000_000, dias=400, taxaAnual=0.11,
                     dataAplicacao="2028-06-01", dataEmissao="2026-12-30")
        self.assertEqual(r["irCentavos"], 0)
        self.assertTrue(r["isento"])

    def test_t4_equivalencia_percentual_cdi(self):
        v = js("RF.percentualCDIEquivalente(R, '2026-12-28', 90, 800)", R=REGRAS)
        self.assertAlmostEqual(v, 90 / 0.85, places=10)
        self.assertAlmostEqual(v, 105.88, places=2)

    def test_equivalencia_taxa(self):
        v = js("RF.taxaCDBEquivalente(R, '2026-12-28', 0.11, 200)", R=REGRAS)
        self.assertAlmostEqual(v, 0.11 / 0.80, places=12)


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestRegras(unittest.TestCase):
    def test_faixas_nas_fronteiras(self):
        for dias, aliq in ((180, 0.225), (181, 0.20), (360, 0.20), (361, 0.175),
                           (720, 0.175), (721, 0.15)):
            v = js("RF.aliquotaIR(R, '2026-12-28', D)", R=REGRAS, D=dias)
            self.assertEqual(v, aliq, dias)

    def test_iof_fronteira_29_30(self):
        self.assertEqual(js("RF.percentualIOF(R, '2026-12-28', 29)", R=REGRAS), 3)
        self.assertEqual(js("RF.percentualIOF(R, '2026-12-28', 30)", R=REGRAS), 0)
        self.assertEqual(js("RF.percentualIOF(R, '2026-12-28', 1)", R=REGRAS), 96)

    def test_tesouro_com_custodia(self):
        r = comparar(produto="tesouro", valorCentavos=1_000_000, dias=365, taxaAnual=0.12,
                     dataAplicacao="2026-12-28")
        self.assertEqual(r["rendimentoBrutoCentavos"], 120000)
        self.assertEqual(r["irCentavos"], 21000)
        self.assertEqual(r["custodiaCentavos"], 2000)
        self.assertEqual(r["valorLiquidoCentavos"], 1097000)

    def test_modo_percentual_do_cdi_contra_decimal(self):
        r = comparar(produto="cdb", valorCentavos=1_000_000, dias=365,
                     percentualCDI=110, cdiAnual=0.1365, dataAplicacao="2026-12-28")
        taxa_ref = (1 + Decimal("0.1365")) ** (Decimal("1.1")) - 1
        bruto_ref = cent(Decimal(10000) * ((1 + taxa_ref) - 1))
        self.assertEqual(r["rendimentoBrutoCentavos"], bruto_ref)

    def test_rentabilidade_real(self):
        r = comparar(produto="cdb", valorCentavos=1_000_000, dias=365, taxaAnual=0.12,
                     dataAplicacao="2026-12-28", inflacaoPeriodo=0.0482)
        nominal = Decimal(99000) / Decimal(1000000)
        real = (1 + nominal) / (1 + Decimal("0.0482")) - 1
        self.assertAlmostEqual(r["rentabilidadeReal"], float(real), places=12)

    def test_memoria_e_legislacao_presentes(self):
        r = comparar(produto="cdb", valorCentavos=1_000_000, dias=200, taxaAnual=0.12,
                     dataAplicacao="2026-12-28")
        self.assertGreaterEqual(len(r["memoria"]), 3)
        self.assertIn("Lei nº 11.033/2004, art. 1º", r["legislacao"])
        self.assertTrue(any("Simulação" in a for a in r["avisos"]))

    def test_recusas(self):
        self.assertIn("erro", comparar(produto="poupanca", valorCentavos=1000, dias=30,
                                       taxaAnual=0.1, dataAplicacao="2026-12-28"))
        self.assertIn("erro", comparar(produto="cdb", valorCentavos=1000, dias=30,
                                       taxaAnual=0.1, dataAplicacao="2004-01-01"))
        self.assertIn("erro", comparar(produto="lci", valorCentavos=1000, dias=30,
                                       taxaAnual=0.1, dataAplicacao="2026-12-28"))
        self.assertIn("erro", comparar(produto="cdb", valorCentavos=-5, dias=30,
                                       taxaAnual=0.1, dataAplicacao="2026-12-28"))
        self.assertIn("erro", comparar(produto="cdb", valorCentavos=1000, dias=0,
                                       taxaAnual=0.1, dataAplicacao="2026-12-28"))


class TestContratoDasRegras(unittest.TestCase):
    """Fase 0: toda família tem versões com vigência, fonte e conferência."""

    def test_todas_as_familias_no_contrato(self):
        for nome in ("renda-fixa", "bolsa", "darf-atraso", "credito"):
            dados = json.loads((ROOT / "regras" / f"{nome}.json").read_text(encoding="utf-8"))
            self.assertEqual(dados["familia"], nome)
            self.assertTrue(dados["versoes"], nome)
            for v in dados["versoes"]:
                self.assertIn("de", v["vigencia"])
                self.assertIn("ate", v["vigencia"])
                self.assertTrue(v["fonte"]["documento"], nome)
                self.assertTrue(v["fonte"]["url"].startswith("http"), nome)
                self.assertTrue(v["fonte"]["conferido_em"], nome)
                self.assertTrue(v["parametros"], nome)

    def test_fontes_md_cobre_as_familias(self):
        fontes = (ROOT / "regras" / "FONTES.md").read_text(encoding="utf-8")
        for nome in ("renda-fixa", "bolsa", "darf-atraso", "credito"):
            self.assertIn(f"{nome}.json", fontes)


if __name__ == "__main__":
    unittest.main()
