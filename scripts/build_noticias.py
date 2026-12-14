#!/usr/bin/env python3
"""
build_noticias.py — Notícias explicadas em /noticias/.

Cada texto responde o que mudou, desde quando vale, quem é afetado e qual
conta muda, com fontes abertas e links para indicadores, calculadoras e
guias do próprio site. O texto editorial fica neste script, com data de
publicação e de revisão explícitas, para a regeneração ser determinística e
não fingir atualização quando só a coleta de dados rodou.

O feed da seção é /noticias/feed.xml, separado do /feed.xml das
divulgações, que continua sendo só o arquivo de competências divulgadas.
O sitemap é escrito por render_index.py, que roda depois deste script; o
menu e o rodapé entram por sync_nav.py.

    python scripts/build_noticias.py
"""

from __future__ import annotations

import sys
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_ferramentas import e, head  # noqa: E402
from build_pages import jsonld_script, migalhas  # noqa: E402

DOCS = ROOT / "docs"
BASE_URL = "https://observatoriodetaxas.tec.br"
URL_HUB = f"{BASE_URL}/noticias/"
URL_FEED = f"{URL_HUB}feed.xml"

NOTICIA_CSS = """
.noticia p{color:var(--papel-70);line-height:1.65;margin:0 0 .9rem}
.noticia p b,.noticia li b{color:var(--papel)}
.noticia h2{margin-top:1.6rem}
.noticia ol,.noticia ul{color:var(--papel-70);line-height:1.6;padding-left:1.3rem;margin:0 0 1rem}
.noticia li{margin:.3rem 0}
.noticia .situacao{border:1px solid var(--linha);border-radius:10px;padding:.9rem 1rem;margin:1rem 0}
.noticia .situacao p{margin:0}
.noticia .fontes li{overflow-wrap:anywhere}
.lista-noticias a{display:block;border:1px solid var(--linha);border-radius:10px;padding:.9rem 1rem;margin:.6rem 0;border-bottom:1px solid var(--linha)}
.lista-noticias a:hover{border-color:color-mix(in srgb,var(--carimbo) 50%,transparent)}
.lista-noticias b{display:block;color:var(--papel);font-family:"Fraunces",Georgia,serif;font-size:1.05rem}
.lista-noticias span{display:block;color:var(--papel-70);font-size:.9rem;margin-top:.2rem}
.lista-noticias time{display:block;color:var(--papel-45);font-size:.82rem;margin-top:.45rem}
"""

RODAPE = """
</main>
<footer>Notícias explicadas do Observatório de Taxas, com fontes abertas e data de revisão.
Conteúdo informativo, sem caráter de recomendação financeira ou orientação jurídica.
</footer>
</div></body></html>
"""

ARTIGOS = [
    {
        "slug": "lci-lca-imposto-de-renda-5-por-cento",
        "titulo": "LCI e LCA novas vão pagar Imposto de Renda de 5%?",
        "h1": "LCI e LCA novas vão pagar Imposto de Renda de 5 por cento",
        "desc": ("O Congresso aprovou Imposto de Renda de 5% sobre o rendimento de LCI e LCA novas. "
                 "Veja o que continua isento, a conta do rendimento líquido e o que ainda falta para virar lei."),
        "resumo": ("Quem já tem o título continua isento pelo texto aprovado. A cobrança nova alcança títulos "
                   "emitidos a partir de 2027 e ainda depende de sanção e publicação."),
        "publicado": date(2026, 12, 14),
        "revisado": date(2026, 12, 14),
    },
]


def dia(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def cabecalho(titulo: str, desc: str, url: str, jsonld: str, crumb_html: str,
              artigo: dict | None = None) -> str:
    html = head(titulo, desc, url, jsonld, crumb_html, [], css_extra=NOTICIA_CSS)
    rss = (f'<link rel="alternate" type="application/rss+xml" title="Notícias do Observatório de Taxas" '
           f'href="{URL_FEED}"/>\n')
    html = html.replace("</head>", rss + "</head>", 1)
    if artigo is not None:
        html = html.replace('<meta property="og:type" content="website"/>',
                            '<meta property="og:type" content="article"/>', 1)
        datas = (f'<meta property="article:published_time" content="{artigo["publicado"].isoformat()}"/>\n'
                 f'<meta property="article:modified_time" content="{artigo["revisado"].isoformat()}"/>\n')
        html = html.replace("</head>", datas + "</head>", 1)
    return html


def corpo_lci_lca() -> str:
    return """
<div class="situacao">
<p><b>Situação em 14 de dezembro de 2026.</b> O Congresso concluiu a votação e o texto aguarda sanção
presidencial. Ainda não é lei.</p>
</div>

<p class="resposta">Quem já tem LCI ou LCA não passa a pagar imposto sobre o título que já possui, pelo texto
aprovado no Congresso. A cobrança nova alcança títulos emitidos a partir de 2027. Os títulos emitidos e
integralizados até 31 de dezembro de 2026 continuam isentos, mesmo se forem vendidos depois para outro
investidor.</p>

<p>A alíquota prevista é de 5 por cento sobre o rendimento da pessoa física, com retenção na fonte. Isso quer
dizer que o imposto sai antes de o rendimento cair na conta. Não é 5 por cento sobre o valor aplicado. Se o
rendimento for de 100 reais, o imposto é de 5 reais e sobram 95 reais, sem contar taxas ou outras condições do
título.</p>

<h2>O que foi aprovado</h2>
<p>O Projeto de Lei 6.155 de 2026 foi aprovado pela Câmara em 9 de dezembro. O Senado aprovou o texto com
mudanças em 10 de dezembro, por 47 votos a 25. Na madrugada de 11 de dezembro, a Câmara concluiu a votação e o
projeto seguiu para sanção presidencial.</p>
<p>O ponto que mais importa para quem investe é a data de emissão. Título antigo continua na regra antiga.
Título novo entra na regra nova. Renovar uma aplicação vencida em 2027 não é manter o título antigo. É comprar
um título novo, e esse título novo pode nascer já com a cobrança de 5 por cento.</p>

<h2>A conta que muda</h2>
<p>Hoje muita LCI e LCA paga um percentual menor do <a href="../../indicadores/cdi/">CDI</a> porque o rendimento
é isento. Com imposto, a comparação precisa ser feita pelo rendimento líquido.</p>
<p>Um exemplo simples ajuda. Uma LCI que paga 90 por cento do CDI entrega 90 por cento do CDI quando é isenta.
Com imposto de 5 por cento sobre o rendimento, ela entrega 85,5 por cento do CDI em termos líquidos, numa conta
simplificada e sem considerar prazo, liquidez, risco do emissor e regras de resgate.</p>
<p>Para entregar os mesmos 90 por cento do CDI depois do imposto, a taxa bruta precisaria subir para cerca de
94,7 por cento do CDI. A conta é 90 dividido por 0,95.</p>
<p>Isso não diz sozinho se vale a pena investir. Diz só que a taxa anunciada deixou de ser a taxa final. A
comparação com CDB, <a href="../../tesouro-direto/">Tesouro Direto</a>, fundos e
<a href="../../quanto-rende-a-poupanca/">poupança</a> precisa usar o valor que sobra depois do imposto e
considerar prazo e liquidez.</p>

<h2>O que ainda pode mudar</h2>
<p>O texto ainda precisa de sanção e publicação. O presidente pode sancionar, vetar trechos ou deixar o prazo
correr conforme a regra constitucional. Para o Imposto de Renda novo valer em 2027, a lei precisa ser publicada
ainda em 2026. Se a publicação ficar para 2027, a cobrança tende a ficar para 2028 por causa da anterioridade
anual.</p>
<p>Também falta a redação final publicada para confirmar a lista completa de títulos alcançados. As fontes
consultadas concordam sobre LCI e LCA. Elas divergem em parte da lista de títulos vizinhos, como CRI, CRA, LIG,
RCA e RCI. Por isso este texto não fecha essa lista antes da publicação oficial.</p>

<h2>O que conferir antes de decidir</h2>
<p>Confira a data de emissão e a data de integralização do título. Confira se a aplicação é nova ou se é um
título antigo comprado de outro investidor. Confira a taxa bruta, o prazo de carência, a liquidez e o emissor.
Depois faça a conta pelo rendimento líquido.</p>
<p>Este texto é informativo e não é recomendação de investimento. A regra final depende da sanção, da publicação
da lei e de eventual regulamentação.</p>

<h2>Para continuar a conta</h2>
<p>
<a class="pill" href="../../indicadores/cdi/">Indicador do CDI</a>
<a class="pill" href="../../simulador-cdi/">Simulador de CDI</a>
<a class="pill" href="../../comparador/">Comparador Selic, CDI e IPCA</a>
<a class="pill" href="../../guias/selic/">Guia da Selic</a>
<a class="pill" href="../../quanto-rende-a-poupanca/">Quanto rende a poupança</a>
<a class="pill" href="../../tesouro-direto/">Tesouro Direto</a>
</p>

<h2>Fontes consultadas</h2>
<ul class="fontes">
<li>Lucas Canuto Advocacia. <a href="https://www.lucascanuto.adv.br/publicacoes/lci-lca-imposto-de-renda-5-pacote-fiscal-2027/">LCI e LCA vão pagar 5 por cento de IR. O que foi aprovado</a>. Publicado em 10 de dezembro de 2026 e atualizado em 11 de dezembro de 2026.</li>
<li>Bittar Antunes. <a href="https://www.bittarantunes.com/post/congresso-aprova-ir-5-lci-cri-lig-2027-sancao">IR de 5 por cento sobre novas LCI e CRI. Congresso aprova e vai à sanção</a>. Consultado em 14 de dezembro de 2026.</li>
<li>Modus Consultoria. <a href="https://www.modusconsultoria.com.br/blog/ajuste-fiscal-vai-a-sancao-lci-lca-fii-fiagro/">Ajuste fiscal vai à sanção. LCI e LCA novas pagam IR em 2027, e fundos imobiliários também entraram na conta</a>. Consultado em 14 de dezembro de 2026.</li>
<li><a href="https://www.planalto.gov.br/ccivil_03/constituicao/constituicao.htm">Constituição Federal</a>, artigo 150, inciso III, alíneas b e c, sobre anterioridade tributária.</li>
</ul>
<p class="mut">Quando sair a sanção ou o veto, este mesmo texto será atualizado com a nova situação e o link
para a publicação oficial.</p>
"""


CORPOS = {
    "lci-lca-imposto-de-renda-5-por-cento": corpo_lci_lca,
}


def pagina_artigo(artigo: dict) -> str:
    url = f"{URL_HUB}{artigo['slug']}/"
    crumb_html, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Notícias", URL_HUB),
        (artigo["h1"], url),
    ])
    organizacao = {
        "@type": "Organization",
        "name": "Observatório de Taxas",
        "url": f"{BASE_URL}/",
        "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/icon-512.png"},
    }
    noticia = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": artigo["h1"],
        "description": artigo["desc"],
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "inLanguage": "pt-BR",
        "datePublished": artigo["publicado"].isoformat(),
        "dateModified": artigo["revisado"].isoformat(),
        "author": organizacao,
        "publisher": organizacao,
        "image": [f"{BASE_URL}/og-image.png"],
        "isPartOf": {"@id": f"{BASE_URL}/#website"},
    }
    jsonld = (jsonld_script(noticia) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    return (cabecalho(artigo["titulo"], artigo["desc"], url, jsonld, crumb_html, artigo)
            + f"""
<article class="noticia">
<header>
<h1>{e(artigo["h1"])}</h1>
<p class="mut">Publicado em <time datetime="{artigo["publicado"].isoformat()}">{dia(artigo["publicado"])}</time>.
Última revisão em <time datetime="{artigo["revisado"].isoformat()}">{dia(artigo["revisado"])}</time>.</p>
</header>
{CORPOS[artigo["slug"]]()}
<p class="mut"><a href="../">Todas as notícias</a></p>
</article>
""" + RODAPE)


def hub() -> str:
    titulo = "Notícias do Observatório de Taxas com fonte e conta aberta"
    desc = ("Mudanças de regra, decisões e divulgações explicadas com fonte aberta, data de revisão "
            "e a conta que muda para quem usa os números.")
    crumb_html, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Notícias", URL_HUB),
    ])
    itens = "".join(
        f'<a href="{a["slug"]}/"><b>{e(a["h1"])}</b><span>{e(a["resumo"])}</span>'
        f'<time datetime="{a["publicado"].isoformat()}">Publicado em {dia(a["publicado"])}'
        f' e revisado em {dia(a["revisado"])}</time></a>'
        for a in ARTIGOS
    )
    lista_ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "Notícias",
        "description": desc,
        "url": URL_HUB,
        "inLanguage": "pt-BR",
        "isPartOf": {"@id": f"{BASE_URL}/#website"},
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": n, "url": f"{URL_HUB}{a['slug']}/", "name": a["h1"]}
                for n, a in enumerate(ARTIGOS, start=1)
            ],
        },
    }
    jsonld = (jsonld_script(lista_ld) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    return (cabecalho(titulo, desc, URL_HUB, jsonld, crumb_html)
            + f"""
<article class="noticia">
<header>
<h1>Notícias</h1>
<p class="resposta">O que mudou, desde quando vale, quem é afetado e qual conta muda na prática.
Cada texto traz fonte aberta, data de revisão e link para o indicador ou a calculadora relacionada.</p>
</header>
<nav class="lista-noticias" aria-label="Notícias">{itens}</nav>
<p class="mut"><a href="feed.xml">Assinar o RSS de Notícias</a></p>
</article>
""" + RODAPE)


def feed() -> str:
    itens = []
    for artigo in ARTIGOS:
        url = f"{URL_HUB}{artigo['slug']}/"
        # Meio-dia em Brasília, para a data do item não virar no fuso de quem lê.
        publicado = format_datetime(datetime(
            artigo["publicado"].year, artigo["publicado"].month, artigo["publicado"].day,
            12, 0, tzinfo=timezone(timedelta(hours=-3))))
        itens.append(
            "    <item>\n"
            f"      <title>{xml_escape(artigo['h1'])}</title>\n"
            f"      <link>{xml_escape(url)}</link>\n"
            f"      <guid isPermaLink=\"true\">{xml_escape(url)}</guid>\n"
            f"      <pubDate>{publicado}</pubDate>\n"
            f"      <description>{xml_escape(artigo['resumo'])}</description>\n"
            "    </item>"
        )
    ultimo = max(a["revisado"] for a in ARTIGOS)
    atualizado = format_datetime(datetime(
        ultimo.year, ultimo.month, ultimo.day, 12, 0,
        tzinfo=timezone(timedelta(hours=-3))))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        "    <title>Notícias do Observatório de Taxas</title>\n"
        f"    <link>{URL_HUB}</link>\n"
        "    <description>Mudanças de regra, decisões e divulgações explicadas com fonte aberta e conta aberta.</description>\n"
        "    <language>pt-BR</language>\n"
        f"    <lastBuildDate>{atualizado}</lastBuildDate>\n"
        f'    <atom:link href="{URL_FEED}" rel="self" type="application/rss+xml"/>\n'
        + "\n".join(itens) + "\n"
        "  </channel>\n"
        "</rss>\n"
    )


def gerar() -> dict[str, str]:
    saida = {"noticias/index.html": hub(), "noticias/feed.xml": feed()}
    for artigo in ARTIGOS:
        saida[f"noticias/{artigo['slug']}/index.html"] = pagina_artigo(artigo)
    return saida


def main() -> None:
    saida = gerar()
    for rel, texto in saida.items():
        out = DOCS / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(texto, encoding="utf-8")
    print(f"Notícias geradas: {len(ARTIGOS)} texto(s), hub e feed.")


if __name__ == "__main__":
    main()
