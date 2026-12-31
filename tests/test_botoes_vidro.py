"""Botões no Tema Vidro do Refy em todo o site (docs/tema.css).

A camada de botões mora no tema.css, que carrega por último nas páginas
com tema, e alinha primário, secundário, chips e controles sem tocar
nos geradores. O Radar mantém a paleta própria e só ganha a forma.

    python -m unittest tests.test_botoes_vidro -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def paginas_com_tema():
    for p in sorted(DOCS.rglob("*.html")):
        rel = p.relative_to(DOCS).as_posix()
        if rel in ("embed.html", "embed-correcao.html", "embed-indice.html", "admin/index.html") or rel.startswith("radar/"):  # admin é só redirecionamento
            continue
        yield rel, p.read_text(encoding="utf-8")


class BotoesVidro(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tema = (DOCS / "tema.css").read_text(encoding="utf-8")
        cls.radar = (DOCS / "radar" / "radar.css").read_text(encoding="utf-8")

    def test_primario_pilula_gradiente_dos_tokens(self):
        for trecho in (
            '--obs-botao-1:var(--obs-destaque)',
            'border-radius:9999px;',
            'background:linear-gradient(180deg,var(--obs-botao-1),var(--obs-botao-2))',
            'button[type="submit"]',
            '.btn-pri',
            '.conferir',
            '.convite-a',
            '.botao',
            '.btn-atual',
        ):
            self.assertIn(trecho, self.tema)

    def test_secundario_e_chips_em_vidro_claro(self):
        for trecho in (
            '.btn:not(.btn-pri)',
            '.copiar-demo',
            '.rj-copiar',
            '.pill,.seg,.preset,.chips button,.rj-modes button',
            '[aria-pressed="true"]',
            '.catalogo button',
            '.carro-seta',
        ):
            self.assertIn(trecho, self.tema)

    def test_controles_em_pilula_e_foco_visivel(self):
        self.assertIn('border-radius:9999px', self.tema)
        self.assertIn(':focus-visible', self.tema)
        self.assertIn('prefers-reduced-transparency', self.tema)
        self.assertIn('prefers-reduced-motion', self.tema)

    def test_camada_nao_toca_na_barra_em_pilula(self):
        camada = self.tema.split("Botões no Tema Vidro", 1)[1]
        self.assertNotIn(".nav-", camada)
        self.assertIn("main :is(", camada)

    def test_toda_pagina_com_tema_carrega_a_camada(self):
        n = 0
        for rel, html in paginas_com_tema():
            n += 1
            self.assertIn("tema.css?v=", html, rel)
        self.assertGreater(n, 900)

    def test_inventario_de_botoes_coberto(self):
        # Classes de botão encontradas no site inteiro em 16/12/2026.
        # Se uma classe nova aparecer, ela precisa entrar na camada ou
        # nesta lista de exceções deliberadas.
        excecoes = {"nav-menu", "nav-tema", "nav-marca", "nav-github",
                    # Botão da busca global: controle da barra em
                    # pílula, com o vidro próprio do nav.css, fora da
                    # camada como os demais controles da barra.
                    "nav-busca",
                    "carro-pontos", "slot", "slot${sub ? ", "opt",
                    "blip", "active",
                    # Botões flutuantes do painel de acessibilidade
                    # (o do painel e o de Libras, da fase 3): identidade
                    # própria (fundo escuro e dourado da marca) no CSS
                    # do painel, fora da camada por não serem botões de
                    # conteúdo e nem morarem no <main>.
                    "a11y-botao", "a11y-libras-botao",
                    # Pílula de velocidade do player "Ouvir esta
                    # notícia": vidro próprio do cartão, no CSS do
                    # gerador de notícias, fora da camada por ser um
                    # controle único de componente.
                    "velocidade-botao",
                    # Botões do player no padrão AudioPlayer do Refy
                    # (tocar e pausar, voltar e avançar 15 segundos):
                    # o mesmo caso da pílula de velocidade, vidro
                    # próprio do cartão no CSS do gerador de notícias.
                    "ouvir-botao", "ouvir-botao ouvir-play",
                    # Botão do acordeão de perguntas no padrão
                    # Accordion do Refy (PR 6): título de texto puro
                    # com chevron, estilo próprio em acordeao.css,
                    # fora da camada por ser o cabeçalho do
                    # componente e não um botão de ação.
                    "acordeao-botao",
                    # Ação leve dos formulários das calculadoras
                    # (redesenho de 30/12/2026, régua do Refy): texto
                    # puro na cor de destaque, sem vidro nem borda,
                    # estilo próprio na régua .fcalc da folha
                    # compartilhada das ferramentas, fora da camada
                    # por ser ação terciária e não botão de vidro.
                    "btn-leve",
                    # Botão de ação do EmptyState da busca global
                    # (Mapa 2, item 4): "limpar a busca" dentro do
                    # fundo da busca, com o vidro próprio do nav.css
                    # (.busca-fundo .vazio-botao), fora da camada
                    # como os demais controles da busca (nav-busca).
                    "vazio-botao",
                    # Botão de copiar do CodeBlock (Mapa 2, item
                    # opcional): controle do componente, com o estilo
                    # próprio da folha do padrão (codeblock.css),
                    # fora da camada como o botão do acordeão.
                    "codeblock-copiar"}
        conhecidas = {"copiar-demo", "copiar", "copiar ghost", "seg",
                      "botao", "carro-seta",
                      "rj-copiar", "conferir", "preset", "pill", "pill mini",
                      "btn-link", "btn btn-pri", "btn", "btn-atual"}
        achadas = set()
        for p in DOCS.rglob("*.html"):
            html = p.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'<(?:button|a)\b[^>]*class="([^"]*)"', html):
                cls = m.group(1)
                if re.search(r"btn|botao|copiar|conferir|seg|preset|pill|"
                             r"carro|slot|opt|blip|nav-", cls):
                    achadas.add(cls)
        novas = achadas - conhecidas - excecoes
        self.assertEqual(novas, set(), f"classes de botão novas: {novas}")

    def test_raio_pilula_vence_tokens_do_refy(self):
        # Os tokens do Refy usam [data-theme]:not([data-refy-scope]) e
        # redefinem --button-radius para 7px. O bloco de raios do tema
        # precisa de especificidade maior e a camada usa 9999px direto,
        # senão o botão sai retangular como em 16/12/2026.
        self.assertIn('html[data-theme]:not([data-refy-scope]){', self.tema)
        self.assertIn('--button-radius:9999px', self.tema)
        camada = self.tema.split("Botões no Tema Vidro", 1)[1]
        self.assertNotIn('border-radius:var(--button-radius)', camada)
        self.assertGreaterEqual(camada.count('border-radius:9999px'), 4)

    def test_respiro_entre_botoes_vizinhos(self):
        self.assertIn('main .plugin{display:flex;flex-direction:column;',
                      self.tema)
        self.assertIn('gap:.65rem', self.tema)
        self.assertIn('margin-inline-start:.6rem', self.tema)
        self.assertIn('min-height:44px;padding:.55rem 1.35rem', self.tema)

    def test_radar_ganha_forma_sem_perder_paleta(self):
        self.assertIn(".botao {\n  border-radius: 999px;", self.radar)
        self.assertIn("var(--fosforo)", self.radar)
        self.assertNotIn("tema.css", (DOCS / "radar" / "index.html")
                         .read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
