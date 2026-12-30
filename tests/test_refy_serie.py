"""Páginas de série no contrato das famílias Stat e KeyValueList do Refy
Design (PR 4).

A especificação veio do MCP do Refy (refy_component das famílias Stat e
KeyValueList, @refy-design/web 1.43.0):

- Stat: `label` mono em caixa alta sobre o número, `value` grande tabular,
  `unit` menor ao lado do valor, `delta` com seta (StatDelta: value,
  trend up/down e sentiment) e `chart` como slot de mini tendência. O
  sentimento aqui é sempre neutro, como a família manda quando subir não
  é bom nem ruim por si: a página mostra a direção e o número, sem julgar.
- KeyValueList: pares label/value com divisória entre eles (layout
  `rows`, valor à direita) e a condição do par no `hint` sob o valor; o
  layout `columns` (grade de pares, rótulo sobre o valor) é o da ficha
  técnica EN, cujos valores são curtos.

Na página PT, a resposta rápida vira Stat (valor atual, com o delta que a
página já publicava como KPI de 12 meses e o minigráfico do catálogo) +
KeyValueList em linhas com os demais pares, e a ficha técnica vira a
mesma KeyValueList em linhas de duas colunas. Na página EN, o cartão
"Latest value" vira o Stat e a "Technical sheet" vira a KeyValueList em
colunas. Nenhum número, data ou texto muda: é troca de estrutura e
apresentação, conferida aqui contra os próprios geradores.

    python -m unittest tests.test_refy_serie -v
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_en as ben  # noqa: E402
import build_indicadores as bi  # noqa: E402
import catalogo_home as ch  # noqa: E402

DOCS = ROOT / "docs"


def sem_tags(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html)


def bloco_stat(html: str) -> str:
    m = re.search(r'<div class="stat">(.*?)</div>', html, re.S)
    assert m, "bloco .stat não encontrado"
    return m.group(1)


def ler_pt(cod: int) -> str:
    return (DOCS / "indicadores" / bi.PAGINAS[cod]["slug"] / "index.html").read_text(encoding="utf-8")


def ler_en(cod: int) -> str:
    return (DOCS / "en" / "indicadores" / bi.PAGINAS[cod]["slug"] / "index.html").read_text(encoding="utf-8")


class TestSeriePT(unittest.TestCase):
    def test_stat_com_valor_unidade_delta_e_tendencia(self):
        for cod in bi.PAGINAS:
            html = ler_pt(cod)
            pts, _ = bi.completos(cod, bi.load_history(cod))
            kpis, _, delta = bi.contexto(cod, pts)
            stat = bloco_stat(html)
            self.assertIn('<span class="stat-rotulo">Valor atual</span>', stat, cod)
            # Valor + unidade concatenados são exatamente o valor formatado
            # da série (nenhum número muda com a troca de estrutura).
            valor_html = re.search(r'<p class="stat-valor">(.*?)</p>', stat, re.S).group(1)
            self.assertEqual(sem_tags(valor_html), bi.valor(cod, pts[-1]["valor"]), cod)
            if bi.PAGINAS[cod].get("suf"):
                self.assertIn('<span class="stat-unidade">', valor_html, cod)
            if delta:
                self.assertIn('<p class="stat-delta">', stat, cod)
                self.assertIn(f'<strong>{delta["texto"]}</strong>', stat, cod)
                self.assertIn(f'<span class="stat-delta-base">{delta["base"]}</span>', stat, cod)
                seta = "▲" if delta["direcao"] == "alta" else "▼"
                self.assertIn(f'aria-hidden="true">{seta}</span>', stat, cod)
            else:
                self.assertNotIn("stat-delta", stat, cod)
            if ch.minigrafico(cod, pts):
                self.assertIn('<svg class="cat-spark"', stat, cod)

    def test_resposta_rapida_keyvaluelist_em_linhas(self):
        for cod in bi.PAGINAS:
            html = ler_pt(cod)
            pts, _ = bi.completos(cod, bi.load_history(cod))
            kpis, _, _ = bi.contexto(cod, pts)
            self.assertIn('<dl class="kv kv-linhas">', html, cod)
            for rotulo, valor_txt, dica in kpis[1:]:
                self.assertIn(f"<dt>{rotulo}</dt>", html, cod)
                self.assertIn(f"<strong>{valor_txt}</strong>", html, cod)
                if dica:
                    self.assertIn(f'<span class="kv-dica">{dica}</span>', html, cod)
            # O KPI consumido pelo Stat não se repete na lista.
            self.assertNotIn("<dt>Valor atual</dt>", html, cod)

    def test_ficha_tecnica_keyvaluelist(self):
        rotulos = ["Indicador", "Produzido por", "Obtido em", "Unidade", "Periodicidade",
                   "Grupo", "Histórico", "Licença dos dados", "Como citar"]
        for cod in bi.PAGINAS:
            html = ler_pt(cod)
            self.assertIn('<dl class="kv kv-ficha">', html, cod)
            self.assertNotIn('<dl class="ficha">', html, cod)
            ficha = re.search(r'<dl class="kv kv-ficha">(.*?)</dl>', html, re.S).group(1)
            pos = [ficha.index(f"<dt>{r}</dt>") for r in rotulos]
            self.assertEqual(pos, sorted(pos), cod)
            m = bi.cat.SERIES[cod]
            for texto in (m["nome"], m["unidade"], m["periodicidade"]):
                self.assertIn(texto, sem_tags(ficha), cod)

    def test_css_do_contrato_em_folha_propria(self):
        # A folha do contrato é docs/serie.css, ligada só nas páginas de
        # série, para não mudar a folha compartilhada das demais páginas
        # (mesma decisão dos PRs #302 e #305).
        folha = (DOCS / "serie.css").read_text(encoding="utf-8")
        for regra in (".stat-valor{", ".stat-unidade{", ".stat-delta{", ".kv-linhas{",
                      ".kv-item{", ".kv-ficha .kv-item{", ".kv-cols{", ".kv-dica{"):
            self.assertIn(regra, folha)
        for cod in bi.PAGINAS:
            self.assertIn('<link rel="stylesheet" href="/serie.css"/>', ler_pt(cod), cod)


class TestSerieEN(unittest.TestCase):
    def test_stat_en(self):
        for cod in ben.SERIES_EN:
            html = ler_en(cod)
            stat = bloco_stat(html)
            self.assertIn('<span class="stat-rotulo">Latest value</span>', stat, cod)
            valor_html = re.search(r'<p class="stat-valor">(.*?)</p>', stat, re.S).group(1)
            esperado = ben.valor_fmt(cod, float(ben.atual(cod)["valor"]))
            self.assertEqual(" ".join(sem_tags(valor_html).split()), " ".join(esperado.split()), cod)
            self.assertIn('<p class="stat-desc">Reference date:', stat, cod)
            self.assertIn('<link rel="stylesheet" href="../../../serie.css"/>', html, cod)

    def test_ficha_en_keyvaluelist_em_colunas(self):
        for cod in ben.SERIES_EN:
            html = ler_en(cod)
            self.assertIn('<dl class="kv kv-cols">', html, cod)
            self.assertNotIn("<caption>Technical sheet of", html, cod)
            ficha = re.search(r'<dl class="kv kv-cols">(.*?)</dl>', html, re.S).group(1)
            for rotulo in ("Producer", "Source series", "Unit", "License", "Open data"):
                self.assertIn(f"<dt>{rotulo}</dt>", ficha, cod)
            self.assertIn(f"SGS {cod} (Central Bank of Brazil)", sem_tags(ficha), cod)


if __name__ == "__main__":
    unittest.main()
