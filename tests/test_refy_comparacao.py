"""Tabela comparativa no padrão da família ComparisonTable do Refy (PR 5).

A especificação veio do MCP do Refy (refy_component da família
ComparisonTable, @refy-design/web 1.43.0): opções lado a lado nas
colunas, um critério por linha (com `hint` opcional sob o nome), caption
como título acessível, `highlight` na opção em destaque com selo; em
tela estreita, rolagem lateral com a coluna do critério fixa; Tab foca a
região rolável e as setas ← e → rolam as colunas.

O padrão vale só para a tabela do resultado do comparador de renda fixa:
a assada, gerada por pagina_comparador em scripts/build_calculadoras.py,
e a que docs/comparador-renda-fixa.js reconstrói a cada comparação, com
a mesma estrutura. O estilo mora em docs/comparacao.css (folha própria,
ligada só nesta página) e o teclado da região em docs/comparacao.js,
exercitado de verdade pela bancada de Node, tests/comparacao_harness.js,
que também monta a tabela dinâmica com os núcleos reais de cálculo.

Ressalva editorial do mapa de ajustes: o site não recomenda produto. O
`highlight` da família NÃO vira selo de recomendação: ele marca só a
coluna de maior valor líquido, com o critério escrito no selo ("Maior
valor líquido nesta simulação"), e empates no maior líquido destacam
juntos. Os cálculos não mudam; os valores seguem conferidos contra o
espelho em Decimal pelo test_calculadoras_paginas.

    python -m unittest tests.test_refy_comparacao -v
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_calculadoras as bc  # noqa: E402

DOCS = ROOT / "docs"
PAGINA = DOCS / "comparador-renda-fixa" / "index.html"
SELO = "Maior valor líquido nesta simulação"
PRODUTOS = ("cdb", "tesouro", "lci", "lca")


def tabela_assada() -> str:
    regras = bc.carregar_regras()
    html = bc.pagina_comparador(regras, bc.padrao(regras))
    return html.split('<table class="comp">', 1)[1].split("</table>", 1)[0]


class TestEstruturaDaTabelaAssada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tab = tabela_assada()
        cls.regras = bc.carregar_regras()
        cls.pad = bc.padrao(cls.regras)
        rf = cls.regras["familias"]["renda-fixa"]
        cls.res = {p: bc.comparar_espelho(rf, p, cls.pad["valor_cent"], cls.pad["dias"],
                                          cls.pad["taxa"], cls.pad["data"], cls.pad["data"])
                   for p in PRODUTOS}

    def test_regiao_rolavel_focavel_e_caption(self):
        html = PAGINA.read_text(encoding="utf-8")
        self.assertIn('<div class="rolagem comp-rolagem" tabindex="0" role="region" '
                      'aria-label="Resultado da comparação">', html)
        self.assertIn("<caption>Exemplo calculado na geração da página:", self.tab)

    def test_produtos_lado_a_lado_e_criterio_por_linha(self):
        cab = self.tab.split("<thead>")[1].split("</thead>")[0]
        pos = [cab.index(f">{rotulo}") for rotulo in
               ("Critério", "CDB", "Tesouro Direto prefixado", "LCI", "LCA")]
        self.assertEqual(pos, sorted(pos))
        for rotulo in ("Rendimento bruto", "IOF", "IR", "Custódia B3",
                       "Valor líquido", "Rendimento líquido"):
            self.assertIn(f'<th scope="row">{rotulo}', self.tab)
        # A orientação antiga (produto por linha) não aparece mais.
        self.assertNotIn('<th scope="col">Produto</th>', self.tab)

    def test_valores_da_linha_confere_com_o_espelho(self):
        linha = self.tab.split('<th scope="row">Valor líquido</th>')[1].split("</tr>")[0]
        for p in PRODUTOS:
            self.assertIn(f"<strong>{bc.reais(self.res[p]['liquido'])}</strong>", linha, p)
        linha = self.tab.split('<th scope="row">Custódia B3')[1].split("</tr>")[0]
        for p in PRODUTOS:
            self.assertIn(bc.reais(self.res[p]["custodia"]), linha, p)

    def test_destaque_e_o_maior_liquido_com_o_criterio_escrito(self):
        maior = max(self.res[p]["liquido"] for p in PRODUTOS)
        esperados = [p for p in PRODUTOS if self.res[p]["liquido"] == maior]
        # No padrão atual, LCI e LCA empatam no maior líquido.
        self.assertEqual(esperados, ["lci", "lca"])
        self.assertEqual(self.tab.count(f'<span class="comp-selo">{SELO}</span>'),
                         len(esperados))
        cab = self.tab.split("<thead>")[1].split("</thead>")[0]
        for p in PRODUTOS:
            trecho = f'<th scope="col" class="comp-destaque">{bc.NOMES[p]}'
            if p in esperados:
                self.assertIn(trecho, cab, p)
            else:
                self.assertNotIn(trecho, cab, p)
        linha = self.tab.split('<th scope="row">Valor líquido</th>')[1].split("</tr>")[0]
        self.assertEqual(linha.count("comp-destaque"), len(esperados))

    def test_nenhum_selo_de_recomendacao(self):
        html = PAGINA.read_text(encoding="utf-8")
        self.assertNotIn("Recomendado", html)
        self.assertNotIn("Recommended", html)

    def test_dica_da_custodia_sob_o_criterio(self):
        self.assertIn('Custódia B3<span class="comp-dica">Cobrada só no Tesouro Direto</span>',
                      self.tab)


class TestFolhaEComportamento(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGINA.read_text(encoding="utf-8")

    def test_folha_propria_ligada_so_nesta_pagina(self):
        self.assertIn('<link rel="stylesheet" href="/comparacao.css"/>', self.html)
        self.assertIn('src="/comparacao.js"', self.html)
        folha = (DOCS / "comparacao.css").read_text(encoding="utf-8")
        # Cor e fundo vêm dos tokens do tema, nunca de valores soltos.
        self.assertIn("var(--carimbo)", folha)
        self.assertIn("var(--surface)", folha)
        sem_comentario = re.sub(r"/\*.*?\*/", "", folha, flags=re.S)
        self.assertNotIn("#", sem_comentario)
        # A coluna do critério fica fixa na rolagem lateral.
        self.assertIn("position: sticky", folha)

    def test_citacoes_do_piloto_continuam_na_pagina(self):
        # Regressão do PR #302: as fontes oficiais seguem com os
        # marcadores do padrão Citation funcionando nesta página.
        fontes = self.html.split("Fontes oficiais", 1)[1]
        self.assertEqual(fontes.count('class="cit-marca"'), 6)
        self.assertIn('<link rel="stylesheet" href="/citacao.css"/>', self.html)
        self.assertIn('src="/citacao.js"', self.html)


class TestBancada(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node não disponível")
    def test_bancada_da_comparacao(self):
        bancada = ROOT / "tests" / "comparacao_harness.js"
        r = subprocess.run(["node", str(bancada), str(DOCS)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ok - nenhum selo de recomendação", r.stdout)


if __name__ == "__main__":
    unittest.main()
