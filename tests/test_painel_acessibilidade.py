"""Painel de acessibilidade em todas as páginas (docs/acessibilidade.css,
docs/acessibilidade.js, scripts/sync_nav.py, partials/nav.html e nav-en.html).

Fase 1 do painel próprio: botão flutuante e diálogo de ajustes (texto,
cores e perfis) replicados pelo sync_nav, como o tema claro/escuro.
Fase 2: grupo de leitura e navegação no mesmo painel (modo de leitura,
leitor da página com a voz do navegador, zoom do conteúdo, cursor
grande com guia de leitura e foco de teclado reforçado).
Fase 3: botão de Libras (VLibras sob demanda, só no PT, com as origens
do serviço liberadas na CSP pelo sync_nav) e falar e preencher
(reconhecimento de voz do navegador junto aos campos).
Fase 4: teclado virtual próprio e navegação por face experimental
(MediaPipe auto-hospedado em docs/face/, token 'wasm-unsafe-eval' na
CSP das páginas com painel), os dois de sessão, nunca ligados ao
abrir a página.
O comportamento do script é travado pela bancada executável
tests/painel_harness.js, no mesmo espírito da bancada do player.

    python -m unittest tests.test_painel_acessibilidade -v
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
# links/index.html fora: página de bio sem chrome (SEM_CHROME do
# sync_nav); o botão e o painel moram no cabeçalho, que ela não tem.
FORA = {"embed.html", "embed-correcao.html", "embed-indice.html", "admin/index.html", "links/index.html"}


def paginas():
    for p in sorted(DOCS.rglob("*.html")):
        rel = p.relative_to(DOCS).as_posix()
        if rel in FORA or rel.startswith("radar/"):
            continue
        yield rel, p.read_text(encoding="utf-8")


class PainelNasPaginas(unittest.TestCase):

    def test_toda_pagina_tem_botao_painel_e_arquivos(self):
        n = 0
        for rel, html in paginas():
            n += 1
            prefixo = "../" * rel.count("/")
            p = re.escape(prefixo)
            self.assertRegex(html, rf'href="{p}acessibilidade\.css\?v=[0-9a-f]{{10}}"', rel)
            self.assertEqual(len(re.findall(r'<link[^>]*acessibilidade\.css', html)), 1, rel)
            self.assertRegex(html, rf'<script src="{p}acessibilidade\.js\?v=[0-9a-f]{{10}}"></script>', rel)
            # Depois do tema: o CSS ganha dos tokens e o JS aplica os
            # ajustes antes da primeira pintura, como o tema.js.
            self.assertGreater(html.index("acessibilidade.js"), html.index("tema.js"), rel)
            self.assertGreater(html.index("acessibilidade.css"), html.index("tema.css"), rel)
            self.assertIn("data-a11y-botao hidden", html, rel)
            self.assertIn("data-a11y-painel", html, rel)
            self.assertIn('aria-controls="painel-acessibilidade"', html, rel)
            if rel.startswith("en/"):
                self.assertIn('aria-label="Accessibility: open the settings panel"', html, rel)
                # Fase 3: Libras é recurso do português; o EN nem tem o botão.
                self.assertNotIn("data-a11y-libras", html, rel)
            else:
                self.assertIn('aria-label="Acessibilidade: abrir o painel de ajustes"', html, rel)
                self.assertIn("data-a11y-libras hidden", html, rel)
                self.assertIn('aria-label="Libras: abrir o tradutor VLibras"', html, rel)
        self.assertGreater(n, 500)

    def test_versao_dos_arquivos_bate_com_o_conteudo(self):
        import hashlib
        for nome in ("acessibilidade.css", "acessibilidade.js"):
            v = hashlib.sha256((DOCS / nome).read_bytes()).hexdigest()[:10]
            for rel, html in paginas():
                for achado in re.findall(rf'{re.escape(nome)}\?v=([0-9a-f]+)"', html):
                    self.assertEqual(achado, v, (rel, nome))

    def test_radar_sem_os_arquivos(self):
        # O Radar tem paleta própria e fica fora do tema; o painel segue
        # a mesma regra. O botão fica no HTML (vem do partial) mas nunca
        # é desocultado, porque o acessibilidade.js não carrega lá.
        for p in (DOCS / "radar").glob("*.html"):
            html = p.read_text(encoding="utf-8")
            self.assertNotIn("acessibilidade.css", html, p.name)
            self.assertNotIn("acessibilidade.js", html, p.name)
            self.assertIn("data-a11y-botao hidden", html, p.name)


class EstruturaDoPainel(unittest.TestCase):

    def test_parciais_trazem_todos_os_controles(self):
        for nome in ("nav.html", "nav-en.html"):
            parcial = (ROOT / "partials" / nome).read_text(encoding="utf-8")
            for gancho in ('data-a11y-botao', 'data-a11y-painel', 'data-a11y-fechar',
                           'data-a11y-restaurar', 'role="dialog"', 'aria-modal="true"'):
                self.assertIn(gancho, parcial, (nome, gancho))
            for perfil in ("baixa-visao", "daltonismo", "tdah", "leitura"):
                self.assertIn(f'data-a11y-perfil="{perfil}"', parcial, (nome, perfil))
            for campo in ("fonte", "letras", "palavras", "linhas", "zoom"):
                self.assertIn(f'data-a11y-passo="{campo}:-1"', parcial, (nome, campo))
                self.assertIn(f'data-a11y-passo="{campo}:1"', parcial, (nome, campo))
                self.assertIn(f'data-a11y-valor="{campo}"', parcial, (nome, campo))
            for opcao in ("dislexia", "contraste", "cinza", "saturacao", "inverter",
                          "modoleitura", "cursor", "guia", "foco"):
                self.assertIn(f'data-a11y-opcao="{opcao}"', parcial, (nome, opcao))
            # Fase 2: linhas que o script esconde quando o recurso não
            # cabe na página (modo de leitura sem artigo, leitor sem
            # speechSynthesis) e o botão de ouvir a página.
            for gancho in ('data-a11y-leitura-linha', 'data-a11y-ler-linha',
                           'data-a11y-ler', 'data-a11y-ler-rotulo',
                           'data-a11y-ler-parar', 'class="a11y-dica"'):
                self.assertIn(gancho, parcial, (nome, gancho))
            # Fase 4: grupo de teclado e face, com o selo de
            # experimental, a explicação que precede a câmera e a
            # linha de mensagem de estado da face.
            for gancho in ('data-a11y-teclado', 'data-a11y-face',
                           'data-a11y-face-explica', 'data-a11y-face-confirmar',
                           'data-a11y-face-cancelar', 'data-a11y-face-msg',
                           'class="a11y-exp"', 'Experimental'):
                self.assertIn(gancho, parcial, (nome, gancho))
            # Opções são botões de alternância, não <input>: página
            # nenhuma ganha campo de formulário por causa do painel
            # (a de apoio, por exemplo, garante não ter <input> algum).
            bloco = parcial.split("data-a11y-painel", 1)[1]
            self.assertNotIn("<input", bloco, nome)
            self.assertNotIn("<form", bloco, nome)

    def test_botao_de_libras_so_no_partial_pt(self):
        pt = (ROOT / "partials" / "nav.html").read_text(encoding="utf-8")
        en = (ROOT / "partials" / "nav-en.html").read_text(encoding="utf-8")
        self.assertIn("data-a11y-libras", pt)
        self.assertIn('aria-label="Libras: abrir o tradutor VLibras"', pt)
        self.assertNotIn("data-a11y-libras", en)
        fonte = (ROOT / "scripts" / "sync_nav.py").read_text(encoding="utf-8")
        self.assertIn("garante_csp_vlibras", fonte)
        self.assertIn("ORIGENS_VLIBRAS", fonte)

    def test_css_fase_3(self):
        css = (DOCS / "acessibilidade.css").read_text(encoding="utf-8")
        for trecho in (".a11y-libras-botao", ".a11y-microfone",
                       "#vlibras-access-wrapper", 'data-ouvindo="true"',
                       '.a11y-libras-botao[aria-pressed="true"]'):
            self.assertIn(trecho, css, trecho)

    def test_sync_nav_versiona_e_insere_os_arquivos(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import sync_nav
        self.assertIn("acessibilidade.css", sync_nav.VERSIONADOS)
        self.assertIn("acessibilidade.js", sync_nav.VERSIONADOS)
        fonte = (ROOT / "scripts" / "sync_nav.py").read_text(encoding="utf-8")
        self.assertIn("garante_acessibilidade", fonte)

    def test_css_cobre_todos_os_ajustes(self):
        css = (DOCS / "acessibilidade.css").read_text(encoding="utf-8")
        for trecho in (
            ".a11y-botao", ".a11y-painel", "position:fixed",
            'html[data-a11y-letras="1"]', 'html[data-a11y-letras="3"]',
            'html[data-a11y-palavras="2"]', 'html[data-a11y-linhas="3"]',
            "html[data-a11y-dislexia]", "OpenDyslexic",
            "fonts/opendyslexic-400.woff2", "fonts/opendyslexic-700.woff2",
            'html[data-theme="light"][data-a11y-contraste="alto"]',
            'html[data-theme="dark"][data-a11y-contraste="alto"]',
            "html[data-a11y-cinza] body{filter:grayscale(1)}",
            "html[data-a11y-saturacao] body{filter:saturate(.35)}",
            "html[data-a11y-inverter] body{filter:invert(1)}",
            "#D9B54A", "#0E1210",
            # Fase 2: zoom do conteúdo, foco reforçado, cursor grande,
            # guia de leitura e modo de leitura guardado pelo :has.
            ".a11y-acao", ".a11y-dica", ".a11y-guia",
            'html[data-a11y-zoom="1"] main{zoom:1.1}',
            'html[data-a11y-zoom="5"] main{zoom:1.5}',
            'html[data-a11y-foco="forte"] :focus-visible',
            "url(cursor-seta.svg)", "url(cursor-mao.svg)",
            "html[data-a11y-leitura]:has(main > article)",
            "main > article .ouvir",
            "figure.embed iframe",
        ):
            self.assertIn(trecho, css, trecho)

    def test_cursores_grandes_auto_hospedados(self):
        for nome in ("cursor-seta.svg", "cursor-mao.svg"):
            arquivo = DOCS / nome
            self.assertTrue(arquivo.is_file(), nome)
            svg = arquivo.read_text(encoding="utf-8")
            self.assertIn("<svg", svg, nome)
            self.assertIn("<path", svg, nome)
            self.assertIn('viewBox="0 0 48 48"', svg, nome)

    def test_fonte_para_dislexia_registrada(self):
        for nome in ("opendyslexic-400.woff2", "opendyslexic-700.woff2"):
            self.assertTrue((DOCS / "fonts" / nome).is_file(), nome)
        licenca = (DOCS / "fonts" / "LICENSE.txt").read_text(encoding="utf-8")
        self.assertIn("opendyslexic", licenca.lower())

    def test_pagina_de_acessibilidade_descreve_o_painel(self):
        html = (DOCS / "acessibilidade" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="painel-t"', html)
        self.assertIn("painel de ajustes", html)
        # Fase 2 descrita sem prometer as fases seguintes.
        for trecho in ("modo de leitura", "Ouvir esta página",
                       "voz do próprio navegador", "narração gravada",
                       "zoom só do conteúdo", "guia de leitura",
                       "foco de teclado reforçado"):
            self.assertIn(trecho, html, trecho)
        # Fase 3 descrita: VLibras sob demanda e falar e preencher.
        for trecho in ("VLibras", "só é buscado no seu toque no botão",
                       "falar e preencher", "serviço do Google"):
            self.assertIn(trecho, html, trecho)

    def test_pagina_de_privacidade_descreve_o_vlibras(self):
        html = (DOCS / "privacidade" / "index.html").read_text(encoding="utf-8")
        for trecho in ("VLibras, só quando você pede", "cdn.jsdelivr.net",
                       "traducao2.vlibras.gov.br", "PostHog",
                       "reconhecimento de voz do seu navegador"):
            self.assertIn(trecho, html, trecho)


class Fase4TecladoEFace(unittest.TestCase):
    """Fase 4 do painel: teclado virtual próprio e navegação por face
    experimental, com o MediaPipe auto-hospedado em docs/face/ e a
    compilação de WebAssembly liberada na CSP só das páginas com
    painel. Os dois recursos são de sessão e nunca persistem ligados;
    o comportamento é travado pela bancada (cenários 10 a 14)."""

    def test_css_fase_4(self):
        css = (DOCS / "acessibilidade.css").read_text(encoding="utf-8")
        for trecho in (".a11y-exp", ".a11y-teclado", ".a11y-tecla",
                       ".a11y-tecla-espaco", ".a11y-teclado-dica",
                       ".a11y-face-barra", ".a11y-face-video",
                       ".a11y-face-parar", ".a11y-face-indicador",
                       "--a11y-dwell"):
            self.assertIn(trecho, css, trecho)

    def test_assets_da_face_auto_hospedados(self):
        base = DOCS / "face"
        for nome in ("vision_bundle.mjs", "face_landmarker.task",
                     "wasm/vision_wasm_internal.js",
                     "wasm/vision_wasm_internal.wasm",
                     "wasm/vision_wasm_nosimd_internal.js",
                     "wasm/vision_wasm_nosimd_internal.wasm"):
            arquivo = base / nome
            self.assertTrue(arquivo.is_file(), nome)
            self.assertGreater(arquivo.stat().st_size, 1000, nome)
        bundle = (base / "vision_bundle.mjs").read_text(encoding="utf-8")
        self.assertIn("FaceLandmarker", bundle)
        # Auto-hospedado de verdade: o pacote não aponta para CDN
        # nenhuma; quem resolve os arquivos é o endereço do site.
        self.assertNotIn("cdn.jsdelivr.net", bundle)
        self.assertNotIn("storage.googleapis.com", bundle)
        licenca = (base / "LICENSE.txt").read_text(encoding="utf-8")
        self.assertIn("Apache License", licenca)
        self.assertIn("mediapipe", licenca.lower())
        self.assertIn("tasks-vision", licenca.lower())

    def _script_src(self, html):
        m = re.search(r'Content-Security-Policy" content="([^"]*)"', html)
        self.assertIsNotNone(m)
        for diretiva in m.group(1).split(";"):
            partes = diretiva.split()
            if partes and partes[0] == "script-src":
                return partes[1:]
        self.fail("página sem script-src")

    def test_csp_libera_wasm_so_nas_paginas_com_painel(self):
        n = 0
        for rel, html in paginas():
            n += 1
            self.assertIn("'wasm-unsafe-eval'", self._script_src(html), rel)
            # O token não é o 'unsafe-eval': eval() segue proibido.
            self.assertNotIn("'unsafe-eval'", self._script_src(html), rel)
        self.assertGreater(n, 500)
        for p in sorted(DOCS.rglob("*.html")):
            rel = p.relative_to(DOCS).as_posix()
            # /links/ não entra nesta metade: sem o painel no corpo,
            # mas a CSP dela segue a regra geral do sync_nav.
            if rel == "links/index.html":
                continue
            if rel in FORA or rel.startswith("radar/"):
                html = p.read_text(encoding="utf-8")
                self.assertNotIn("'wasm-unsafe-eval'",
                                 self._script_src(html), rel)

    def test_garante_csp_face(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import sync_nav
        base = ('<html><head><meta http-equiv="Content-Security-Policy" '
                'content="default-src \'self\'; script-src \'self\' '
                '\'sha256-abc=\'"></head><body></body></html>')
        uma = sync_nav.garante_csp_face(base, "index.html")
        self.assertIn("script-src 'self' 'sha256-abc=' 'wasm-unsafe-eval'",
                      uma)
        self.assertEqual(sync_nav.garante_csp_face(uma, "index.html"), uma)
        self.assertEqual(
            sync_nav.garante_csp_face(base, "radar/index.html"), base)

    def test_pagina_de_acessibilidade_descreve_a_fase_4(self):
        html = (DOCS / "acessibilidade" / "index.html").read_text(encoding="utf-8")
        for trecho in ("teclado virtual", "navegação por face",
                       "experimental", "nenhuma imagem sai do navegador",
                       "nunca nascem ligados"):
            self.assertIn(trecho, html, trecho)

    def test_pagina_de_privacidade_descreve_a_face(self):
        html = (DOCS / "privacidade" / "index.html").read_text(encoding="utf-8")
        for trecho in ("Navegação por face, só quando você pede",
                       "MediaPipe", "Apache 2.0",
                       "nenhuma imagem é enviada a servidor algum"):
            self.assertIn(trecho, html, trecho)



class RebobinadorSemSobreposicao(unittest.TestCase):
    """Rebobinador: a linha do tempo (.fita-outer) é fixa na borda
    inferior em largura total, e os botões flutuantes ficavam por cima
    dos pontos finais e do rótulo do mês (reportado por Leandro em
    21/12/2026). O sync_nav injeta só nessa página o bloco que sobe os
    botões e o painel a altura da faixa (--fita-h da página: 92px, e
    84px até 560px) mais a folga de 1rem/5rem das outras páginas.
    Não há versão em inglês do Rebobinador: o gatilho do sync é a
    marca da fita, não o idioma, então uma versão EN futura com a
    mesma fita é coberta pelo mesmo mecanismo (travado no teste do
    garante_fita, que não depende do caminho da página)."""

    def test_pagina_do_rebobinador_tem_o_bloco_da_fita(self):
        html = (DOCS / "rebobinar.html").read_text(encoding="utf-8")
        self.assertIn('class="fita-outer"', html)
        self.assertIn("<!-- fita:start -->", html)
        self.assertIn('<style id="a11y-fita">', html)
        self.assertIn("html .a11y-botao, html .a11y-libras-botao", html)
        self.assertIn("bottom: calc(var(--fita-h, 92px) + 1rem", html)
        self.assertIn("html .a11y-painel", html)
        self.assertIn("bottom: calc(var(--fita-h, 92px) + 5rem", html)
        self.assertIn("max-height: calc(100dvh - var(--fita-h, 92px)"
                      " - 6.5rem)", html)
        # Fase 4: o teclado virtual e a barra da face, também fixos na
        # borda inferior, sobem pela mesma regra.
        self.assertIn("html .a11y-teclado, html .a11y-face-barra", html)

    def test_altura_de_reserva_bate_com_a_fita_da_pagina(self):
        # O 92px de reserva da regra é o --fita-h do :root da página:
        # se a faixa mudar de altura, os dois têm que mudar juntos.
        html = (DOCS / "rebobinar.html").read_text(encoding="utf-8")
        m = re.search(r"--fita-h:\s*(\d+)px", html)
        self.assertIsNotNone(m)
        self.assertIn(f"var(--fita-h, {m.group(1)}px)", html)

    def test_nenhuma_outra_pagina_tem_o_bloco(self):
        com_fita = []
        for p in sorted(DOCS.rglob("*.html")):
            rel = p.relative_to(DOCS).as_posix()
            html = p.read_text(encoding="utf-8")
            if 'class="fita-outer"' in html:
                com_fita.append(rel)
            if rel == "rebobinar.html":
                continue
            self.assertNotIn("a11y-fita", html, rel)
            self.assertNotIn("fita:start", html, rel)
        # Hoje só o Rebobinador PT tem a linha do tempo; a versão EN
        # não existe. Se nascer outra página com a fita, ela entra
        # aqui e o teste do bloco passa a valer para ela também.
        self.assertEqual(com_fita, ["rebobinar.html"])

    def test_garante_fita_so_age_onde_ha_fita(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import sync_nav
        base = ('<html><head><link rel="stylesheet" href="tema.css" />'
                "</head><body>{}</body></html>")
        com = base.format('<div class="fita-outer"></div>')
        sem = base.format("<p>conteúdo</p>")
        self.assertEqual(sync_nav.garante_fita(sem, "en/exemplo.html"), sem)
        uma = sync_nav.garante_fita(com, "en/rebobinar.html")
        self.assertIn('<style id="a11y-fita">', uma)
        # Antes do tema.css: o tema vem depois de todo <style> de
        # página (invariante do tests/test_tema.py).
        self.assertLess(uma.index("a11y-fita"), uma.index("tema.css"))
        self.assertEqual(sync_nav.garante_fita(uma, "en/rebobinar.html"), uma)


class BancadaDoPainel(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"),
                         "node não disponível para a bancada do painel")
    def test_bancada_do_painel(self):
        # Bancada executável (tests/painel_harness.js): monta o painel
        # num DOM mínimo, carrega o docs/acessibilidade.js de verdade e
        # exercita abrir, fechar, prender o foco, aplicar, persistir e
        # restaurar. Trava o comportamento, não só a presença do código.
        bancada = ROOT / "tests" / "painel_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "acessibilidade.js")],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
