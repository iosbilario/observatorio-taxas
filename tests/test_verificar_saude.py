"""Testes do verificador gratuito de saúde, sem rede."""
import http.client
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import verificar_saude as vs  # noqa: E402

AGORA = datetime(2026, 12, 17, 23, 0, tzinfo=timezone.utc)


def buscar_ok(url, origem=None):
    if url.endswith("/data/meta.json"):
        return 200, json.dumps(
            {"conferido_em": "2026-12-17T22:17:00+00:00"}).encode()
    if url.startswith(vs.ADMIN + "/api/"):
        return 401, b"{}"
    if url.startswith(vs.ADMIN):
        return 302, b""
    return 200, b"ok"


class VerificarSaude(unittest.TestCase):
    def test_leitura_parcial_aproveita_o_que_veio(self):
        class RespostaCortada:
            def read(self, _quantidade):
                raise http.client.IncompleteRead(b"comeco", 1000)
        self.assertEqual(vs.ler_comeco(RespostaCortada()), b"comeco")

    def test_tudo_saudavel(self):
        self.assertEqual(vs.verificar(AGORA, buscar_ok), [])

    def test_301_transitorio_da_admin_nao_vira_problema(self):
        chamadas = {"api": 0}

        def buscar_intermittente(url, origem=None):
            if url.startswith(vs.ADMIN + "/api/"):
                chamadas["api"] += 1
                if chamadas["api"] == 1:
                    return 301, b""
            return buscar_ok(url, origem)
        self.assertEqual(vs.verificar(AGORA, buscar_intermittente), [])
        self.assertEqual(chamadas["api"], 2)

    def test_meta_cortado_na_primeira_leitura_se_recupera(self):
        chamadas = {"meta": 0}

        def buscar_cortado(url, origem=None):
            if url.endswith("/data/meta.json"):
                chamadas["meta"] += 1
                if chamadas["meta"] == 1:
                    return 200, b'{"conferido_em": "2026-12-17T22:'
            return buscar_ok(url, origem)
        self.assertEqual(vs.verificar(AGORA, buscar_cortado), [])
        self.assertEqual(chamadas["meta"], 2)

    def test_301_persistente_da_admin_continua_problema(self):
        def buscar_sempre_301(url, origem=None):
            if url.startswith(vs.ADMIN + "/api/"):
                return 301, b""
            return buscar_ok(url, origem)
        problemas = vs.verificar(AGORA, buscar_sempre_301)
        self.assertTrue(any("API da admin" in p for p in problemas))

    def test_coleta_parada_aparece(self):
        def buscar_velho(url, origem=None):
            if url.endswith("/data/meta.json"):
                return 200, json.dumps(
                    {"conferido_em": "2026-12-16T20:00:00+00:00"}).encode()
            return buscar_ok(url, origem)
        problemas = vs.verificar(AGORA, buscar_velho)
        self.assertTrue(any("coleta parada" in p for p in problemas))

    def test_site_fora_e_admin_aberta_aparecem(self):
        def buscar_ruim(url, origem=None):
            if url == vs.SITE + "/":
                return 503, b""
            if url.startswith(vs.ADMIN + "/api/"):
                return 200, b"{}"
            return buscar_ok(url, origem)
        problemas = vs.verificar(AGORA, buscar_ruim)
        self.assertTrue(any("site principal" in p for p in problemas))
        self.assertTrue(any("API da admin" in p for p in problemas))


if __name__ == "__main__":
    unittest.main()
