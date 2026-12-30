"""Páginas do ICE-UF: a página do índice, o bloco nas fichas e o embed.

A frente 2 do desenho aprovado em 30/12/2026: /combustiveis/indice/ com
o ranking ordenável da edição atual e uma página por edição arquivada,
o bloco do índice nas 27 fichas de estado (nota, componentes, posição,
dispersão fora da nota e poder de compra) e docs/embed-indice.html no
padrão dos embeds do site. Tudo conferido contra data/indices-uf.json
e data/combustiveis.json commitados, sem rede: número publicado é o
número do arquivo, e UF sem dados aparece como sem dados.

A divergência catálogo × páginas × sitemap mora aqui: o conjunto de
páginas da seção deriva de combustiveis_catalogo (ESTADOS +
PAGINA_INDICE) e das edições do arquivo do índice, e o sitemap tem que
ter exatamente as mesmas URLs da seção, nem uma a mais, nem uma a menos.

    python -m unittest tests.test_indice_combustiveis_paginas -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_combustiveis as bc  # noqa: E402
import combustiveis_catalogo as cc  # noqa: E402

DOCS = ROOT / "docs"
SECAO = DOCS / "combustiveis"
BASE = "https://observatoriodetaxas.tec.br"
INDICE = json.loads((ROOT / "data" / "indices-uf.json").read_text(encoding="utf-8"))
RETRATO = json.loads((ROOT / "data" / "combustiveis.json").read_text(encoding="utf-8"))
ATUAL = INDICE["edicoes"][-1]


def fmt_nota(v: float) -> str:
    return bc.fmt_nota(v)


def pagina_indice() -> str:
    return (SECAO / "indice" / "index.html").read_text(encoding="utf-8")


class TestPaginaDoIndice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = pagina_indice()

    def test_edicao_atual_e_referencia(self):
        self.assertIn(f"Edição de {bc.mes_extenso(ATUAL['mes'])}", self.html)
        self.assertIn("Brasil = 100", self.html)
        self.assertIn(bc.data_extensa(ATUAL["coletado_em"]), self.html)

    def test_ranking_completo_na_ordem_padrao(self):
        ordem = bc.ordenados(ATUAL)
        maior, menor = ordem[0], ordem[-1]
        self.assertIn(f"{maior['nome']}, {fmt_nota(maior['nota'])}", self.html)
        self.assertIn(f"a menor, a de\n{menor['nome']}, {fmt_nota(menor['nota'])}", self.html)
        # A primeira linha do corpo da tabela é a maior nota, e cada UF
        # com nota aparece uma vez, com os três componentes ao lado.
        corpo = re.search(r"<tbody>(.*?)</tbody>", self.html, re.S).group(1)
        linhas = re.findall(r"<tr>", corpo)
        self.assertEqual(len(linhas), len(ordem))
        primeira = re.search(r"<tr>(.*?)</tr>", corpo, re.S).group(1)
        self.assertIn(f"/combustiveis/{cc.slug_estado(maior['uf'])}/", primeira)
        self.assertIn(fmt_nota(maior["nota"]), primeira)
        for r in ordem:
            self.assertIn(f"/combustiveis/{cc.slug_estado(r['uf'])}/", corpo, r["uf"])
            for chave in ("a_gasolina", "b_glp", "d_variacao_12m"):
                self.assertIn(fmt_nota(r["componentes"][chave]), corpo,
                              (r["uf"], chave))

    def test_padrao_table_sem_busca(self):
        self.assertIn('<table class="tabela-refy" data-tabela>', self.html)
        self.assertIn('data-tabela-controles hidden', self.html)
        self.assertIn('<th scope="col" data-ordem="numero" aria-sort="ascending">Posição</th>',
                      self.html)
        self.assertIn('<script src="/tabela.js?v=1" defer></script>', self.html)
        # 27 linhas não são lista longa: nada de busca (a do tabela.js
        # anunciaria "instituições" no estado vazio).
        self.assertNotIn("data-tabela-busca", self.html)

    def test_metodologia_publicada(self):
        m = INDICE["metodologia"]
        self.assertIn(m["formula"], self.html)
        self.assertIn("peso 45", self.html)
        self.assertIn("peso 35", self.html)
        self.assertIn("peso 20", self.html)
        self.assertIn("Registro de mudanças", self.html)
        self.assertIn("índice calculado", self.html)
        self.assertIn('href="/data/indices-uf.json"', self.html)

    def test_sem_linguagem_de_melhor_ou_pior(self):
        for termo in ("melhor estado", "pior estado", "melhor desempenho",
                      "pior desempenho", "ranking de gestão", "nota do governo"):
            self.assertNotIn(termo, self.html.lower())

    def test_incorporar_e_imprensa(self):
        self.assertIn('href="/embed-indice.html"', self.html)
        self.assertIn('href="/imprensa/"', self.html)


class TestEdicoesArquivadas(unittest.TestCase):
    def test_uma_pagina_por_edicao_antiga(self):
        for ed in INDICE["edicoes"][:-1]:
            arq = SECAO / "indice" / ed["mes"] / "index.html"
            self.assertTrue(arq.exists(), ed["mes"])
            html = arq.read_text(encoding="utf-8")
            self.assertIn(f"Edição de {bc.mes_extenso(ed['mes'])}", html, ed["mes"])
            self.assertIn("A edição atual é a de", html, ed["mes"])
            self.assertIn(
                f'<link rel="canonical" href="{BASE}/combustiveis/indice/{ed["mes"]}/"/>',
                html, ed["mes"])

    def test_edicao_atual_nao_tem_arquivo_duplicado(self):
        self.assertFalse((SECAO / "indice" / ATUAL["mes"] / "index.html").exists())

    def test_sem_dados_aparece_como_sem_dados(self):
        # Janeiro de 2026: o AP não tem GLP no retrato e ficou fora da
        # nota (registro da frente 1). Na página arquivada ele aparece
        # nomeado como sem dados, e nunca com nota.
        ed = next(e for e in INDICE["edicoes"] if e["mes"] == "2026-01")
        self.assertIn("AP", ed["sem_dados"])
        html = (SECAO / "indice" / "2026-01" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Sem dados nesta edição: Amapá", html)
        corpo = re.search(r"<tbody>(.*?)</tbody>", html, re.S).group(1)
        self.assertNotIn("/combustiveis/ap/", corpo)


class TestBlocoNasFichas(unittest.TestCase):
    def test_toda_ficha_tem_o_bloco_e_o_link_de_volta(self):
        for est in cc.ESTADOS:
            html = (SECAO / cc.slug_estado(est["uf"]) / "index.html").read_text(
                encoding="utf-8")
            self.assertIn("Índice de Combustíveis por Estado (ICE-UF)", html, est["uf"])
            self.assertIn('href="/combustiveis/indice/"', html, est["uf"])

    def test_nota_componentes_e_posicao_conferem(self):
        for est in cc.ESTADOS:
            html = (SECAO / cc.slug_estado(est["uf"]) / "index.html").read_text(
                encoding="utf-8")
            r = bc.resultado_da_uf(ATUAL, est["uf"])
            if r is None:
                self.assertIn("Sem dados na edição", html, est["uf"])
                continue
            self.assertIn(f'<p class="valor">{fmt_nota(r["nota"])}</p>', html, est["uf"])
            pos = bc.posicao(ATUAL, est["uf"])
            n = len(bc.ordenados(ATUAL))
            self.assertIn(f"posição {pos} de {n}", html, est["uf"])
            self.assertIn("não é nota de desempenho", html, est["uf"])

    def test_dispersao_e_poder_de_compra(self):
        salario = bc.salario_minimo_vigente()
        self.assertIsNotNone(salario)
        semana = bc.semana_atual(RETRATO)
        for est in cc.ESTADOS:
            html = (SECAO / cc.slug_estado(est["uf"]) / "index.html").read_text(
                encoding="utf-8")
            entrada = semana["estados"][est["uf"]]
            g, glp = entrada["gasolina-comum"], entrada["glp"]
            cv_g = g["desvio"] / g["medio"] * 100
            self.assertIn(f"variaram {bc.fmt_num(cv_g, 1)}%", html, est["uf"])
            self.assertIn(f"({g['postos']} postos pesquisados)", html, est["uf"])
            litros = salario / g["medio"]
            self.assertIn(f"cerca de {bc.fmt_num(litros, 0)} litros de gasolina",
                          html, est["uf"])
            if g["postos"] < 30 or glp["postos"] < 30:
                self.assertIn("Amostra pequena nesta semana", html, est["uf"])


class TestEmbed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (DOCS / "embed-indice.html").read_text(encoding="utf-8")

    def test_estrutura_do_padrao(self):
        self.assertIn("frame-ancestors", self.html)  # o comentário que nega a trava
        self.assertNotIn("frame-ancestors 'none'", self.html)
        self.assertIn('class="plaq"', self.html)
        self.assertIn('href="https://observatoriodetaxas.tec.br/combustiveis/indice/"',
                      self.html)
        self.assertIn("Fonte: ANP", self.html)
        self.assertIn("<noscript>", self.html)

    def test_edicao_atual_embutida_sem_insumos(self):
        self.assertIn(f'"mes": "{ATUAL["mes"]}"', self.html)
        maior = bc.ordenados(ATUAL)[0]
        self.assertIn(f'"nome": "{maior["nome"]}"', self.html)
        # Só nota e componentes: os preços de insumo ficam no JSON
        # público, não no quadro.
        self.assertNotIn("gasolina_uf_12m", self.html)

    def test_sync_nav_ignora_o_embed(self):
        sync = (ROOT / "scripts" / "sync_nav.py").read_text(encoding="utf-8")
        self.assertIn('"embed-indice.html"', sync)


class TestCatalogoPaginasSitemap(unittest.TestCase):
    def test_sitemap_tem_exatamente_as_urls_da_secao(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        locs = set(re.findall(r"<loc>([^<]+)</loc>", sitemap))
        da_secao = {u for u in locs if u.startswith(f"{BASE}/combustiveis/")}
        esperadas = {f"{BASE}/combustiveis/",
                     f"{BASE}/combustiveis/indice/"}
        esperadas |= {f"{BASE}/combustiveis/{cc.slug_estado(e['uf'])}/"
                      for e in cc.ESTADOS}
        esperadas |= {f"{BASE}/combustiveis/indice/{ed['mes']}/"
                      for ed in INDICE["edicoes"][:-1]}
        self.assertEqual(da_secao, esperadas)

    def test_nacional_e_fichas_ligam_para_o_indice(self):
        nacional = (SECAO / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="/combustiveis/indice/"', nacional)
        ed = ATUAL
        maior = bc.ordenados(ed)[0]
        self.assertIn(f"maior\nnota é a de {maior['nome']}, {fmt_nota(maior['nota'])}",
                      nacional)


class TestBancadaNode(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node não disponível")
    def test_ordenacao_do_ranking(self):
        bancada = ROOT / "tests" / "indice_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "tabela.js")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for nome in (
            "controles nascem escondidos e o script os revela",
            "cabeçalhos ganham botões de ordenação",
            "ordenar pela nota: crescente, decrescente e ordem original",
            "aria-sort acompanha a nota e volta para a posição na ordem original",
            "ordenar pelo componente A usa o valor numérico, não o texto",
            "ordenar por estado ignora acento e usa o nome",
        ):
            self.assertIn(f"ok - {nome}", r.stdout)


if __name__ == "__main__":
    unittest.main()
