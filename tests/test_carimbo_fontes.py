"""Regressão de 16/12/2026: carimbo de conferência fora do HTML e fontes
subsetadas.

O instante da última conferência replicado no header de todas as páginas
mudava a cada coleta com novidade, e cada snapshot criava versão nova de
quase todo o site no histórico Git. O aviso de coleta velha agora lê o
docs/data/meta.json no navegador (nav.js). As fontes de docs/fonts/ são
subsetadas por scripts/subset_fontes.py para os caracteres do site e as
faixas de eixo que o CSS declara.
"""

import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import sync_nav  # noqa: E402


class TestCarimboForaDoHtml(unittest.TestCase):
    def test_nenhuma_pagina_carrega_o_instante(self):
        com_carimbo = []
        for caminho in (ROOT / "docs").rglob("*.html"):
            if "data-ultima-conferencia" in caminho.read_text(encoding="utf-8"):
                com_carimbo.append(caminho.relative_to(ROOT).as_posix())
        self.assertEqual(com_carimbo, [])

    def test_bloco_do_nav_nao_depende_do_meta(self):
        corpo = sync_nav.corpo_do_partial(sync_nav.PARTIAL)
        bloco = sync_nav.bloco(corpo, "../../", None, "../../en/index.html")
        self.assertIn('data-meta-url="../../data/meta.json"', bloco)
        self.assertNotIn("{{", bloco)
        # Mesmo bloco de novo, byte a byte: regenerar sem mudança de dados
        # não toca página nenhuma.
        self.assertEqual(bloco, sync_nav.bloco(corpo, "../../", None, "../../en/index.html"))

    def test_nav_js_le_o_meta_e_degrada_sem_aviso(self):
        js = (ROOT / "docs" / "nav.js").read_text(encoding="utf-8")
        self.assertIn('fetch(url, { cache: "no-store" })', js)
        self.assertIn("meta.conferido_em || meta.gerado_em", js)
        self.assertIn(".catch(", js)


# Tetos de peso depois do subset de 16/12/2026, com folga pequena para
# regenerar com outra versão do fonttools sem quebrar o teste à toa.
TETOS = {
    "fraunces.woff2": 58_000,
    "archivo.woff2": 22_000,
    "ibmplexmono-400.woff2": 14_000,
    "ibmplexmono-500.woff2": 14_500,
    "ibmplexmono-600.woff2": 15_000,
    "ibmplexserif-latin-400.woff2": 19_500,
    "ibmplexserif-latin-600.woff2": 20_000,
    "manrope-latin-0.woff2": 24_500,
    "sourcesans3-latin-0.woff2": 25_500,
}


class TestFontesSubsetadas(unittest.TestCase):
    def test_peso_dentro_do_teto_e_formato_woff2(self):
        for nome, teto in TETOS.items():
            caminho = ROOT / "docs" / "fonts" / nome
            dados = caminho.read_bytes()
            self.assertEqual(dados[:4], b"wOF2", nome)
            self.assertLessEqual(len(dados), teto, nome)
            # Cabeçalho WOFF2: comprimento total declarado bate com o arquivo.
            self.assertEqual(struct.unpack(">I", dados[8:12])[0], len(dados), nome)

    def test_script_de_subset_documenta_caracteres_e_eixos(self):
        texto = (ROOT / "scripts" / "subset_fontes.py").read_text(encoding="utf-8")
        self.assertIn("U+00A0-00FF", texto)
        self.assertIn('"fraunces.woff2": {"wght": (500, 700), "opsz": (9, 72)}', texto)
        self.assertIn("--layout-features=*", texto)


if __name__ == "__main__":
    unittest.main()
