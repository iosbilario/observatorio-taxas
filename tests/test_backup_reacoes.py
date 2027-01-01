"""Backup das reações e logs do Worker de reações.

    python -m unittest tests.test_backup_reacoes -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import backup_reacoes as BR  # noqa: E402


class TestMontarRetrato(unittest.TestCase):
    def test_separa_reacoes_e_plays_e_ignora_limite(self):
        retrato = BR.montar_retrato({
            "reacao:noticia-a:📈": "3",
            "reacao:noticia-a:👏": "2",
            "reacao:noticia-b:📉": "1",
            "audio:noticia-a": "7",
            "limite:abcdef": "20",
            "outra-chave": "9",
        }, fonte="api-kv", gerado_em="2027-01-01T00:00:00+00:00")
        self.assertFalse(retrato["parcial"])
        self.assertEqual(retrato["total_interacoes"], 6)
        self.assertEqual(retrato["total_reproducoes"], 7)
        por_slug = {n["slug"]: n for n in retrato["noticias"]}
        self.assertEqual(set(por_slug), {"noticia-a", "noticia-b"})
        self.assertEqual(por_slug["noticia-a"]["contagens"]["📈"], 3)
        self.assertEqual(por_slug["noticia-a"]["reproducoes"], 7)
        self.assertEqual(por_slug["noticia-b"]["reproducoes"], 0)

    def test_valor_sujo_vira_zero_e_nunca_negativo(self):
        retrato = BR.montar_retrato({
            "reacao:noticia-a:📈": "-4",
            "reacao:noticia-a:👏": "lixo",
            "audio:noticia-a": "",
        }, fonte="api-kv")
        noticia = retrato["noticias"][0]
        self.assertEqual(noticia["contagens"]["📈"], 0)
        self.assertEqual(noticia["contagens"]["👏"], 0)
        self.assertEqual(retrato["total_interacoes"], 0)

    def test_parcial_deixa_play_desconhecido_como_null(self):
        retrato = BR.montar_retrato(
            {"reacao:noticia-a:📈": "1"}, fonte="worker-publico",
            parcial=True, inclui_reproducoes=False, aviso="motivo")
        self.assertTrue(retrato["parcial"])
        self.assertIsNone(retrato["total_reproducoes"])
        self.assertIsNone(retrato["noticias"][0]["reproducoes"])
        self.assertEqual(retrato["aviso"], "motivo")


class TestConfiguracao(unittest.TestCase):
    def test_namespace_vem_do_wrangler_das_reacoes(self):
        self.assertEqual(BR.namespace_id(),
                         "e0e6cbbf49784025b1e18d2534f4484d")

    def test_worker_das_reacoes_com_logs_ligados(self):
        toml = (ROOT / "reacoes" / "wrangler.toml").read_text(encoding="utf-8")
        self.assertIn("[observability]", toml)
        self.assertIn("enabled = true", toml)

    def test_workflow_semanal_grava_no_arquivo_versionado(self):
        workflow = (ROOT / ".github" / "workflows" / "backup-reacoes.yml"
                    ).read_text(encoding="utf-8")
        self.assertIn("schedule:", workflow)
        self.assertIn("scripts/backup_reacoes.py", workflow)
        self.assertIn("data/reacoes-backup.json", workflow)
        self.assertIn("secrets.CLOUDFLARE_API_TOKEN", workflow)
        self.assertIn("secrets.CLOUDFLARE_ACCOUNT_ID", workflow)
        self.assertIn("contents: write", workflow)

    def test_retrato_inicial_existe_e_bate_com_o_formato(self):
        import json
        retrato = json.loads(
            (ROOT / "data" / "reacoes-backup.json").read_text(encoding="utf-8"))
        for campo in ("gerado_em", "fonte", "parcial", "total_interacoes",
                      "total_reproducoes", "noticias"):
            self.assertIn(campo, retrato)
        for noticia in retrato["noticias"]:
            self.assertEqual(set(noticia["contagens"]), set(BR.EMOJIS))


if __name__ == "__main__":
    unittest.main()
