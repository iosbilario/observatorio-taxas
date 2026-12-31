"""IPCA por região e por grupo (IBGE SIDRA tabela 7060).

Coletor e páginas em scripts/build_ipca_regiao_grupo.py. A regeneração das
páginas usa só o retrato guardado em data/ipca_regiao_grupo.json, sem rede;
quem consulta a API é o fetch.py, na coleta do monitor.yml.

    python -m unittest tests.test_ipca_regiao_grupo -v
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_ipca_regiao_grupo as R  # noqa: E402


def pagina(slug: str) -> str:
    return (DOCS / "indicadores" / slug / "index.html").read_text(encoding="utf-8")


def texto_visivel(html: str) -> str:
    # Só o conteúdo da página: header, rodapé e o link do RSS são replicados
    # pelo sync_nav.py e iguais no site inteiro.
    main = re.search(r"<main\b.*?</main>", html, flags=re.S).group(0)
    return re.sub(r"<!--.*?-->", "", main, flags=re.S)


class TestRetrato(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = R.carregar()
        cls.comp = cls.dados["competencia"]

    def test_retrato_completo_e_copia_do_site_igual(self):
        R.validar(self.dados)
        self.assertEqual(self.dados["tabela_sidra"], 7060)
        self.assertEqual(len(self.dados["areas"]), 16)
        self.assertEqual(len(self.dados["brasil"]["grupos"]), 9)
        self.assertEqual(self.dados["periodos"][-1], self.comp)
        self.assertEqual(R.ARQUIVO.read_bytes(), (ROOT / "docs" / "data" / R.ARQUIVO.name).read_bytes())

    def test_areas_tem_slug_unico_e_nivel_do_ibge(self):
        slugs = [a["slug"] for a in self.dados["areas"]]
        self.assertEqual(len(set(slugs)), len(slugs))
        self.assertIn("ipca-sao-paulo", slugs)
        self.assertEqual({a["nivel"] for a in self.dados["areas"]}, {"N6", "N7"})

    def test_contribuicao_e_soma_dos_grupos(self):
        self.assertAlmostEqual(R.contribuicao(1.70, 21.7017), 0.3689289, places=6)
        grupos = R.grupos_ordenados(self.dados["brasil"], self.comp)
        soma = sum(g["contribuicao"] for g in grupos)
        geral = self.dados["brasil"]["geral"]["mensal"][self.comp]
        self.assertAlmostEqual(soma, geral, delta=0.01)
        contribuicoes = [g["contribuicao"] for g in grupos]
        self.assertEqual(contribuicoes, sorted(contribuicoes, reverse=True))

    def test_ranking_ordenado_e_posicao(self):
        for campo in ("mensal", "acumulada_12_meses"):
            rank = R.ranking(self.dados, campo)
            valores = [l["valor"] for l in rank]
            self.assertEqual(valores, sorted(valores, reverse=True))
            self.assertEqual([l["posicao"] for l in rank], list(range(1, 17)))
            self.assertEqual(R.posicao(self.dados, rank[0]["area"], campo), 1)

    def test_normalizar_resposta_da_api(self):
        def resultado(cat_id, cat_nome, localidade, serie):
            return {"classificacoes": [{"id": "315", "nome": "Geral, grupo",
                                        "categoria": {cat_id: cat_nome}}],
                    "series": [{"localidade": localidade, "serie": serie}]}
        brasil = {"id": "1", "nivel": {"id": "N1", "nome": "Brasil"}, "nome": "Brasil"}
        bruto = []
        for var_id, *_ in R.VARIAVEIS:
            resultados = [resultado(R.GERAL, "Índice geral", brasil,
                                    {"202611": "0.36", "202610": ".."})]
            for i in range(10):
                loc = {"id": str(100 + i), "nivel": {"id": "N7", "nome": "Região Metropolitana"},
                       "nome": f"Cidade {i} - SP"}
                resultados.append(resultado(R.GERAL, "Índice geral", loc, {"202611": "0.10"}))
                for cat_id, nome in R.GRUPOS:
                    resultados.append(resultado(cat_id, f"1.{nome}", loc, {"202611": "0.10"}))
            for cat_id, nome in R.GRUPOS:
                resultados.append(resultado(cat_id, f"1.{nome}", brasil, {"202611": "0.10"}))
            bruto.append({"id": var_id, "variavel": "x", "unidade": "%",
                          "resultados": resultados})
        dados = R.normalizar(bruto, "2026-12-12")
        self.assertEqual(dados["competencia"], "2026-11")
        self.assertEqual(dados["brasil"]["geral"]["mensal"], {"2026-11": 0.36})
        self.assertEqual(dados["areas"][0]["slug"], "ipca-cidade-0")
        self.assertEqual(dados["brasil"]["grupos"]["7170"]["nome"], "Alimentação e bebidas")

    def test_coleta_sem_rede_mantem_o_retrato(self):
        with mock.patch.object(R, "consultar", side_effect=OSError("sem rede")):
            dados = R.coletar()
        self.assertEqual(dados["competencia"], self.comp)

    def test_regeneracao_sem_rede(self):
        # Gera num diretório temporário: escrever em docs/ aqui apagaria o
        # header, o tema e o rodapé que o sync_nav.py replica depois.
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(R, "OUT_DIR", Path(tmp)), \
                mock.patch.object(R.urllib.request, "urlopen",
                                  side_effect=AssertionError("regeneração usou rede")):
            R.main([])
            geradas = sorted(Path(tmp).glob("*/index.html"))
            self.assertEqual(len(geradas), 18)
            regiao = (Path(tmp) / "ipca-por-regiao" / "index.html").read_text(encoding="utf-8")
            self.assertIn(R.competencia_txt(self.comp), regiao)


class TestPaginas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = R.carregar()
        cls.comp = cls.dados["competencia"]
        cls.regiao = pagina("ipca-por-regiao")
        cls.grupo = pagina("ipca-por-grupo")

    def test_paginas_existem_com_fonte_competencia_e_coleta(self):
        slugs = ["ipca-por-regiao", "ipca-por-grupo"] + [a["slug"] for a in self.dados["areas"]]
        for slug in slugs:
            html = pagina(slug)
            self.assertIn("IBGE, SIDRA tabela 7060", html, slug)
            self.assertIn(R.competencia_txt(self.comp), html, slug)
            self.assertIn(R.data_br(self.dados["coletado_em"]), html, slug)
            self.assertIn("/data/ipca_regiao_grupo.json", html, slug)
            visivel = texto_visivel(html)
            self.assertNotIn("—", visivel, slug)
            self.assertNotIn("ciclo", visivel.lower(), slug)

    def test_regiao_traz_ranking_maior_e_menor(self):
        rank = R.ranking(self.dados, "mensal")
        for linha in (rank[0], rank[-1]):
            self.assertIn(R.nome_area(linha["area"]), self.regiao)
            self.assertIn(R.pct(linha["valor"]), self.regiao)
        for area in self.dados["areas"]:
            self.assertIn(f'href="{R.url_area(area)}"', self.regiao, area["slug"])
        self.assertIn(f'href="{R.GRUPO_URL}"', self.regiao)
        self.assertIn(f'href="{R.IPCA_URL}"', self.regiao)

    def test_grupo_traz_variacao_peso_e_contribuicao(self):
        grupos = R.grupos_ordenados(self.dados["brasil"], self.comp)
        for g in grupos:
            self.assertIn(g["nome"], self.grupo)
            self.assertIn(R.pct(g["mensal"]), self.grupo)
            self.assertIn(R.pp(g["contribuicao"], 3), self.grupo)
        self.assertIn(f'href="{R.REGIAO_URL}"', self.grupo)
        self.assertIn(f'href="{R.IPCA_URL}"', self.grupo)

    def test_pagina_da_area_compara_com_o_brasil_e_tem_historico(self):
        sp = next(a for a in self.dados["areas"] if a["slug"] == "ipca-sao-paulo")
        html = pagina("ipca-sao-paulo")
        self.assertIn(R.pct(sp["geral"]["mensal"][self.comp]), html)
        self.assertIn(R.pct(sp["geral"]["acumulada_12_meses"][self.comp]), html)
        self.assertIn(R.pct(self.dados["brasil"]["geral"]["mensal"][self.comp]), html)
        for periodo in self.dados["periodos"]:
            self.assertIn(R.competencia_txt(periodo), html, periodo)
        self.assertIn(f'href="{R.REGIAO_URL}"', html)
        self.assertIn(f'href="{R.GRUPO_URL}"', html)
        self.assertIn(f'href="{R.IPCA_URL}"', html)

    def test_json_ld_com_dataset_e_faq(self):
        for slug in ("ipca-por-regiao", "ipca-por-grupo", "ipca-sao-paulo"):
            blocos = re.findall(r'<script type="application/ld\+json">(.*?)</script>',
                                pagina(slug), flags=re.S)
            tipos = {json.loads(b)["@type"] for b in blocos}
            self.assertTrue({"Dataset", "FAQPage", "BreadcrumbList"} <= tipos, slug)

    def test_links_no_sitemap_rodape_e_pagina_nacional(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn(R.REGIAO_URL, sitemap)
        self.assertIn(R.GRUPO_URL, sitemap)
        for area in self.dados["areas"]:
            self.assertIn(R.url_area(area), sitemap, area["slug"])
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("indicadores/ipca-por-regiao/", rodape)
        self.assertIn("indicadores/ipca-por-grupo/", rodape)
        for slug in ("ipca", "ipca-12-meses"):
            html = pagina(slug)
            self.assertIn(f'href="{R.REGIAO_URL}"', html, slug)
            self.assertIn(f'href="{R.GRUPO_URL}"', html, slug)


if __name__ == "__main__":
    unittest.main()
