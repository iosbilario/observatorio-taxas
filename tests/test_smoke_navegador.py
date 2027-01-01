"""Testes do teste de navegador (scripts/smoke_navegador.py) que não
precisam de navegador: o servidor local, o roteamento do domínio e a lista
de cenários contra o site gerado. O navegador de verdade roda no job
navegador do validate.yml e no deploy.yml.
"""
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import smoke_navegador as sn  # noqa: E402


class ServidorLocal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        raiz = Path(cls._tmp.name)
        (raiz / "mcp").mkdir()
        (raiz / "index.html").write_text("capa", encoding="utf-8")
        (raiz / "mcp" / "index.html").write_text("mcp", encoding="utf-8")
        (raiz / "rebobinar.html").write_text("rebobinar", encoding="utf-8")
        cls.raiz = raiz
        cls.servidor, cls.origem = sn.subir_servidor(raiz)

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()
        cls._tmp.cleanup()

    def abrir(self, caminho):
        with urllib.request.urlopen(self.origem + caminho, timeout=5) as r:
            return r.status, r.read().decode()

    def test_arquivo_do_site_como_o_pages(self):
        self.assertEqual(sn.arquivo_do_site(self.raiz, "/"), self.raiz / "index.html")
        self.assertEqual(sn.arquivo_do_site(self.raiz, "/mcp/"), self.raiz / "mcp" / "index.html")
        self.assertEqual(sn.arquivo_do_site(self.raiz, "/rebobinar"), self.raiz / "rebobinar.html")
        self.assertIsNone(sn.arquivo_do_site(self.raiz, "/nada/"))
        self.assertIsNone(sn.arquivo_do_site(self.raiz, "/../segredo"))

    def test_servidor_serve_a_pasta(self):
        self.assertEqual(self.abrir("/"), (200, "capa"))
        self.assertEqual(self.abrir("/mcp/"), (200, "mcp"))
        self.assertEqual(self.abrir("/rebobinar"), (200, "rebobinar"))
        self.assertEqual(self.abrir("/rebobinar.html?x=1"), (200, "rebobinar"))

    def test_servidor_responde_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.abrir("/nada/")
        self.assertEqual(ctx.exception.code, 404)


class Cenarios(unittest.TestCase):
    def test_nomes_unicos(self):
        nomes = [c.nome for c in sn.CENARIOS]
        self.assertEqual(len(nomes), len(set(nomes)))

    def test_cobre_o_que_a_qa_manual_nao_viu(self):
        alturas = {c.contexto["viewport"]["height"] for c in sn.CENARIOS if c.caminho.startswith("/embed")}
        self.assertIn(220, alturas)  # altura mínima da Retransmissora
        self.assertTrue(any(c.contexto.get("is_mobile") for c in sn.CENARIOS))
        self.assertTrue(any(c.caminho.startswith("/en/") for c in sn.CENARIOS))
        self.assertTrue(any(c.busca for c in sn.CENARIOS))

    @unittest.skipUnless((ROOT / "docs" / "index.html").is_file(), "docs/ não gerado")
    def test_paginas_dos_cenarios_existem_no_build(self):
        for c in sn.CENARIOS:
            caminho = c.caminho.split("?")[0]
            with self.subTest(cenario=c.nome):
                self.assertIsNotNone(sn.arquivo_do_site(ROOT / "docs", caminho))


if __name__ == "__main__":
    unittest.main()
