#!/usr/bin/env python3
"""Replica o header de navegação e o rodapé em todas as páginas de docs/.

Rodapé: `partials/rodape.html`, inserido no fim do <footer> de cada página
(marcadores `rodape:start` e `rodape:end`). O texto de procedência da página
fica acima dele. O header ganha também `estrelas.js` (contador do GitHub).
A versão linkada no rodapé ({{VERSAO}}) vem do CITATION.cff, a fonte única
que o PR companheiro de cada release já atualiza: bumpou lá, o próximo
sync_nav (pipeline do PR ou coleta de hora em hora) troca o rodapé inteiro.

O bloco canônico é `partials/nav.html`, na raiz do repositório — fora de
docs/ de propósito, porque docs/ é o que o GitHub Pages serve.

O header é HTML estático dentro de cada página, nunca injetado por
JavaScript: crawler de LLM em geral não executa JS, e ser legível por
máquina é estratégia central deste site.

Por página, o script ajusta:
  - o prefixo relativo dos links ("", "../", "../../"), conforme a
    profundidade, para funcionar no Pages e também via file://;
  - o item ativo, via aria-current="page";
  - a classe `tema-radar` no <body> das páginas do Radar;
  - o <link> para nav.css, inserido antes de </head> se faltar.

É idempotente: rodar duas vezes não muda nada. Rode sempre depois dos
geradores (build_pages.py, build_correcao.py), que reescrevem as páginas
de reajuste e correção do zero.

    python scripts/sync_nav.py            # aplica
    python scripts/sync_nav.py --conferir # só reporta, não escreve (CI)

PÁGINA NOVA: basta ter os marcadores `nav:start` e `nav:end` no corpo, ou
nenhum — o script insere sozinho, depois do skip link. Depois é só rodar.
"""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
PARTIAL = RAIZ / "partials" / "nav.html"
PARTIAL_RODAPE = RAIZ / "partials" / "rodape.html"
PARTIAL_EN = RAIZ / "partials" / "nav-en.html"
PARTIAL_RODAPE_EN = RAIZ / "partials" / "rodape-en.html"
BASE_URL = "https://observatoriodetaxas.tec.br"

import sys as _sys
_sys.path.insert(0, str(RAIZ / "scripts"))
from nucleo_en import caminhos_nucleo, par_en, par_pt  # noqa: E402


def _slugs_series() -> list[str]:
    texto = (RAIZ / "scripts" / "build_indicadores.py").read_text(encoding="utf-8")
    return re.findall(r'slug="([a-z0-9-]+)"', texto)


NUCLEO = set(caminhos_nucleo(_slugs_series()))

INICIO = "<!-- nav:start -->"
FIM = "<!-- nav:end -->"
NOTA = ("<!-- Header replicado de partials/nav.html por scripts/sync_nav.py. "
        "Não edite aqui: edite o partial e rode o script. -->")
RODAPE_INICIO = "<!-- rodape:start -->"
RODAPE_FIM = "<!-- rodape:end -->"
NOTA_RODAPE = ("<!-- Rodapé replicado de partials/rodape.html por scripts/sync_nav.py. "
               "Não edite aqui: edite o partial e rode o script. -->")
SCRIPT_ESTRELAS = "estrelas.js"
SCRIPT_NAV = "nav.js"   # menu compacto do header (botão Menu), mesma origem
SCRIPT_BUSCA = "busca.js"   # busca global (paleta de comando), mesma origem
SCRIPT_TOAST = "toast.js"   # Toast do Refy (Mapa 2, item 7), mesma origem
CSS_TOAST = "toast.css"     # folha do Toast, mesma origem

# Ficam de fora, e por motivo — não por esquecimento.
IGNORADAS = {
    "embed.html":
        "payload de iframe; o header vazaria para o site de terceiros",
    "embed-correcao.html":
        "payload de iframe; o header vazaria para o site de terceiros",
    "embed-indice.html":
        "payload de iframe; o header vazaria para o site de terceiros",
    "admin/index.html":
        "redirecionamento para a admin privada; sem nav nem rodapé",
}

# Sincronizadas, mas sem o chrome do site, e por motivo: recebem as
# garantias de <head> (tema, ícones, CSP, folhas dos componentes),
# mas não o bloco do cabeçalho nem o bloco de links do rodapé. Os
# marcadores das duas regiões ficam vazios nessas páginas.
SEM_CHROME = {
    "links/index.html":
        "página de bio (/links/): página limpa, só com o bloco "
        "próprio dela e os cartões de destino, sem o menu do "
        "cabeçalho nem os links do rodapé (pedido do dono em "
        "02/01/2027)",
}


def chave_ativa(rel: str) -> str | None:
    """Qual item do menu representa esta página. None = nenhum."""
    if rel.startswith("en/"):
        resto = rel[3:]
        if resto in ("", "index.html"):
            return "painel"
        if resto.startswith("indicadores/"):
            return "indicadores"
        if resto.startswith(("reajuste/", "correcao/", "comparador/", "simulador-cdi/")):
            return "calculadoras"
        if resto.startswith("focus/"):
            return "focus"
        if resto.startswith("dados/"):
            return "dados"
        if resto.startswith("mcp/"):
            return "mcp"
        return None
    if rel == "index.html":
        return "painel"
    if rel.startswith("noticias/"):
        return "noticias"
    if rel.startswith(("calculadoras/", "comparador-renda-fixa/", "darf-em-atraso/",
                       "emprestimos-e-financiamentos/", "preco-medio/",
                       "reajuste/", "correcao/", "comparador/", "simulador-cdi/")):
        return "calculadoras"
    if rel.startswith("taxas-de-juros/"):
        return "juros"
    if rel.startswith("combustiveis/"):
        return "combustiveis"
    if rel.startswith("indicadores/"):
        return "indicadores"
    # radar/**, mudancas/, rebobinar.html e var.html: sem item próprio no
    # menu. O Radar saiu do menu enquanto o coletor não está no ar;
    # /mudancas/ é alcançada pelo carimbo da capa; Rebobinador e VAR saíram
    # do menu no estudo de navegação de 28/12/2026 e seguem no bloco Explore
    # da home e no rodapé. Sem item, sem aria-current — mentir seria pior.
    return None


def corpo_do_partial(caminho: Path = PARTIAL) -> str:
    bruto = caminho.read_text(encoding="utf-8")
    # O comentário de cabeçalho do partial explica o processo para quem edita
    # o repositório; não precisa viajar para dentro de 528 páginas.
    sem_comentario = re.sub(r"^\s*<!--.*?-->\s*", "", bruto, count=1, flags=re.S)
    return sem_comentario.strip()


def bloco(corpo: str, prefixo: str, ativo: str | None, lang_href: str = "") -> str:
    # O instante da última conferência NÃO entra no HTML: replicado em
    # todas as páginas, ele mudava a cada coleta e cada snapshot criava
    # versão nova de quase todo o site no histórico Git. O header leva só
    # o endereço do meta.json (data-meta-url, via {{P}}) e o nav.js lê o
    # conferido_em de lá no navegador para o aviso de coleta velha.
    html = corpo.replace("{{P}}", prefixo).replace("{{LANG_HREF}}", lang_href)
    if ativo:
        alvo = f'data-nav="{ativo}"'
        if alvo not in html:
            raise SystemExit(f"item '{ativo}' não existe no partial")
        html = html.replace(alvo, f'{alvo} aria-current="page"', 1)
    return f"{INICIO}\n{NOTA}\n{html}\n{FIM}"


def garante_marcadores(html: str, rel: str) -> str:
    """Cria o par de marcadores na primeira vez, no lugar certo da página."""
    if INICIO in html and FIM in html:
        return html

    vazio = f"{INICIO}\n{FIM}"

    # 1. Páginas que já tinham uma barra de topo própria: o header global
    #    toma o lugar dela. Deixar as duas seria navegação em dobro.
    for classe in ("top", "topo"):
        padrao = re.compile(
            rf'[ \t]*<header class="{classe}">.*?</header>\n?', re.S)
        if padrao.search(html):
            return padrao.sub(vazio + "\n", html, count=1)

    # 2. Logo depois do skip link, que permanece o primeiro focável.
    skip = re.compile(r'(<a class="(?:skip-link|pular)"[^>]*>.*?</a>)', re.S)
    if skip.search(html):
        return skip.sub(r"\1\n" + vazio, html, count=1)

    # 3. Último recurso: abertura do <body>.
    corpo = re.compile(r"(<body[^>]*>)")
    if corpo.search(html):
        return corpo.sub(r"\1\n" + vazio, html, count=1)

    raise SystemExit(f"não achei onde colocar o nav em {rel}")


def garante_css(html: str, prefixo: str) -> str:
    if "nav.css" in html:
        return html
    link = f'  <link rel="stylesheet" href="{prefixo}nav.css" />\n'
    if "</head>" not in html:
        raise SystemExit("página sem </head>")
    return html.replace("</head>", link + "</head>", 1)


def garante_script_estrelas(html: str, prefixo: str) -> str:
    """Script externo do contador de estrelas (mesma origem: script-src 'self')."""
    if SCRIPT_ESTRELAS in html:
        return html
    tag = f'  <script src="{prefixo}{SCRIPT_ESTRELAS}" defer></script>\n'
    if "</head>" not in html:
        raise SystemExit("página sem </head>")
    return html.replace("</head>", tag + "</head>", 1)


def garante_script_nav(html: str, prefixo: str) -> str:
    """Script do menu compacto. Sem ele, o header continua usável: os links
    descem para uma segunda linha em vez de ficarem atrás do botão."""
    if re.search(r'src="(?:\.\./)*nav\.js', html):
        return html
    tag = f'  <script src="{prefixo}{SCRIPT_NAV}" defer></script>\n'
    if "</head>" not in html:
        raise SystemExit("página sem </head>")
    return html.replace("</head>", tag + "</head>", 1)


def garante_script_busca(html: str, prefixo: str) -> str:
    """Script da busca global (paleta de comando). Sem ele, o botão da
    lupa continua escondido e a paleta nunca abre: o header segue
    usável, como sem o script do menu."""
    if re.search(r'src="(?:\.\./)*busca\.js', html):
        return html
    tag = f'  <script src="{prefixo}{SCRIPT_BUSCA}" defer></script>\n'
    if "</head>" not in html:
        raise SystemExit("página sem </head>")
    return html.replace("</head>", tag + "</head>", 1)


def garante_toast(html: str, prefixo: str) -> str:
    """Folha e script do Toast (docs/toast.css + docs/toast.js).

    A região do aviso mora nos partials de navegação, ao lado do painel
    de acessibilidade; estes dois arquivos dão a forma e o comportamento.
    Sem eles, a região fica vazia e invisível, e as ações de cópia
    mantêm as confirmações locais que já tinham. Idempotente: cada
    arquivo entra uma vez só, antes do </head>."""
    if "</head>" not in html:
        raise SystemExit("página sem </head>")
    tags = ""
    if CSS_TOAST not in html:
        tags += f'  <link rel="stylesheet" href="{prefixo}{CSS_TOAST}" />\n'
    if SCRIPT_TOAST not in html:
        tags += f'  <script src="{prefixo}{SCRIPT_TOAST}" defer></script>\n'
    if not tags:
        return html
    return html.replace("</head>", tags + "</head>", 1)


def garante_marcadores_rodape(html: str, rel: str) -> str:
    """Primeira vez: o par de marcadores entra no fim do último <footer>.

    Se o conteúdo do <footer> está dentro de um <div class="wrap"> (landing,
    Radar), o bloco entra no fim desse div, para herdar a largura e o recuo."""
    if RODAPE_INICIO in html and RODAPE_FIM in html:
        return html
    pos = html.rfind("</footer>")
    if pos < 0:
        raise SystemExit(f"{rel} sem <footer>: crie um antes de sincronizar")
    abre = html.rfind("<footer", 0, pos)
    miolo = html[abre:pos]
    fecha_wrap = re.search(r"</div>\s*$", miolo)
    if '<div class="wrap">' in miolo and fecha_wrap:
        pos = abre + fecha_wrap.start()
    return html[:pos] + f"{RODAPE_INICIO}\n{RODAPE_FIM}\n" + html[pos:]


def versao_release() -> str:
    """Versão atual, do CITATION.cff (fonte única, atualizada no PR
    companheiro de cada release). Sem ela o rodapé mentiria, então falha."""
    texto = (RAIZ / "CITATION.cff").read_text(encoding="utf-8")
    m = re.search(r'^version:\s*"?([0-9]+\.[0-9]+\.[0-9]+)"?\s*$', texto, re.M)
    if not m:
        raise SystemExit("CITATION.cff sem version válida para o rodapé")
    return m.group(1)


def bloco_rodape(corpo: str, prefixo: str, ano: int,
                 versao: str | None = None) -> str:
    html = (corpo.replace("{{P}}", prefixo).replace("{{ANO}}", str(ano))
            .replace("{{VERSAO}}", versao or versao_release()))
    return f"{RODAPE_INICIO}\n{NOTA_RODAPE}\n{html}\n{RODAPE_FIM}"


def garante_tema(html: str, rel: str) -> str:
    """Páginas do Radar carregam a paleta do Radar no mesmo header."""
    if not rel.startswith("radar/"):
        return html
    m = re.search(r"<body([^>]*)>", html)
    if not m:
        raise SystemExit(f"{rel} sem <body>")
    atributos = m.group(1)
    if "tema-radar" in atributos:
        return html
    if 'class="' in atributos:
        novo = atributos.replace('class="', 'class="tema-radar ', 1)
    else:
        novo = atributos + ' class="tema-radar"'
    return html[:m.start()] + f"<body{novo}>" + html[m.end():]


# Tema claro/escuro do site (docs/tema.css + docs/tema.js + tokens do Refy).
# O Radar fica de fora: tem paleta própria (tema-radar) e não está no menu.
SEM_TEMA_CLARO = ("radar/",)
COR_TEMA = "#ffffff"


def garante_tema_site(html: str, rel: str, prefixo: str) -> str:
    """Modo claro por padrão em todas as páginas, com botão de tema.

    1. <html> com data-theme="light" (tema.js troca para "dark" se a pessoa
       escolheu; sem JS a página fica clara);
    2. tokens do Refy, tema.css e tema.js logo depois do nav.css, ou seja,
       depois do <style> da página (tema.css precisa vir por último);
    3. meta theme-color clara."""
    if rel.startswith(SEM_TEMA_CLARO):
        return html
    m = re.search(r"<html([^>]*)>", html)
    if not m:
        raise SystemExit(f"{rel} sem <html>")
    if "data-theme=" not in m.group(1):
        html = html[:m.start()] + f'<html{m.group(1)} data-theme="light">' + html[m.end():]

    if "tema.css" not in html:
        tags = ((f'  <link rel="stylesheet" href="{prefixo}refy/tokens.css" />\n'
                 if "refy/tokens.css" not in html else "")
                + f'  <link rel="stylesheet" href="{prefixo}tema.css" />\n'
                f'  <script src="{prefixo}tema.js"></script>\n')
        nav = re.search(r'[ \t]*<link rel="stylesheet" href="[./]*nav\.css" ?/?>\n?', html)
        if not nav:
            raise SystemExit(f"{rel} sem nav.css")
        fim = nav.end()
        sep = "" if html[fim - 1] == "\n" else "\n"
        html = html[:fim] + sep + tags + html[fim:]

    html = re.sub(r'(<meta name="theme-color" content=")[^"]*(")', rf"\g<1>{COR_TEMA}\g<2>", html, count=1)
    return html


def garante_acessibilidade(html: str, rel: str, prefixo: str) -> str:
    """Painel de acessibilidade (docs/acessibilidade.css + acessibilidade.js).

    Logo depois do tema.js: o CSS precisa vir depois do tema.css (os
    ajustes de contraste e de texto ganham dos tokens do tema) e o JS
    aplica os ajustes salvos antes da primeira pintura, como o tema.
    O Radar fica de fora, junto com o tema: tem paleta própria. O botão
    e o painel em si vêm dos partials de navegação, como o botão de tema;
    sem os arquivos, eles ficam `hidden` para sempre."""
    if rel.startswith(SEM_TEMA_CLARO):
        return html
    if "acessibilidade.css" in html:
        return html
    tags = (f'  <link rel="stylesheet" href="{prefixo}acessibilidade.css" />\n'
            f'  <script src="{prefixo}acessibilidade.js"></script>\n')
    m = re.search(r'[ \t]*<script src="(?:\.\./)*tema\.js(?:\?v=[0-9a-f]+)?"></script>\n?', html)
    if not m:
        raise SystemExit(f"{rel} sem tema.js para ancorar o painel")
    fim = m.end()
    sep = "" if html[fim - 1] == "\n" else "\n"
    return html[:fim] + sep + tags + html[fim:]


# VLibras (fase 3 do painel de acessibilidade): o tradutor de Libras só
# carrega sob demanda, no toque do botão de Libras, e só nas páginas em
# português com o painel (a versão em inglês nem tem o botão, e o Radar
# fica de fora com o resto do painel). A CSP dessas páginas libera só
# as origens do serviço: o código vem de vlibras.gov.br servido pela
# rede jsDelivr, a tradução e o dicionário moram nos subdomínios do
# VLibras, o player do avatar é um iframe dessas mesmas origens e o
# widget traz um serviço de métricas próprio (PostHog). Fora dessas
# páginas, a CSP fica exatamente como os geradores a escreveram.
ORIGENS_VLIBRAS = {
    "script-src": ("https://vlibras.gov.br", "https://cdn.jsdelivr.net"),
    "img-src": ("https://vlibras.gov.br", "https://cdn.jsdelivr.net"),
    "connect-src": ("https://vlibras.gov.br", "https://cdn.jsdelivr.net",
                    "https://traducao2.vlibras.gov.br",
                    "https://dicionario2.vlibras.gov.br",
                    "https://repositorio.vlibras.gov.br",
                    "https://us.i.posthog.com"),
    "frame-src": ("https://vlibras.gov.br", "https://cdn.jsdelivr.net"),
}

RE_META_CSP = re.compile(
    r'(<meta\s+http-equiv="Content-Security-Policy"\s+content=")([^"]*)(")', re.I)


def garante_callout(html: str, rel: str, prefixo: str) -> str:
    """Folha do padrão Callout (docs/callout.css), só onde há aviso.

    O padrão (família Callout do Refy, portada no estudo do item 7 do
    mapa) mora numa folha própria, ligada só nas páginas que têm o
    componente (.callout, a ressalva dos juros) ou o gancho que ele
    estiliza (.aviso, das calculadoras, da PTAX, do calendário e afins):
    entrar na folha compartilhada mudaria o hash de cache de todas as
    páginas do site, como acordeao.css e citacao.css. A condição é o
    conteúdo da página, não uma lista de caminhos: página nova que emitir
    .aviso ganha a folha sozinha, e quem perder o aviso perde o link na
    regeneração seguinte. Idempotente.

    A 404 fica de fora por motivo, não por esquecimento: é página manual
    e o único .aviso dela é uma região de status oculta com estilo
    próprio deliberado (borda dourada no <style> da página), não um aviso
    metodológico invisível."""
    if rel == "404.html" or "callout.css" in html:
        return html
    if 'class="aviso"' not in html and 'class="callout' not in html:
        return html
    if "</head>" not in html:
        raise SystemExit(f"{rel} sem </head>")
    link = f'  <link rel="stylesheet" href="{prefixo}callout.css" />\n'
    return html.replace("</head>", link + "</head>", 1)


def garante_codeblock(html: str, rel: str, prefixo: str) -> str:
    """Folha do padrão CodeBlock (docs/codeblock.css), só onde há bloco.

    O padrão (família CodeBlock do Refy, item opcional do mapa 2) mora
    numa folha própria, ligada só nas páginas que têm o componente
    (.codeblock: o endereço do servidor em /mcp/ PT e EN, o trecho de
    incorporação da Retransmissora e o da seção dela na home), pelo
    mesmo critério do Callout: a condição é o conteúdo da página, não
    uma lista de caminhos, e entrar na folha compartilhada mudaria o
    hash de cache de todas as páginas. O comportamento de cópia é o
    do toast.js, que toda página já carrega, então nenhuma página
    ganha script novo por causa do padrão. Idempotente."""
    if "codeblock.css" in html:
        return html
    if 'class="codeblock"' not in html and 'class="codeblock ' not in html:
        return html
    if "</head>" not in html:
        raise SystemExit(f"{rel} sem </head>")
    link = f'  <link rel="stylesheet" href="{prefixo}codeblock.css" />\n'
    return html.replace("</head>", link + "</head>", 1)


def garante_navcard(html: str, rel: str, prefixo: str) -> str:
    """Folha do padrão NavCard (docs/navcard.css), só onde há cartão.

    O padrão (família NavCard do Refy, portada para a página de links)
    mora numa folha própria, ligada só nas páginas que têm o componente
    (.navcard), pelo mesmo critério do Callout e do CodeBlock: a
    condição é o conteúdo da página, não uma lista de caminhos, e entrar
    na folha compartilhada mudaria o hash de cache de todas as páginas.
    Sem comportamento próprio: o cartão é um link comum, então nenhuma
    página ganha script novo por causa do padrão. Idempotente."""
    if "navcard.css" in html:
        return html
    if 'class="navcard"' not in html and 'class="navcard ' not in html:
        return html
    if "</head>" not in html:
        raise SystemExit(f"{rel} sem </head>")
    link = f'  <link rel="stylesheet" href="{prefixo}navcard.css" />\n'
    return html.replace("</head>", link + "</head>", 1)


def garante_csp_vlibras(html: str, rel: str) -> str:
    """CSP das páginas PT com painel libera as origens do VLibras.

    Determinístico e idempotente: as origens entram no fim de cada
    diretiva, uma vez só, e as páginas que não tinham frame-src ganham
    a diretiva logo depois do default-src, com 'self' preservado."""
    if rel.startswith("en/") or rel.startswith(SEM_TEMA_CLARO):
        return html
    m = RE_META_CSP.search(html)
    if not m:
        raise SystemExit(f"{rel} sem meta de CSP para o VLibras")
    diretivas = [d.strip() for d in m.group(2).split(";") if d.strip()]
    nomes = [d.split()[0] for d in diretivas]
    saida = []
    for d in diretivas:
        nome, *fontes = d.split()
        if nome in ORIGENS_VLIBRAS:
            for origem in ORIGENS_VLIBRAS[nome]:
                if origem not in fontes:
                    fontes.append(origem)
            d = " ".join([nome] + fontes)
        saida.append(d)
        if nome == "default-src" and "frame-src" not in nomes:
            saida.append("frame-src 'self' "
                         + " ".join(ORIGENS_VLIBRAS["frame-src"]))
    return html[:m.start()] + m.group(1) + "; ".join(saida) \
        + m.group(3) + html[m.end():]


# Navegação por face (fase 4 do painel): a detecção roda com MediaPipe
# em WebAssembly, auto-hospedado em docs/face/, e compilar WebAssembly
# pede o token 'wasm-unsafe-eval' na script-src. Ele NÃO é o
# 'unsafe-eval': não libera eval() nem script embutido, só a compilação
# de módulos WebAssembly, e o csp_hashes.py o preserva (só mexe em
# hashes e no 'unsafe-inline'). Vale nas páginas com o painel, em
# português e em inglês (a navegação por face existe nos dois idiomas;
# quem é só do português é a Libras). Radar, embeds e admin ficam de
# fora, como o resto do painel. Nada do MediaPipe carrega com a
# página: o acessibilidade.js só busca os arquivos de docs/face/
# quando a pessoa confirma a ativação do recurso.
TOKEN_WASM = "'wasm-unsafe-eval'"


def garante_csp_face(html: str, rel: str) -> str:
    """CSP das páginas com painel libera a compilação de WebAssembly.

    Determinístico e idempotente: o token entra uma vez só, no fim da
    diretiva script-src (o csp_hashes.py acrescenta os hashes depois
    dele, na mesma ordem, ao regenerar)."""
    if rel.startswith(SEM_TEMA_CLARO):
        return html
    m = RE_META_CSP.search(html)
    if not m:
        raise SystemExit(f"{rel} sem meta de CSP para a navegação por face")
    diretivas = [d.strip() for d in m.group(2).split(";") if d.strip()]
    saida = []
    for d in diretivas:
        nome, *fontes = d.split()
        if nome == "script-src" and TOKEN_WASM not in fontes:
            fontes.append(TOKEN_WASM)
            d = " ".join([nome] + fontes)
        saida.append(d)
    return html[:m.start()] + m.group(1) + "; ".join(saida) \
        + m.group(3) + html[m.end():]


# Rebobinador: a linha do tempo (.fita-outer) é fixa na borda inferior,
# em largura total, com a altura da variável --fita-h da própria página
# (92px; 84px até 560px). Os botões flutuantes do painel ficariam por
# cima dos pontos finais e do rótulo do mês à direita. Só nas páginas
# que têm a fita, um bloco de estilo próprio sobe os botões (e o painel
# aberto) a altura da faixa mais a folga que eles têm nas outras
# páginas: 1rem para os botões, 5rem para o painel, que também perde a
# mesma altura do max-height para o topo não sair da tela. O teclado
# virtual e a barra da navegação por face (fase 4), também fixos na
# borda inferior, sobem pela mesma regra. A regra usa
# a --fita-h da página, então acompanha o valor de celular sozinha, e
# mora só nessas páginas: no CSS compartilhado ela existiria no site
# inteiro para valer numa página só. Sem versão em inglês do
# Rebobinador hoje; se uma nascer com a mesma fita, o sync cobre,
# porque o gatilho é a marca da fita, não o caminho da página.
FITA_INICIO = "<!-- fita:start -->"
FITA_FIM = "<!-- fita:end -->"


def bloco_fita() -> str:
    return (f"{FITA_INICIO}\n"
            '  <style id="a11y-fita">\n'
            "    /* Botões flutuantes e painel acima da linha do tempo do\n"
            "       Rebobinador (gerado por scripts/sync_nav.py). */\n"
            "    html .a11y-botao, html .a11y-libras-botao {\n"
            "      bottom: calc(var(--fita-h, 92px) + 1rem"
            " + env(safe-area-inset-bottom, 0px));\n"
            "    }\n"
            "    html .a11y-painel {\n"
            "      bottom: calc(var(--fita-h, 92px) + 5rem"
            " + env(safe-area-inset-bottom, 0px));\n"
            "      max-height: calc(100dvh - var(--fita-h, 92px) - 6.5rem);\n"
            "    }\n"
            "    html .a11y-teclado, html .a11y-face-barra {\n"
            "      bottom: calc(var(--fita-h, 92px) + 1rem"
            " + env(safe-area-inset-bottom, 0px));\n"
            "    }\n"
            "  </style>\n"
            f"  {FITA_FIM}")


def garante_fita(html: str, rel: str) -> str:
    """Páginas com a linha do tempo do Rebobinador ganham o bloco que
    levanta os botões flutuantes; as demais ficam byte a byte iguais.
    Idempotente, como o bloco de ícones. O bloco entra logo antes do
    <link> do tema.css: o tema precisa vir depois de qualquer <style>
    da página (tests/test_tema.py), e a regra da fita ganha da do
    acessibilidade.css pela especificidade (html .a11y-botao), não
    pela ordem."""
    if 'class="fita-outer"' not in html:
        return html
    bloco = bloco_fita()
    if FITA_INICIO in html:
        html = re.sub(r"[ \t]*" + re.escape(FITA_INICIO) + r".*?"
                      + re.escape(FITA_FIM) + r"\n?", "", html,
                      count=1, flags=re.S)
    m = re.search(r'[ \t]*<link rel="stylesheet" href="(?:\.\./)*tema\.css'
                  r'(?:\?v=[0-9a-f]+)?" ?/>', html)
    if not m:
        raise SystemExit(f"{rel} sem tema.css para ancorar o bloco da fita")
    return html[:m.start()] + "  " + bloco + "\n" + html[m.start():]


# Ícones (docs/favicon.*, scripts/build_icones.py). Arquivos com URL própria:
# o Google não usa favicon embutido em data: no resultado da busca.
ICONES_INICIO = "<!-- icones:start -->"
ICONES_FIM = "<!-- icones:end -->"


def bloco_icones(prefixo: str) -> str:
    return (f"{ICONES_INICIO}\n"
            f'  <link rel="icon" href="{prefixo}favicon.ico" sizes="48x48" />\n'
            f'  <link rel="icon" href="{prefixo}favicon.svg" type="image/svg+xml" />\n'
            f'  <link rel="icon" href="{prefixo}icon-192.png" sizes="192x192" type="image/png" />\n'
            f'  <link rel="apple-touch-icon" href="{prefixo}apple-touch-icon.png" />\n'
            f'  <link rel="manifest" href="{prefixo}site.webmanifest" />\n'
            '  <link rel="alternate" type="application/rss+xml" title="Observatório de Taxas — divulgações" '
            'href="https://observatoriodetaxas.tec.br/feed.xml" />\n'
            f"  {ICONES_FIM}")


def garante_icones(html: str, prefixo: str) -> str:
    """Troca o favicon embutido (data:) pelo bloco de arquivos, uma vez por
    página, logo antes de </head>. Idempotente."""
    html = re.sub(r'[ \t]*<link rel="icon" href="data:[^"]*" ?/?>\n?', "", html)
    bloco = bloco_icones(prefixo)
    if ICONES_INICIO in html:
        return re.sub(re.escape(ICONES_INICIO) + r".*?" + re.escape(ICONES_FIM), lambda _: bloco, html,
                      count=1, flags=re.S)
    if "</head>" not in html:
        raise SystemExit("página sem </head>")
    return html.replace("</head>", "  " + bloco + "\n</head>", 1)


# Arquivos compartilhados por todas as páginas. O endereço leva ?v=<hash do
# conteúdo>: quando o arquivo muda, a URL muda e o navegador não usa a cópia
# velha do cache (o GitHub Pages manda max-age=600). Sem isso, uma página
# nova pode carregar com o nav.css antigo por até 10 minutos.
VERSIONADOS = ("nav.css", "nav.js", "busca.js", "toast.css", "toast.js", "tema.css", "tema.js", "acessibilidade.css", "acessibilidade.js", "refy/tokens.css", "estrelas.js", "var-nucleo.js", "demonstrativo.js", "mudancas.js", "catalogo.js", "historico.js", "evolucao.js", "sobre.js")


def _versao(nome: str) -> str:
    import hashlib
    return hashlib.sha256((DOCS / nome).read_bytes()).hexdigest()[:10]


def versiona_arquivos(html: str) -> str:
    for nome in VERSIONADOS:
        if not (DOCS / nome).is_file():
            continue
        v = _versao(nome)
        html = re.sub(rf'((?:href|src)="(?:\.\./)*{re.escape(nome)})(?:\?v=[0-9a-f]+)?"',
                      rf'\g<1>?v={v}"', html)
    return html


HREFLANG_INICIO = "<!-- hreflang:start -->"
HREFLANG_FIM = "<!-- hreflang:end -->"


def garante_hreflang(html: str, rel: str) -> str:
    """hreflang recíproco nas páginas do núcleo bilíngue; fora dele, nada."""
    if rel.startswith("en/"):
        pt = par_pt(rel)
        caminho_pt = pt[: -len("index.html")] if pt.endswith("index.html") else pt
        caminho_en = "en/" + caminho_pt
    else:
        en = par_en(rel, NUCLEO)
        if en is None:
            return html
        caminho_pt = rel[: -len("index.html")] if rel.endswith("index.html") else rel
        if caminho_pt == "index.html":
            caminho_pt = ""
        caminho_en = en
    bloco_h = (
        f"{HREFLANG_INICIO}\n"
        f'  <link rel="alternate" hreflang="pt-BR" href="{BASE_URL}/{caminho_pt}" />\n'
        f'  <link rel="alternate" hreflang="en" href="{BASE_URL}/{caminho_en}" />\n'
        f'  <link rel="alternate" hreflang="x-default" href="{BASE_URL}/{caminho_pt}" />\n'
        f"  {HREFLANG_FIM}"
    )
    if HREFLANG_INICIO in html:
        return re.sub(re.escape(HREFLANG_INICIO) + r".*?" + re.escape(HREFLANG_FIM),
                      lambda _: bloco_h, html, count=1, flags=re.S)
    canonica = re.search(r'[ \t]*<link rel="canonical"[^>]*>\n?', html)
    if canonica:
        return html[:canonica.end()] + "  " + bloco_h + "\n" + html[canonica.end():]
    if "</head>" not in html:
        raise SystemExit(f"{rel} sem </head>")
    return html.replace("</head>", "  " + bloco_h + "\n</head>", 1)


def lang_href(rel: str, prefixo: str) -> str:
    """Destino do seletor de idioma: página equivalente ou home do idioma."""
    if rel.startswith("en/"):
        return prefixo + par_pt(rel)
    en = par_en(rel, NUCLEO)
    return prefixo + (en if en else "en/index.html")


def sincroniza(caminho: Path, corpo: str, rodape: str | None = None, ano: int | None = None) -> bool:
    rel = caminho.relative_to(DOCS).as_posix()
    original = caminho.read_text(encoding="utf-8")

    prefixo = "../" * rel.count("/")
    html = garante_marcadores(original, rel)
    html = garante_tema(html, rel)
    html = garante_css(html, prefixo)
    html = garante_script_estrelas(html, prefixo)
    html = garante_script_nav(html, prefixo)
    html = garante_script_busca(html, prefixo)
    html = garante_toast(html, prefixo)
    html = garante_tema_site(html, rel, prefixo)
    html = garante_acessibilidade(html, rel, prefixo)
    html = garante_callout(html, rel, prefixo)
    html = garante_codeblock(html, rel, prefixo)
    html = garante_navcard(html, rel, prefixo)
    html = garante_csp_vlibras(html, rel)
    html = garante_csp_face(html, rel)
    html = garante_fita(html, rel)
    html = garante_icones(html, prefixo)
    html = versiona_arquivos(html)
    html = garante_hreflang(html, rel)

    if rel in SEM_CHROME:
        # Página limpa: os marcadores ficam, o conteúdo dos dois
        # blocos não. O rodapé próprio da página (fora dos
        # marcadores) não é tocado.
        html = re.sub(
            re.escape(INICIO) + r".*?" + re.escape(FIM),
            lambda _: f"{INICIO}\n{FIM}",
            html,
            count=1,
            flags=re.S,
        )
        if RODAPE_INICIO in html:
            html = re.sub(
                re.escape(RODAPE_INICIO) + r".*?" + re.escape(RODAPE_FIM),
                lambda _: f"{RODAPE_INICIO}\n{RODAPE_FIM}",
                html,
                count=1,
                flags=re.S,
            )
    else:
        novo_bloco = bloco(corpo, prefixo, chave_ativa(rel), lang_href(rel, prefixo))
        html = re.sub(
            re.escape(INICIO) + r".*?" + re.escape(FIM),
            lambda _: novo_bloco,          # lambda: o bloco tem \1, \g e afins
            html,
            count=1,
            flags=re.S,
        )

        if rodape is not None:
            html = garante_marcadores_rodape(html, rel)
            novo_rodape = bloco_rodape(rodape, prefixo, ano or date.today().year)
            html = re.sub(
                re.escape(RODAPE_INICIO) + r".*?" + re.escape(RODAPE_FIM),
                lambda _: novo_rodape,
                html,
                count=1,
                flags=re.S,
            )

    if html == original:
        return False
    caminho.write_text(html, encoding="utf-8")
    return True


def main() -> None:
    conferir = "--conferir" in sys.argv
    corpo = corpo_do_partial()
    rodape = corpo_do_partial(PARTIAL_RODAPE)
    corpo_en = corpo_do_partial(PARTIAL_EN)
    rodape_en = corpo_do_partial(PARTIAL_RODAPE_EN)

    def partials_de(caminho: Path):
        rel = caminho.relative_to(DOCS).as_posix()
        return (corpo_en, rodape_en) if rel.startswith("en/") else (corpo, rodape)
    ano = date.today().year

    alvos, puladas = [], []
    for caminho in sorted(DOCS.rglob("*.html")):
        rel = caminho.relative_to(DOCS).as_posix()
        if rel in IGNORADAS:
            puladas.append(rel)
        else:
            alvos.append(caminho)

    if conferir:
        pendentes = []
        for caminho in alvos:
            antes = caminho.read_text(encoding="utf-8")
            c, r = partials_de(caminho)
            if sincroniza(caminho, c, r, ano):
                caminho.write_text(antes, encoding="utf-8")
                pendentes.append(caminho.relative_to(DOCS).as_posix())
        if pendentes:
            print(f"nav desatualizado em {len(pendentes)} página(s):")
            for p in pendentes[:10]:
                print("  -", p)
            raise SystemExit(1)
        print(f"nav em dia nas {len(alvos)} páginas.")
        return

    mudadas = sum(sincroniza(caminho, *partials_de(caminho), ano) for caminho in alvos)
    sem_item = sum(1 for c in alvos
                   if chave_ativa(c.relative_to(DOCS).as_posix()) is None)

    print(f"nav sincronizado: {mudadas} página(s) alterada(s) de {len(alvos)}.")
    print(f"sem item ativo (esperado): {sem_item} página(s) em correcao/.")
    for rel in puladas:
        print(f"pulada: {rel} — {IGNORADAS[rel]}")


if __name__ == "__main__":
    main()
