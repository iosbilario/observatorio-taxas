"""Admin privada (caminho B): modo privado dos coletores e análises.

    python -m unittest tests.test_admin_privada -v
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import admin_privado  # noqa: E402
import fetch_backlinks as FB  # noqa: E402
import fetch_stats as FS  # noqa: E402

CRED = {"GOATCOUNTER_TOKEN": "token-teste", "BING_WEBMASTER_API_KEY": "chave-teste"}


class Resposta:
    status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return {"ok": True}


class TestModoPrivado(unittest.TestCase):
    def test_privado_e_o_padrao(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertTrue(admin_privado.modo_privado())
        with mock.patch.dict(os.environ, {"ADMIN_MODO_PRIVADO": "0"}, clear=True):
            self.assertFalse(admin_privado.modo_privado())

    def test_grava_no_worker_com_credencial_da_fonte(self):
        with mock.patch.dict(os.environ, CRED, clear=True), \
                mock.patch("admin_privado.requests.post",
                           return_value=Resposta()) as post:
            self.assertTrue(admin_privado.gravar("stats", {"a": 1}))
        url = post.call_args[0][0]
        self.assertTrue(url.endswith("/api/coleta/stats"))
        self.assertNotIn("token-teste", url)
        self.assertEqual(post.call_args[1]["headers"]["X-Coleta-Fonte"], "goatcounter")

    def test_sem_credencial_falha_segura(self):
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch("admin_privado.requests.post") as post:
            self.assertFalse(admin_privado.gravar("stats", {"a": 1}))
            post.assert_not_called()

    def test_backlinks_modo_privado_nao_grava_publico(self):
        with mock.patch.dict(os.environ, CRED), \
                mock.patch.object(FB.admin_privado, "gravar", return_value=True) as g, \
                mock.patch.object(FB, "write_json") as w:
            FB.grava({"links": []})
        g.assert_called_once_with("backlinks", {"links": []})
        w.assert_not_called()


class TestAnalises(unittest.TestCase):
    def test_origens_de_rede_somam(self):
        casos = {"facebook.com": "Facebook", "Facebook": "Facebook",
                 "l.facebook.com": "Facebook", "instagram.com": "Instagram",
                 "Instagram": "Instagram", "linkedin.com": "LinkedIn",
                 "LinkedIn": "LinkedIn", "github.com": "GitHub"}
        for nome, esperado in casos.items():
            self.assertEqual(FS.nome_origem(nome), esperado, nome)
        soma = FS.soma_origens([{"nome": "facebook.com", "acessos": 13},
                                {"nome": "Facebook", "acessos": 10}])
        self.assertEqual(soma, [{"nome": "Facebook", "acessos": 23}])

    def test_campanha_por_rede(self):
        itens = [
            {"name": "noticias-rpm", "source": "linkedin.com",
             "medium": "social", "count": 5},
            {"name": "noticias-rpm", "source": "LinkedIn",
             "medium": "social", "count": 2},
            {"name": "noticias-rpm", "source": "facebook.com",
             "medium": "social", "count": 3},
            {"name": "bio", "count": 4},
        ]
        self.assertEqual(FS.campanhas_detalhe(itens), [
            {"campanha": "noticias-rpm", "origem": "LinkedIn",
             "meio": "social", "acessos": 7},
            {"campanha": "bio", "origem": "", "meio": "", "acessos": 4},
            {"campanha": "noticias-rpm", "origem": "Facebook",
             "meio": "social", "acessos": 3},
        ])

    def test_citacao_casa_com_origem_da_rede(self):
        stats = {"origens_30d": {"externas": [
            {"nome": "Facebook", "acessos": 23},
            {"nome": "instagram.com", "acessos": 10},
            {"nome": "GitHub", "acessos": 7},
        ]}}
        acessos = FB.acessos_por_dominio(stats)
        self.assertEqual(acessos["facebook.com"], 23)
        self.assertEqual(acessos["instagram.com"], 10)
        self.assertEqual(acessos["github.com"], 7)

    def test_sem_json_publico_da_admin(self):
        for caminho in ("docs/admin.js", "docs/data/stats.json",
                        "docs/data/backlinks.json", "data/stats.json",
                        "data/backlinks.json"):
            self.assertFalse((ROOT / caminho).exists(), caminho)
        # O /admin/ antigo só redireciona para a admin privada.
        html = (ROOT / "docs/admin/index.html").read_text(encoding="utf-8")
        self.assertIn("https://admin.observatoriodetaxas.tec.br/", html)


if __name__ == "__main__":
    unittest.main()
