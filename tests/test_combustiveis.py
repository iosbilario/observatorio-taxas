"""Páginas de preços de combustíveis da ANP (/combustiveis/).

Sem rede: as páginas geradas são conferidas contra o retrato commitado em
data/combustiveis.json (a mesma fonte do gerador), e as regras editoriais
da seção são testadas no HTML: semana de referência em destaque com o
aviso de que não é preço do dia, médias oficiais sem recálculo, os cinco
produtos na nacional, só gasolina e botijão nos estados e nenhuma página
de município.

    python -m unittest tests.test_combustiveis -v
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_combustiveis as bc  # noqa: E402
import combustiveis_catalogo as cc  # noqa: E402

DOCS = ROOT / "docs"
SECAO = DOCS / "combustiveis"
RETRATO = json.loads((ROOT / "data" / "combustiveis.json").read_text(encoding="utf-8"))


class TestFuncoes(unittest.TestCase):
    def test_formatos(self):
        self.assertEqual(bc.fmt_rs(6.45), "R$ 6,45")
        self.assertEqual(bc.fmt_rs(116.06), "R$ 116,06")
        self.assertEqual(bc.data_extensa("2026-12-13"), "13 de dezembro de 2026")
        self.assertEqual(bc.mes_extenso("2001-07"), "julho de 2001")

    def test_grafico_quebra_na_lacuna(self):
        pontos = [{"mes": "2020-07", "medio": 4.0}, {"mes": "2020-08", "medio": 4.1},
                  {"mes": "2020-11", "medio": 4.3}, {"mes": "2020-12", "medio": 4.4}]
        svg = bc.grafico_mensal(pontos, "teste")
        self.assertEqual(svg.count("M"), 2)  # dois trechos: antes e depois da pausa
        self.assertIn('role="img"', svg)

    def test_semana_atual_e_anterior(self):
        self.assertEqual(bc.semana_atual(RETRATO)["inicio"], max(RETRATO["semanas"]))
        anterior = bc.semana_anterior(RETRATO)
        if len(RETRATO["semanas"]) > 1:
            self.assertLess(anterior["inicio"], bc.semana_atual(RETRATO)["inicio"])


class TestPaginasGeradas(unittest.TestCase):
    def test_paginas_da_secao_e_nenhuma_de_municipio(self):
        # O conjunto esperado deriva do catálogo e do arquivo do índice:
        # a nacional, uma página por estado de ESTADOS, a página do
        # ICE-UF (PAGINA_INDICE) e uma arquivada por edição antiga.
        indice = json.loads((ROOT / "data" / "indices-uf.json").read_text(encoding="utf-8"))
        esperadas = {SECAO / "index.html",
                     SECAO / cc.PAGINA_INDICE["slug"] / "index.html"}
        esperadas |= {SECAO / cc.slug_estado(est["uf"]) / "index.html" for est in cc.ESTADOS}
        esperadas |= {SECAO / cc.PAGINA_INDICE["slug"] / ed["mes"] / "index.html"
                      for ed in indice["edicoes"][:-1]}
        paginas = set(SECAO.rglob("index.html"))
        self.assertEqual(paginas, esperadas)

    def test_nacional_tem_os_cinco_produtos_e_a_semana(self):
        html = (SECAO / "index.html").read_text(encoding="utf-8")
        semana = bc.semana_atual(RETRATO)
        self.assertIn("Semana de referência", html)
        self.assertIn(bc.semana_extensa(semana), html)
        self.assertIn("não o preço de hoje", html)
        for p in cc.PRODUTOS:
            atual = semana["brasil"][p["chave"]]
            self.assertIn(bc.fmt_rs(atual["medio"]), html, p["chave"])
            self.assertIn(p["nome"], html, p["chave"])
        for est in cc.ESTADOS:
            self.assertIn(f'/combustiveis/{cc.slug_estado(est["uf"])}/', html, est["uf"])

    def test_nacional_tem_graficos_e_ano_a_ano(self):
        html = (SECAO / "index.html").read_text(encoding="utf-8")
        self.assertEqual(html.count('class="graf-precos"'), 5)
        self.assertIn("Ano a ano", html)
        self.assertIn("2001", html)

    def test_estados_so_gasolina_e_botijao(self):
        semana = bc.semana_atual(RETRATO)
        for est in cc.ESTADOS:
            html = (SECAO / cc.slug_estado(est["uf"]) / "index.html").read_text(encoding="utf-8")
            entrada = semana["estados"][est["uf"]]
            self.assertIn(bc.fmt_rs(entrada["gasolina-comum"]["medio"]), html, est["uf"])
            self.assertIn(bc.fmt_rs(entrada["glp"]["medio"]), html, est["uf"])
            self.assertIn("Semana de referência", html, est["uf"])
            self.assertIn("Os últimos 12 meses", html, est["uf"])
            # Os produtos que são só da página nacional não viram destaque no estado.
            self.assertNotIn('id="prod-etanol"', html, est["uf"])
            self.assertIn("Decreto nº 8.777/2016", html, est["uf"])

    def test_titulos_cabem(self):
        for pagina in SECAO.rglob("index.html"):
            html = pagina.read_text(encoding="utf-8")
            titulo = re.search(r"<title>([^<]+)</title>", html).group(1)
            self.assertLessEqual(len(titulo), 70, (pagina, titulo))

    def test_nacional_tem_tabela_do_icms_com_vigencia(self):
        # A tabela do ICMS monofásico mora na página nacional, com o valor
        # atual e o valor de 1º de fevereiro de 2027 lado a lado e a
        # vigência escrita (Convênios ICMS nº 127 e nº 128/2026, do
        # Confaz, conferidos no DOU de 28/10/2026). O texto não promete
        # repasse integral à bomba.
        html = (SECAO / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="icms-t"', html)
        for trecho in ("R$ 1,57 por litro", "R$ 1,64 por litro",
                       "R$ 1,17 por litro", "R$ 1,30 por litro",
                       "R$ 1,47 por quilo", "R$ 1,54 por quilo",
                       "Até 31 de janeiro de 2027",
                       "A partir de 1º de fevereiro de 2027",
                       "R$ 19,11", "R$ 20,02",
                       "Convênio ICMS nº 127", "Convênio ICMS nº 128",
                       "não quer dizer bomba mais cara"):
            self.assertIn(trecho, html, trecho)

    def test_indice_atual_tem_contexto_do_icms_e_arquivadas_nao(self):
        # O cartão de contexto do imposto novo entra só na edição atual
        # do ICE-UF: edição arquivada fica como saiu, sem o cartão.
        atual = (SECAO / "indice" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="icms-ice-t"', atual)
        self.assertIn("A metodologia do ICE-UF não muda", atual)
        indice = json.loads((ROOT / "data" / "indices-uf.json").read_text(encoding="utf-8"))
        for ed in indice["edicoes"][:-1]:
            arq = (SECAO / "indice" / ed["mes"] / "index.html").read_text(encoding="utf-8")
            self.assertNotIn('id="icms-ice-t"', arq, ed["mes"])

    def test_fichas_tem_referencia_ao_icms_novo(self):
        # O bloco do ICE-UF nas páginas de estado cita a virada do ICMS
        # com os valores novos e aponta para a tabela da página nacional.
        for est in cc.ESTADOS:
            html = (SECAO / cc.slug_estado(est["uf"]) / "index.html").read_text(encoding="utf-8")
            self.assertIn("passa de 1,57 para 1,64 real por litro na", html, est["uf"])
            self.assertIn("de 1,47 para 1,54 real por quilo no GLP", html, est["uf"])

    def test_dados_abertos_da_secao(self):
        dados = json.loads((DOCS / "data" / "combustiveis.json").read_text(encoding="utf-8"))
        self.assertEqual(dados["semanas"].keys(), RETRATO["semanas"].keys())
        csv_txt = (DOCS / "data" / "combustiveis.csv").read_text(encoding="utf-8")
        self.assertIn("Gasolina comum", csv_txt)
        self.assertIn("Botijão de gás (GLP P13)", csv_txt)


if __name__ == "__main__":
    unittest.main()
