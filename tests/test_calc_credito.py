"""Motor da calculadora de empréstimos e financiamentos
(docs/calc-credito.js + calc-nucleo.js).

O código testado roda em node, os mesmos arquivos servidos ao navegador.
As referências são uma reimplementação em Decimal a partir das regras de
regras/credito.json, e os casos T11 a T16 do plano de calculadoras,
calculados em Decimal a partir do Decreto 6.306/2007, art. 7º, e da
Resolução CMN 4.881/2020, art. 4º (memória no relatório da frente 5).

Divergência conhecida e documentada: no T11, a Calculadora do Cidadão
publica total pago de R$ 1.354,80 e juros de R$ 64,80, que são 4 vezes a
prestação arredondada e o total menos o principal. A convenção deste
motor (a mesma que reproduz o T13 parcela a parcela) arredonda os juros
ao centavo por mês e ajusta a última parcela pelo saldo, o que dá
R$ 1.354,81 e R$ 64,81: um centavo acima nos dois. A prestação de
R$ 338,70, que é o número do exemplo oficial, sai exata.

    python -m unittest tests.test_calc_credito -v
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
REGRAS = json.loads((ROOT / "regras" / "credito.json").read_text(encoding="utf-8"))
DIARIA = Decimal("0.000082")
ADICIONAL = Decimal("0.0038")
CARGA_MAX = Decimal("0.03373")


def js(expr: str, **dados) -> object:
    prog = (f"const C=require({json.dumps(str(ROOT / 'docs' / 'calc-credito.js'))});"
            + "".join(f"const {k}={json.dumps(v)};" for k, v in dados.items())
            + f"process.stdout.write(JSON.stringify(({expr})));")
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def simular(**entrada):
    return js("C.simular(R, E)", R=REGRAS, E=entrada)


def antecipar(**entrada):
    return js("C.antecipar(E)", E=entrada)


def cent(x: Decimal) -> int:
    return int((x * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def somar_meses(d: date, k: int) -> date:
    total = d.year * 12 + (d.month - 1) + k
    ano, mes = total // 12, total % 12 + 1
    if mes == 12:
        ultimo = 31
    else:
        ultimo = (date(ano, mes + 1, 1) - date(ano, mes, 1)).days
    return date(ano, mes, min(d.day, ultimo))


def cronograma_ref(saldo_cent: int, taxa: Decimal, n: int, sistema: str,
                   carencia: int, modo: str, lib: date) -> list:
    linhas, saldo = [], saldo_cent
    for g in range(1, carencia + 1):
        juros = cent(Decimal(saldo) / 100 * taxa)
        if modo == "capitaliza":
            saldo += juros
            linhas.append(("carencia", somar_meses(lib, g), juros, 0, 0, saldo))
        else:
            linhas.append(("carencia", somar_meses(lib, g), juros, 0, juros, saldo))
    if sistema == "price":
        fixa = (cent(Decimal(saldo) / 100 / n) if taxa == 0 else
                cent(Decimal(saldo) / 100 * taxa / (1 - (1 + taxa) ** (-n))))
    else:
        fixa = cent(Decimal(saldo) / 100 / n)
    for k in range(1, n + 1):
        juros = cent(Decimal(saldo) / 100 * taxa)
        if k == n:
            amort, parc = saldo, saldo + juros
        elif sistema == "price":
            parc, amort = fixa, fixa - juros
        else:
            amort, parc = fixa, fixa + juros
        saldo -= amort
        linhas.append(("parcela", somar_meses(lib, carencia + k), juros, amort, parc, saldo))
    return linhas


def iof_ref(valor_cent: int, base: list, lib: date) -> tuple:
    soma = Decimal(0)
    for tipo, data_v, _j, amort, _p, _s in base:
        if tipo != "parcela":
            continue
        soma += Decimal(amort) / 100 * DIARIA * min((data_v - lib).days, 365)
    diario = cent(soma)
    adicional = cent(Decimal(valor_cent) / 100 * ADICIONAL)
    teto = cent(Decimal(valor_cent) / 100 * CARGA_MAX)
    return diario, adicional, min(diario + adicional, teto)


def cet_ref(fc0_cent: int, fluxos: list) -> Decimal:
    """fluxos: [(dias, centavos)]. Bisseção em Decimal sobre a fórmula
    do art. 4º da Resolução CMN 4.881/2020."""
    alvo = Decimal(fc0_cent) / 100

    def npv(r: Decimal) -> Decimal:
        return sum(Decimal(v) / 100 / (1 + r) ** (Decimal(d) / 365) for d, v in fluxos)

    lo, hi = Decimal("-0.999999"), Decimal(1)
    while npv(hi) > alvo:
        hi *= 2
    for _ in range(160):
        mid = (lo + hi) / 2
        if npv(mid) > alvo:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def pct2(x) -> Decimal:
    """Percentual com 2 casas, como a divulgação do CET."""
    return (Decimal(str(x)) * 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


BASE = dict(valorCentavos=1_000_000, taxaMensal=0.02, parcelas=12, sistema="price",
            dataLiberacao="2027-01-04", carenciaMeses=0, carenciaModo="juros",
            iofTratamento="financiado", tarifaCentavos=0, seguroMensalCentavos=0)


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestCasosDoPlano(unittest.TestCase):
    def test_t11_ancora_oficial_da_calculadora_do_cidadao(self):
        r = simular(valorCentavos=129_000, taxaMensal=0.0199, parcelas=4, sistema="price",
                    dataLiberacao="2026-12-04", carenciaMeses=0, carenciaModo="juros",
                    iofTratamento="nenhum", tarifaCentavos=0, seguroMensalCentavos=0)
        # A prestação do exemplo oficial sai exata.
        self.assertEqual(r["parcelaPriceCentavos"], 33_870)
        self.assertEqual(r["primeiraParcelaCentavos"], 33_870)
        # Total e juros um centavo acima do publicado pelo BCB, pela
        # convenção documentada no cabeçalho deste arquivo.
        self.assertEqual(r["totalPagoCentavos"], 135_481)
        self.assertEqual(r["totalJurosCentavos"], 6_481)
        ref = cronograma_ref(129_000, Decimal("0.0199"), 4, "price", 0, "juros", date(2026, 12, 4))
        self.assertEqual([l["parcelaCentavos"] for l in r["cronograma"]],
                         [x[4] for x in ref])

    def test_t12_sac_puro(self):
        r = simular(valorCentavos=12_000_000, taxaMensal=0.01, parcelas=12, sistema="sac",
                    dataLiberacao="2026-12-04", carenciaMeses=0, carenciaModo="juros",
                    iofTratamento="nenhum", tarifaCentavos=0, seguroMensalCentavos=0)
        self.assertEqual(r["amortSacCentavos"], 1_000_000)
        self.assertEqual(r["primeiraParcelaCentavos"], 1_120_000)
        self.assertEqual(r["ultimaParcelaCentavos"], 1_010_000)
        parcelas = [l["parcelaCentavos"] for l in r["cronograma"]]
        self.assertEqual(parcelas, [1_120_000 - 10_000 * k for k in range(12)])
        self.assertEqual(r["totalJurosCentavos"], 780_000)
        self.assertEqual(r["totalPagoCentavos"], 12_780_000)

    def test_t13_price_com_iof_financiado(self):
        r = simular(**BASE)
        lib = date(2027, 1, 4)
        base = cronograma_ref(1_000_000, Decimal("0.02"), 12, "price", 0, "juros", lib)
        self.assertEqual([l["dias"] for l in r["cronograma"]],
                         [31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 365])
        diario, adicional, total_iof = iof_ref(1_000_000, base, lib)
        self.assertEqual((diario, adicional, total_iof), (16_737, 3_800, 20_537))
        self.assertEqual(r["iof"]["diarioCentavos"], diario)
        self.assertEqual(r["iof"]["adicionalCentavos"], adicional)
        self.assertEqual(r["iof"]["totalCentavos"], total_iof)
        self.assertFalse(r["iof"]["tetoAplicado"])
        self.assertEqual(r["saldoFinanciadoCentavos"], 1_020_537)
        self.assertEqual(r["liquidoLiberadoCentavos"], 1_000_000)
        self.assertEqual(r["parcelaPriceCentavos"], 96_502)
        self.assertEqual(r["ultimaParcelaCentavos"], 96_496)
        self.assertEqual(r["totalPagoCentavos"], 1_158_018)
        self.assertEqual(r["totalJurosCentavos"], 137_481)
        fin = cronograma_ref(1_020_537, Decimal("0.02"), 12, "price", 0, "juros", lib)
        self.assertEqual([l["parcelaCentavos"] for l in r["cronograma"]], [x[4] for x in fin])
        self.assertEqual([l["amortizacaoCentavos"] for l in r["cronograma"]], [x[3] for x in fin])
        self.assertEqual([l["saldoCentavos"] for l in r["cronograma"]], [x[5] for x in fin])

    def test_t14_teto_do_iof(self):
        r = simular(valorCentavos=1_000_000, taxaMensal=0.0, parcelas=1, sistema="price",
                    dataLiberacao="2025-01-06", carenciaMeses=23, carenciaModo="juros",
                    iofTratamento="financiado", tarifaCentavos=0, seguroMensalCentavos=0)
        # Parcela única 24 meses depois da liberação: 730 dias, e a parte
        # diária para no teto de 365 dias.
        amort = [l for l in r["cronograma"] if l["tipo"] == "parcela"]
        self.assertEqual(len(amort), 1)
        self.assertEqual(amort[0]["dias"], 730)
        self.assertEqual(r["iof"]["diarioCentavos"], 29_930)
        self.assertEqual(r["iof"]["adicionalCentavos"], 3_800)
        self.assertEqual(r["iof"]["totalCentavos"], 33_730)
        self.assertTrue(r["iof"]["tetoAplicado"])

    def test_t15_cet_do_fluxo_do_t13(self):
        r = simular(**BASE)
        lib = date(2027, 1, 4)
        fin = cronograma_ref(1_020_537, Decimal("0.02"), 12, "price", 0, "juros", lib)
        fluxos = [((x[1] - lib).days, x[4]) for x in fin]
        esperado = cet_ref(1_000_000, fluxos)
        self.assertEqual(pct2(r["cet"]["anual"]), Decimal("32.03"))
        self.assertEqual(pct2(r["cet"]["anual"]), pct2(float(esperado)))
        self.assertEqual(pct2(r["cet"]["mensal"]), Decimal("2.34"))

    def test_t15_ancora_sem_encargos(self):
        # Um único pagamento de R$ 12.682,42 a 365 dias por R$ 10.000,00
        # liberados: CET de 26,82% ao ano, o (1,02)^12 - 1 da taxa pura.
        r = js("C.resolverCet(1000000, [{dias: 365, valorCent: 1268242}])")
        self.assertEqual(pct2(r), Decimal("26.82"))
        self.assertAlmostEqual(js("C.taxaAnualDeMensal(0.02)"), 0.268242, places=6)
        self.assertAlmostEqual(js("C.taxaMensalDeAnual(0.268242)"), 0.02, places=5)

    def test_t16_amortizacao_antecipada_sac(self):
        base = dict(saldoCentavos=6_000_000, taxaMensal=0.01, sistema="sac", restantes=6,
                    amortizacaoCentavos=1_000_000, aporteCentavos=3_000_000,
                    dataBase="2027-07-04")
        prazo = antecipar(**base, modo="prazo")
        self.assertEqual(prazo["novoSaldoCentavos"], 3_000_000)
        self.assertEqual([l["parcelaCentavos"] for l in prazo["cronograma"]],
                         [1_030_000, 1_020_000, 1_010_000])
        self.assertEqual(prazo["totalJurosCentavos"], 60_000)
        parcela = antecipar(**base, modo="parcela")
        self.assertEqual([l["parcelaCentavos"] for l in parcela["cronograma"]],
                         [530_000, 525_000, 520_000, 515_000, 510_000, 505_000])
        self.assertEqual(parcela["totalJurosCentavos"], 105_000)
        self.assertEqual(parcela["totalJurosCentavos"] - prazo["totalJurosCentavos"], 45_000)


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestRegrasERecusas(unittest.TestCase):
    def test_iof_descontado_reduz_o_liquido_e_sobe_o_cet(self):
        r = simular(**{**BASE, "iofTratamento": "descontado"})
        self.assertEqual(r["saldoFinanciadoCentavos"], 1_000_000)
        self.assertEqual(r["liquidoLiberadoCentavos"], 1_000_000 - 20_537)
        self.assertEqual(r["parcelaPriceCentavos"], 94_560)
        fin = simular(**BASE)
        self.assertGreater(r["cet"]["anual"], fin["cet"]["anual"])

    def test_tarifa_e_seguro_entram_no_cet_e_no_total(self):
        r = simular(**{**BASE, "tarifaCentavos": 20_000, "seguroMensalCentavos": 3_000})
        self.assertEqual(r["liquidoLiberadoCentavos"], 1_000_000 - 20_000)
        self.assertEqual(r["totalSeguroCentavos"], 36_000)
        self.assertEqual(r["totalPagoCentavos"], 1_158_018 + 36_000 + 20_000)
        sem = simular(**BASE)
        self.assertGreater(r["cet"]["anual"], sem["cet"]["anual"])
        # O seguro não amortiza: o saldo fecha em zero no mesmo prazo.
        self.assertEqual(r["cronograma"][-1]["saldoCentavos"], 0)

    def test_carencia_pagando_juros(self):
        r = simular(valorCentavos=1_000_000, taxaMensal=0.02, parcelas=10, sistema="sac",
                    dataLiberacao="2027-01-04", carenciaMeses=2, carenciaModo="juros",
                    iofTratamento="nenhum", tarifaCentavos=0, seguroMensalCentavos=0)
        car = [l for l in r["cronograma"] if l["tipo"] == "carencia"]
        self.assertEqual(len(car), 2)
        self.assertTrue(all(l["parcelaCentavos"] == 20_000 for l in car))
        self.assertTrue(all(l["saldoCentavos"] == 1_000_000 for l in car))
        ref = cronograma_ref(1_000_000, Decimal("0.02"), 10, "sac", 2, "juros", date(2027, 1, 4))
        self.assertEqual([l["parcelaCentavos"] for l in r["cronograma"]], [x[4] for x in ref])
        self.assertEqual([l["saldoCentavos"] for l in r["cronograma"]], [x[5] for x in ref])

    def test_carencia_com_capitalizacao(self):
        r = simular(valorCentavos=1_000_000, taxaMensal=0.02, parcelas=10, sistema="sac",
                    dataLiberacao="2027-01-04", carenciaMeses=2, carenciaModo="capitaliza",
                    iofTratamento="nenhum", tarifaCentavos=0, seguroMensalCentavos=0)
        car = [l for l in r["cronograma"] if l["tipo"] == "carencia"]
        self.assertTrue(all(l["parcelaCentavos"] == 0 for l in car))
        self.assertEqual(car[-1]["saldoCentavos"], 1_040_400)
        ref = cronograma_ref(1_000_000, Decimal("0.02"), 10, "sac", 2, "capitaliza", date(2027, 1, 4))
        self.assertEqual([l["saldoCentavos"] for l in r["cronograma"]], [x[5] for x in ref])

    def test_taxa_zero(self):
        r = simular(valorCentavos=120_000, taxaMensal=0.0, parcelas=12, sistema="price",
                    dataLiberacao="2027-01-04", carenciaMeses=0, carenciaModo="juros",
                    iofTratamento="nenhum", tarifaCentavos=0, seguroMensalCentavos=0)
        self.assertEqual(r["parcelaPriceCentavos"], 10_000)
        self.assertEqual(r["totalJurosCentavos"], 0)
        self.assertEqual(pct2(r["cet"]["anual"]), Decimal("0.00"))

    def test_antecipar_price_e_quitacao(self):
        r = antecipar(saldoCentavos=500_000, taxaMensal=0.02, sistema="price", restantes=6,
                      parcelaCentavos=90_000, aporteCentavos=200_000, modo="prazo",
                      dataBase="2027-03-04")
        self.assertEqual(r["novoSaldoCentavos"], 300_000)
        self.assertEqual(r["cronograma"][-1]["saldoCentavos"], 0)
        self.assertLess(r["parcelasRestantes"], 6)
        q = antecipar(saldoCentavos=500_000, taxaMensal=0.02, sistema="price", restantes=6,
                      parcelaCentavos=90_000, aporteCentavos=500_000, modo="parcela",
                      dataBase="2027-03-04")
        self.assertEqual(q["cronograma"], [])
        self.assertEqual(q["totalJurosCentavos"], 0)

    def test_memoria_legislacao_e_avisos(self):
        r = simular(**BASE)
        self.assertGreaterEqual(len(r["memoria"]), 5)
        self.assertTrue(any("Decreto nº 6.306/2007" in l for l in r["legislacao"]))
        self.assertTrue(any("4.881/2020" in l for l in r["legislacao"]))
        self.assertTrue(any("Não é oferta de crédito" in a for a in r["avisos"]))
        self.assertTrue(any("piso" in a for a in r["avisos"]))

    def test_recusas(self):
        self.assertIn("erro", simular(**{**BASE, "valorCentavos": 0}))
        self.assertIn("erro", simular(**{**BASE, "taxaMensal": -0.01}))
        self.assertIn("erro", simular(**{**BASE, "parcelas": 0}))
        self.assertIn("erro", simular(**{**BASE, "sistema": "americano"}))
        self.assertIn("erro", simular(**{**BASE, "dataLiberacao": "04/01/2027"}))
        self.assertIn("erro", simular(**{**BASE, "iofTratamento": "depois"}))
        # Liberação antes da vigência da regra (22/01/2015): sem parâmetro.
        self.assertIn("erro", simular(**{**BASE, "dataLiberacao": "2014-06-04"}))
        # Aporte maior que o saldo e aporte zero.
        self.assertIn("erro", antecipar(saldoCentavos=100_000, taxaMensal=0.01, sistema="sac",
                                        restantes=6, amortizacaoCentavos=20_000,
                                        aporteCentavos=100_001, modo="prazo",
                                        dataBase="2027-03-04"))
        self.assertIn("erro", antecipar(saldoCentavos=100_000, taxaMensal=0.01, sistema="sac",
                                        restantes=6, amortizacaoCentavos=20_000,
                                        aporteCentavos=0, modo="prazo",
                                        dataBase="2027-03-04"))


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestColaDaPagina(unittest.TestCase):
    """A cola (docs/emprestimos-e-financiamentos.js) de ponta a ponta,
    na bancada tests/emprestimos_harness.js: formulário, motor e
    renderização com os valores padrão assados na página. É o teste que
    faltou na peça do DARF, em que a suíte passava e a página não
    entregava a série ao motor."""

    def test_harness(self):
        bancada = ROOT / "tests" / "emprestimos_harness.js"
        pagina = ROOT / "docs" / "emprestimos-e-financiamentos" / "index.html"
        r = subprocess.run([NODE, str(bancada), str(pagina)],
                           capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise AssertionError(f"stdout: {r.stdout}\nstderr: {r.stderr}")
        saida = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertTrue(saida["ok"], saida["falhas"])


if __name__ == "__main__":
    unittest.main()
