"""Hora da última mudança nas páginas de série.

A Referência é o dia a que o valor se refere na fonte e nunca ganha
hora. A Última mudança ganha "às HH:MM" quando o coletor guardou o
instante em que observou aquela mudança (ultima_mudanca_em do
manifesto, gravado pelo fetch.py da coleta em diante, sem retroativo).

    python -m unittest tests.test_ultima_mudanca_hora -v
"""

from __future__ import annotations

import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_indicadores as bi  # noqa: E402
import fetch  # noqa: E402

CARIMBO = "2026-12-29T14:17:52-03:00"


def ponto(data: str, valor: str) -> dict:
    """Ponto no formato que load_history entrega ao contexto."""
    return {"dt": datetime.strptime(data, "%d/%m/%Y"),
            "valor": float(valor), "bruto": valor}


def kpi(kpis: list, rotulo: str):
    return next((v for r, v, _ in kpis if r == rotulo), None)


class TestExibicao(unittest.TestCase):
    def setUp(self):
        self._manifesto_real = bi._MANIFESTO

    def tearDown(self):
        bi._MANIFESTO = self._manifesto_real

    def manifesto(self, entrada: dict | None) -> None:
        bi._MANIFESTO = {} if entrada is None else {entrada["codigo"]: entrada}

    def pts_dolar(self) -> list[dict]:
        return [ponto("29/12/2025", "5.5739"), ponto("26/12/2026", "5.6691"),
                ponto("29/12/2026", "5.6797")]

    def test_com_carimbo_mostra_data_e_hora_no_campo_e_na_frase(self):
        self.manifesto({"codigo": 1, "ultima_mudanca": "29/12/2026",
                        "ultima_mudanca_em": CARIMBO})
        kpis, frases, _ = bi.contexto(1, self.pts_dolar())
        self.assertEqual(kpi(kpis, "Última mudança"), "29/12/2026 às 14:17")
        self.assertTrue(any(f.startswith("A última mudança foi em 29/12/2026 às 14:17:")
                            for f in frases), frases)

    def test_referencia_nunca_mostra_hora(self):
        self.manifesto({"codigo": 1, "ultima_mudanca": "29/12/2026",
                        "ultima_mudanca_em": CARIMBO})
        kpis, _, _ = bi.contexto(1, self.pts_dolar())
        self.assertEqual(kpi(kpis, "Referência"), "29/12/2026")

    def test_carimbo_em_utc_e_convertido_para_brasilia(self):
        self.manifesto({"codigo": 1, "ultima_mudanca": "29/12/2026",
                        "ultima_mudanca_em": "2026-12-29T17:17:52+00:00"})
        kpis, _, _ = bi.contexto(1, self.pts_dolar())
        self.assertEqual(kpi(kpis, "Última mudança"), "29/12/2026 às 14:17")

    def test_sem_carimbo_mostra_so_a_data(self):
        self.manifesto({"codigo": 1, "ultima_mudanca": "29/12/2026",
                        "ultima_mudanca_em": None})
        kpis, frases, _ = bi.contexto(1, self.pts_dolar())
        self.assertEqual(kpi(kpis, "Última mudança"), "29/12/2026")
        self.assertTrue(any(f.startswith("A última mudança foi em 29/12/2026:")
                            for f in frases), frases)

    def test_sem_manifesto_mostra_so_a_data(self):
        self.manifesto(None)
        kpis, _, _ = bi.contexto(1, self.pts_dolar())
        self.assertEqual(kpi(kpis, "Última mudança"), "29/12/2026")

    def test_carimbo_de_outra_mudanca_nao_entra(self):
        # O carimbo guardado é da mudança de 26/12; a página exibe a de
        # 29/12, que ainda não tem carimbo próprio.
        self.manifesto({"codigo": 1, "ultima_mudanca": "26/12/2026",
                        "ultima_mudanca_em": "2026-12-26T11:02:00-03:00"})
        kpis, _, _ = bi.contexto(1, self.pts_dolar())
        self.assertEqual(kpi(kpis, "Última mudança"), "29/12/2026")

    def test_serie_mensal_nao_mostra_hora(self):
        # A referência da série mensal é o mês; mesmo com carimbo no
        # manifesto, o campo segue só com o mês.
        self.manifesto({"codigo": 13762, "ultima_mudanca": "01/11/2026",
                        "ultima_mudanca_em": CARIMBO})
        pts = [ponto("01/10/2026", "83.28"), ponto("01/11/2026", "83.61")]
        kpis, _, _ = bi.contexto(13762, pts)
        self.assertEqual(kpi(kpis, "Última mudança"), "novembro de 2026")


class TestColetor(unittest.TestCase):
    AGORA = datetime(2026, 12, 29, 14, 17, 52, tzinfo=fetch.BRT)

    @staticmethod
    def hist(*pares: tuple[str, str]) -> list[dict]:
        return [{"data": d, "valor": v} for d, v in pares]

    def test_ponto_novo_com_valor_diferente_carimba_agora(self):
        existing = self.hist(("01/12/2026", "5.00"), ("02/12/2026", "5.10"))
        merged = existing + [{"data": "03/12/2026", "valor": "5.20"}]
        self.assertEqual(
            fetch.carimbo_ultima_mudanca({}, existing, merged, self.AGORA),
            CARIMBO)

    def test_revisao_do_ponto_da_mudanca_carimba_agora(self):
        existing = self.hist(("01/12/2026", "5.00"), ("02/12/2026", "5.10"))
        merged = self.hist(("01/12/2026", "5.00"), ("02/12/2026", "5.15"))
        anterior = {"ultima_mudanca_em": "2026-12-02T09:00:00-03:00"}
        self.assertEqual(
            fetch.carimbo_ultima_mudanca(anterior, existing, merged, self.AGORA),
            CARIMBO)

    def test_sem_mudanca_nova_preserva_o_carimbo(self):
        existing = self.hist(("01/12/2026", "5.00"), ("02/12/2026", "5.10"))
        anterior = {"ultima_mudanca_em": "2026-12-02T09:00:00-03:00"}
        self.assertEqual(
            fetch.carimbo_ultima_mudanca(anterior, existing, list(existing),
                                         self.AGORA),
            "2026-12-02T09:00:00-03:00")

    def test_sem_mudanca_e_sem_carimbo_fica_sem(self):
        # Sem retroativo: a mudança já estava no histórico antes de o
        # registro existir, então nada de hora inventada.
        existing = self.hist(("01/12/2026", "5.00"), ("02/12/2026", "5.10"))
        self.assertIsNone(
            fetch.carimbo_ultima_mudanca({}, existing, list(existing),
                                         self.AGORA))
        self.assertIsNone(
            fetch.carimbo_ultima_mudanca(None, existing, list(existing),
                                         self.AGORA))

    def test_diferenca_so_de_formato_nao_e_mudanca(self):
        existing = self.hist(("01/12/2026", "5.6797"), ("02/12/2026", "5.6797"))
        merged = self.hist(("01/12/2026", "5.6797"), ("02/12/2026", "5.67970"))
        self.assertIsNone(
            fetch.carimbo_ultima_mudanca({}, existing, merged, self.AGORA))

    def test_ponto_novo_com_mesmo_valor_nao_carimba(self):
        existing = self.hist(("01/12/2026", "5.00"), ("02/12/2026", "5.10"))
        merged = existing + [{"data": "03/12/2026", "valor": "5.10"}]
        anterior = {"ultima_mudanca_em": "2026-12-02T09:00:00-03:00"}
        self.assertEqual(
            fetch.carimbo_ultima_mudanca(anterior, existing, merged, self.AGORA),
            "2026-12-02T09:00:00-03:00")

    def test_manifesto_sempre_traz_o_campo(self):
        history = self.hist(("01/12/2026", "5.00"), ("02/12/2026", "5.10"))
        entrada = fetch.manifest_entry(1, "Dólar", history)
        self.assertIn("ultima_mudanca_em", entrada)
        self.assertIsNone(entrada["ultima_mudanca_em"])
        entrada = fetch.manifest_entry(1, "Dólar", history,
                                       ultima_mudanca_em=CARIMBO)
        self.assertEqual(entrada["ultima_mudanca_em"], CARIMBO)
        self.assertEqual(entrada["ultima_mudanca"], "02/12/2026")


if __name__ == "__main__":
    unittest.main()
