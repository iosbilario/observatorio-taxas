"""Achados de texto e layout da QA pós-migração (31/12/2026).

O embed e a descrição do gráfico ficam em tests/embed_harness.js. Aqui
ficam as manchetes do Rebobinador (mês em minúscula no meio da frase) e o
rótulo da lista de valores das séries, que não pode quebrar no meio da
palavra.

    python -m unittest tests.test_textos_qa -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"

MESES = ("Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho",
         "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro")
MES_NO_MEIO = re.compile(r"\S.*\b(" + "|".join(MESES) + r") de \d{4}")


class ManchetesDoRebobinador(unittest.TestCase):

    def test_manchete_da_home_nao_capitaliza_o_mes_no_meio(self):
        html = (DOCS / "index.html").read_text(encoding="utf-8")
        achadas = re.findall(r'<p class="manchete-mes">([^<]*)</p>', html)
        if not achadas:
            self.skipTest("home sem bloco do Rebobinador neste build")
        for manch in achadas:
            self.assertIsNone(MES_NO_MEIO.search(manch), manch)
            self.assertTrue(manch[:1].isupper(), manch)

    @unittest.skipUnless(shutil.which("node"), "node não disponível")
    def test_todas_as_manchetes_do_rebobinar(self):
        # Roda os templates e o preenchimento de verdade do rebobinar.html
        # com um mês qualquer e confere cada manchete: começa em maiúscula
        # e o mês só aparece capitalizado quando abre a frase.
        html = (SITE / "rebobinar.html").read_text(encoding="utf-8")
        cap = re.search(r"function cap\(s\) \{.*?\}\n", html).group(0)
        tpl = re.search(r"const T_MANCH = \{.*?\n    \};\n", html, re.S).group(0)
        preenche = re.search(r"function preencheManch\(.*?\n    \}\n", html, re.S).group(0)
        js = (cap + tpl + preenche +
              "const out = [];"
              "for (const k of Object.keys(T_MANCH)) for (const t of T_MANCH[k])"
              " out.push(preencheManch(t, 'dezembro de 2026', 'o dólar'));"
              "console.log(JSON.stringify(out));")
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        manchetes = json.loads(r.stdout)
        self.assertGreater(len(manchetes), 10)
        for manch in manchetes:
            self.assertTrue(manch[:1].isupper(), manch)
            self.assertIsNone(MES_NO_MEIO.search(manch), manch)
        self.assertIn("Foi o dólar que ditou o rumo de dezembro de 2026", manchetes)
        self.assertIn("Dezembro de 2026: o dólar rouba a cena", manchetes)


class RotuloDaListaDeValores(unittest.TestCase):

    def test_rotulo_so_quebra_entre_palavras(self):
        # O main das páginas usa overflow-wrap:anywhere; sem reverter no
        # rótulo, "REFERÊNCIA" quebrava como "REFERÊNCI A" a 600px.
        css = (SITE / "serie.css").read_text(encoding="utf-8")
        regra = re.search(r"\.kv dt\{([^}]*)\}", css)
        self.assertIsNotNone(regra)
        self.assertIn("overflow-wrap:normal", regra.group(1))


if __name__ == "__main__":
    unittest.main()
