"""Coletor de backlinks (scripts/fetch_backlinks.py) e seção na /admin/.

A API do Bing Webmaster é simulada: nenhum teste acessa a rede nem usa a
chave de verdade.

    python -m unittest tests.test_backlinks -v
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_backlinks as FB  # noqa: E402

CHAVE_FALSA = "chave-de-teste-que-nao-pode-vazar"


class Resposta:
    def __init__(self, dados):
        self.dados = dados

    def raise_for_status(self):
        pass

    def json(self):
        return self.dados


def bing_falso(falhar=False):
    """Session.get simulado: GetUserSites, GetLinkCounts e GetUrlLinks."""
    def get(url, params=None, timeout=None):
        if falhar:
            raise ConnectionError(f"falha em {url}?apikey={params['apikey']}")
        metodo = url.rsplit("/", 1)[1]
        if metodo == "GetUserSites":
            return Resposta({"d": {"Sites": [
                {"Url": "https://outro.example/", "IsVerified": True},
                {"Url": "https://observatoriodetaxas.tec.br/", "IsVerified": True}]}})
        if metodo == "GetLinkCounts":
            if params["page"] == 0:
                return Resposta({"d": {"TotalPages": 2, "Links": [
                    {"Url": "https://observatoriodetaxas.tec.br/indicadores/cdi", "Count": 2}]}})
            return Resposta({"d": {"TotalPages": 2, "Links": [
                {"Url": "https://observatoriodetaxas.tec.br/", "Count": 1}]}})
        if metodo == "GetUrlLinks":
            if params["link"].endswith("/indicadores/cdi"):
                return Resposta({"d": {"TotalPages": 1, "Details": [
                    {"Url": "https://shiroifinancas.com.br/o-que-e-cdi/",
                     "AnchorText": "Observatório de Taxas"},
                    {"Url": "https://observatoriodetaxas.tec.br/guias/cdi/",
                     "AnchorText": "link interno, fora da lista"}]}})
            return Resposta({"d": {"TotalPages": 1, "Details": [
                {"Url": "https://blog.example/post", "AnchorText": "números do Brasil"}]}})
        raise AssertionError(metodo)
    return get


CONHECIDOS = {"links": [
    {"origem": "https://shiroifinancas.com.br/o-que-e-cdi/",
     "destino": "https://observatoriodetaxas.tec.br/indicadores/cdi",
     "ancora": "Observatório de Taxas", "tipo": "citação editorial",
     "visto_em": "2026-12-12"},
    {"origem": "https://mcptry.com/servers/io.github.iosbilario/observatorio-de-taxas",
     "destino": "https://observatoriodetaxas.tec.br/", "ancora": "",
     "tipo": "diretório MCP", "visto_em": "2026-12-12"}]}


class Coletor(unittest.TestCase):
    def roda(self, tmp, get=None, chave=CHAVE_FALSA, anterior=None, argv=None):
        base = Path(tmp)
        (base / "data").mkdir(exist_ok=True)
        (base / "data" / "backlinks-conhecidos.json").write_text(
            json.dumps(CONHECIDOS), encoding="utf-8")
        (base / "data" / "stats.json").write_text(json.dumps(
            {"origens_30d": {"externas": [{"nome": "blog.example", "acessos": 7}]}}),
            encoding="utf-8")
        if anterior is not None:
            (base / "data" / "backlinks.json").write_text(
                json.dumps(anterior), encoding="utf-8")
        env = {"ADMIN_MODO_PRIVADO": "0", **({"BING_WEBMASTER_API_KEY": chave} if chave else {})}
        with mock.patch.dict(os.environ, env, clear=False), \
                mock.patch.object(FB, "DATA_DIR", base / "data"), \
                mock.patch.object(FB, "DOCS_DATA_DIR", base / "docs" / "data"), \
                mock.patch.object(FB, "CONHECIDOS_PATH",
                                  base / "data" / "backlinks-conhecidos.json"), \
                mock.patch.object(FB, "CSV_PATH",
                                  base / "data" / "backlinks-search-console.csv"), \
                mock.patch.object(FB, "STATS_PATH", base / "data" / "stats.json"), \
                mock.patch("requests.Session.get", side_effect=get or bing_falso()):
            if not chave:
                os.environ.pop("BING_WEBMASTER_API_KEY", None)
            FB.main(argv or [])
        caminho = base / "data" / "backlinks.json"
        return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else None

    def test_coleta_do_bing_funde_com_registro_conhecido(self):
        with tempfile.TemporaryDirectory() as tmp:
            b = self.roda(tmp)
            espelho = json.loads((Path(tmp) / "docs" / "data" / "backlinks.json")
                                 .read_text(encoding="utf-8"))
        self.assertEqual(b, espelho)
        self.assertIsNotNone(b["ultima_coleta_bing"])
        por_dominio = {l["dominio"]: l for l in b["links"]}
        # Paginação de GetLinkCounts lida inteira, link interno fora.
        self.assertEqual(set(por_dominio),
                         {"shiroifinancas.com.br", "blog.example", "mcptry.com"})
        shiroi = por_dominio["shiroifinancas.com.br"]
        self.assertEqual(shiroi["fonte"], "Bing Webmaster + registro conhecido")
        self.assertEqual(shiroi["tipo"], "citação editorial")
        self.assertEqual(shiroi["ancora"], "Observatório de Taxas")
        self.assertEqual(shiroi["primeira_vez_visto"], "2026-12-12")
        self.assertEqual(por_dominio["blog.example"]["acessos_30d"], 7)
        self.assertEqual(b["totais"]["dominios"], 3)
        self.assertEqual(b["totais"]["backlinks"], 3)
        self.assertNotIn(CHAVE_FALSA, json.dumps(b))

    def test_primeira_vez_visto_preservada_e_sumido_vira_inativo(self):
        anterior = {"ultima_coleta_bing": "2026-12-06", "links": [
            {"dominio": "blog.example", "origem": "https://blog.example/post",
             "destino": "https://observatoriodetaxas.tec.br/", "ancora": "",
             "fontes": ["Bing Webmaster"], "fonte": "Bing Webmaster", "tipo": "",
             "primeira_vez_visto": "2026-11-01", "ultima_vez_visto": "2026-12-06",
             "ativo": True, "acessos_30d": 0},
            {"dominio": "sumiu.example", "origem": "https://sumiu.example/x",
             "destino": "https://observatoriodetaxas.tec.br/", "ancora": "",
             "fontes": ["Bing Webmaster"], "fonte": "Bing Webmaster", "tipo": "",
             "primeira_vez_visto": "2026-10-01", "ultima_vez_visto": "2026-12-06",
             "ativo": True, "acessos_30d": 0}]}
        with tempfile.TemporaryDirectory() as tmp:
            b = self.roda(tmp, anterior=anterior)
        por_dominio = {l["dominio"]: l for l in b["links"]}
        self.assertEqual(por_dominio["blog.example"]["primeira_vez_visto"], "2026-11-01")
        self.assertGreater(por_dominio["blog.example"]["ultima_vez_visto"], "2026-12-06")
        self.assertFalse(por_dominio["sumiu.example"]["ativo"])
        self.assertEqual(por_dominio["sumiu.example"]["ultima_vez_visto"], "2026-12-06")
        self.assertEqual(b["totais"]["backlinks"], 3)   # inativo fora dos totais

    def test_falha_da_api_mantem_snapshot_anterior(self):
        anterior = {"ultima_coleta_bing": "2026-12-06", "links": [], "totais": {}}
        with tempfile.TemporaryDirectory() as tmp:
            b = self.roda(tmp, get=bing_falso(falhar=True), anterior=anterior)
        self.assertEqual(b, anterior)

    def test_sem_chave_e_com_snapshot_nao_toca_nos_arquivos(self):
        anterior = {"ultima_coleta_bing": "2026-12-06", "links": [], "totais": {}}
        with tempfile.TemporaryDirectory() as tmp:
            b = self.roda(tmp, chave="", anterior=anterior)
        self.assertEqual(b, anterior)

    def test_sem_chave_e_sem_snapshot_nasce_do_registro_conhecido(self):
        with tempfile.TemporaryDirectory() as tmp:
            b = self.roda(tmp, chave="")
        self.assertIsNone(b["ultima_coleta_bing"])
        self.assertEqual({l["dominio"] for l in b["links"]},
                         {"shiroifinancas.com.br", "mcptry.com"})
        self.assertTrue(all(l["fonte"] == "registro conhecido" for l in b["links"]))

    def test_csv_do_search_console_entra_quando_existe(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "data").mkdir()
            (base / "data" / "backlinks-search-console.csv").write_text(
                "Página de origem,Página de destino\n"
                "https://jornal.example/materia,https://observatoriodetaxas.tec.br/focus/\n",
                encoding="utf-8")
            links = FB.links_csv("2026-12-13",
                                 base / "data" / "backlinks-search-console.csv")
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["dominio"], "jornal.example")
        self.assertEqual(links[0]["fontes"], ["Search Console"])


class Painel(unittest.TestCase):
    def test_secao_na_admin_e_snapshot_commitado(self):
        js = (DOCS / "admin.js").read_text(encoding="utf-8")
        self.assertIn("Quem cita o Observatório", js)
        self.assertIn("../data/backlinks.json", js)
        self.assertIn("nenhuma fonte gratuita enxerga todos os backlinks", js)
        html = (DOCS / "admin" / "index.html").read_text(encoding="utf-8")
        self.assertIn("https://admin.observatoriodetaxas.tec.br/", html)
        self.assertNotIn("backlinks.json", html)
        self.assertIn('<meta name="robots" content="noindex, nofollow"/>', html)
        self.assertNotIn("/admin/", (DOCS / "sitemap.xml").read_text(encoding="utf-8"))
        dados = json.loads((ROOT / "data" / "backlinks.json").read_text(encoding="utf-8"))
        espelho = json.loads((DOCS / "data" / "backlinks.json").read_text(encoding="utf-8"))
        self.assertEqual(dados, espelho)
        self.assertGreaterEqual(dados["totais"]["dominios"], 1)
        conhecidos = json.loads((ROOT / "data" / "backlinks-conhecidos.json")
                                .read_text(encoding="utf-8"))
        self.assertTrue(conhecidos["links"])
        workflow = (ROOT / "desenvolvimento" / "backlinks-workflow.yml").read_text(encoding="utf-8")
        self.assertIn("BING_WEBMASTER_API_KEY", workflow)
        self.assertIn(".github/workflows/backlinks.yml", workflow)


if __name__ == "__main__":
    unittest.main()
