"""Rodapé do site (partials/rodape.html) e contador de estrelas do GitHub.

    python -m unittest tests.test_rodape -v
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

import fetch_github  # noqa: E402
import sync_nav  # noqa: E402

COLUNAS = ("Produto", "Documentação", "Para IAs", "Projeto")
COLUNAS_EN = ("Product", "Documentation", "For AI assistants", "Project")


def paginas():
    # /links/ fica fora: é SEM_CHROME do sync_nav (página de bio limpa,
    # sem cabeçalho nem rodapé, pedido do dono em 02/01/2027); a
    # cobertura dela fica em tests/test_links.py.
    for p in sorted(DOCS.rglob("*.html")):
        rel = p.relative_to(DOCS).as_posix()
        if rel not in sync_nav.IGNORADAS and rel not in sync_nav.SEM_CHROME:
            yield rel, p.read_text(encoding="utf-8")


class TestRodape(unittest.TestCase):
    def test_todas_as_paginas_tem_um_footer_com_o_rodape_dentro(self):
        total = 0
        for rel, html in paginas():
            self.assertEqual(html.count("<footer"), 1, rel)
            footer = re.search(r"<footer\b.*?</footer>", html, re.S).group(0)
            self.assertIn(sync_nav.RODAPE_INICIO, footer, rel)
            self.assertIn(sync_nav.RODAPE_FIM, footer, rel)
            colunas = COLUNAS_EN if rel.startswith("en/") else COLUNAS
            for coluna in colunas:
                self.assertIn(f">{coluna}</h2>", footer, f"{rel}: {coluna}")
            total += 1
        self.assertGreater(total, 500)

    def test_links_internos_do_rodape_existem(self):
        corpo = sync_nav.corpo_do_partial(sync_nav.PARTIAL_RODAPE)
        for alvo in re.findall(r'href="\{\{P\}\}([^"#]*)', corpo):
            caminho = DOCS / alvo
            self.assertTrue(caminho.is_file() or (caminho / "index.html").is_file(), alvo)

    def test_instagram_aponta_para_a_conta_atual_em_todo_o_site(self):
        # A conta @observatoriodetaxas foi desabilitada em 16/12/2026 e a
        # atual é @observatorio.de.taxas. Rodapés, sameAs das homes e o
        # registro de backlinks não podem voltar a apontar para a antiga.
        antiga = "https://www.instagram.com/observatoriodetaxas/"
        atual = "https://www.instagram.com/observatorio.de.taxas/"
        fontes = (
            ROOT / "partials" / "rodape.html",
            ROOT / "partials" / "rodape-en.html",
            ROOT / "scripts" / "build_en.py",
            ROOT / "data" / "backlinks-conhecidos.json",
        )
        for fonte in fontes:
            texto = fonte.read_text(encoding="utf-8")
            self.assertNotIn(antiga, texto, str(fonte))
            self.assertIn(atual, texto, str(fonte))

        total_atual = 0
        for caminho in DOCS.rglob("*"):
            if not caminho.is_file():
                continue
            texto = caminho.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn(antiga, texto, str(caminho.relative_to(DOCS)))
            total_atual += texto.count(atual)
        self.assertGreater(total_atual, 500)
        for home in (DOCS / "index.html", DOCS / "en" / "index.html"):
            self.assertGreaterEqual(home.read_text(encoding="utf-8").count(atual), 2)

    def test_flipboard_no_conjunto_de_redes_do_rodape(self):
        # Ícone do Flipboard por último no conjunto de redes dos dois
        # partials, só ícone com aria-label, SVG inline (sem imagem
        # externa, para não mexer na CSP) e o endereço atual do perfil,
        # @obsdetaxas. O endereço provisório do cadastro
        # (@Observatrio26is) morreu quando o nome de usuário mudou,
        # então nada pode apontar para ele.
        url = "https://flipboard.com/@obsdetaxas"
        for partial, rotulo in (
            (sync_nav.PARTIAL_RODAPE, "Observatório de Taxas no Flipboard"),
            (sync_nav.PARTIAL_RODAPE_EN, "Observatório de Taxas on Flipboard"),
        ):
            corpo = sync_nav.corpo_do_partial(partial)
            redes = corpo.split('class="rodape-redes"')[1].split("</div>")[0]
            self.assertNotIn("@Observatrio26is", corpo, str(partial))
            self.assertIn(f'href="{url}"', redes, str(partial))
            self.assertIn(f'aria-label="{rotulo}"', redes, str(partial))
            self.assertIn("M0 0v24h24V0z", redes, str(partial))
            self.assertNotIn("<img", redes, str(partial))
            # Por último: depois de LinkedIn, Instagram e Facebook.
            self.assertLess(redes.index("linkedin.com"), redes.index(url), str(partial))
            self.assertLess(redes.index("instagram.com"), redes.index(url), str(partial))
            self.assertLess(redes.index("facebook.com"), redes.index(url), str(partial))
        total = 0
        for rel, html in paginas():
            footer = re.search(r"<footer\b.*?</footer>", html, re.S).group(0)
            self.assertIn(url, footer, rel)
            total += footer.count(url)
        self.assertGreater(total, 500)

    def test_procedencia_continua_no_rodape_das_paginas_de_indice(self):
        html = (DOCS / "reajuste" / "ipca-julho-2026" / "index.html").read_text(encoding="utf-8")
        footer = re.search(r"<footer\b.*?</footer>", html, re.S).group(0)
        self.assertIn("produzidos pelo IBGE", footer)
        self.assertIn("FGV IBRE", footer)

    def test_ano_do_rodape_e_o_da_geracao(self):
        corpo = sync_nav.corpo_do_partial(sync_nav.PARTIAL_RODAPE)
        self.assertIn("{{ANO}}", corpo)
        self.assertIn("© 2031 Observatório", sync_nav.bloco_rodape(corpo, "", 2031))

    def test_versao_do_rodape_vem_do_citation_e_linka_a_release(self):
        # Fonte única: o PR companheiro de release atualiza o CITATION.cff e
        # o sync_nav troca {{VERSAO}} no site todo. Nada de versão escrita à
        # mão no partial, senão ela envelhece na release seguinte.
        versao = sync_nav.versao_release()
        self.assertRegex(versao, r"^\d+\.\d+\.\d+$")
        link = (f'href="https://github.com/iosbilario/observatorio-taxas'
                f'/releases/tag/v{versao}"')
        for partial in (sync_nav.PARTIAL_RODAPE, sync_nav.PARTIAL_RODAPE_EN):
            corpo = sync_nav.corpo_do_partial(partial)
            self.assertIn("releases/tag/v{{VERSAO}}\"", corpo)
            self.assertIn(">v{{VERSAO}}</a>", corpo)
            self.assertNotIn(versao, corpo, "versão hardcoded no partial")
        # Trocar a fonte troca o rodapé, sem tocar no partial.
        corpo = sync_nav.corpo_do_partial(sync_nav.PARTIAL_RODAPE)
        self.assertIn("releases/tag/v9.9.9\"",
                      sync_nav.bloco_rodape(corpo, "", 2031, "9.9.9"))
        for rel, html in paginas():
            self.assertIn(link, html, rel)
            self.assertNotIn("{{VERSAO}}", html, rel)

    def test_selo_refy_na_secao_de_selos_da_home_e_fora_do_rodape(self):
        # Selo da auditoria de conformidade do Refy (issue #23 do
        # refy-design, release 1.52.0 dele). Ele entrou na base do
        # rodapé pelo PR #328, mas a CSP das páginas não liberava a
        # imagem e o selo não aparecia; o Leandro decidiu então mover
        # o selo para a seção "Selos e auditorias públicas" da home,
        # na fileira dos selos em imagem, ao lado do Carimbo e da ODI.
        # Continua hotlink de propósito: a nota muda a cada medição e
        # o selo se atualiza sozinho; um arquivo local congelaria a
        # nota de hoje. A liberação da origem na CSP é conferida em
        # tests/test_csp.py (CspImagensExternas).
        relatorio = ("https://refy.design/en/docs/conformance-audit"
                     "#observatoriodetaxas")
        selo = "https://refy.design/auditorias/observatoriodetaxas.svg"
        # Fora dos dois partials: a base do rodapé guarda só o crédito
        # em texto, como era antes do #328.
        for partial in (sync_nav.PARTIAL_RODAPE, sync_nav.PARTIAL_RODAPE_EN):
            corpo = sync_nav.corpo_do_partial(partial)
            self.assertNotIn(selo, corpo, str(partial))
            self.assertNotIn(relatorio, corpo, str(partial))
            base = corpo.split('class="rodape-base"')[1]
            credito = base.split("</p>")[0]
            self.assertIn('href="https://refy.design"', credito, str(partial))
        # Fora do bloco sincronizado do rodapé em todas as páginas.
        for rel, html in paginas():
            bloco = html.split(sync_nav.RODAPE_INICIO)[1]
            bloco = bloco.split(sync_nav.RODAPE_FIM)[0]
            self.assertNotIn(selo, bloco, rel)
            self.assertNotIn("rodape-selo-refy", bloco, rel)
        # Na seção de selos da home gerada, na mesma fileira dos selos
        # do Carimbo e da ODI, depois do selo da ODI.
        home = (DOCS / "index.html").read_text(encoding="utf-8")
        secao = home.split('class="selos-auditorias"')[1].split("</ul>")[0]
        self.assertIn("https://carimbo.tec.br/api/selo/", secao)
        self.assertIn("https://certificates.theodi.org/", secao)
        self.assertIn(f'src="{selo}"', secao)
        self.assertIn(f'href="{relatorio}"', secao)
        self.assertIn('alt="Auditoria de conformidade do Refy: nota C, '
                      '2 de 3 critérios medidos, 31 de dezembro de 2026, '
                      'auditado com o Refy 1.52.0 — clique para ver o '
                      'relatório"', secao)
        self.assertLess(secao.index("certificates.theodi.org"),
                        secao.index(selo))

    def test_selo_refy_tem_entrada_completa_na_pagina_de_selos(self):
        # A página /selos/ reúne as entradas completas de cada selo,
        # com nota, data e o que a auditoria mede; a da home é só a
        # fileira dos selos em imagem. A entrada do Refy fecha a seção
        # Selos, depois da entrada da SMPED, com o mesmo selo em
        # hotlink da home e o relatório como destino. A origem da
        # imagem precisa estar no img-src da própria página, senão a
        # CSP bloqueia o selo como bloqueou no rodapé (PR #328); a
        # varredura geral dessa regra fica em tests/test_csp.py.
        relatorio = ("https://refy.design/en/docs/conformance-audit"
                     "#observatoriodetaxas")
        selo = "https://refy.design/auditorias/observatoriodetaxas.svg"
        pagina = (DOCS / "selos" / "index.html").read_text(encoding="utf-8")
        secao = pagina.split('aria-labelledby="selos-t"')[1]
        secao = secao.split("</section>")[0]
        self.assertIn("<h3>Refy, conformidade com o sistema de design</h3>",
                      secao)
        self.assertIn(f'src="{selo}"', secao)
        self.assertIn(f'href="{relatorio}"', secao)
        self.assertIn("73,6", secao)
        self.assertLess(secao.index("Selo de Acessibilidade Digital "
                                    "da SMPED"),
                        secao.index("Refy, conformidade"))
        csp = pagina.split('http-equiv="Content-Security-Policy"')[1]
        csp = csp.split("/>")[0]
        img_src = csp.split("img-src ")[1].split(";")[0]
        self.assertIn("https://refy.design", img_src)

    def test_rodape_fora_da_impressao_digital_do_sitemap(self):
        import render_index
        html = (DOCS / "sobre" / "index.html").read_text(encoding="utf-8")
        outro = re.sub(r"© \d{4} Observatório", "© 2099 Observatório", html)
        self.assertNotEqual(html, outro)
        self.assertEqual(render_index.impressao_digital_html(html), render_index.impressao_digital_html(outro))


class TestEstrelas(unittest.TestCase):
    def test_header_tem_link_do_github_e_script_de_mesma_origem(self):
        for rel, html in paginas():
            self.assertIn('class="nav-github"', html, rel)
            prefixo = "../" * rel.count("/")
            self.assertRegex(html, rf'<script src="{re.escape(prefixo)}estrelas\.js\?v=[0-9a-f]{{10}}" defer></script>', rel)

    def test_botao_do_github_so_com_icone(self):
        # Sem texto nem contador visível, como as redes sociais do rodapé.
        # O número de estrelas vive só no aria-label, via estrelas.js.
        for partial in ("nav.html", "nav-en.html"):
            corpo = (ROOT / "partials" / partial).read_text(encoding="utf-8")
            bloco = corpo.split('class="nav-github"')[1].split("</a>")[0]
            self.assertNotIn("nav-github-rotulo", bloco, partial)
            self.assertNotIn("nav-github-total", bloco, partial)
            self.assertNotIn("data-estrelas", bloco, partial)
            self.assertIn("aria-label=", corpo.split('class="nav-github"')[1].split(">")[0], partial)
        js = (DOCS / "estrelas.js").read_text(encoding="utf-8")
        self.assertIn('querySelector(".nav-github")', js)
        self.assertIn("aria-label", js)

    def test_home_sem_formulario_so_email(self):
        html = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('id="carta"', html)
        self.assertNotIn("Carta à redação", html)
        self.assertIn("mailto:leandro.data.eng+observatorio@gmail.com", html)

    def test_script_nao_fala_com_o_github(self):
        js = (DOCS / "estrelas.js").read_text(encoding="utf-8")
        codigo = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
        self.assertNotIn("github.com", codigo)
        self.assertIn('"data/github.json"', codigo)

    def test_arquivo_publicado_valido(self):
        for p in (*fetch_github.SAIDAS, DOCS / "data" / "github.json"):
            d = json.loads(p.read_text(encoding="utf-8"))
            self.assertIsInstance(d["estrelas"], int)
            self.assertGreaterEqual(d["estrelas"], 0)

    def test_extrai_estrelas_rejeita_valores_invalidos(self):
        self.assertEqual(fetch_github.extrai_estrelas({"stargazers_count": 7}), 7)
        for ruim in ({}, {"stargazers_count": -1}, {"stargazers_count": "7"}, {"stargazers_count": True}):
            with self.assertRaises(ValueError):
                fetch_github.extrai_estrelas(ruim)

    def test_so_grava_quando_o_numero_muda(self):
        with tempfile.TemporaryDirectory() as d:
            saidas = [Path(d) / "a" / "github.json", Path(d) / "b" / "github.json"]
            self.assertTrue(fetch_github.grava_se_mudou(3, saidas))
            self.assertFalse(fetch_github.grava_se_mudou(3, saidas))
            self.assertTrue(fetch_github.grava_se_mudou(4, saidas))
            self.assertEqual(json.loads(saidas[1].read_text(encoding="utf-8"))["estrelas"], 4)

    def test_erro_de_rede_nao_derruba_o_monitor(self):
        with mock.patch.object(fetch_github, "consulta", side_effect=OSError("sem rede")), \
             mock.patch.object(fetch_github, "grava_se_mudou") as grava:
            self.assertEqual(fetch_github.main(), 0)
            grava.assert_not_called()


if __name__ == "__main__":
    unittest.main()
