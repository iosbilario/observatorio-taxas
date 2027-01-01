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

    def test_access_redireciona_raiz_e_api(self):
        def buscar_access(url, origem=None):
            if url.startswith(vs.ADMIN):
                return 302, b"", {
                    "Location": (
                        "https://observatorio.cloudflareaccess.com/"
                        "cdn-cgi/access/login/admin.observatoriodetaxas.tec.br")}
            return buscar_ok(url, origem)
        self.assertEqual(vs.verificar(AGORA, buscar_access), [])

    def test_access_pagina_de_login_na_raiz_e_na_api(self):
        corpo = b"<html><title>Cloudflare Access</title>login</html>"

        def buscar_pagina(url, origem=None):
            if url.startswith(vs.ADMIN):
                return 200, corpo, {}
            return buscar_ok(url, origem)
        self.assertEqual(vs.verificar(AGORA, buscar_pagina), [])

    def test_access_redirecionamento_para_outro_host_continua_problema(self):
        def buscar_outro(url, origem=None):
            if url.startswith(vs.ADMIN + "/api/"):
                return 302, b"", {"Location": "https://exemplo.com/login"}
            return buscar_ok(url, origem)
        problemas = vs.verificar(AGORA, buscar_outro)
        self.assertTrue(any("API da admin" in p for p in problemas))

    def test_access_host_parecido_nao_passa(self):
        for destino in (
                "https://cloudflareaccess.com.exemplo.com/login",
                "https://exemplo.com/?destino=cloudflareaccess.com"):
            def buscar_falso(url, origem=None, destino=destino):
                if url.startswith(vs.ADMIN + "/api/"):
                    return 302, b"", {"Location": destino}
                return buscar_ok(url, origem)
            problemas = vs.verificar(AGORA, buscar_falso)
            self.assertTrue(
                any("API da admin" in p for p in problemas), destino)

    def test_admin_aberta_com_conteudo_continua_problema(self):
        def buscar_aberta(url, origem=None):
            if url == vs.ADMIN + "/":
                return 200, b"<html>painel da admin</html>", {}
            if url.startswith(vs.ADMIN + "/api/"):
                return 200, b'{"total": 42}', {}
            return buscar_ok(url, origem)
        problemas = vs.verificar(AGORA, buscar_aberta)
        self.assertTrue(any("admin deslogada" in p for p in problemas))
        self.assertTrue(any("API da admin" in p for p in problemas))

    def test_mcp_dormindo_acorda_na_segunda_tentativa(self):
        chamadas = {"mcp": 0}

        def buscar_dormindo(url, origem=None):
            if url.startswith(vs.MCP):
                chamadas["mcp"] += 1
                if chamadas["mcp"] == 1:
                    # Render gratuito acordando: a primeira chamada
                    # não responde 200, a segunda já encontra o
                    # serviço de pé.
                    return 503, b""
            return buscar_ok(url, origem)
        self.assertEqual(vs.verificar(AGORA, buscar_dormindo), [])
        self.assertEqual(chamadas["mcp"], 2)

    def test_mcp_fora_de_verdade_aparece(self):
        chamadas = {"mcp": 0}

        def buscar_mcp_fora(url, origem=None):
            if url.startswith(vs.MCP):
                chamadas["mcp"] += 1
                return 503, b""
            return buscar_ok(url, origem)
        problemas = vs.verificar(AGORA, buscar_mcp_fora)
        self.assertTrue(any("servidor MCP" in p for p in problemas))
        # Falhou nas duas tentativas antes de virar problema.
        self.assertEqual(chamadas["mcp"], 2)

    def test_busca_do_mcp_usa_timeout_generoso(self):
        capturado = {}
        buscar_original = vs.buscar

        def buscar_capturando(url, origem=None, timeout=20, tentativas=3):
            capturado.update(
                url=url, timeout=timeout, tentativas=tentativas)
            return 200, b"ok", {}
        vs.buscar = buscar_capturando
        try:
            status, _corpo, _cab = vs.buscar_mcp(f"{vs.MCP}/health")
        finally:
            vs.buscar = buscar_original
        self.assertEqual(status, 200)
        self.assertEqual(capturado["url"], f"{vs.MCP}/health")
        self.assertEqual(capturado["timeout"], vs.TIMEOUT_MCP_SEGUNDOS)
        # Generoso de verdade: bem acima dos 20 segundos da busca comum,
        # na ordem do minuto que o Render gratuito leva para acordar.
        self.assertGreaterEqual(capturado["timeout"], 60)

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
