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
        # O bloco virou CodeBlock (Mapa 2, item opcional): o <pre> ganhou
        # a classe do padrão na frente, sem perder o que a auditoria de
        # 19/12/2026 travou — focável pelo teclado, região nomeada.
        self.assertIn('<pre class="codeblock-pre snip" tabindex="0" role="region" '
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
        # O embed deixou de ser limitação em 19/12/2026, e o teste com
        # leitor de tela real foi feito no mesmo dia: saiu da lista de
        # limitações e virou registro na seção de auditoria.
        self.assertNotIn("Gráfico incorporado em outro site", corpo)
        limites = corpo.split('id="limites-t"')[1].split("</section>")[0]
        self.assertNotIn("leitor de tela", limites)
        self.assertIn("VoiceOver", corpo)
        self.assertIn("Nenhuma divergência", corpo)
        self.assertIn("19 de dezembro de 2026", corpo)


def _norm_nome(s: str) -> str:
    """Normaliza para comparar nome acessível e texto visível (WCAG 2.5.3):
    sem acento, minúsculas, só letras e dígitos separados por espaço."""
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _luminancia(hexcor: str) -> float:
    hexcor = hexcor.lstrip("#")
    r, g, b = (int(hexcor[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contraste(fg: str, bg: str) -> float:
    l1, l2 = _luminancia(fg), _luminancia(bg)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


class TestAccessMonitor20261219(unittest.TestCase):
    """Correções da medição do AccessMonitor de 19/12/2026 (20 páginas):
    nome acessível com o texto visível, elementos obsoletos, foco, contraste
    dos selos da home e da 404, botão de submeter, caption em tempo de
    execução, links em nav, contentinfo e dl."""

    def test_nome_acessivel_contem_o_texto_visivel_no_site_todo(self):
        from html.parser import HTMLParser

        class Varredura(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.pilha = []
                self.falhas = []
                self.ocultos = 0

            def handle_starttag(self, tag, attrs):
                d = dict(attrs)
                oculto = (self.ocultos > 0 or d.get("aria-hidden") == "true"
                          or "hidden" in d)
                if oculto:
                    self.ocultos += 1
                self.pilha.append([tag, d, [], oculto])

            def handle_data(self, data):
                for el in self.pilha:
                    el[2].append(data)

            def handle_endtag(self, tag):
                idx = None
                for i in range(len(self.pilha) - 1, -1, -1):
                    if self.pilha[i][0] == tag:
                        idx = i
                        break
                if idx is None:
                    return
                el = self.pilha[idx]
                del self.pilha[idx:]
                if el[3]:
                    self.ocultos -= 1
                t, d, partes, oculto = el
                if t in ("a", "button") and not oculto:
                    rotulo = d.get("aria-label")
                    if rotulo is not None:
                        vis = _norm_nome("".join(partes))
                        if vis and vis not in _norm_nome(rotulo):
                            self.falhas.append(
                                (t, "".join(partes).strip()[:40], rotulo[:70]))

        falhas = []
        for pagina in sorted(DOCS.rglob("*.html")):
            v = Varredura()
            v.feed(pagina.read_text(encoding="utf-8"))
            for f in v.falhas:
                falhas.append((str(pagina.relative_to(DOCS)),) + f)
        self.assertEqual(falhas, [])

    def test_sem_elemento_obsoleto_b_no_site(self):
        # A tag obsoleta é escrita por partes para a asserção não se
        # confundir com o <strong> que a substituiu no site todo.
        abre = "<" + "b>"
        fecha = "<" + "/b>"
        for alvo in sorted(DOCS.rglob("*.html")) + sorted(DOCS.glob("*.js")):
            texto = alvo.read_text(encoding="utf-8")
            self.assertNotIn(abre, texto, str(alvo))
            self.assertNotIn(fecha, texto, str(alvo))

    def test_nenhum_script_remove_o_foco(self):
        # A medição apontou "JavaScript que remove o foco" em páginas com o
        # embed; não há blur nem onfocus em nenhum script ou página do site.
        for alvo in sorted(DOCS.glob("*.js")) + sorted(DOCS.rglob("*.html")):
            texto = alvo.read_text(encoding="utf-8")
            self.assertNotIn(".blur(", texto, str(alvo))
            self.assertNotIn("onfocus", texto, str(alvo))

    def test_selos_de_variacao_da_home_acima_de_4_5(self):
        home = ler("index.html")
        claro = re.search(r'html:root\[data-theme\]\{(.*?)\}', home, re.S).group(1)
        escuro = re.search(
            r'html:root\[data-theme="dark"\]\{(.*?)\}', home, re.S).group(1)
        sobe_c = re.search(r"--sobe:(#[0-9a-fA-F]+)", claro).group(1)
        cai_c = re.search(r"--cai:(#[0-9a-fA-F]+)", claro).group(1)
        sobe_e = re.search(r"--sobe:(#[0-9a-fA-F]+)", escuro).group(1)
        cai_e = re.search(r"--cai:(#[0-9a-fA-F]+)", escuro).group(1)
        # Fundo claro: a superfície branca dos cartões; escuro: o fundo do site.
        self.assertGreaterEqual(_contraste(sobe_c, "#ffffff"), 4.5)
        self.assertGreaterEqual(_contraste(cai_c, "#ffffff"), 4.5)
        self.assertGreaterEqual(_contraste(sobe_e, "#0e1210"), 4.5)
        self.assertGreaterEqual(_contraste(cai_e, "#0e1210"), 4.5)
        # A cor nunca é o único código: seta e sinal acompanham o número.
        self.assertIn("▲", home)
        self.assertIn("▼", home)
        self.assertIn("■", home)

    def test_404_botao_principal_acima_de_4_5(self):
        pagina = ler("404.html")
        m = re.search(
            r"\.e404-acoes a:first-child\{background:linear-gradient\(180deg,"
            r"(#[0-9a-fA-F]+),(#[0-9a-fA-F]+)\)", pagina)
        self.assertIsNotNone(m)
        for parada in m.groups():
            self.assertGreaterEqual(_contraste("#ffffff", parada), 4.5)

    def test_formularios_com_botao_de_submeter(self):
        sim = ler("simulador-cdi/index.html")
        form_sim = sim.split('<form id="form-sim"')[1].split("</form>")[0]
        self.assertIn('<button type="submit">Simular</button>', form_sim)
        comp = ler("comparador/index.html")
        form_comp = comp.split('<form id="form-comp"')[1].split("</form>")[0]
        self.assertIn('<button type="submit">Comparar</button>', form_comp)

    def test_simulador_da_nome_a_tabela_gerada_em_execucao(self):
        js = ler("simulador-cdi.js")
        self.assertIn('el("caption", "Memória de cálculo da simulação', js)

    def test_noticia_links_de_continuar_dentro_de_nav(self):
        for slug in ("rpm-dezembro-2026-ipca-acima-do-teto-em-2027",
                     "paf-2027-divida-federal-11-5-trilhoes",
                     "lci-lca-imposto-de-renda-5-por-cento"):
            pagina = ler(f"noticias/{slug}/index.html")
            self.assertIn('<h2 id="continuar-conta">Para continuar a conta</h2>',
                          pagina)
            bloco = pagina.split('<nav aria-labelledby="continuar-conta">')[1]
            bloco = bloco.split("</nav>")[0]
            self.assertIn('class="pill"', bloco)

    def test_en_rodape_fora_do_main(self):
        for rel in ("en/index.html", "en/indicadores/cdi/index.html"):
            pagina = ler(rel)
            self.assertLess(pagina.index("</main>"), pagina.index("<footer>"))

    def test_sobre_dt_dd_filhos_diretos_do_dl(self):
        sobre = ler("sobre/index.html")
        self.assertNotIn("<dl>\n<div>", sobre)
        self.assertNotIn("<dl><div", sobre)
        self.assertIn('<dl class="total">', sobre)
        # O layout de duas colunas do recibo virou grade do próprio dl.
        self.assertIn(".recibo dl{margin:0;display:grid", sobre)


class TestAccessMonitorRestos20261219(unittest.TestCase):
    """Restos da remedição do AccessMonitor de 19/12/2026, depois do
    PR #195: os padrões que os contratos daquele PR não enxergavam.
    Medição e remedição em observatorio-linkedin/acessibilidade/."""

    def test_instagram_sem_abreviacao_no_rotulo_visivel(self):
        # O botão de compartilhar no Instagram mostrava "Insta" com
        # aria-label "Compartilhar no Instagram". A varredura do PR #195
        # usa contenção de substring ("insta" está dentro de "instagram")
        # e não via o problema; a regra 2.5.3 comparada por palavra via.
        # O rótulo visível virou o nome inteiro da rede.
        fonte = (ROOT / "scripts" / "build_noticias.py").read_text(encoding="utf-8")
        self.assertIn("<span>Instagram</span>", fonte)
        self.assertNotIn("<span>Insta</span>", fonte)
        for pagina in sorted((DOCS / "noticias").glob("*/index.html")):
            texto = pagina.read_text(encoding="utf-8")
            self.assertNotIn("<span>Insta</span>", texto, str(pagina))
            if 'aria-label="Compartilhar no Instagram"' in texto:
                self.assertIn("<span>Instagram</span>", texto, str(pagina))

    def test_nome_acessivel_contem_o_texto_visivel_por_palavra(self):
        # Versão por palavra da varredura do PR #195, só nas notícias:
        # cada palavra do texto visível de um link ou botão com aria-label
        # precisa ser uma palavra inteira do nome acessível.
        from html.parser import HTMLParser

        class Varredura(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.pilha = []
                self.falhas = []
                self.ocultos = 0

            def handle_starttag(self, tag, attrs):
                d = dict(attrs)
                oculto = (self.ocultos > 0 or d.get("aria-hidden") == "true"
                          or "hidden" in d)
                if oculto:
                    self.ocultos += 1
                self.pilha.append([tag, d, [], oculto])

            def handle_data(self, data):
                for el in self.pilha:
                    el[2].append(data)

            def handle_endtag(self, tag):
                idx = None
                for i in range(len(self.pilha) - 1, -1, -1):
                    if self.pilha[i][0] == tag:
                        idx = i
                        break
                if idx is None:
                    return
                el = self.pilha[idx]
                del self.pilha[idx:]
                if el[3]:
                    self.ocultos -= 1
                t, d, partes, oculto = el
                if t in ("a", "button") and not oculto:
                    rotulo = d.get("aria-label")
                    if rotulo is not None:
                        vis = _norm_nome("".join(partes)).split()
                        nome = set(_norm_nome(rotulo).split())
                        faltando = [p for p in vis if p not in nome]
                        if faltando:
                            self.falhas.append(
                                (t, "".join(partes).strip()[:40], rotulo[:70]))

        falhas = []
        for pagina in sorted((DOCS / "noticias").rglob("*.html")):
            v = Varredura()
            v.feed(pagina.read_text(encoding="utf-8"))
            for f in v.falhas:
                falhas.append((str(pagina.relative_to(DOCS)),) + f)
        self.assertEqual(falhas, [])

    def test_continuar_eh_lista_dentro_do_nav(self):
        # O PR #195 envolveu as pílulas em <nav>, mas elas seguiram irmãs
        # adjacentes dentro de um <p> e a remedição manteve 1 caso na
        # notícia do RPM. O agrupamento vira lista dentro do nav.
        for slug in ("rpm-dezembro-2026-ipca-acima-do-teto-em-2027",
                     "paf-2027-divida-federal-11-5-trilhoes",
                     "lci-lca-imposto-de-renda-5-por-cento",
                     "ipc-s-dezembro-2026-conta-de-luz"):
            pagina = ler(f"noticias/{slug}/index.html")
            bloco = pagina.split('<nav aria-labelledby="continuar-conta">')[1]
            bloco = bloco.split("</nav>")[0]
            self.assertIn('<ul class="continuar-lista">', bloco, slug)
            self.assertIn('<li><a class="pill"', bloco, slug)
            self.assertNotIn("<p>", bloco, slug)

    def test_js_nao_cria_elemento_obsoleto_em_execucao(self):
        # A varredura do PR #195 procurava a tag literal nos arquivos; o
        # elemento obsoleto do simulador e do comparador nasce em tempo de
        # execução, via createElement no helper el(). O contrato cobre a
        # fábrica de elementos, não só o texto literal.
        for alvo in sorted(DOCS.glob("*.js")):
            texto = alvo.read_text(encoding="utf-8")
            self.assertNotIn('el("b"', texto, str(alvo))
            self.assertNotIn("el('b'", texto, str(alvo))
            self.assertNotIn('createElement("b")', texto, str(alvo))
            self.assertNotIn("createElement('b')", texto, str(alvo))
        self.assertIn('el("strong", C.br(res.resultado[k].pct, 2) + "%")',
                      ler("comparador.js"))
        self.assertIn('el("strong", reais(final))', ler("simulador-cdi.js"))

    def test_retransmissora_campo_oculto_tambem_desabilitado(self):
        # Os campos de mês do período personalizado ficam numa linha
        # display:none até a pessoa escolher "Personalizado". Parte dos
        # avaliadores só olha o estilo do próprio campo, conta o input
        # escondido como focável e aponta "JavaScript que remove o foco"
        # (2 casos na retransmissora). Desabilitado, nenhum avaliador o
        # conta como focável, e a ordem de tabulação real não muda.
        pagina = ler("retransmissora.html")
        self.assertIn('<input type="month" id="de" disabled', pagina)
        self.assertIn('<input type="month" id="ate" disabled', pagina)
        self.assertIn('$("de").disabled = $("ate").disabled = '
                      'st.periodo !== "custom";', pagina)

    def test_selic_deltas_legiveis_no_cartao_escuro(self):
        # O cartão da Selic na home é sempre escuro (gradiente), nos dois
        # temas, mas as cores de variação (--sobe/--cai/--igual) trocam
        # com o tema da página: no tema claro, os valores pensados para
        # fundo claro ficavam sobre o cartão escuro (medido: 2,12:1 no
        # delta estável, 2,29:1 no de alta e 1,81:1 no de baixa). O PR
        # #195 mediu as variáveis contra branco e contra o fundo do tema
        # escuro, nunca contra o cartão. Aqui o fundo é a parada mais
        # clara do gradiente composta sobre branco, #353836, e o fundo
        # sólido da variante sem transparência, #0e1210.
        home = ler("index.html")
        for classe, cor in (("up", "#5fd49b"), ("down", "#ff8a80"),
                            ("flat", "#b9bcb4")):
            regra = (r"#selic \.stat-delta\." + classe + r"\{color:"
                     + cor + r"\}")
            self.assertRegex(home, regra)
            self.assertGreaterEqual(_contraste(cor, "#353836"), 4.5, classe)
            self.assertGreaterEqual(_contraste(cor, "#0e1210"), 4.5, classe)


class TestAccessMonitorFinal20261219(unittest.TestCase):
    """Rodada final da remedição de 19/12/2026, depois do PR #196: o
    foco marcado nos dois elementos do gráfico incorporado e os nomes
    dos botões de reação (estes, corrigidos no componente e travados
    pela bancada de tests/reacoes_harness.js, invocada de
    tests/test_noticias.py)."""

    def test_embed_sem_nenhuma_api_de_foco(self):
        # A remedição seguiu marcando "JavaScript que remove o foco"
        # (F55) nos únicos dois elementos focáveis do embed, o link da
        # plaquinha e o <summary> da tabela, em todas as páginas com o
        # gráfico. A investigação desta rodada (corpo do PR) leu o
        # código do teste do avaliador e rodou o embed num navegador
        # de verdade: o script do embed não chama nenhuma API de foco,
        # nenhum dos dois elementos tem handler, e o foco fica preso
        # nos dois, no embed solto e dentro do iframe das páginas de
        # série. O que o avaliador lê como "não manteve o foco" é o
        # activeElement do documento principal, que para qualquer
        # elemento dentro de iframe é o próprio <iframe>. Este
        # contrato fixa a metade que é do site: nenhuma API de foco
        # entra no embed, e os dois elementos seguem sem handler.
        embed = ler("embed.html")
        for proibido in (".blur(", ".focus(", "onfocus", "activeElement",
                         "tabindex"):
            self.assertNotIn(proibido, embed)
        self.assertIn(
            '<a class="plaq" id="plaq" '
            'href="https://observatoriodetaxas.tec.br" target="_blank" '
            'rel="noopener noreferrer">', embed)
        self.assertIn("<summary>Ver os dados em tabela</summary>", embed)


if __name__ == "__main__":
    unittest.main()
