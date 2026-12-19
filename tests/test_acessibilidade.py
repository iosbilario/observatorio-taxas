"""Acessibilidade: regressões das auditorias de 13/12/2026 (itens 1 a 6)
e de 19/12/2026 (G1, G2, L1, L2 e L4).

    python -m unittest tests.test_acessibilidade -v
"""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def ler(rel: str) -> str:
    return (DOCS / rel).read_text(encoding="utf-8")


class TestAcessibilidade(unittest.TestCase):
    def test_home_codigo_embed_focavel_e_cartao_section(self):
        home = ler("index.html")
        self.assertIn('<pre class="snip" tabindex="0" role="region" '
                      'aria-label="Código para incorporar o gráfico">', home)
        self.assertIn('<section class="card plugin" aria-labelledby="plugin-gpt-t">', home)
        self.assertNotIn('<aside class="card plugin"', home)

    def test_indicador_sem_landmark_duplicado_e_com_caption(self):
        pagina = ler("indicadores/meta-selic/index.html")
        self.assertEqual(pagina.count('aria-labelledby="mud-t"'), 1)
        self.assertIn('aria-label="Tabela de mudanças recentes"', pagina)
        self.assertIn("<caption>Mudanças recentes registradas nesta série</caption>", pagina)
        self.assertIn("da série</caption>", pagina)

    def test_dados_links_com_nome_da_serie_e_alvo(self):
        dados = ler("dados/index.html")
        self.assertIn('aria-label="CSV da série Meta Selic"', dados)
        self.assertIn('aria-label="JSON da série Meta Selic"', dados)
        self.assertIn('aria-label="Termos de uso da série Meta Selic"', dados)
        self.assertGreaterEqual(dados.count('class="alvo"'), 81)
        self.assertIn("<caption>Séries de ", dados)
        tema = ler("tema.css")
        self.assertIn("a.alvo", tema)
        self.assertIn("min-height:40px", tema)

    def test_email_longo_quebra_dentro_do_cartao(self):
        self.assertIn("main a{overflow-wrap:anywhere}", ler("tema.css"))

    def test_tabelas_caption_scope_e_cabecalho_de_linha(self):
        self.assertIn("<caption>Projeções medianas do Boletim Focus", ler("focus/index.html"))
        en = ler("en/index.html")
        self.assertNotIn("<th>", en)
        self.assertIn('<th scope="col">Indicator</th>', en)
        self.assertIn("<caption>Latest value of each indicator", en)
        multa = ler("correcao-monetaria-com-multa-e-juros/index.html")
        self.assertIn("<caption>Conta do exemplo, parcela por parcela</caption>", multa)
        self.assertGreaterEqual(multa.count('<th scope="row">'), 15)

    def test_relatar_com_issue_email_e_noticias_faladas(self):
        pagina = ler("acessibilidade/index.html")
        # As duas vias de contato da seção de relato, visíveis e
        # tocáveis: issue no GitHub (sem template no repo, título
        # sugerido no parâmetro) e e-mail com assunto preenchido.
        self.assertIn(
            'href="https://github.com/iosbilario/observatorio-taxas'
            '/issues/new?title=Barreira%20de%20acessibilidade%3A%20',
            pagina)
        self.assertIn(">Abrir uma issue no GitHub</a>", pagina)
        self.assertIn(
            'href="mailto:leandro.data.eng+observatorio@gmail.com'
            '?subject=Barreira%20de%20acessibilidade%20no%20'
            'Observat%C3%B3rio%20de%20Taxas"', pagina)
        self.assertIn(">Enviar e-mail</a>", pagina)
        self.assertIn('class="acoes"', pagina)
        # Destaque para a versão falada das notícias, com link.
        self.assertIn('<h2 id="ouvir-t">Notícias também para ouvir</h2>',
                      pagina)
        self.assertIn("Ouvir esta notícia", pagina)
        self.assertIn("narração completa", pagina)
        self.assertIn('href="../noticias/"', pagina)

    def test_declaracao_de_acessibilidade(self):
        pagina = ler("acessibilidade/index.html")
        self.assertIn("<h1>Acessibilidade</h1>", pagina)
        self.assertIn("WCAG 2.2", pagina)
        self.assertIn('datetime="2026-12-19"', pagina)
        self.assertIn("leandro.data.eng+observatorio@gmail.com", pagina)
        self.assertIn('aria-label="Símbolo de acessibilidade"', pagina)
        self.assertIn("acessibilidade/", ler("index.html"))
        sitemap = ler("sitemap.xml")
        self.assertIn("<loc>https://observatoriodetaxas.tec.br/acessibilidade/</loc>", sitemap)
        # Voz do projeto: sem travessão e sem a palavra proibida na página nova.
        corpo = pagina.split("<article>")[1].split("</article>")[0]
        self.assertNotIn("—", corpo)
        self.assertNotRegex(corpo.lower(), r"\bciclo\b")


def _luminancia(hexs: str) -> float:
    h = hexs.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _razao(a: str, b: str) -> float:
    la, lb = _luminancia(a), _luminancia(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _token(tema: str, nome: str) -> str:
    # O tema.css tem mais de um bloco por tema (destaque, tokens Vidro,
    # reforço de contraste): o token vale no bloco que o declara.
    css = ler("tema.css")
    for bloco in re.findall(rf'html\[data-theme="{tema}"\]\{{([^}}]*)\}}', css):
        m = re.search(rf"--{nome}:(#[0-9a-fA-F]{{6}})", bloco)
        if m:
            return m.group(1)
    raise AssertionError(f"--{nome} não declarado no tema {tema}")


class TestAuditoria20261219(unittest.TestCase):
    """Correções da auditoria de 19/12/2026 (WCAG 2.2 AA)."""

    def test_g2_borda_de_campos_e_cartoes_acima_de_3_para_1(self):
        # WCAG 1.4.11: a borda que identifica campo e cartão (--linha, que
        # aponta para --line) precisa de 3:1 contra o fundo da página e
        # contra a superfície do cartão, nos dois temas. Antes: 1,23:1 e
        # 1,41:1 contra o fundo.
        tema = ler("tema.css")
        self.assertIn("--linha:var(--line)", tema)
        for modo in ("light", "dark"):
            linha = _token(modo, "line")
            for fundo in ("bg", "surface"):
                razao = _razao(linha, _token(modo, fundo))
                self.assertGreaterEqual(
                    razao, 3.0, f"--line do tema {modo} contra --{fundo}: {razao:.2f}:1")

    def test_l4_placeholder_sem_reducao_de_opacidade(self):
        # Com opacity:.75 o placeholder media ~3,9:1 no claro; com a cor
        # cheia do ink-3 passa de 7:1 nos dois temas (WCAG 1.4.3).
        css = ler("tema.css")
        regra = re.search(r"input::placeholder\{([^}]*)\}", css).group(1)
        self.assertNotIn("opacity", regra)
        self.assertIn("color:var(--ink-3)", regra)

    def test_g1_embed_com_tabela_completa_dos_pontos(self):
        embed = ler("embed.html")
        # O resumo falado do gráfico continua lá.
        self.assertIn('role="img" aria-label="Gráfico de ', embed)
        # E a tabela completa mora num <details> fechado, montada dos
        # mesmos pontos filtrados do gráfico.
        self.assertIn('<details class="dados" id="dados" hidden>', embed)
        self.assertIn("<summary>Ver os dados em tabela</summary>", embed)
        self.assertIn("function montaTabela()", embed)
        self.assertIn("montaTabela();", embed)
        self.assertIn("<table><caption>Dados de ", embed)
        self.assertIn('<th scope="col">Data</th>', embed)
        self.assertIn('<th scope="col" class="num">Valor</th>', embed)
        self.assertIn('classList.toggle("dados-abertos", this.open)', embed)

    @unittest.skipUnless(shutil.which("node"),
                         "node não disponível para a bancada do embed")
    def test_g1_embed_monta_a_tabela_dos_pontos(self):
        # Bancada executável (tests/embed_harness.js): carrega o script
        # inline do embed num DOM mínimo com um histórico de 24 pontos e
        # confere a tabela montada (caption, scope, valores formatados).
        bancada = ROOT / "tests" / "embed_harness.js"
        resultado = subprocess.run(
            ["node", str(bancada), str(DOCS / "embed.html")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(resultado.returncode, 0,
                         resultado.stdout + resultado.stderr)

    def test_l1_toda_tabela_do_site_tem_nome(self):
        # Varredura do L1: nenhuma <table> publicada sem <caption> logo
        # depois da abertura nem aria-label/aria-labelledby na própria tag.
        sem_nome = []
        for p in sorted(DOCS.rglob("*.html")):
            html = p.read_text(encoding="utf-8")
            for m in re.finditer(r"<table\b[^>]*>", html):
                tag = m.group(0)
                resto = html[m.end():m.end() + 200].lstrip().lower()
                if resto.startswith("<caption"):
                    continue
                if "aria-label" in tag or "aria-labelledby" in tag:
                    continue
                sem_nome.append(f"{p.relative_to(DOCS).as_posix()}: {tag[:60]}")
        self.assertEqual(sem_nome, [])

    def test_l1_hub_e_cdi_com_caption(self):
        hub = ler("indicadores/index.html")
        self.assertIn("<caption>Os indicadores acompanhados, com o último valor de cada um</caption>", hub)
        cdi = ler("indicadores/cdi/index.html")
        self.assertIn("<caption>Os dados usados</caption>", cdi)

    def test_l2_landmarks_de_compartilhar_diferenciados(self):
        noticia = ler("noticias/paf-2027-divida-federal-11-5-trilhoes/index.html")
        self.assertIn('aria-label="Compartilhar esta notícia (início do artigo)"', noticia)
        self.assertIn('aria-label="Compartilhar esta notícia (fim do artigo)"', noticia)
        self.assertNotIn('aria-label="Compartilhar esta notícia">', noticia)

    def test_pagina_de_acessibilidade_sem_a_limitacao_corrigida(self):
        pagina = ler("acessibilidade/index.html")
        corpo = pagina.split("<article>")[1].split("</article>")[0]
        # O embed deixou de ser limitação; o leitor de tela real continua.
        self.assertNotIn("Gráfico incorporado em outro site", corpo)
        self.assertIn("Teste com leitor de tela", corpo)
        self.assertIn("19 de dezembro de 2026", corpo)


if __name__ == "__main__":
    unittest.main()
