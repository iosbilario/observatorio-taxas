"""Motor da calculadora de DARF em atraso (docs/calc-darf.js + calc-nucleo.js).

O código testado roda em node, os mesmos arquivos servidos ao navegador.
As referências são uma reimplementação em Decimal a partir das regras de
regras/darf-atraso.json, e o caso T5 do plano de calculadoras, com os
valores esperados calculados em Decimal a partir da Lei 9.430/1996,
art. 61: multa de mora de 0,33% por dia, limitada a 20%, e juros pela
Selic acumulada mensalmente mais 1% no mês do pagamento.

    python -m unittest tests.test_calc_darf -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path

getcontext().prec = 50
ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
REGRAS = json.loads((ROOT / "regras" / "darf-atraso.json").read_text(encoding="utf-8"))
HISTORICO = json.loads((ROOT / "docs" / "data" / "4390_history.json").read_text(encoding="utf-8"))

FIXTURE_T5 = [{"data": "01/06/2026", "valor": "1.10"},
              {"data": "01/07/2026", "valor": "1.10"}]


def js(expr: str, **dados) -> object:
    prog = (f"const D=require({json.dumps(str(ROOT / 'docs' / 'calc-darf.js'))});"
            + "".join(f"const {k}={json.dumps(v)};" for k, v in dados.items())
            + f"process.stdout.write(JSON.stringify(({expr})));")
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def calcular(**entrada):
    return js("D.calcular(R, E)", R=REGRAS, E=entrada)


def cent(x: Decimal) -> int:
    return int((x * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def ref(valor_cent: int, vencimento: str, pagamento: str, selic: dict) -> dict:
    """Referência independente em Decimal. selic: {(ano, mês): Decimal %}."""
    v = date.fromisoformat(vencimento)
    p = date.fromisoformat(pagamento)
    dias = (p - v).days
    if dias <= 0:
        return {"dias": 0, "multa": 0, "juros": 0, "total": valor_cent}
    valor = Decimal(valor_cent) / 100
    multa = cent(valor * min(Decimal("0.0033") * dias, Decimal("0.2")))
    juros = 0
    if (v.year, v.month) != (p.year, p.month):
        soma = Decimal(0)
        ano, mes = v.year, v.month
        while True:
            mes += 1
            if mes > 12:
                mes, ano = 1, ano + 1
            if (ano, mes) == (p.year, p.month):
                break
            soma += selic[(ano, mes)]
        juros = cent(valor * (soma + 1) / 100)
    return {"dias": dias, "multa": multa, "juros": juros,
            "total": valor_cent + multa + juros}


def selic_decimal(historico) -> dict:
    out = {}
    for ponto in historico:
        d, m, a = ponto["data"].split("/")
        out[(int(a), int(m))] = Decimal(ponto["valor"])
    return out


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestCasoDoPlano(unittest.TestCase):
    def test_t5_multa_no_teto_e_juros_de_dois_meses(self):
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-08-20", selic=FIXTURE_T5)
        esperado = ref(100_000, "2026-05-29", "2026-08-20", selic_decimal(FIXTURE_T5))
        self.assertEqual(r["diasAtraso"], 83)
        self.assertEqual(r["diasAtraso"], esperado["dias"])
        self.assertAlmostEqual(r["multaPercentualBruta"], 0.2739, places=10)
        self.assertEqual(r["multaPercentual"], 0.2)
        self.assertTrue(r["tetoAplicado"])
        self.assertEqual(r["multaCentavos"], 20_000)
        self.assertEqual(r["multaCentavos"], esperado["multa"])
        self.assertAlmostEqual(r["jurosPercentual"], 3.20, places=10)
        self.assertEqual(r["jurosCentavos"], 3_200)
        self.assertEqual(r["jurosCentavos"], esperado["juros"])
        self.assertEqual(r["totalCentavos"], 123_200)
        self.assertEqual(r["totalCentavos"], esperado["total"])
        self.assertEqual([j["taxa"] for j in r["jurosMeses"]], [1.10, 1.10])

    def test_t5_com_a_serie_real_publicada(self):
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-08-20", selic=HISTORICO)
        esperado = ref(100_000, "2026-05-29", "2026-08-20", selic_decimal(HISTORICO))
        self.assertEqual(r["multaCentavos"], esperado["multa"])
        self.assertEqual(r["jurosCentavos"], esperado["juros"])
        self.assertEqual(r["totalCentavos"], esperado["total"])
        self.assertEqual(len(r["jurosMeses"]), 2)


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestRegras(unittest.TestCase):
    def test_multa_sem_teto(self):
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-06-08", selic=[])
        self.assertEqual(r["diasAtraso"], 10)
        self.assertAlmostEqual(r["multaPercentual"], 0.033, places=10)
        self.assertFalse(r["tetoAplicado"])
        self.assertEqual(r["multaCentavos"], 3_300)

    def test_fronteira_do_teto_60_e_61_dias(self):
        base = dict(valorCentavos=100_000, vencimento="2026-03-02",
                    selic=[{"data": "01/04/2026", "valor": "1.09"}])
        r60 = calcular(**base, pagamento="2026-05-01")
        self.assertEqual(r60["diasAtraso"], 60)
        self.assertAlmostEqual(r60["multaPercentual"], 0.198, places=10)
        self.assertFalse(r60["tetoAplicado"])
        r61 = calcular(**base, pagamento="2026-05-02")
        self.assertEqual(r61["diasAtraso"], 61)
        self.assertEqual(r61["multaPercentual"], 0.2)
        self.assertTrue(r61["tetoAplicado"])
        self.assertEqual(r61["multaCentavos"], 20_000)

    def test_pagamento_no_mes_do_vencimento_sem_juros(self):
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-05-30", selic=[])
        self.assertEqual(r["diasAtraso"], 1)
        self.assertEqual(r["multaCentavos"], 330)
        self.assertEqual(r["jurosCentavos"], 0)
        self.assertEqual(r["jurosMeses"], [])
        self.assertEqual(r["totalCentavos"], 100_330)

    def test_pagamento_no_mes_seguinte_so_um_por_cento(self):
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-06-15", selic=[])
        self.assertEqual(r["diasAtraso"], 17)
        self.assertEqual(r["jurosMeses"], [])
        self.assertAlmostEqual(r["jurosPercentual"], 1.0, places=10)
        self.assertEqual(r["jurosCentavos"], 1_000)

    def test_pagamento_no_vencimento_sem_acrescimo(self):
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-05-29", selic=[])
        self.assertEqual(r["diasAtraso"], 0)
        self.assertEqual(r["multaCentavos"], 0)
        self.assertEqual(r["jurosCentavos"], 0)
        self.assertEqual(r["totalCentavos"], 100_000)

    def test_virada_de_ano_nos_meses_de_juros(self):
        selic = [{"data": "01/12/2025", "valor": "1.20"},
                 {"data": "01/01/2026", "valor": "1.16"}]
        r = calcular(valorCentavos=100_000, vencimento="2025-11-28",
                     pagamento="2026-02-10", selic=selic)
        esperado = ref(100_000, "2025-11-28", "2026-02-10", selic_decimal(selic))
        self.assertEqual([j["mes"] for j in r["jurosMeses"]], ["2025-12", "2026-01"])
        self.assertEqual(r["jurosCentavos"], esperado["juros"])
        self.assertEqual(r["totalCentavos"], esperado["total"])

    def test_memoria_e_legislacao_presentes(self):
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-08-20", selic=FIXTURE_T5)
        self.assertGreaterEqual(len(r["memoria"]), 4)
        self.assertIn("Lei nº 9.430/1996, art. 61", r["legislacao"])
        self.assertTrue(any("Sicalc" in a for a in r["avisos"]))

    def test_recusas(self):
        # Mês do meio sem taxa na série: recusa, sem estimar.
        r = calcular(valorCentavos=100_000, vencimento="2026-05-29",
                     pagamento="2026-09-20", selic=FIXTURE_T5)
        self.assertIn("erro", r)
        self.assertIn("4390", r["erro"])
        # Vencimento antes da vigência da regra (1997-01-01).
        self.assertIn("erro", calcular(valorCentavos=100_000, vencimento="1996-05-29",
                                       pagamento="1996-08-20", selic=FIXTURE_T5))
        # Valor e datas inválidos.
        self.assertIn("erro", calcular(valorCentavos=0, vencimento="2026-05-29",
                                       pagamento="2026-08-20", selic=FIXTURE_T5))
        self.assertIn("erro", calcular(valorCentavos=-100, vencimento="2026-05-29",
                                       pagamento="2026-08-20", selic=FIXTURE_T5))
        self.assertIn("erro", calcular(valorCentavos=100_000, vencimento="29/05/2026",
                                       pagamento="2026-08-20", selic=FIXTURE_T5))
        self.assertIn("erro", calcular(valorCentavos=100_000, vencimento="2026-05-29",
                                       pagamento="2026-02-30", selic=FIXTURE_T5))

    def test_indice_selic(self):
        idx = js("D.indiceSelic(H)", H=[{"data": "01/06/2026", "valor": "1.10"},
                                        {"data": "01/07/2026", "valor": "1.22"},
                                        {"data": "ruim", "valor": "1.00"},
                                        {"data": "01/08/2026", "valor": "x"}])
        self.assertEqual(idx, {"2026-06": 1.10, "2026-07": 1.22})


if __name__ == "__main__":
    unittest.main()
