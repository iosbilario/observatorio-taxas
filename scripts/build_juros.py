#!/usr/bin/env python3
"""
build_juros.py — Taxas de juros de crédito por banco (/taxas-de-juros/).

Gera, a partir do retrato data/taxas_juros.json (coletado semanalmente por
scripts/fetch_juros.py do serviço Olinda taxaJuros v2 do Banco Central):

  - docs/taxas-de-juros/index.html: o índice das 29 modalidades, com menor,
    mediana e maior taxa ao mês de cada uma;
  - docs/taxas-de-juros/<slug>/index.html: uma página por modalidade, com a
    tabela completa de instituições ordenada da menor para a maior taxa
    média, a janela de apuração em destaque e, quando existe série do SGS
    correspondente já coletada, a média de mercado dela;
  - docs/data/taxas-juros.json e docs/data/taxas-juros.csv: os dados abertos
    da seção, no mesmo formato das demais séries do site.

O índice e cada página de modalidade levam um Dataset schema.org gerado do
retrato (dataset_indice e dataset_modalidade), para o Google Dataset Search:
é a mesma marcação que as séries e os combustíveis já têm nas páginas deles
e que esta seção só tinha embutida no catálogo de /dados/.

Sem rede e sem data de hoje no conteúdo: a página só muda quando o retrato
muda, como as demais páginas geradas de retrato. A tabela é fiel à fonte:
nenhuma instituição omitida e taxa de 0,00% mantida como o Banco Central
publica, com nota editorial na página. Nada aqui é recomendação de
instituição ou de crédito, e as páginas dizem isso em destaque.

Chamado por build_indicadores.main().

    python scripts/build_juros.py
"""

from __future__ import annotations

import calendar
import csv
import io
import json
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
import juros_modalidades as jm  # noqa: E402
from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_ferramentas import e, head  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402

DOCS = ROOT / "docs"
DATA = ROOT / "data"
BASE_URL = "https://observatoriodetaxas.tec.br"
SECAO_URL = f"{BASE_URL}/taxas-de-juros/"
RETRATO = DATA / "taxas_juros.json"
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

# Nome curto de cada modalidade, só para o <title> da página (que o site
# mantém em até 70 caracteres): o nome completo da fonte fica no H1, na
# tabela e na descrição. Chave: slug da modalidade.
CURTOS = {
    "cartao-de-credito-rotativo-pessoa-fisica": "Rotativo do cartão",
    "cartao-de-credito-parcelado-pessoa-fisica": "Cartão parcelado",
    "cheque-especial-pessoa-fisica": "Cheque especial PF",
    "cheque-especial-pessoa-juridica": "Cheque especial PJ",
    "credito-consignado-inss": "Consignado INSS",
    "credito-consignado-privado": "Consignado privado",
    "credito-consignado-publico": "Consignado público",
    "credito-pessoal-nao-consignado": "Crédito pessoal não consignado",
    "desconto-de-cheques-pessoa-fisica": "Desconto de cheques PF",
    "desconto-de-cheques-pessoa-juridica": "Desconto de cheques PJ",
    "financiamento-de-veiculos": "Financiamento de veículos",
    "aquisicao-de-outros-bens": "Aquisição de outros bens",
    "arrendamento-mercantil-de-veiculos": "Arrendamento de veículos",
    "capital-de-giro-ate-365-dias-pessoa-juridica": "Capital de giro até 365 dias",
    "capital-de-giro-ate-365-dias-pos-fixado-pessoa-juridica": "Giro até 365 dias pós-fixado",
    "capital-de-giro-acima-de-365-dias-pessoa-juridica": "Capital de giro acima de 365 dias",
    "capital-de-giro-acima-de-365-dias-pos-fixado-pessoa-juridica": "Capital de giro longo pós-fixado",
    "conta-garantida-pessoa-juridica": "Conta garantida PJ",
    "conta-garantida-pos-fixado-pessoa-juridica": "Conta garantida PJ pós-fixada",
    "desconto-de-duplicatas": "Desconto de duplicatas",
    "antecipacao-de-faturas-de-cartao": "Antecipação de faturas",
    "vendor": "Vendor",
    "adiantamento-sobre-contratos-de-cambio": "ACC em moeda estrangeira",
    "financiamento-imobiliario-taxas-de-mercado-prefixado": "Imobiliário de mercado prefixado",
    "financiamento-imobiliario-taxas-de-mercado-tr": "Imobiliário de mercado (TR)",
    "financiamento-imobiliario-taxas-de-mercado-ipca": "Imobiliário de mercado (IPCA)",
    "financiamento-imobiliario-taxas-reguladas-prefixado": "Imobiliário regulado prefixado",
    "financiamento-imobiliario-taxas-reguladas-tr": "Imobiliário regulado (TR)",
    "financiamento-imobiliario-taxas-reguladas-ipca": "Imobiliário regulado (IPCA)",
}

# A ressalva sai no padrão Callout do Refy (estudo do item 7 do mapa):
# tom warn, título curto e role="note", na folha docs/callout.css. É o
# aviso que protege o leitor de ler a média como oferta; o texto é o
# mesmo de antes, só a estrutura e a apresentação mudaram.
AVISO_TITULO = "Antes de ler a tabela"
AVISO = (
    "A ordem é só numérica, da menor para a maior taxa média, e não avalia atendimento, prazo, "
    "tarifas ou segurança de nenhuma instituição. A taxa de cada linha é a média dos contratos "
    "fechados na janela indicada, ponderada pelo valor contratado: ela não é oferta nem cotação "
    "para um contrato novo, e mistura clientes de perfis de risco diferentes, que pagam taxas "
    "diferentes na mesma instituição. Para contratar, a comparação é pelo Custo Efetivo Total "
    "(CET), que a instituição é obrigada a informar antes da assinatura. O Observatório não "
    "recomenda instituição nem operação de crédito."
)
NOTA_ZERO = (
    "A tabela reproduz a fonte sem omitir instituição. Quando uma instituição aparece com "
    "0,00%, é o valor que o Banco Central publica para ela naquela janela: a média que a "
    "instituição informou para os contratos do período. Taxa de 0,00% nesta tabela não é oferta "
    "de crédito gratuito nem condição promocional aberta a novos contratos."
)

# Estilo do padrão Table do Refy nas páginas de modalidade: controles de
# busca, botões de ordenação nos cabeçalhos e estado vazio. Mora aqui, como
# css_extra só destas páginas, para não mudar a folha compartilhada do site
# inteiro. Os paddings são os tokens da família (--table-cell-padding: 14px;
# --table-heading-padding: 10px 14px), e cor, fundo e raio vêm dos tokens
# do Tema Vidro (--papel, --linha, --carimbo, --surface).
TABELA_CSS = """
.tabela-controles{margin:0 0 .8rem}
.tabela-dica{color:var(--papel-70);font-size:.9rem;margin:.2rem 0 .6rem}
.tabela-busca-rotulo{display:block;font-family:"IBM Plex Mono",monospace;
font-size:.64rem;letter-spacing:.1em;text-transform:uppercase;
color:var(--papel-45);margin:0 0 .35rem}
.tabela-busca{width:min(420px,100%);padding:10px 14px;border:1px solid var(--linha);
border-radius:10px;background:color-mix(in srgb, var(--surface, #fff) 92%, transparent);
color:var(--papel);font:inherit;font-size:.95rem}
.tabela-busca:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.tabela-status{color:var(--papel-45);font-size:.84rem;margin:.45rem 0 0;min-height:1.2em}
table.tabela-refy{min-width:600px}
.tabela-refy td.num,.tabela-refy th[data-ordem="numero"]{text-align:right}
.tabela-ordena{display:inline-flex;align-items:center;gap:.35rem;background:none;
border:0;padding:0;margin:0;font:inherit;color:inherit;letter-spacing:inherit;
text-transform:inherit;cursor:pointer}
.tabela-ordena:focus-visible{outline:2px solid var(--carimbo);outline-offset:2px}
.tabela-refy th[aria-sort="ascending"] .tabela-ordena::after{content:"↑";color:var(--carimbo)}
.tabela-refy th[aria-sort="descending"] .tabela-ordena::after{content:"↓";color:var(--carimbo)}
.tabela-refy th[data-ordem] .tabela-ordena:hover::after{content:"↕";color:var(--papel-45)}
.tabela-refy th[aria-sort] .tabela-ordena:hover::after{content:none}
.tabela-refy tr[hidden]{display:none}
.tabela-vazia td{text-align:left;white-space:normal;color:var(--papel-70);padding:14px}
"""


def fmt_pct(v: float) -> str:
    return f"{fmt_num(v, 2)}%"


def data_extensa(iso: str) -> str:
    """'2026-12-04' em '4 de dezembro de 2026'."""
    ano, mes, dia = (int(p) for p in iso.split("-"))
    return f"{dia} de {MESES[mes - 1]} de {ano}"


def mes_extenso(ano_mes: str) -> str:
    """'2026-11' em 'novembro de 2026'."""
    ano, mes = (int(p) for p in ano_mes.split("-"))
    return f"{MESES[mes - 1]} de {ano}"


def titulo_curto(nome_fonte: str) -> str:
    """Nome da modalidade na fonte, em forma de título de página."""
    return (nome_fonte
            .replace(" - Prefixado", " prefixado")
            .replace(" - Pós-fixado referenciado em juros flutuantes", " pós-fixado (juros flutuantes)")
            .replace(" - Pós-fixado referenciado em TR", " pós-fixado (TR)")
            .replace(" - Pós-fixado referenciado em IPCA", " pós-fixado (IPCA)")
            .replace(" - Pós-fixado referenciado em moeda estrangeira", " pós-fixado (moeda estrangeira)"))


def resumo(instituicoes: list[dict]) -> dict:
    """Menor, mediana e maior taxa ao mês de uma modalidade."""
    taxas = [i["taxa_mes"] for i in instituicoes]
    return {"n": len(taxas), "menor": min(taxas), "mediana": median(taxas), "maior": max(taxas)}


def janela_texto(m: dict) -> str:
    if m["tipo"] == "diaria":
        return f"{data_extensa(m['inicio'])} a {data_extensa(m['fim'])}"
    return mes_extenso(m["ano_mes"])


def janela_curta(m: dict) -> str:
    if m["tipo"] == "diaria":
        di = m["inicio"]
        df = m["fim"]
        return (f"{int(di[8:])}/{int(di[5:7])} a {int(df[8:])}/{int(df[5:7])}/{df[:4]}")
    return mes_extenso(m["ano_mes"])


def carregar() -> dict:
    return json.loads(RETRATO.read_text(encoding="utf-8"))


def bloco_media_sgs(m: dict) -> str:
    """A média de mercado da família, da série do SGS já coletada, se houver."""
    chave = jm.POR_CHAVE[(m["codigo_segmento"], m["codigo_modalidade"])]
    codigo = chave["serie_media"]
    if not codigo:
        return ""
    pts = bi.load_history(codigo)
    if not pts:
        return ""
    ult = pts[-1]
    slug = bi.PAGINAS[codigo]["slug"]
    return f"""
<section class="card" aria-labelledby="media-t"><h2 id="media-t">A média do sistema nesta família</h2>
<p>O Banco Central também calcula a taxa média desta família de modalidades sobre os contratos em
carteira, publicada na <a href="/indicadores/{slug}/">série {codigo} do SGS</a>: <strong>{e(bi.valor(codigo, ult['valor']))}</strong> em
{e(bi.data_ref(codigo, ult['dt']))}. Ela cobre o financiamento imobiliário com taxas de mercado de pessoas físicas
com todas as indexações juntas. Não é a média da tabela acima, que traz só os contratos novos do mês,
separados por instituição e por indexação.</p>
</section>"""


def distribuicao_secao() -> list[dict]:
    """Os arquivos abertos da seção, como distribuição dos Datasets dela."""
    return [
        {"@type": "DataDownload", "encodingFormat": "application/json",
         "contentUrl": f"{BASE_URL}/data/taxas-juros.json"},
        {"@type": "DataDownload", "encodingFormat": "text/csv",
         "contentUrl": f"{BASE_URL}/data/taxas-juros.csv"},
    ]


def dataset_indice(retrato: dict) -> dict:
    """Dataset schema.org da seção inteira, para o Google Dataset Search.

    Gerado do retrato: contagens, janela diária mais recente e data da
    coleta vêm do arquivo, para a marcação nunca divergir da página. O
    mesmo conjunto já aparece embutido no catálogo de /dados/ (build_dados);
    aqui ele fica na página de destino da própria seção.
    """
    modalidades = retrato["modalidades"]
    total = sum(len(m["instituicoes"]) for m in modalidades)
    diaria = next(m for m in modalidades if m["tipo"] == "diaria")
    return {
        "@context": "https://schema.org", "@type": "Dataset",
        "@id": f"{SECAO_URL}#dataset",
        "name": "Taxas de juros de operações de crédito por instituição financeira",
        "description": (f"Taxa média de juros das {len(modalidades)} modalidades de crédito por "
                        f"instituição financeira ({total} linhas de instituições), nas janelas "
                        "de apuração do Banco Central do Brasil (cinco dias úteis; médias "
                        "mensais no financiamento imobiliário), coletada do serviço Olinda "
                        "taxaJuros v2 e republicada pelo Observatório de Taxas. A janela "
                        f"diária mais recente vai de {data_extensa(diaria['inicio'])} a "
                        f"{data_extensa(diaria['fim'])}."),
        "url": SECAO_URL, "inLanguage": "pt-BR", "isAccessibleForFree": True,
        "license": bi.ODBL_URL,
        "creator": {"@type": "Organization", "name": "Banco Central do Brasil",
                    "url": "https://www.bcb.gov.br/"},
        "provider": {"@type": "Organization", "name": "Banco Central do Brasil",
                     "url": "https://www.bcb.gov.br/"},
        "publisher": {"@type": "Organization", "name": "Observatório de Taxas",
                      "url": f"{BASE_URL}/"},
        "spatialCoverage": {"@type": "Place", "name": "Brasil"},
        "dateModified": retrato["coletado_em"],
        "distribution": distribuicao_secao() + [
            {"@type": "DataDownload", "encodingFormat": "application/vnd.oai.openapi+json",
             "contentUrl": f"{BASE_URL}/openapi.json",
             "name": "OpenAPI — descrição dos arquivos de dados do Observatório de Taxas"}],
    }


def dataset_modalidade(m: dict, r: dict, titulo: str, periodo_desc: str) -> dict:
    """Dataset schema.org da modalidade, gerado da linha dela no retrato.

    A distribuição aponta para os arquivos da seção, que é onde as linhas
    desta modalidade estão (não há arquivo por modalidade).
    """
    url = f"{SECAO_URL}{m['slug']}/"
    if m["tipo"] == "diaria":
        cobertura = f"{m['inicio']}/{m['fim']}"
    else:
        ano, mes = (int(p) for p in m["ano_mes"].split("-"))
        cobertura = f"{m['ano_mes']}-01/{m['ano_mes']}-{calendar.monthrange(ano, mes)[1]:02d}"
    return {
        "@context": "https://schema.org", "@type": "Dataset",
        "@id": f"{url}#dataset",
        "name": f"{titulo} ({m['segmento']}) — taxa média por instituição financeira",
        "description": (f"Taxa média de {titulo.lower()} por instituição financeira "
                        f"{periodo_desc}: {r['n']} instituições, menor de {fmt_pct(r['menor'])} "
                        f"ao mês, mediana de {fmt_pct(r['mediana'])} e maior de "
                        f"{fmt_pct(r['maior'])}, do conjunto \"Taxas de juros de operações de "
                        "crédito por instituição financeira\" do Banco Central do Brasil "
                        "(serviço Olinda taxaJuros v2), republicado pelo Observatório de Taxas."),
        "url": url, "inLanguage": "pt-BR", "isAccessibleForFree": True,
        "license": bi.ODBL_URL,
        "creator": {"@type": "Organization", "name": "Banco Central do Brasil",
                    "url": "https://www.bcb.gov.br/"},
        "provider": {"@type": "Organization", "name": "Banco Central do Brasil",
                     "url": "https://www.bcb.gov.br/"},
        "publisher": {"@type": "Organization", "name": "Observatório de Taxas",
                      "url": f"{BASE_URL}/"},
        "spatialCoverage": {"@type": "Place", "name": "Brasil"},
        "temporalCoverage": cobertura,
        "variableMeasured": {"@type": "PropertyValue", "name": "Taxa média de juros",
                             "unitText": "% ao mês"},
        "distribution": distribuicao_secao(),
        "isPartOf": {"@id": f"{SECAO_URL}#dataset"},
    }


def sem_marcacao(texto: str) -> str:
    """Nome de instituição vindo do Banco Central, para o texto do FAQ.

    O FAQ vai cru para o HTML do acordeão e para o JSON-LD (o mesmo texto
    nos dois), então não dá para escapar aqui sem aparecer &amp; no JSON-LD.
    Nome de banco não tem < nem >: tirá-los impede que um dado da fonte
    abra uma tag na página."""
    return str(texto).replace("<", "").replace(">", "")


def pagina_modalidade(m: dict, coletado_em: str) -> str:
    titulo = titulo_curto(m["modalidade"])
    r = resumo(m["instituicoes"])
    menor = m["instituicoes"][0]
    url = f"{SECAO_URL}{m['slug']}/"
    janela = janela_texto(m)
    if m["tipo"] == "diaria":
        periodo_desc = f"na janela de cinco dias úteis de {janela}"
        metodo_janela = ("As modalidades desta seção são apuradas em janelas de cinco dias úteis: cada "
                          "publicação cobre os contratos fechados naqueles cinco dias.")
    else:
        periodo_desc = f"no mês de {janela}"
        metodo_janela = ("O financiamento imobiliário é apurado em média mensal: cada publicação cobre os "
                          "contratos fechados naquele mês.")
    title = f"{CURTOS[m['slug']]} por banco: menor de {fmt_pct(r['menor'])} ao mês"
    desc = (f"Taxa média de {titulo.lower()} por instituição financeira {periodo_desc}: "
            f"menor de {fmt_pct(r['menor'])} ao mês, mediana de {fmt_pct(r['mediana'])} e maior de "
            f"{fmt_pct(r['maior'])}, em {r['n']} instituições, nos dados do Banco Central.")
    crumb_html, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Taxas de juros por banco", SECAO_URL),
        (titulo, url)])
    perguntas = [
        (f"Qual é a menor taxa média de {titulo.lower()} nesta publicação?",
         f"A menor é a de {sem_marcacao(menor['nome'])}, {fmt_pct(menor['taxa_mes'])} ao mês "
         f"({fmt_pct(menor['taxa_ano'])} ao ano). É a média dos contratos daquela instituição "
         f"{periodo_desc}, e não uma oferta aberta a qualquer cliente: a taxa de um contrato "
         "novo depende do perfil de quem contrata."),
        ("A taxa da tabela é a que eu vou pagar se contratar?",
         "Não. A tabela mostra médias de contratos já fechados, ponderadas pelo valor. A taxa de "
         "um contrato novo varia com o perfil de risco, o prazo, o valor e as garantias, e a "
         "comparação correta entre propostas é pelo Custo Efetivo Total (CET), que inclui juros, "
         "tarifas e seguros e que a instituição deve informar antes da assinatura."),
        (f"Por que a referência é {janela}, e não a semana atual?",
         "Porque o Banco Central publica estas médias com defasagem, em geral de 14 dias úteis "
         "entre a janela e a divulgação, o tempo de as instituições enviarem os dados e de a "
         "apuração fechar. A data em destaque nesta página é a da janela apurada, para o número "
         "nunca parecer mais novo do que é."),
        ("Por que uma instituição conhecida não aparece na tabela?",
         "Segundo o Banco Central, uma instituição pode não aparecer porque não fez operações "
         "nesta modalidade no período ou porque não prestou as informações no prazo previsto. A "
         "ausência não é nota nem punição, é o retrato da janela."),
    ]
    jsonld = (jsonld_script(dataset_modalidade(m, r, titulo, periodo_desc)) + "\n"
              + faq_ld(url, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    linhas = ""
    for pos, i in enumerate(m["instituicoes"], 1):
        linhas += (f'<tr><td class="num">{pos}</td><td>{e(i["nome"])}</td>'
                   f'<td class="num">{fmt_pct(i["taxa_mes"])}</td>'
                   f'<td class="num">{fmt_pct(i["taxa_ano"])}</td></tr>')
    corpo = f"""<article>
<h1>{e(titulo)} <span class="mut">({e(m['segmento'])})</span></h1>
<p class="lead">A taxa média de {e(titulo.lower())} por instituição financeira, nos contratos fechados
{e(periodo_desc)}. A tabela é completa, como o Banco Central publica, e está ordenada da menor
para a maior taxa média ao mês.</p>
<section class="card destaque" aria-labelledby="janela-t"><h2 id="janela-t">Janela de apuração</h2>
<p class="valor">{e(janela)}</p>
<p>{e("Cinco dias úteis de contratos." if m["tipo"] == "diaria" else "Média mensal dos contratos.")} Retrato coletado pelo Observatório em {e(coletado_em)}.
A publicação destas médias pelo Banco Central tem defasagem habitual de 14 dias úteis.</p>
<p>Menor taxa média: <strong>{fmt_pct(r['menor'])}</strong> ao mês ({e(menor['nome'])}).
Mediana das instituições: <strong>{fmt_pct(r['mediana'])}</strong> ao mês.
Maior: <strong>{fmt_pct(r['maior'])}</strong> ao mês. Instituições na janela: <strong>{r['n']}</strong>.</p>
<p><a class="pill" href="/taxas-de-juros/">Todas as modalidades</a>
<a class="pill" href="/dados/">Baixar os dados</a></p></section>
<div class="callout callout-warn" role="note">
<p class="callout-titulo">{AVISO_TITULO}</p>
<p>{AVISO}</p>
</div>
<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">As instituições, da menor para a maior taxa média</h2>
<div class="tabela-controles" data-tabela-controles hidden>
<p class="tabela-dica">Ordene por qualquer coluna nos cabeçalhos, ou busque a instituição pelo nome.
A coluna Posição marca a ordem padrão, da menor para a maior taxa ao mês.</p>
<label class="tabela-busca-rotulo" for="busca-{m['slug']}">Buscar instituição</label>
<input class="tabela-busca" type="search" id="busca-{m['slug']}" data-tabela-busca
placeholder="Nome da instituição" autocomplete="off"/>
<p class="tabela-status" data-tabela-status role="status"></p>
</div>
<div class="rolagem"><table class="tabela-refy" data-tabela><caption>Taxa média de {e(titulo.lower())} por instituição, {e(periodo_desc)}</caption>
<thead><tr><th scope="col" data-ordem="numero">Posição</th><th scope="col" data-ordem="texto">Instituição</th>
<th scope="col" data-ordem="numero" aria-sort="ascending">Taxa ao mês</th>
<th scope="col" data-ordem="numero">Taxa ao ano</th></tr></thead>
<tbody>{linhas}</tbody>
<tbody class="tabela-vazia" data-tabela-vazia hidden><tr><td colspan="4">Nenhuma instituição
encontrada para a busca. Apague o texto da busca para ver a tabela completa.</td></tr></tbody>
</table></div>
</section>
{bloco_media_sgs(m)}
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como o Banco Central calcula</h2>
<p>Cada taxa é a média das taxas pactuadas nas operações da instituição no período, ponderada pelos
valores contratados, e representa o custo efetivo médio da operação: a taxa praticada mais os encargos
fiscais e operacionais. {e(metodo_janela)} Os números vêm do conjunto "Taxas de juros de operações de
crédito por instituição financeira", do Banco Central, servido pelo serviço Olinda taxaJuros v2 e
republicado aqui sob a licença ODbL, a mesma das séries do SGS.</p>
<p>{NOTA_ZERO}</p>
</section>
{faq_html(perguntas)}
</article>"""
    rodape = f"""
</main>
<footer>Fonte: Banco Central do Brasil, conjunto "Taxas de juros de operações de crédito por instituição
financeira" (serviço Olinda taxaJuros v2), licença ODbL. Republicado pelo Observatório de Taxas sem
omitir instituição e sem alterar valores. Esta página não é recomendação de instituição nem de crédito.
</footer>
</div></body></html>
"""
    return com_acordeao(head(title, desc, url, jsonld, crumb_html, ["tabela.js?v=1"],
                             css_extra=TABELA_CSS) + corpo + rodape)


def pagina_indice(retrato: dict) -> str:
    modalidades = retrato["modalidades"]
    title = "Taxas de juros de crédito por banco | Observatório de Taxas"
    desc = ("A taxa média de juros de cada modalidade de crédito por instituição financeira, na janela "
            "mais recente publicada pelo Banco Central: menor, mediana e maior de 29 modalidades de "
            "pessoa física e jurídica.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("Taxas de juros por banco", SECAO_URL)])
    lista = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": "Taxas de juros de crédito por banco", "url": SECAO_URL,
        "numberOfItems": len(modalidades),
        "itemListElement": [{"@type": "ListItem", "position": i,
                             "url": f"{SECAO_URL}{m['slug']}/",
                             "name": f"{titulo_curto(m['modalidade'])} ({m['segmento']})"}
                            for i, m in enumerate(modalidades, 1)],
    }
    jsonld = (jsonld_script(dataset_indice(retrato)) + "\n" + jsonld_script(lista) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    grupos = [("Pessoa Física", [m for m in modalidades if m["segmento"] == "Pessoa Física" and m["tipo"] == "diaria"]),
              ("Financiamento imobiliário (médias mensais)", [m for m in modalidades if m["tipo"] == "mensal"]),
              ("Pessoa Jurídica", [m for m in modalidades if m["segmento"] == "Pessoa Jurídica"])]
    blocos = []
    for nome_grupo, itens in grupos:
        linhas = ""
        for m in itens:
            r = resumo(m["instituicoes"])
            linhas += (f'<tr><td><a href="/taxas-de-juros/{m["slug"]}/">{e(titulo_curto(m["modalidade"]))}</a></td>'
                       f'<td class="num">{r["n"]}</td>'
                       f'<td class="num">{fmt_pct(r["menor"])}</td>'
                       f'<td class="num">{fmt_pct(r["mediana"])}</td>'
                       f'<td class="num">{fmt_pct(r["maior"])}</td>'
                       f'<td>{e(janela_curta(m))}</td></tr>')
        gid = "g-" + "".join(c if c.isalnum() else "-" for c in nome_grupo.lower())
        blocos.append(f'<h2 class="grupo" id="{gid}">{e(nome_grupo)}</h2>'
                      '<div class="rolagem"><table class="tabela-hub">'
                      f'<caption>Modalidades de {e(nome_grupo.lower())}: instituições, menor, mediana e maior taxa ao mês</caption>'
                      '<thead><tr><th scope="col">Modalidade</th><th scope="col">Instituições</th>'
                      '<th scope="col">Menor</th><th scope="col">Mediana</th><th scope="col">Maior</th>'
                      '<th scope="col">Janela</th></tr></thead>'
                      f'<tbody>{linhas}</tbody></table></div>')
    janela_diaria = next(m for m in modalidades if m["tipo"] == "diaria")
    corpo = f"""<article>
<h1>Taxas de juros de crédito por banco</h1>
<p class="lead">A taxa média que cada instituição financeira cobrou em cada modalidade de crédito, na
janela mais recente publicada pelo Banco Central do Brasil. As modalidades de crédito andam em janelas
de cinco dias úteis (a mais recente vai de {e(data_extensa(janela_diaria['inicio']))} a
{e(data_extensa(janela_diaria['fim']))}) e o financiamento imobiliário sai em médias mensais.</p>
<div class="callout callout-warn" role="note">
<p class="callout-titulo">{AVISO_TITULO}</p>
<p>{AVISO}</p>
</div>
<p class="mut">Cada modalidade tem uma página com a tabela completa de instituições, ordenada da menor
para a maior taxa média, e a janela de apuração em destaque. Os dados também estão em
<a href="/dados/">dados abertos</a>, em JSON e CSV. Para estimar o custo de rolar uma dívida com as
taxas médias do sistema, veja <a href="/quanto-custa-o-credito/">quanto custa o crédito</a>.</p>
{"".join(blocos)}
<section class="card" aria-labelledby="met-t"><h2 id="met-t">De onde vêm os números</h2>
<p>Do conjunto "Taxas de juros de operações de crédito por instituição financeira", do Banco Central,
servido pelo serviço Olinda taxaJuros v2 e republicado sob a licença ODbL. Cada taxa é a média das
taxas pactuadas nas operações do período, ponderada pelos valores contratados, e representa o custo
efetivo médio da operação, com os encargos fiscais e operacionais. A publicação tem defasagem habitual
de 14 dias úteis, e o Observatório atualiza esta seção uma vez por semana. Instituição que não aparece
numa modalidade não fez operações nela no período ou não informou os dados no prazo, segundo o próprio
Banco Central.</p>
<p>{NOTA_ZERO}</p>
</section>
</article>"""
    rodape = """
</main>
<footer>Fonte: Banco Central do Brasil, conjunto "Taxas de juros de operações de crédito por instituição
financeira" (serviço Olinda taxaJuros v2), licença ODbL. Republicado pelo Observatório de Taxas sem
omitir instituição e sem alterar valores. Esta seção não é recomendação de instituição nem de crédito.
</footer>
</div></body></html>
"""
    return head(title, desc, SECAO_URL, jsonld, crumb_html, []) + corpo + rodape


def csv_completo(retrato: dict) -> str:
    """CSV de todas as modalidades e instituições, no dialeto do site."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["modalidade", "segmento", "tipo", "janela", "instituicao", "cnpj8",
                "posicao", "taxa_ao_mes", "taxa_ao_ano"])
    for m in retrato["modalidades"]:
        if m["tipo"] == "diaria":
            janela = (f"{m['inicio'][8:]}/{m['inicio'][5:7]}/{m['inicio'][:4]} a "
                      f"{m['fim'][8:]}/{m['fim'][5:7]}/{m['fim'][:4]}")
        else:
            janela = f"{m['ano_mes'][5:]}/{m['ano_mes'][:4]}"
        for pos, i in enumerate(m["instituicoes"], 1):
            w.writerow([m["modalidade"], m["segmento"], m["tipo"], janela, i["nome"], i["cnpj8"],
                        pos, str(i["taxa_mes"]).replace(".", ","),
                        str(i["taxa_ano"]).replace(".", ",")])
    return "﻿" + buf.getvalue()


def main(argv: list[str] | None = None) -> None:
    retrato = carregar()
    coletado_em = data_extensa(retrato["coletado_em"])
    secao = DOCS / "taxas-de-juros"
    secao.mkdir(parents=True, exist_ok=True)
    for m in retrato["modalidades"]:
        out = secao / m["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina_modalidade(m, coletado_em), encoding="utf-8")
    (secao / "index.html").write_text(pagina_indice(retrato), encoding="utf-8")
    dados = DOCS / "data"
    dados.mkdir(parents=True, exist_ok=True)
    (dados / "taxas-juros.json").write_text(
        json.dumps(retrato, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (dados / "taxas-juros.csv").write_text(csv_completo(retrato), encoding="utf-8", newline="")
    total = sum(len(m["instituicoes"]) for m in retrato["modalidades"])
    print(f"Juros por banco: índice + {len(retrato['modalidades'])} páginas de modalidade "
          f"({total} linhas) + dados abertos em docs/data/.")


if __name__ == "__main__":
    main()
