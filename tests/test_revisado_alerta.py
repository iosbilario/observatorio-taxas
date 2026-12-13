"""Regressão dos dois itens prometidos no TabNews em 12/12/2026:
"revisado em" ao lado do número e alerta de coleta velha (12 horas)."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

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
        self.assertIn("data-ultima-publicacao", js)
        self.assertIn("alerta-coleta", js)

    def test_partials_carregam_o_instante_da_ultima_publicacao(self):
        for nome in ("nav.html", "nav-en.html"):
            html = (ROOT / "partials" / nome).read_text(encoding="utf-8")
            self.assertIn('data-ultima-publicacao="{{ULTIMA_PUBLICACAO}}"', html)

    def test_paginas_publicadas_tem_o_instante_preenchido(self):
        for rel in ("index.html", "indicadores/meta-selic/index.html", "en/index.html"):
            html = (ROOT / "docs" / rel).read_text(encoding="utf-8")
            self.assertIn("data-ultima-publicacao=\"20", html, rel)
            self.assertNotIn("{{ULTIMA_PUBLICACAO}}", html, rel)


if __name__ == "__main__":
    unittest.main()
