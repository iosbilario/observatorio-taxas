"""Índice de Combustíveis por Estado (ICE-UF), metodologia versão 1.

A fórmula é conferida contra a tabela calculada à mão no desenho
aprovado (novembro de 2026: RR 116,4, AC 108,9, SP 99,7, Brasil 100) e
contra um retrato sintético com a conta feita no comentário de cada
teste. Os casos de borda do desenho entram como teste: UF com dado
faltante fica fora da nota, a dispersão semanal não entra na nota e a
edição publicada nunca é reescrita quando a ANP revisa o passado (a
revisão é anotada uma vez no registro e entra nas edições seguintes).

    python -m unittest tests.test_indice_combustiveis -v
"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import combustiveis_catalogo as cc  # noqa: E402
import indice_combustiveis as ice  # noqa: E402

RETRATO = json.loads((ROOT / "data" / "combustiveis.json").read_text(encoding="utf-8"))
ARQUIVO = ROOT / "data" / "indices-uf.json"


def _meses(inicio: tuple[int, int], fim: tuple[int, int]) -> list[str]:
    meses, (ano, mes) = [], inicio
    while (ano, mes) <= fim:
        meses.append(f"{ano:04d}-{mes:02d}")
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    return meses


def retrato_sintetico() -> dict:
    """Brasil estável (gasolina 6,00 e botijão 100,00 em todos os meses)
    e todas as UFs iguais ao Brasil, de jan/2024 a mar/2025, com três
    exceções pensadas para a edição de jan/2025:

    - RR: gasolina 7,20 e botijão 130,00, mas em jan/2024 a gasolina era
      6,00. Na edição de jan/2025: A = 120,0, B = 130,0, D = média de
      120,0 (gasolina subiu 20% contra 0% do Brasil) e 100,0 (botijão
      estável) = 110,0; nota = 0,45×120 + 0,35×130 + 0,20×110 = 121,5.
    - AP: sem o botijão de jan/2025, para cair em sem_dados.
    """
    meses = _meses((2024, 1), (2025, 3))

    def serie(valor: float) -> list[dict]:
        return [{"mes": m, "medio": valor} for m in meses]

    retrato = {
        "fonte": {"nome": "fonte de teste"},
        "coletado_em": "2025-04-01",
        "semanas": {},
        "mensal": {
            "brasil": {"gasolina-comum": serie(6.00), "glp": serie(100.00)},
            "estados": {est["uf"]: {"gasolina-comum": serie(6.00),
                                    "glp": serie(100.00)}
                        for est in cc.ESTADOS},
        },
    }
    rr = retrato["mensal"]["estados"]["RR"]
    rr["gasolina-comum"] = [{"mes": m, "medio": 6.00 if m == "2024-01" else 7.20}
                            for m in meses]
    rr["glp"] = serie(130.00)
    ap = retrato["mensal"]["estados"]["AP"]
    ap["glp"] = [p for p in ap["glp"] if p["mes"] != "2025-01"]
    return retrato


def _por_uf(edicao: dict) -> dict[str, dict]:
    return {r["uf"]: r for r in edicao["resultados"]}


class TestFormulaSintetica(unittest.TestCase):
    def setUp(self):
        self.doc = ice.gerar(retrato_sintetico())
        self.jan = next(e for e in self.doc["edicoes"] if e["mes"] == "2025-01")

    def test_meses_de_edicao(self):
        # Sem o mês de 12 meses antes não há componente D: as edições
        # começam em jan/2025 num retrato que começa em jan/2024.
        self.assertEqual([e["mes"] for e in self.doc["edicoes"]],
                         ["2025-01", "2025-02", "2025-03"])

    def test_componentes_e_nota_do_rr(self):
        rr = _por_uf(self.jan)["RR"]
        self.assertEqual(rr["componentes"], {"a_gasolina": 120.0, "b_glp": 130.0,
                                             "d_variacao_12m": 110.0})
        self.assertEqual(rr["nota"], 121.5)

    def test_uf_igual_ao_brasil_vale_100(self):
        sp = _por_uf(self.jan)["SP"]
        self.assertEqual(sp["nota"], 100.0)
        self.assertEqual(sp["componentes"], {"a_gasolina": 100.0, "b_glp": 100.0,
                                             "d_variacao_12m": 100.0})

    def test_brasil_e_100_por_construcao(self):
        br = _por_uf(self.jan)["BR"]
        self.assertEqual(br["nota"], 100.0)
        self.assertEqual(br["componentes"]["a_gasolina"], 100.0)

    def test_uf_sem_dado_fica_fora_da_nota(self):
        self.assertEqual(self.jan["sem_dados"], ["AP"])
        self.assertNotIn("AP", _por_uf(self.jan))
        self.assertEqual(len(self.jan["resultados"]), 27)  # Brasil + 26 UFs

    def test_metodologia_registrada(self):
        met = self.doc["metodologia"]
        self.assertEqual(met["versao"], 1)
        pesos = [met["componentes"][c]["peso"]
                 for c in ("a_gasolina", "b_glp", "d_variacao_12m")]
        self.assertEqual(pesos, [0.45, 0.35, 0.20])
        self.assertAlmostEqual(sum(pesos), 1.0)


class TestDispersaoForaDaNota(unittest.TestCase):
    def test_semanas_nao_mudam_a_nota(self):
        # A dispersão vem das semanas e fica fora da nota pelo desenho:
        # encher o retrato de semanas extremas não move nenhuma edição.
        retrato = retrato_sintetico()
        base = ice.gerar(retrato)
        retrato["semanas"] = {"2025-03-30": {"inicio": "2025-03-30",
                                             "fim": "2025-04-05",
                                             "brasil": {}, "estados": {}}}
        self.assertEqual(ice.gerar(retrato), base)


class TestEstabilidadeDasEdicoes(unittest.TestCase):
    def test_regenerar_nao_muda_nada(self):
        retrato = retrato_sintetico()
        doc = ice.gerar(retrato)
        self.assertEqual(ice.gerar(retrato, doc), doc)

    def test_revisao_da_fonte_nao_reescreve_a_edicao(self):
        retrato = retrato_sintetico()
        doc = ice.gerar(retrato)
        nota_publicada = _por_uf(doc["edicoes"][0])["RR"]["nota"]

        revisado = copy.deepcopy(retrato)
        for ponto in revisado["mensal"]["estados"]["RR"]["gasolina-comum"]:
            if ponto["mes"] == "2025-01":
                ponto["medio"] = 7.50  # a ANP corrigiu o mês já publicado
        doc2 = ice.gerar(revisado, doc)

        jan = next(e for e in doc2["edicoes"] if e["mes"] == "2025-01")
        self.assertEqual(_por_uf(jan)["RR"]["nota"], nota_publicada)
        self.assertEqual(_por_uf(jan)["RR"]["insumos"]["gasolina_uf"], 7.20)
        registros = [r for r in doc2["registro_mudancas"]
                     if r["mes"] == "2025-01" and r["tipo"] == "revisao_da_fonte"]
        self.assertEqual(len(registros), 1)
        # Regenerar de novo com o mesmo retrato não duplica o registro.
        doc3 = ice.gerar(revisado, doc2)
        self.assertEqual(doc3, doc2)

    def test_revisao_entra_nas_edicoes_seguintes(self):
        retrato = retrato_sintetico()
        doc = ice.gerar(retrato)  # edições publicadas até mar/2025

        revisado = copy.deepcopy(retrato)
        for ponto in revisado["mensal"]["estados"]["RR"]["gasolina-comum"]:
            if ponto["mes"] == "2024-05":
                ponto["medio"] = 6.60  # revisão num mês ainda sem edição
        for mensal in (revisado["mensal"]["brasil"]["gasolina-comum"],
                       revisado["mensal"]["brasil"]["glp"]):
            mensal.append({"mes": "2025-04", "medio": mensal[-1]["medio"]})
            mensal.append({"mes": "2025-05", "medio": mensal[-1]["medio"]})
        for prods in revisado["mensal"]["estados"].values():
            for produto in ("gasolina-comum", "glp"):
                ultimo = prods[produto][-1]["medio"]
                prods[produto].append({"mes": "2025-04", "medio": ultimo})
                prods[produto].append({"mes": "2025-05", "medio": ultimo})

        doc2 = ice.gerar(revisado, doc)
        maio = next(e for e in doc2["edicoes"] if e["mes"] == "2025-05")
        # A base de 12 meses da edição nova é o valor revisado, e as
        # edições antigas continuam exatamente como foram publicadas.
        self.assertEqual(_por_uf(maio)["RR"]["insumos"]["gasolina_uf_12m"], 6.60)
        for antiga, nova in zip(doc["edicoes"], doc2["edicoes"]):
            self.assertEqual(antiga, nova)


class TestArquivoReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(ARQUIVO.read_text(encoding="utf-8"))

    def test_13_edicoes_de_largada(self):
        meses = [e["mes"] for e in self.doc["edicoes"]]
        self.assertEqual(len(meses), 13)
        self.assertEqual(meses[0], "2025-11")
        self.assertEqual(meses[-1], "2026-11")

    def test_tabela_do_desenho_novembro_2026(self):
        nov = _por_uf(self.doc["edicoes"][-1])
        esperado = {  # (A, B, D, nota) da tabela conferida do desenho
            "RR": (117.0, 124.3, 100.9, 116.4),
            "AC": (114.4, 108.9, 96.5, 108.9),
            "SP": (98.3, 101.2, 100.3, 99.7),
            "BR": (100.0, 100.0, 100.0, 100.0),
        }
        for uf, (a, b, d, nota) in esperado.items():
            r = nov[uf]
            self.assertEqual(r["componentes"], {"a_gasolina": a, "b_glp": b,
                                                "d_variacao_12m": d}, uf)
            self.assertEqual(r["nota"], nota, uf)

    def test_lacuna_real_do_ap_em_janeiro_2026(self):
        # O retrato não traz o GLP do Amapá em jan/2026: a UF fica fora
        # da nota dessa edição e completa nas demais.
        for edicao in self.doc["edicoes"]:
            if edicao["mes"] == "2026-01":
                self.assertEqual(edicao["sem_dados"], ["AP"])
                self.assertEqual(len(edicao["resultados"]), 27)
            else:
                self.assertEqual(edicao["sem_dados"], [], edicao["mes"])
                self.assertEqual(len(edicao["resultados"]), 28, edicao["mes"])

    def test_nota_bate_com_os_insumos(self):
        for edicao in self.doc["edicoes"]:
            for r in edicao["resultados"]:
                nota, componentes = ice._nota(r["insumos"])
                self.assertEqual(r["nota"], round(nota, 1), (edicao["mes"], r["uf"]))
                self.assertEqual(r["componentes"],
                                 {c: round(v, 1) for c, v in componentes.items()},
                                 (edicao["mes"], r["uf"]))

    def test_arquivo_commitado_e_o_que_o_pipeline_produz(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp) / "indices-uf.json"
            copia.write_bytes(ARQUIVO.read_bytes())
            ice.atualizar(RETRATO, copia)
            self.assertEqual(copia.read_bytes(), ARQUIVO.read_bytes())


if __name__ == "__main__":
    unittest.main()
