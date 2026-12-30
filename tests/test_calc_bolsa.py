"""Motor da apuração simplificada de ações (docs/calc-bolsa.js +
calc-nucleo.js).

O código testado roda em node, os mesmos arquivos servidos ao navegador.
As referências são uma reimplementação em Decimal a partir das regras de
regras/bolsa.json, e os casos T6 a T10 do plano de calculadoras, com os
valores esperados calculados em Decimal a partir da Lei 11.033/2004: o
T10 é o caso de ouro da própria Receita Federal (venda de R$ 60.000,00,
ganho de R$ 9.967,00, imposto de R$ 1.495,05 e R$ 1.492,05 a pagar).

    python -m unittest tests.test_calc_bolsa -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from decimal import ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path

getcontext().prec = 50
ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
REGRAS = json.loads((ROOT / "regras" / "bolsa.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_calculadoras as bc  # noqa: E402


def js(expr: str, **dados) -> object:
    prog = (f"const B=require({json.dumps(str(ROOT / 'docs' / 'calc-bolsa.js'))});"
            + "".join(f"const {k}={json.dumps(v)};" for k, v in dados.items())
            + f"process.stdout.write(JSON.stringify(({expr})));")
    r = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


def op(tipo, preco, qtd=1000, custos=0, dt=False, ativo="XXXX3"):
    return {"tipo": tipo, "ativo": ativo, "quantidade": qtd, "preco": preco,
            "custosCentavos": custos, "dayTrade": dt}


def apurar(operacoes, pc=0, pd=0, ic=0, idt=0, competencia="2026-11"):
    return js("B.apurar(R, E)", R=REGRAS,
              E={"competencia": competencia, "operacoes": operacoes,
                 "prejuizoAcumuladoCentavos": {"comum": pc, "dayTrade": pd},
                 "irrfCentavos": {"comum": ic, "dayTrade": idt}})


def cent(x: Decimal) -> int:
    return int((x * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def meio(x: Decimal) -> int:
    return int(x.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def ref(operacoes, pc=0, pd=0, ic=0, idt=0) -> dict:
    """Referência independente em Decimal, das fórmulas da seção 10.3 do
    plano. Operações com preco em reais (Decimal via str)."""
    pos = {}
    res_comum = 0
    vendas_comum = 0
    for o in operacoes:
        if o["dayTrade"]:
            continue
        p = pos.setdefault(o["ativo"], [0, 0])
        bruto = cent(Decimal(o["quantidade"]) * Decimal(str(o["preco"])))
        if o["tipo"] == "compra":
            p[0] += o["quantidade"]
            p[1] += bruto + o["custosCentavos"]
        else:
            baixado = meio(Decimal(p[1] * o["quantidade"]) / p[0])
            res_comum += bruto - o["custosCentavos"] - baixado
            vendas_comum += bruto
            p[0] -= o["quantidade"]
            p[1] -= baixado
    dtc, dtv = {}, {}
    for o in operacoes:
        if not o["dayTrade"]:
            continue
        bruto = cent(Decimal(o["quantidade"]) * Decimal(str(o["preco"])))
        mapa = dtc if o["tipo"] == "compra" else dtv
        d = mapa.setdefault(o["ativo"], [0, 0, 0])
        d[0] += o["quantidade"]
        d[1] += bruto + (o["custosCentavos"] if o["tipo"] == "compra" else 0)
        d[2] += o["custosCentavos"] if o["tipo"] == "venda" else 0
    res_dt = 0
    for ativo, c in dtc.items():
        v = dtv.get(ativo, [0, 0, 0])
        baixado = meio(Decimal(c[1] * v[0]) / c[0]) if v[0] else 0
        if v[0]:
            res_dt += v[1] - v[2] - baixado

    def caixa(resultado, prej, irrf, aliquota, isento):
        r = {"resultado": resultado, "usado": 0, "base": 0, "imposto": 0,
             "devido": 0, "restante": prej, "isento": False}
        if resultado < 0:
            r["restante"] = prej - resultado
        elif resultado > 0 and isento:
            r["isento"] = True
        elif resultado > 0:
            r["usado"] = min(prej, resultado)
            r["base"] = resultado - r["usado"]
            r["imposto"] = cent(Decimal(r["base"]) / 100 * aliquota)
            r["devido"] = max(r["imposto"] - irrf, 0)
            r["restante"] = prej - r["usado"]
        return r

    isento = 0 < vendas_comum <= 2_000_000 and res_comum > 0
    a = caixa(res_comum, pc, ic, Decimal("0.15"), isento)
    b = caixa(res_dt, pd, idt, Decimal("0.20"), False)
    return {"comum": a, "dt": b, "darf": a["devido"] + b["devido"],
            "vendas_comum": vendas_comum}


def confere(r, esperado):
    for caixa in ("comum", "dayTrade"):
        chave = "comum" if caixa == "comum" else "dt"
        ap, rf = r["apuracao"][caixa], esperado[chave]
        assert ap["resultadoCentavos"] == rf["resultado"], caixa
        assert ap["prejuizoUsadoCentavos"] == rf["usado"], caixa
        assert ap["baseCentavos"] == rf["base"], caixa
        assert ap["impostoCentavos"] == rf["imposto"], caixa
        assert ap["devidoCentavos"] == rf["devido"], caixa
        assert ap["prejuizoRestanteCentavos"] == rf["restante"], caixa
    assert r["darf"]["valorCentavos"] == esperado["darf"]


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestCasosDoPlano(unittest.TestCase):
    def test_t6_preco_medio_com_custos(self):
        ops = [op("compra", 20, 100, 1000), op("compra", 30, 100, 1000),
               op("venda", 34, 100, 1000)]
        r = apurar(ops)
        self.assertNotIn("erro", r)
        self.assertEqual(r["vendas"][0]["resultadoCentavos"], 88_000)
        self.assertEqual(r["posicoes"]["XXXX3"]["quantidade"], 100)
        self.assertEqual(r["posicoes"]["XXXX3"]["custoCentavos"], 251_000)
        self.assertEqual(r["posicoes"]["XXXX3"]["precoMedioCentavos"], 2_510)
        confere(r, ref(ops))

    def test_t7_mes_tributado_com_compensacao(self):
        ops = [op("compra", 25), op("venda", 30)]
        r = apurar(ops, pc=200_000, ic=300)
        self.assertEqual(r["totalVendasAcoesCentavos"], 3_000_000)
        self.assertFalse(r["isencao"]["aplicada"])
        self.assertEqual(r["apuracao"]["comum"]["baseCentavos"], 300_000)
        self.assertEqual(r["apuracao"]["comum"]["impostoCentavos"], 45_000)
        self.assertEqual(r["darf"]["valorCentavos"], 44_700)
        self.assertEqual(r["darf"]["codigo"], "6015")
        self.assertEqual(r["irrfEstimadoCentavos"]["comum"], 150)
        confere(r, ref(ops, pc=200_000, ic=300))

    def test_t8_mes_isento(self):
        ops = [op("compra", 175, 100), op("venda", 195, 100)]
        r = apurar(ops)
        self.assertEqual(r["totalVendasAcoesCentavos"], 1_950_000)
        self.assertTrue(r["isencao"]["aplicada"])
        self.assertTrue(r["apuracao"]["comum"]["isento"])
        self.assertEqual(r["apuracao"]["comum"]["resultadoCentavos"], 200_000)
        self.assertEqual(r["darf"]["valorCentavos"], 0)
        self.assertTrue(any("isento" in m for m in r["memoria"]))
        confere(r, ref(ops))

    def test_t9_day_trade_isolado_da_caixa_comum(self):
        ops = [op("compra", 50, 100, 0, True), op("venda", 60, 100, 0, True)]
        r = apurar(ops, pc=500_000, pd=30_000, idt=1_000)
        self.assertEqual(r["apuracao"]["dayTrade"]["baseCentavos"], 70_000)
        self.assertEqual(r["apuracao"]["dayTrade"]["impostoCentavos"], 14_000)
        self.assertEqual(r["darf"]["valorCentavos"], 13_000)
        self.assertEqual(r["apuracao"]["comum"]["prejuizoRestanteCentavos"], 500_000)
        self.assertEqual(r["irrfEstimadoCentavos"]["dayTrade"], 1_000)
        confere(r, ref(ops, pc=500_000, pd=30_000, idt=1_000))

    def test_t10_caso_de_ouro_da_receita(self):
        ops = [op("compra", 50.033), op("venda", 60)]
        r = apurar(ops, ic=300)
        self.assertEqual(r["apuracao"]["comum"]["resultadoCentavos"], 996_700)
        self.assertEqual(r["apuracao"]["comum"]["impostoCentavos"], 149_505)
        self.assertEqual(r["darf"]["valorCentavos"], 149_205)
        self.assertEqual(r["irrfEstimadoCentavos"]["comum"], 300)
        confere(r, ref(ops, ic=300))


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestPrecoMedioExibido(unittest.TestCase):
    """O preço médio unitário exibido tem as casas que o valor pede.

    Regressão de 30/12/2026: a memória da compra do caso de ouro escrevia
    "preço médio de R$ 50,03" (custo dividido pela quantidade e
    arredondado ao centavo para exibir), enquanto a mesma memória e o
    restante da página tratam o preço como R$ 50,033 (R$ 50.033,00 por
    1.000 ações). A exibição segue a régua do preço unitário, de duas a
    quatro casas; o dinheiro do cálculo e o campo numérico
    precoMedioCentavos continuam em centavos inteiros.
    """

    def test_formatador_do_preco_medio(self):
        self.assertEqual(js("B.precoMedioTxt(5003300, 1000)"), "R$ 50,033")
        self.assertEqual(js("B.precoMedioTxt(251000, 100)"), "R$ 25,10")
        self.assertEqual(js("B.precoMedioTxt(6000000, 1000)"), "R$ 60,00")
        self.assertEqual(js("B.precoMedioTxt(100001, 3)"), "R$ 333,3367")

    def test_memoria_do_caso_de_ouro_concordando(self):
        r = apurar([op("compra", 50.033), op("venda", 60)], ic=300)
        compra = r["memoria"][0]
        self.assertIn("a R$ 50,033", compra)
        self.assertIn("preço médio de R$ 50,033.", compra)
        self.assertNotIn("preço médio de R$ 50,03.", compra)
        # O motor não mudou: mesmos centavos de sempre.
        self.assertEqual(r["darf"]["valorCentavos"], 149_205)

    def test_campo_numerico_segue_em_centavos(self):
        r = apurar([op("compra", 50.033)])
        self.assertEqual(r["posicoes"]["XXXX3"]["precoMedioCentavos"], 5_003)
        self.assertIn("preço médio de R$ 50,033.", r["memoria"][0])


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestRegras(unittest.TestCase):
    def test_fronteira_da_isencao(self):
        no_limite = [op("compra", 100, 100), op("venda", 200, 100)]
        r = apurar(no_limite)
        self.assertEqual(r["totalVendasAcoesCentavos"], 2_000_000)
        self.assertTrue(r["apuracao"]["comum"]["isento"])
        self.assertEqual(r["darf"]["valorCentavos"], 0)
        acima = [op("compra", 100, 100), op("venda", 200.01, 100)]
        r = apurar(acima)
        self.assertFalse(r["apuracao"]["comum"]["isento"])
        self.assertEqual(r["apuracao"]["comum"]["impostoCentavos"], 150_015)
        self.assertEqual(r["darf"]["valorCentavos"], 150_015)

    def test_ganho_isento_nao_consome_prejuizo(self):
        ops = [op("compra", 175, 100), op("venda", 195, 100)]
        r = apurar(ops, pc=300_000)
        self.assertEqual(r["apuracao"]["comum"]["prejuizoUsadoCentavos"], 0)
        self.assertEqual(r["apuracao"]["comum"]["prejuizoRestanteCentavos"], 300_000)

    def test_prejuizo_acumula_mesmo_em_mes_isento(self):
        ops = [op("compra", 100, 100), op("venda", 90, 100)]
        r = apurar(ops, pc=50_000)
        self.assertEqual(r["apuracao"]["comum"]["resultadoCentavos"], -100_000)
        self.assertEqual(r["apuracao"]["comum"]["prejuizoRestanteCentavos"], 150_000)
        self.assertEqual(r["darf"]["valorCentavos"], 0)

    def test_prejuizo_maior_que_o_ganho(self):
        ops = [op("compra", 25), op("venda", 30)]
        r = apurar(ops, pc=900_000)
        self.assertEqual(r["apuracao"]["comum"]["baseCentavos"], 0)
        self.assertEqual(r["apuracao"]["comum"]["impostoCentavos"], 0)
        self.assertEqual(r["apuracao"]["comum"]["prejuizoRestanteCentavos"], 400_000)

    def test_prejuizo_day_trade_nao_compensa_comum(self):
        ops = [op("compra", 25), op("venda", 30)]
        r = apurar(ops, pd=900_000)
        self.assertEqual(r["apuracao"]["comum"]["baseCentavos"], 500_000)
        self.assertEqual(r["apuracao"]["comum"]["impostoCentavos"], 75_000)
        self.assertEqual(r["apuracao"]["dayTrade"]["prejuizoRestanteCentavos"], 900_000)

    def test_irrf_maior_que_o_imposto_vira_credito(self):
        ops = [op("compra", 25), op("venda", 30)]
        r = apurar(ops, pc=490_000, ic=2_000)
        self.assertEqual(r["apuracao"]["comum"]["baseCentavos"], 10_000)
        self.assertEqual(r["apuracao"]["comum"]["impostoCentavos"], 1_500)
        self.assertEqual(r["apuracao"]["comum"]["devidoCentavos"], 0)
        self.assertEqual(r["apuracao"]["comum"]["irrfCreditoCentavos"], 500)

    def test_sobra_de_day_trade_vira_posicao_comum(self):
        ops = [op("compra", 50, 100, 0, True), op("venda", 60, 60, 0, True)]
        r = apurar(ops)
        self.assertEqual(r["apuracao"]["dayTrade"]["resultadoCentavos"], 60_000)
        self.assertEqual(r["posicoes"]["XXXX3"]["quantidade"], 40)
        self.assertEqual(r["posicoes"]["XXXX3"]["custoCentavos"], 200_000)
        confere(r, ref(ops))

    def test_vencimento_ultimo_dia_de_semana_do_mes_seguinte(self):
        r = apurar([op("compra", 25), op("venda", 30)], competencia="2026-11")
        self.assertEqual(r["darf"]["vencimento"], "2026-12-31")
        r = apurar([op("compra", 25), op("venda", 30)], competencia="2026-12")
        self.assertEqual(r["darf"]["vencimento"], "2027-01-29")

    def test_memoria_legislacao_e_avisos(self):
        r = apurar([op("compra", 50.033), op("venda", 60)], ic=300)
        self.assertGreaterEqual(len(r["memoria"]), 3)
        self.assertTrue(any("11.033/2004, art. 2º" in x for x in r["legislacao"]))
        self.assertTrue(any("ReVar" in a for a in r["avisos"]))
        self.assertTrue(any("FII" in a for a in r["avisos"]))

    def test_recusas(self):
        self.assertIn("erro", apurar([op("venda", 30, 100)]))  # sem posição
        self.assertIn("erro", apurar([op("compra", 50, 100, 0, True),
                                      op("venda", 60, 200, 0, True)]))  # descoberto DT
        self.assertIn("erro", apurar([]))
        self.assertIn("erro", apurar([op("compra", 25)], competencia="2026-13"))
        self.assertIn("erro", apurar([op("compra", 25, 0)]))
        self.assertIn("erro", apurar([op("compra", -1)]))
        ruim = op("compra", 25)
        ruim["ativo"] = "XX"
        self.assertIn("erro", apurar([ruim]))
        self.assertIn("erro", apurar([op("compra", 25)], pc=-1))


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestInterpretarLista(unittest.TestCase):
    def lista(self, texto):
        return js("B.interpretarLista(T)", T=texto)

    def test_formato_completo(self):
        r = self.lista("compra PETR4 100 38,50 5,00\nvenda PETR4 100 41,00 5,00 dt")
        self.assertNotIn("erro", r)
        self.assertEqual(len(r["operacoes"]), 2)
        self.assertEqual(r["operacoes"][0]["custosCentavos"], 500)
        self.assertFalse(r["operacoes"][0]["dayTrade"])
        self.assertTrue(r["operacoes"][1]["dayTrade"])

    def test_sem_custos_e_abreviado(self):
        r = self.lista("c VALE3 200 62,10\nv VALE3 200 63,00")
        self.assertEqual([o["tipo"] for o in r["operacoes"]], ["compra", "venda"])
        self.assertEqual(r["operacoes"][0]["custosCentavos"], 0)
        self.assertAlmostEqual(r["operacoes"][0]["preco"], 62.10)

    def test_erros_de_linha(self):
        self.assertIn("Linha 1", self.lista("compra PETR4 cem 38,50")["erro"])
        self.assertIn("erro", self.lista(""))
        self.assertIn("erro", self.lista("aluga PETR4 100 38,50"))


@unittest.skipUnless(NODE, "node não instalado (no CI ele existe)")
class TestEspelhoDoGerador(unittest.TestCase):
    """O JS do navegador e o espelho em Decimal do gerador concordam nos
    exemplos assados da página (T6 e T10)."""

    def test_t6_e_t10_js_contra_espelho(self):
        fam = bc.carregar_regras()["familias"]["bolsa"]
        for exemplo in (bc.exemplo_bolsa(), bc.exemplo_preco_medio()):
            esp = bc.apuracao_bolsa_espelho(fam, exemplo)
            ops = [op(o["tipo"], float(o["preco"]), o["quantidade"], o["custos"],
                      o["day_trade"], o["ativo"]) for o in exemplo["operacoes"]]
            r = apurar(ops, pc=exemplo["prejuizo"]["comum"], pd=exemplo["prejuizo"]["day_trade"],
                       ic=exemplo["irrf"]["comum"], idt=exemplo["irrf"]["day_trade"],
                       competencia=exemplo["competencia"])
            self.assertNotIn("erro", r)
            self.assertEqual(r["darf"]["valorCentavos"], esp["darf"]["valor"])
            self.assertEqual(r["apuracao"]["comum"]["impostoCentavos"],
                             esp["apuracao"]["comum"]["imposto"])
            self.assertEqual(r["resultadoMesCentavos"]["comum"], esp["resultado"]["comum"])
            self.assertEqual(r["darf"]["vencimento"], esp["darf"]["vencimento"].isoformat())


if __name__ == "__main__":
    unittest.main()
