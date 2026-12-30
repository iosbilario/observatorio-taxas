"""Player de narração no padrão da família AudioPlayer do Refy Design.

A especificação veio do MCP do Refy (refy_component da família
AudioPlayer, @refy-design/web 1.43.0): play e pausa, linha do tempo com
tempo decorrido e total, saltos de 15 segundos, duração conhecida antes
de o arquivo carregar (a prop duration), o arquivo só baixa no play
(preload="none"), description acima dos controles e artwork com a capa.
O contrato de teclado da família: Tab anda entre tocar, voltar, linha
do tempo e avançar; Enter ou Espaço toca ou pausa; as setas na linha do
tempo movem um segundo.

O porte estático mora no template da notícia: scripts/build_noticias.py
gera o cartão (função ouvir, com o estilo em NOTICIA_CSS) e
docs/ouvir.js dirige o <audio> sem controles nativos, exercitado de
verdade pela bancada de Node, tests/ouvir_harness.js. Vale para todas
as matérias com narração de uma vez. O contador de reproduções e o menu
de velocidade do cartão anterior seguem no mesmo script e no mesmo
cartão. É o PR 2 do mapa de ajustes em
~/workspace/observatorio-refy/mapa-ajustes-refy.md.

    python -m unittest tests.test_refy_audioplayer -v
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

DOCS = ROOT / "docs"
NOTICIAS = DOCS / "noticias"


def artigo_exemplo(**extra):
    artigo = {
        "slug": "materia-de-teste",
        "audio": "audio.mp3",
        "audio_segundos": 754,
        "imagem": "foto-capa.jpg",
    }
    artigo.update(extra)
    return artigo


class TestOuvirGeraOPadrao(unittest.TestCase):
    def test_estrutura_completa_do_player(self):
        import build_noticias
        html = build_noticias.ouvir(artigo_exemplo())
        # Capa (artwork), título e descrição da família.
        self.assertIn(
            '<img class="ouvir-capa" src="foto-capa.jpg" alt="" '
            'width="56" height="56" loading="lazy">', html)
        self.assertIn('<span class="ouvir-rotulo">Ouvir esta notícia</span>',
                      html)
        self.assertIn(
            '<span class="ouvir-descricao">Narração por voz sintetizada '
            '· 12 min 34 s</span>', html)
        # Controles: voltar, tocar, avançar, linha do tempo e tempos.
        self.assertIn('data-player-voltar aria-label="Voltar 15 segundos"',
                      html)
        self.assertIn('data-player-play aria-label="Ouvir a narração" '
                      'aria-pressed="false"', html)
        self.assertIn('data-player-icone-play', html)
        self.assertIn('data-player-icone-pausa', html)
        self.assertIn('data-player-avancar aria-label="Avançar 15 segundos"',
                      html)
        self.assertIn(
            '<input type="range" class="ouvir-linha" data-player-linha '
            'min="0" max="754" step="1" value="0"', html)
        self.assertIn('aria-valuetext="0:00 de 12:34"', html)
        self.assertIn(
            '<span class="ouvir-tempo" data-player-total '
            'aria-hidden="true">12:34</span>', html)
        # O <audio> não tem controles nativos e só baixa no play.
        self.assertIn('<audio preload="none" src="audio.mp3"', html)
        self.assertNotIn("<audio controls", html)
        self.assertIn('data-ouvir="materia-de-teste"', html)
        # O que o cartão anterior já tinha segue: contador (data-ouvir,
        # acima), velocidade em menu e o marco de acessibilidade.
        self.assertIn('class="velocidade-menu"', html)
        self.assertIn('class="ouvir-icone"', html)
        self.assertIn('class="ouvir-oculto"', html)

    def test_sem_capa_o_player_sai_sem_artwork(self):
        import build_noticias
        html = build_noticias.ouvir(artigo_exemplo(imagem=None))
        self.assertNotIn("ouvir-capa", html)
        self.assertIn("data-player-play", html)

    def test_sem_audio_nao_gera_player(self):
        import build_noticias
        self.assertEqual(build_noticias.ouvir({"slug": "x"}), "")

    def test_tempo_relogio(self):
        import build_noticias
        self.assertEqual(build_noticias.tempo_relogio(0), "0:00")
        self.assertEqual(build_noticias.tempo_relogio(9), "0:09")
        self.assertEqual(build_noticias.tempo_relogio(754), "12:34")
        self.assertEqual(build_noticias.tempo_relogio(697), "11:37")


class TestPlayerNasPaginasPublicadas(unittest.TestCase):
    def test_todas_as_materias_com_narracao_tem_o_player_novo(self):
        import build_noticias
        com_audio = [a for a in build_noticias.ARTIGOS if a.get("audio")]
        # O alcance desta troca: todas as matérias publicadas têm
        # narração hoje, então o template novo vale para o acervo todo.
        self.assertEqual(len(com_audio), len(build_noticias.ARTIGOS))
        self.assertGreater(len(com_audio), 0)
        for artigo in com_audio:
            html = (NOTICIAS / artigo["slug"] / "index.html").read_text(
                encoding="utf-8")
            for trecho in ("data-player-play", "data-player-voltar",
                           "data-player-avancar", "data-player-linha",
                           'class="ouvir-capa"',
                           '<script src="../../ouvir.js?v=6" defer></script>'):
                self.assertIn(trecho, html, artigo["slug"])
            self.assertNotIn("<audio controls", html, artigo["slug"])
            self.assertNotIn("ouvir-foto", html, artigo["slug"])
            self.assertNotIn("ouvir-duracao", html, artigo["slug"])

    def test_hub_sem_player(self):
        hub = (NOTICIAS / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("data-player-linha", hub)
        self.assertNotIn("ouvir.js", hub)


class TestEstiloDoPlayer(unittest.TestCase):
    def test_css_do_padrao_no_template_da_noticia(self):
        import build_noticias
        css = build_noticias.NOTICIA_CSS
        for trecho in (
            ".noticia .ouvir .ouvir-capa{width:56px;height:56px;",
            "max-height:56px",
            ".noticia .ouvir .ouvir-controles{",
            ".noticia .ouvir .ouvir-botao{width:40px;height:40px;",
            ".noticia .ouvir .ouvir-linha{",
            "::-webkit-slider-thumb",
            "::-moz-range-thumb",
            ".ouvir-linha:focus-visible{outline:2px solid var(--ouvir-ouro)",
            ".ouvir-botao:focus-visible{outline:2px solid var(--ouvir-ouro)",
            "prefers-reduced-transparency",
            # Compactação da fileira de controles nas telas estreitas,
            # para a linha do tempo não perder o mínimo de 56px.
            "@media (max-width:360px)",
            ".ouvir-botao{width:36px;height:36px",
        ):
            self.assertIn(trecho, css)
        # O trilho pintado lê o progresso que o script publica na
        # variável do próprio elemento.
        self.assertIn("var(--progresso,0%)", css)


class TestBancadaDoPlayer(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node não disponível")
    def test_bancada_do_script(self):
        bancada = ROOT / "tests" / "ouvir_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "ouvir.js")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for nome in (
            "player começa pausado, com ícone de tocar e o total declarado",
            "tocar chama o play e troca o botão para pausar",
            "timeupdate move a linha, o decorrido e o aria-valuetext",
            "arrastar a linha busca o ponto no áudio",
            "avançar salta 15 segundos",
            "avançar perto do fim trava na duração total",
            "ao terminar a narração, o botão volta a mostrar tocar",
            "metadados refinam o total e o máximo da linha",
            # E o comportamento antigo, que não podia regredir:
            "velocidade 1.5 sobrevive ao começo da reprodução",
            # O defeito do iPhone de 30/12/2026: os ícones são <svg> e
            # no WebKit a propriedade hidden não reflete no atributo;
            # a troca é pelo atributo e o estado se ressincroniza
            # também quando o play/pause vem dos controles do sistema.
            "webkit: o player começa com tocar visível e pausa oculto, pelo atributo",
            "webkit: tocar troca os ícones pelo atributo, que é o que o CSS lê",
            "webkit: a pausa vinda do sistema, só pelo evento, devolve o ícone de tocar",
            "webkit: o play vindo do sistema, só pelo playing, troca o ícone para pausa",
            "webkit: o timeupdate ressincroniza o ícone com o estado real do áudio",
        ):
            self.assertIn("OK     " + nome, r.stdout)


if __name__ == "__main__":
    unittest.main()
