"""Testes do protocolo MCP e dos requisitos das plataformas (sem rede).

Cobre o que ChatGPT (plugin directory) e Claude (connectors directory)
verificam no servidor: Streamable HTTP, initialize nas versões de protocolo
atuais, tools/list com title e readOnlyHint/destructiveHint, erros com
detalhe, tamanho de resposta e limite de taxa.
"""

from __future__ import annotations

import json
import logging
import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ["OBS_MCP_DADOS"] = str(ROOT / "data")
logging.disable(logging.INFO)

from starlette.testclient import TestClient  # noqa: E402

from servidor_mcp import servidor  # noqa: E402

H = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

META_MODERNA = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientInfo": {"name": "teste", "version": "1"},
                "io.modelcontextprotocol/clientCapabilities": {}}


def rpc(c, method, params=None, id_=1):
    r = c.post("/mcp", headers=H, json={"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}})
    return r


def rpc_moderno(c, method, params=None, nome=None, id_=1):
    """Requisição na revisão 2026-07-28 (envelope em _meta + cabeçalhos)."""
    p = dict(params or {})
    p["_meta"] = META_MODERNA
    h = {**H, "MCP-Protocol-Version": "2026-07-28", "Mcp-Method": method}
    if nome is not None:
        h["Mcp-Name"] = nome
    return c.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": id_, "method": method, "params": p})


class TestProtocolo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = TestClient(servidor.criar_app())
        cls.c = cls.ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.ctx.__exit__(None, None, None)

    def test_health(self):
        self.assertEqual(self.c.get("/health").json()["status"], "ok")

    def test_desafio_openai_sem_token_responde_404(self):
        os.environ.pop("OBS_MCP_OPENAI_CHALLENGE", None)
        self.assertEqual(self.c.get("/.well-known/openai-apps-challenge").status_code, 404)

    def test_desafio_openai_devolve_token_em_texto_puro(self):
        os.environ["OBS_MCP_OPENAI_CHALLENGE"] = "  tok-123abc \n"
        try:
            r = self.c.get("/.well-known/openai-apps-challenge")
        finally:
            del os.environ["OBS_MCP_OPENAI_CHALLENGE"]
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.text, "tok-123abc")
        self.assertTrue(r.headers["content-type"].startswith("text/plain"))

    def test_initialize_em_versoes_atuais(self):
        for v in ("2025-03-26", "2025-06-18", "2025-11-25"):
            r = rpc(self.c, "initialize", {"protocolVersion": v, "capabilities": {},
                                           "clientInfo": {"name": "teste", "version": "1"}})
            res = r.json()["result"]
            self.assertEqual(res["serverInfo"]["name"], "observatorio-taxas")
            self.assertIn("tools", res["capabilities"])
            self.assertTrue(res["protocolVersion"])

    def test_tools_list_atende_as_duas_plataformas(self):
        tools = rpc(self.c, "tools/list").json()["result"]["tools"]
        self.assertEqual({t["name"] for t in tools},
                         {"get_latest_indicator", "get_indicator_history", "calculate_adjustment", "compare_indicators"})
        for t in tools:
            self.assertLessEqual(len(t["name"]), 64)
            self.assertTrue(t.get("title"), t["name"])
            a = t["annotations"]
            self.assertIs(a["readOnlyHint"], True, t["name"])
            self.assertIs(a["destructiveHint"], False, t["name"])
            self.assertIn("inputSchema", t)
            self.assertIn("outputSchema", t)
            desc = t["description"].lower()
            for proibido in ("ignore", "always call", "sempre chame", "system prompt", "instruç"):
                self.assertNotIn(proibido, desc, t["name"])

    def test_chamada_estruturada(self):
        res = rpc(self.c, "tools/call", {"name": "get_latest_indicator", "arguments": {"indicador": "selic"}}).json()["result"]
        self.assertFalse(res["isError"])
        self.assertEqual(res["structuredContent"]["codigo_sgs"], 432)
        self.assertEqual(json.loads(res["content"][0]["text"])["codigo_sgs"], 432)

    def test_erro_tem_codigo_e_mensagem(self):
        res = rpc(self.c, "tools/call", {"name": "get_latest_indicator", "arguments": {"indicador": "xyz"}}).json()["result"]
        self.assertTrue(res["isError"])
        corpo = json.loads(re.search(r"\{.*\}", res["content"][0]["text"], re.S).group(0))
        self.assertEqual(corpo["erro"], "indicador_desconhecido")
        self.assertTrue(corpo["mensagem"])

    def test_validacao_de_parametros(self):
        res = rpc(self.c, "tools/call", {"name": "calculate_adjustment",
                                          "arguments": {"valor": -1, "indice": "selic-mensal",
                                                        "data_inicial": "2025-01", "data_final": "2025-06"}}).json()["result"]
        self.assertTrue(res["isError"])
        res = rpc(self.c, "tools/call", {"name": "get_indicator_history",
                                          "arguments": {"indicador": "x" * 200, "data_inicial": "2025-01",
                                                        "data_final": "2025-06"}}).json()["result"]
        self.assertTrue(res["isError"])

    def test_corpo_grande_rejeitado(self):
        r = self.c.post("/mcp", headers=H, content=b'{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{"x":"'
                        + b"a" * 70_000 + b'"}}')
        self.assertGreaterEqual(r.status_code, 400)


class TestSkills(unittest.TestCase):
    """Extensão Skills (SEP-2640) na revisão 2026-07-28, sem quebrar as antigas."""

    @classmethod
    def setUpClass(cls):
        cls.ctx = TestClient(servidor.criar_app())
        cls.c = cls.ctx.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.ctx.__exit__(None, None, None)

    def test_discover_declara_extensao_skills(self):
        from servidor_mcp import skill
        res = rpc_moderno(self.c, "server/discover").json()["result"]
        self.assertIn("2026-07-28", res["supportedVersions"])
        caps = res["capabilities"]
        self.assertIn("resources", caps)
        self.assertEqual(caps["extensions"]["io.modelcontextprotocol/skills"], {})
        self.assertEqual(res["resultType"], "complete")
        self.assertEqual(skill.resultado_lista()["skills"][0]["uri"], skill.URI)

    def test_skills_list_manifesto_confere_com_os_bytes(self):
        import hashlib
        from servidor_mcp import skill
        res = rpc_moderno(self.c, "skills/list").json()["result"]
        self.assertEqual(res["resultType"], "complete")
        self.assertIn("ttlMs", res)
        self.assertIn(res["cacheScope"], ("public", "private"))
        self.assertEqual(len(res["skills"]), 1)
        e = res["skills"][0]
        self.assertEqual(e["uri"], "skill://consultar-observatorio/SKILL.md")
        self.assertEqual(e["frontmatter"], skill.FRONTMATTER)
        self.assertEqual(len(e["resources"]), 1)
        r = e["resources"][0]
        self.assertEqual(r["uri"], e["uri"])
        self.assertEqual(r["size"], len(skill.TEXTO.encode("utf-8")))
        self.assertEqual(r["digest"], "sha256:" + hashlib.sha256(skill.TEXTO.encode("utf-8")).hexdigest())

    def test_skills_get_e_uri_desconhecida(self):
        from servidor_mcp import skill
        res = rpc_moderno(self.c, "skills/get", {"uri": skill.URI}).json()["result"]
        self.assertEqual(res["skill"]["uri"], skill.URI)
        self.assertEqual(res["skill"], skill.entrada())
        erro = rpc_moderno(self.c, "skills/get", {"uri": "skill://nada/SKILL.md"}).json()["error"]
        self.assertEqual(erro["code"], -32602)

    def test_resources_read_devolve_o_skill_md(self):
        from servidor_mcp import skill
        res = rpc_moderno(self.c, "resources/read", {"uri": skill.URI}, nome=skill.URI).json()["result"]
        item = res["contents"][0]
        self.assertEqual(item["uri"], skill.URI)
        self.assertEqual(item["mimeType"], "text/markdown")
        self.assertEqual(item["text"], skill.TEXTO)
        # E pela era antiga também: o resource existe fora da extensão.
        res = rpc(self.c, "resources/read", {"uri": skill.URI}).json()["result"]
        self.assertEqual(res["contents"][0]["text"], skill.TEXTO)
        lista = rpc(self.c, "resources/list").json()["result"]["resources"]
        self.assertIn(skill.URI, {r["uri"] for r in lista})

    def test_era_moderna_mantem_as_4_ferramentas(self):
        tools = rpc_moderno(self.c, "tools/list").json()["result"]["tools"]
        self.assertEqual({t["name"] for t in tools},
                         {"get_latest_indicator", "get_indicator_history", "calculate_adjustment", "compare_indicators"})
        res = rpc_moderno(self.c, "tools/call", {"name": "get_latest_indicator", "arguments": {"indicador": "selic"}},
                          nome="get_latest_indicator").json()["result"]
        self.assertFalse(res["isError"])
        self.assertEqual(json.loads(res["content"][0]["text"])["codigo_sgs"], 432)


class TestLimiteDeTaxa(unittest.TestCase):
    def test_429_com_retry_after(self):
        with TestClient(servidor.criar_app(por_minuto=5)) as c:
            codigos = [rpc(c, "tools/list").status_code for _ in range(7)]
            self.assertEqual(codigos[:5], [200] * 5)
            r = rpc(c, "tools/list")
            self.assertEqual(r.status_code, 429)
            self.assertIn("Retry-After", r.headers)
            self.assertEqual(r.json()["erro"], "limite_de_taxa")
            self.assertEqual(c.get("/health").status_code, 200, "health fica fora do limite")

    def test_clientes_diferentes_tem_janelas_separadas(self):
        lim = servidor.LimiteDeTaxa(None, por_minuto=1)
        self.assertTrue(lim.permitido("a")[0])
        self.assertFalse(lim.permitido("a")[0])
        self.assertTrue(lim.permitido("b")[0])

    def test_janela_libera_depois_que_a_janela_passa(self):
        lim = servidor.LimiteDeTaxa(None, por_minuto=2)
        self.assertTrue(lim.permitido("a")[0])
        self.assertTrue(lim.permitido("a")[0])
        self.assertFalse(lim.permitido("a")[0])
        # Envelhece os registros para além dos 60 s da janela deslizante.
        lim._janelas["a"] = [t - 61 for t in lim._janelas["a"]]
        lim._global = [t - 61 for t in lim._global]
        self.assertTrue(lim.permitido("a")[0], "janela vencida tem de liberar de novo")

    def test_cf_connecting_ip_define_o_cliente_e_vence_o_x_forwarded_for(self):
        lim = servidor.LimiteDeTaxa(None)

        def chave(headers):
            return lim._cliente({"headers": headers, "client": ("10.0.0.1", 1)})

        base = [(b"cf-connecting-ip", b"203.0.113.9"), (b"x-forwarded-for", b"203.0.113.9, 10.0.0.1")]
        self.assertEqual(chave(base), chave([(b"cf-connecting-ip", b"203.0.113.9"),
                                             (b"x-forwarded-for", b"198.51.100.7, 10.0.0.2")]),
                         "o X-Forwarded-For não muda o cliente quando a borda informou o IP")
        self.assertNotEqual(chave(base), chave([(b"cf-connecting-ip", b"198.51.100.7")]),
                            "CF-Connecting-IP diferente é cliente diferente")
        self.assertEqual(chave([(b"true-client-ip", b"203.0.113.9")]), chave(base),
                         "True-Client-IP é a reserva sobrescrita pela mesma borda")

    def test_x_forwarded_for_contado_pela_direita_pula_saltos_confiaveis(self):
        lim = servidor.LimiteDeTaxa(None)  # padrão: 1 salto confiável no fim da cadeia

        def chave(xff):
            return lim._cliente({"headers": [(b"x-forwarded-for", xff)], "client": ("10.0.0.1", 1)})

        real = chave(b"203.0.113.9, 10.0.0.1")
        self.assertEqual(real, chave(b"198.51.100.7, 203.0.113.9, 10.0.0.1"),
                         "valor forjado à esquerda dos saltos confiáveis não muda a chave")
        self.assertEqual(real, chave(b"1.2.3.4, 5.6.7.8, 203.0.113.9, 192.168.0.7"),
                         "nem vários forjados à esquerda, nem trocar o proxy confiável")
        self.assertNotEqual(real, chave(b"198.51.100.7, 10.0.0.1"),
                            "IP diferente à esquerda do salto confiável é cliente diferente")

    def test_ataque_girar_o_primeiro_x_forwarded_for_nao_ganha_janela_nova(self):
        with TestClient(servidor.criar_app(por_minuto=2)) as c:
            def chama(i):
                # Mesmo cliente real na borda, primeiro salto do XFF girando a cada pedido.
                return c.post("/mcp", headers={**H, "CF-Connecting-IP": "203.0.113.10",
                                               "X-Forwarded-For": f"10.9.9.{i}, 203.0.113.10, 172.71.0.1"},
                              json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).status_code

            self.assertEqual([chama(i) for i in range(3)], [200, 200, 429],
                             "girar o valor forjável do X-Forwarded-For não pode abrir janela nova")

    def test_ataque_sem_cabecalho_da_borda_girar_a_esquerda_nao_ganha_janela_nova(self):
        lim = servidor.LimiteDeTaxa(None, por_minuto=2)
        chaves = set()
        for i in range(3):
            scope = {"headers": [(b"x-forwarded-for", f"10.8.8.{i}, 203.0.113.10, 172.71.0.1".encode())],
                     "client": ("10.0.0.1", 1)}
            chaves.add(lim._cliente(scope))
        self.assertEqual(len(chaves), 1, "a chave é o IP à esquerda do salto confiável, não o forjado")
        chave = chaves.pop()
        self.assertTrue(lim.permitido(chave)[0])
        self.assertTrue(lim.permitido(chave)[0])
        self.assertFalse(lim.permitido(chave)[0], "o limite estoura na mesma janela")

    def test_saltos_confiaveis_configuravel_por_variavel_de_ambiente(self):
        anterior = os.environ.pop("OBS_MCP_SALTOS_CONFIAVEIS", None)
        try:
            self.assertEqual(servidor.LimiteDeTaxa(None).saltos_confiaveis, 1)
            os.environ["OBS_MCP_SALTOS_CONFIAVEIS"] = "2"
            lim = servidor.LimiteDeTaxa(None)
            self.assertEqual(lim.saltos_confiaveis, 2)
            chave = lim._cliente({"headers": [(b"x-forwarded-for", b"9.9.9.9, 203.0.113.9, 172.71.0.1, 10.0.0.1")],
                                  "client": ("10.0.0.1", 1)})
            self.assertEqual(chave, lim._cliente({"headers": [(b"cf-connecting-ip", b"203.0.113.9")],
                                                  "client": ("10.0.0.1", 1)}),
                             "com 2 saltos confiáveis, vale o IP à esquerda dos dois últimos")
            os.environ["OBS_MCP_SALTOS_CONFIAVEIS"] = "abc"
            self.assertEqual(servidor.LimiteDeTaxa(None).saltos_confiaveis, 1, "valor inválido cai no padrão")
        finally:
            if anterior is None:
                os.environ.pop("OBS_MCP_SALTOS_CONFIAVEIS", None)
            else:
                os.environ["OBS_MCP_SALTOS_CONFIAVEIS"] = anterior

    def test_ips_diferentes_no_cabecalho_tem_janelas_separadas(self):
        with TestClient(servidor.criar_app(por_minuto=2)) as c:
            def chama(cf):
                return c.post("/mcp", headers={**H, "CF-Connecting-IP": cf},
                              json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).status_code

            self.assertEqual([chama("203.0.113.10") for _ in range(3)], [200, 200, 429])
            self.assertEqual(chama("198.51.100.20"), 200, "outro IP da borda tem janela própria")

    def test_padrao_de_120_e_variavel_de_ambiente(self):
        anterior = os.environ.pop("OBS_MCP_LIMITE_POR_MINUTO", None)
        try:
            self.assertEqual(servidor.LimiteDeTaxa(None).por_minuto, 120)
            os.environ["OBS_MCP_LIMITE_POR_MINUTO"] = "7"
            self.assertEqual(servidor.LimiteDeTaxa(None).por_minuto, 7)
            os.environ["OBS_MCP_LIMITE_POR_MINUTO"] = "abc"
            self.assertEqual(servidor.LimiteDeTaxa(None).por_minuto, 120, "valor inválido cai no padrão")
        finally:
            if anterior is None:
                os.environ.pop("OBS_MCP_LIMITE_POR_MINUTO", None)
            else:
                os.environ["OBS_MCP_LIMITE_POR_MINUTO"] = anterior

    def test_ip_nao_e_guardado_em_claro(self):
        lim = servidor.LimiteDeTaxa(None)
        chave = lim._cliente({"headers": [(b"x-forwarded-for", b"203.0.113.9, 10.0.0.1")], "client": ("10.0.0.1", 1)})
        self.assertNotIn("203", chave)
        self.assertEqual(len(chave), 16)


if __name__ == "__main__":
    unittest.main()
