"""Regressão dos dois itens prometidos no TabNews em 12/12/2026:
"revisado em" ao lado do número e alerta de coleta velha (12 horas)."""

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from fetch import meta_atualizado  # noqa: E402
from revisoes import revisao_recente  # noqa: E402

COLETAS = [
    {"gerado_em": "2026-12-13T04:12:17-03:00", "revisoes": [
        {"codigo": 1619, "data": "01/12/2026", "antes": "1621", "depois": "1621.00"},
    ]},
    {"gerado_em": "2026-12-11T19:39:13-03:00", "revisoes": [
        {"codigo": 4390, "data": "01/12/2026", "antes": "0.41", "depois": "0.46"},
        {"codigo": 4390, "data": "01/11/2026", "antes": "0.90", "depois": "0.91"},
    ]},
]


class TestRevisaoRecente(unittest.TestCase):
    def test_pega_a_revisao_mais_recente_da_serie(self):
        r = revisao_recente(4390, COLETAS)
        self.assertEqual(r["gerado_em"], "2026-12-11T19:39:13-03:00")
        self.assertEqual(r["data"], "01/12/2026")
        self.assertEqual((r["antes"], r["depois"]), (0.41, 0.46))

    def test_formatacao_nao_e_revisao(self):
        self.assertIsNone(revisao_recente(1619, COLETAS))

    def test_sem_revisao_registrada(self):
        self.assertIsNone(revisao_recente(432, COLETAS))
        self.assertIsNone(revisao_recente(432, []))


class TestAlertaColetaVelha(unittest.TestCase):
    def test_nav_js_compara_com_limite_de_12_horas(self):
        js = (ROOT / "docs" / "nav.js").read_text(encoding="utf-8")
        self.assertIn("12 * 60 * 60 * 1000", js)
        self.assertIn("data-meta-url", js)
        self.assertIn("conferido_em", js)
        self.assertIn("alerta-coleta", js)

    def test_partials_carregam_so_o_endereco_do_meta(self):
        # O instante da conferência não entra no HTML: replicado em todas
        # as páginas, ele mudava a cada coleta e inflava o histórico Git.
        for nome in ("nav.html", "nav-en.html"):
            html = (ROOT / "partials" / nome).read_text(encoding="utf-8")
            self.assertIn('data-meta-url="{{P}}data/meta.json"', html)
            self.assertNotIn("ULTIMA_CONFERENCIA", html)

    def test_paginas_publicadas_sem_carimbo_variavel(self):
        for rel in ("index.html", "indicadores/meta-selic/index.html", "en/index.html"):
            html = (ROOT / "docs" / rel).read_text(encoding="utf-8")
            self.assertIn("data-meta-url=", html, rel)
            self.assertIn("data/meta.json", html, rel)
            self.assertNotIn("data-ultima-conferencia", html, rel)


BRT = timezone(timedelta(hours=-3))
META = {"gerado_em": "2026-12-13T04:12:17-03:00",
        "gerado_em_fmt": "13/12/2026 às 04:12",
        "conferido_em": "2026-12-13T21:12:00-03:00",
        "conferido_em_fmt": "13/12/2026 às 21:12",
        "timezone": "America/Sao_Paulo (UTC-3)"}


class TestSinalDeVidaDaColeta(unittest.TestCase):
    def test_sem_mudanca_e_conferencia_recente_nao_grava(self):
        agora = datetime(2026, 12, 13, 22, 17, tzinfo=BRT)
        self.assertIsNone(meta_atualizado(META, agora, houve_mudanca=False))

    def test_sem_mudanca_apos_6_horas_registra_conferencia(self):
        agora = datetime(2026, 12, 14, 3, 17, tzinfo=BRT)
        meta = meta_atualizado(META, agora, houve_mudanca=False)
        self.assertEqual(meta["conferido_em"], "2026-12-14T03:17:00-03:00")
        self.assertEqual(meta["gerado_em"], META["gerado_em"])

    def test_com_mudanca_atualiza_publicacao_e_conferencia(self):
        agora = datetime(2026, 12, 13, 22, 17, tzinfo=BRT)
        meta = meta_atualizado(META, agora, houve_mudanca=True)
        self.assertEqual(meta["gerado_em"], "2026-12-13T22:17:00-03:00")
        self.assertEqual(meta["conferido_em"], "2026-12-13T22:17:00-03:00")

    def test_meta_antigo_sem_conferido_usa_o_gerado_como_base(self):
        antigo = {k: v for k, v in META.items() if not k.startswith("conferido")}
        agora = datetime(2026, 12, 13, 9, 17, tzinfo=BRT)
        self.assertIsNone(meta_atualizado(antigo, agora, houve_mudanca=False))
        agora = datetime(2026, 12, 13, 21, 17, tzinfo=BRT)
        meta = meta_atualizado(antigo, agora, houve_mudanca=False)
        self.assertEqual(meta["conferido_em"], "2026-12-13T21:17:00-03:00")
        self.assertEqual(meta["gerado_em"], META["gerado_em"])


if __name__ == "__main__":
    unittest.main()
