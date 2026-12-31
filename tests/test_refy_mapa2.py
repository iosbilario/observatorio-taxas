"""Mapa 2 de adoção do Refy (famílias Charts, ReferenceRange, EventTimeline,
EmptyState, Skeleton, Segmented e Toast), portadas para o site estático.

A especificação veio do MCP do Refy (refy_component das sete famílias,
@refy-design/web 1.51.0; respostas brutas em
~/workspace/observatorio-refy/chamadas/). Cada item do mapa tem a sua
classe de testes aqui, na ordem dos commits do PR:

1. Charts: o embed do gráfico (docs/embed.html, o construtor de gráficos
   das séries e das notícias) ganha a régua da família: legenda nomeada
   com a unidade do eixo, descrição textual do gráfico, tooltip no mesmo
   formato para mouse, toque e teclado, e a navegação por teclado da
   família (setas entre os pontos, Home/End, Enter/Espaço fixa, Escape
   limpa). A tabela completa dos pontos já existia (auditoria de
   19/12/2026) e continua. O ouvinte de teclado é da janela, sem
   tabindex e sem API de foco, pelo contrato dessa mesma auditoria
   (tests/test_acessibilidade.py); o Segmented do item 6 segue a mesma
   regra com rádios nativos.

    python -m unittest tests.test_refy_mapa2 -v
"""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def ler(rel: str) -> str:
    return (DOCS / rel).read_text(encoding="utf-8")


class TestChartsEmbed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("embed.html")

    def test_legenda_nomeada_com_unidade_do_eixo(self):
        self.assertIn('class="legenda"', self.html)
        self.assertIn('id="legenda-txt"', self.html)
        self.assertIn('id="eixo-y"', self.html)
        self.assertIn('$("legenda-txt").textContent = m.nome', self.html)
        self.assertIn("valores em ", self.html)
        self.assertIn("datas no eixo horizontal", self.html)

    def test_descricao_textual_do_grafico(self):
        self.assertIn('id="graf-desc"', self.html)
        self.assertIn("mínimo de ", self.html)
        self.assertIn("máximo de ", self.html)
        self.assertIn("último valor ", self.html)

    def test_teclado_da_familia(self):
        # O embed não pode ter tabindex nem API de foco (contrato da
        # auditoria de 19/12/2026, travado em test_acessibilidade.py):
        # o ouvinte de teclado é da janela, com guarda para os controles
        # nativos, e as teclas da família continuam as mesmas.
        self.assertNotIn("tabindex", self.html)
        self.assertNotIn(".focus(", self.html)
        for tecla in ('"ArrowRight"', '"ArrowLeft"', '"Home"', '"End"', '"Enter"', '"Escape"'):
            self.assertIn(tecla, self.html)
        self.assertIn('window.addEventListener("keydown"', self.html)
        # O mesmo mostrar() serve ao mouse, ao toque e ao teclado.
        self.assertIn("function mostrar(i)", self.html)

    def test_teclado_respeita_o_navegador(self):
        self.assertIn("ev.altKey || ev.ctrlKey || ev.metaKey", self.html)
        self.assertNotIn("Use as setas do teclado", self.html)

    def test_bancada_do_embed_continua_verde(self):
        r = subprocess.run(["node", "tests/embed_harness.js", "docs/embed.html"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()


class TestReferenceRange(unittest.TestCase):
    def test_faixa_configurada_no_catalogo(self):
        sys.path.insert(0, str(ROOT / "servidor_mcp"))
        import catalogo as cat
        cfg = cat.SERIES[13522]["faixa_referencia"]
        self.assertEqual((cfg["baixa"], cfg["alta"]), (1.5, 4.5))
        # Nenhuma outra série tem faixa configurada: sem referência
        # oficial, faixa seria invenção (a Selic não tem banda oficial).
        com_faixa = [c for c, s in cat.SERIES.items() if "faixa_referencia" in s]
        self.assertEqual(com_faixa, [13522])

    def test_paginas_do_ipca_tem_o_meter(self):
        for slug in ("ipca-12-meses", "ipca", "meta-de-inflacao"):
            html = ler(f"indicadores/{slug}/index.html")
            self.assertIn('class="faixa" role="meter"', html, slug)
            self.assertIn("1,5% a 4,5%", html, slug)
            self.assertIn('class="faixa-banda"', html, slug)
            self.assertIn('class="faixa-ponto"', html, slug)

    def test_status_com_palavra(self):
        # Valores fixos, não os da página publicada: a coleta regenera a
        # página, e o status do dia muda sem que o código tenha mudado.
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_indicadores as bi
        for v, status in ((1.49, "Abaixo da banda"), (1.5, "Dentro da banda"),
                          (3.0, "Dentro da banda"), (4.5, "Dentro da banda"),
                          (4.51, "Acima da banda")):
            self.assertIn(f">{status}</span>", bi.faixa_html(13522, [{"valor": v}]), v)

    def test_rotulos_na_mesma_escala_da_banda(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_indicadores as bi
        html = bi.faixa_html(13522, [{"valor": 4.82}])
        self.assertIn('class="faixa-banda" style="left:20.0%;width:40.0%"', html)
        self.assertIn('<span style="left:20.0%">1,5%</span>', html)
        self.assertIn('<span style="left:60.0%">4,5%</span>', html)
        self.assertIn('class="faixa-ponto" style="left:64.3%"', html)

    def test_selic_sem_faixa(self):
        # Desvio documentado: a Selic não tem banda oficial, e faixa
        # inventada é pior que faixa nenhuma.
        html = ler("indicadores/meta-selic/index.html")
        self.assertNotIn('class="faixa"', html)


class TestEventTimelineMudancas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("mudancas/index.html")

    def test_estrutura_da_linha_do_tempo(self):
        self.assertIn('class="linha-tempo"', self.html)
        self.assertIn('class="lt-evento"', self.html)
        self.assertIn("Coleta do Observatório", self.html)
        self.assertIn('class="lt-data"', self.html)

    def test_eventos_agrupados_por_data_com_acao(self):
        self.assertIn("<time datetime=", self.html)
        self.assertIn("ver no GitHub", self.html)


class TestEmptyState(unittest.TestCase):
    def test_ice_uf_sem_dados(self):
        html = ler("combustiveis/indice/2026-01/index.html")
        self.assertIn('class="vazio"', html)
        self.assertIn("Sem dados nesta edição: Amapá", html)
        self.assertIn('class="vazio-acao"', html)

    def test_busca_sem_resultado(self):
        parcial = (ROOT / "partials" / "nav.html").read_text(encoding="utf-8")
        self.assertIn('data-busca-vazio', parcial)
        self.assertIn('class="vazio-titulo"', parcial)
        self.assertIn('data-busca-limpar', parcial)
        parcial_en = (ROOT / "partials" / "nav-en.html").read_text(encoding="utf-8")
        self.assertIn('data-busca-limpar', parcial_en)
        js = ler("busca.js")
        self.assertIn('querySelector("[data-busca-limpar]")', js)

    def test_embed_sem_dados(self):
        html = ler("embed.html")
        self.assertIn("Sem dados neste período", html)
        self.assertIn('class="vazio-titulo"', html)

    def test_mudancas_primeira_publicacao(self):
        import sys as _s
        _s.path.insert(0, str(ROOT / "scripts"))
        import build_mudancas as bm
        html = bm.pagina({}, {})
        self.assertIn('class="vazio"', html)
        self.assertIn("Primeira publicação desta página", html)

    def test_folha_do_padrao_existe(self):
        self.assertTrue((DOCS / "vazio.css").exists())


class TestSkeleton(unittest.TestCase):
    def test_embed_nasce_com_esqueleto_e_aria_busy(self):
        html = ler("embed.html")
        self.assertIn('id="wrap" aria-busy="true"', html)
        self.assertIn('class="esq"', html)
        self.assertIn('setAttribute("aria-busy", "false")', html)
        self.assertIn("prefers-reduced-motion", html)

    def test_serie_com_moldura_e_esqueleto(self):
        html = ler("indicadores/ipca/index.html")
        self.assertIn('class="graf-moldura"', html)
        self.assertIn('class="graf-esq"', html)
        css = ler("serie.css")
        self.assertIn(".graf-esq", css)
        self.assertIn("prefers-reduced-motion", css)

    def test_home_spark_vazio_e_esqueleto(self):
        html = ler("index.html")
        self.assertIn(".spark:empty", html)
        # Sem histórico, o esqueleto para em vez de pulsar para sempre.
        self.assertEqual(html.count('box.classList.add("sem-dados")'), 2)


class TestSegmented(unittest.TestCase):
    def test_embed_tem_o_grupo_de_periodo(self):
        html = ler("embed.html")
        self.assertIn('role="radiogroup" aria-label="Período do gráfico"', html)
        # Rádios nativos do mesmo nome: a tabulação para no marcado e as
        # setas movem foco e marcação pelo navegador, sem API de foco e
        # sem tabindex (contrato da auditoria de 19/12/2026). Desvio do
        # radiogroup de botões do Refy: sem Home/End programados.
        self.assertIn('type="radio" name="seg-periodo"', html)
        for meses in ("6", "12", "24", "60", "0"):
            self.assertIn(f'id="seg-op-{meses}"', html)
            self.assertIn(f'value="{meses}"', html)
        self.assertIn('id="seg-op-24" value="24" checked', html)
        self.assertIn('addEventListener("change"', html)

    def test_bancada_do_segmentado(self):
        r = subprocess.run(
            ["node", str(ROOT / "tests" / "segmentado_harness.js"),
             str(ROOT / "docs" / "embed.html")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("FALHA", r.stdout)


class TestToast(unittest.TestCase):
    def test_regiao_unica_nos_partials(self):
        for nome, rotulo in (("nav.html", "Avisos temporários"),
                             ("nav-en.html", "Temporary notices")):
            parcial = (ROOT / "partials" / nome).read_text(encoding="utf-8")
            self.assertIn('data-toast-regiao', parcial, nome)
            self.assertIn(rotulo, parcial, nome)

    def test_sync_nav_liga_folha_e_script(self):
        import sys as _s
        _s.path.insert(0, str(ROOT / "scripts"))
        import sync_nav
        self.assertIn("toast.css", sync_nav.VERSIONADOS)
        self.assertIn("toast.js", sync_nav.VERSIONADOS)
        html = '<html><head><link rel="stylesheet" href="nav.css" /></head><body></body></html>'
        saida = sync_nav.garante_toast(html, "../")
        self.assertIn('href="../toast.css"', saida)
        self.assertIn('src="../toast.js"', saida)
        self.assertEqual(sync_nav.garante_toast(saida, "../"), saida)

    def test_paginas_carregam_o_toast(self):
        for rel in ("index.html", "indicadores/ipca/index.html",
                    "api/index.html", "mcp/index.html", "en/mcp/index.html"):
            html = ler(rel)
            self.assertIn("toast.css?v=", html, rel)
            self.assertIn("toast.js?v=", html, rel)
            self.assertIn("data-toast-regiao", html, rel)

    def test_bancada_do_toast(self):
        r = subprocess.run(
            ["node", str(ROOT / "tests" / "toast_harness.js"),
             str(ROOT / "docs" / "toast.js")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("FALHA", r.stdout)

    def test_acoes_de_copia_usam_o_toast(self):
        for rel in ("compartilhar.js", "demonstrativo.js", "sobre.js",
                    "comparador.js", "simulador-cdi.js",
                    "comparador-renda-fixa.js", "darf-em-atraso.js",
                    "emprestimos-e-financiamentos.js", "preco-medio.js",
                    "api/api.js"):
            self.assertIn("ObservatorioToast", ler(rel), rel)
        for rel in ("retransmissora.html", "var.html", "rebobinar.html",
                    "apoie/index.html"):
            self.assertIn("ObservatorioToast", ler(rel), rel)

    def test_sucesso_so_depois_da_copia(self):
        # A cópia passa pela rotina única, que espera o resultado.
        for rel in ("preco-medio.js", "darf-em-atraso.js",
                    "emprestimos-e-financiamentos.js", "comparador-renda-fixa.js",
                    "var.html", "rebobinar.html", "retransmissora.html"):
            fonte = ler(rel)
            self.assertIn("ObservatorioToast.copiar(", fonte, rel)
            self.assertNotIn("clipboard.writeText", fonte, rel)

    def test_mcp_tem_copia_do_endereco(self):
        # O endereço virou CodeBlock (item opcional do mapa 2): o botão
        # copia do próprio bloco (data-copiar-alvo + data-copiar-fiel),
        # e o endereço mora uma vez só, no <code> do bloco.
        for rel in ("mcp/index.html", "en/mcp/index.html"):
            html = ler(rel)
            self.assertIn('data-copiar-alvo="cb-endereco"', html, rel)
            self.assertIn('data-copiar-fiel', html, rel)
            self.assertIn('<code id="cb-endereco">https://observatorio-taxas-mcp.onrender.com/mcp</code>', html, rel)

    def test_api_delega_os_botoes_do_swagger(self):
        js = ler("api/api.js")
        self.assertIn(".copy-to-clipboard", js)
        self.assertIn("ObservatorioToast", js)
