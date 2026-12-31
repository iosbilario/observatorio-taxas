#!/usr/bin/env python3
"""
build_combustiveis.py — Preços de combustíveis da ANP (/combustiveis/).

Gera, a partir do retrato data/combustiveis.json (coletado semanalmente
por scripts/fetch_combustiveis.py do Levantamento de Preços de
Combustíveis da ANP):

  - docs/combustiveis/index.html: a página nacional, com o último valor
    semanal dos cinco produtos do catálogo, o gráfico do histórico mensal
    de cada um desde 2001, a tabela ano a ano e o índice dos estados;
  - docs/combustiveis/<uf>/index.html: uma página por estado, só com
    gasolina comum e botijão (o recorte aprovado), com a média estadual
    oficial da semana, a comparação com a média nacional, os últimos
    12 meses dos dois produtos e o bloco do ICE-UF do estado;
  - docs/combustiveis/indice/index.html: a página do Índice de
    Combustíveis por Estado (ICE-UF), com o ranking da edição mais
    recente, a metodologia publicada e o registro de mudanças;
  - docs/combustiveis/indice/<mes>/index.html: uma página por edição
    arquivada do índice (todas menos a mais recente, que mora no
    endereço curto);
  - docs/embed-indice.html: o quadro incorporável do ranking, para a
    imprensa e os parceiros, no padrão dos demais embeds do site;
  - docs/data/combustiveis.json e docs/data/combustiveis.csv: os dados
    abertos da seção;
  - data/indices-uf.json: o ICE-UF (scripts/indice_combustiveis.py),
    calculado das médias mensais do retrato, e a cópia pública dele em
    docs/data/indices-uf.json.

Sem rede e sem data de hoje no conteúdo: a página só muda quando o
retrato muda. As médias são as oficiais da ANP, como vêm nas planilhas
agregadas (Brasil e estados ponderados pelas vendas, segundo a agência),
nunca recalculadas aqui. A semana de referência fica em destaque no topo
de cada página, porque a pesquisa é semanal e o dado mais novo tem dias
de idade quando sai: nada aqui é preço do dia.

Chamado por build_indicadores.main().

    python scripts/build_combustiveis.py
"""

from __future__ import annotations

import csv
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import combustiveis_catalogo as cc  # noqa: E402
import indice_combustiveis  # noqa: E402
from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_ferramentas import e, head  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402

DOCS = ROOT / "docs"
DATA = ROOT / "data"
BASE_URL = "https://observatoriodetaxas.tec.br"
SECAO_URL = f"{BASE_URL}/combustiveis/"
RETRATO = DATA / "combustiveis.json"
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
MES_CURTO = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

CSS_GRAF = """
.graf-precos{width:100%;height:auto;display:block}
.graf-precos .gl{fill:none;stroke:var(--carimbo);stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
.graf-precos .ge{stroke:var(--linha);stroke-width:1}
.graf-precos .gt{font-size:11px;fill:var(--neutro)}
.graf-precos .gp{fill:var(--carimbo)}
"""

FONTE_RODAPE = """Fonte: Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP),
Levantamento de Preços de Combustíveis (LPC), dados abertos sob o Decreto nº 8.777/2016.
Republicado pelo Observatório de Taxas com os valores como a ANP publica, sem recalcular médias."""

# Estilo do padrão Table do Refy (docs/tabela.js) na página do índice: os
# mesmos tokens da família e do Tema Vidro das páginas de modalidade de
# /taxas-de-juros/ (lá, TABELA_CSS em scripts/build_juros.py), aqui como
# css_extra só da página do ICE-UF, para não mudar a folha compartilhada.
# Sem a busca do padrão: são 27 linhas, não uma lista longa, e a busca do
# tabela.js filtra pela segunda coluna anunciando "instituições".
TABELA_CSS = """
.tabela-controles{margin:0 0 .8rem}
.tabela-dica{color:var(--papel-70);font-size:.9rem;margin:.2rem 0 .6rem}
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
"""

INDICE_URL = f"{SECAO_URL}{cc.PAGINA_INDICE['slug']}/"


def fmt_nota(v: float) -> str:
    """Nota e componentes do ICE-UF: uma casa, vírgula decimal."""
    return fmt_num(v, 1)


def salario_minimo_vigente() -> float | None:
    """O salário mínimo vigente, da série 1619 do SGS (data/1619.json,
    o mesmo arquivo das páginas-pergunta). None se o arquivo faltar: a
    tradução de poder de compra some da ficha, sem chutar valor."""
    try:
        bruto = json.loads((DATA / "1619.json").read_text(encoding="utf-8"))
        return float(str(bruto["valor"]).replace(",", "."))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def edicao_atual(indice: dict) -> dict:
    return indice["edicoes"][-1]


def ordenados(edicao: dict) -> list[dict]:
    """Os resultados da edição na ordem do ranking: da maior para a
    menor nota, sem a linha do Brasil (que é a referência, não um
    concorrente). Empate de nota desempata pelo nome, para a ordem ser
    estável entre regenerações."""
    ufs = [r for r in edicao["resultados"] if r["uf"] != "BR"]
    return sorted(ufs, key=lambda r: (-r["nota"], r["nome"]))


def posicao(edicao: dict, uf: str) -> int | None:
    """A posição da UF no ranking da edição (1 = maior nota). None se a
    UF está sem dados na edição."""
    for i, r in enumerate(ordenados(edicao), 1):
        if r["uf"] == uf:
            return i
    return None


def resultado_da_uf(edicao: dict, uf: str) -> dict | None:
    for r in edicao["resultados"]:
        if r["uf"] == uf:
            return r
    return None


def fmt_rs(v: float) -> str:
    return f"R$ {fmt_num(v, 2)}"


def data_extensa(iso: str) -> str:
    ano, mes, dia = (int(p) for p in iso.split("-"))
    return f"{dia} de {MESES[mes - 1]} de {ano}"


def semana_extensa(semana: dict) -> str:
    return f"{data_extensa(semana['inicio'])} a {data_extensa(semana['fim'])}"


def mes_extenso(ano_mes: str) -> str:
    ano, mes = (int(p) for p in ano_mes.split("-"))
    return f"{MESES[mes - 1]} de {ano}"


def _mes_idx(ano_mes: str) -> int:
    ano, mes = (int(p) for p in ano_mes.split("-"))
    return ano * 12 + mes


def grafico_mensal(pontos: list[dict], rotulo: str) -> str:
    """SVG do histórico mensal: linha quebrada nas lacunas (a pesquisa já
    parou por semanas, como em 2020), com os anos no eixo de baixo e o
    menor e o maior valor marcados."""
    if len(pontos) < 2:
        return ""
    w, h = 720, 230
    esq, dir_, topo, base = 8, 8, 16, 26
    vs = [p["medio"] for p in pontos]
    lo, hi = min(vs), max(vs)
    if hi == lo:
        hi = lo + 1
    i0, i1 = _mes_idx(pontos[0]["mes"]), _mes_idx(pontos[-1]["mes"])

    def x(p):
        return esq + (_mes_idx(p["mes"]) - i0) / (i1 - i0) * (w - esq - dir_)

    def y(v):
        return topo + (hi - v) / (hi - lo) * (h - topo - base)

    partes, ant = [], None
    for p in pontos:
        cmd = "M" if ant is None or _mes_idx(p["mes"]) - _mes_idx(ant["mes"]) > 1 else "L"
        partes.append(f'{cmd}{x(p):.1f} {y(p["medio"]):.1f}')
        ant = p
    ult = pontos[-1]
    anos = ""
    for ano in range(int(pontos[0]["mes"][:4]), int(pontos[-1]["mes"][:4]) + 1):
        if ano % 5 and ano != int(pontos[-1]["mes"][:4]):
            continue
        xa = esq + (ano * 12 + 1 - i0) / (i1 - i0) * (w - esq - dir_)
        anos += f'<text class="gt" x="{xa:.0f}" y="{h - 8}">{ano}</text>'
    return (
        f'<svg class="graf-precos" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="{e(rotulo)}: histórico mensal de {e(mes_extenso(pontos[0]["mes"]))} a '
        f'{e(mes_extenso(pontos[-1]["mes"]))}, de {fmt_rs(lo)} a {fmt_rs(hi)}">'
        f'<line class="ge" x1="{esq}" y1="{y(lo):.1f}" x2="{w - dir_}" y2="{y(lo):.1f}"/>'
        f'<line class="ge" x1="{esq}" y1="{y(hi):.1f}" x2="{w - dir_}" y2="{y(hi):.1f}"/>'
        f'<text class="gt" x="{esq}" y="{y(hi) - 4:.0f}">máx {fmt_rs(hi)}</text>'
        f'<text class="gt" x="{esq}" y="{y(lo) + 14:.0f}">mín {fmt_rs(lo)}</text>'
        f'<path class="gl" d="{" ".join(partes)}"/>'
        f'<circle class="gp" cx="{x(ult):.1f}" cy="{y(ult["medio"]):.1f}" r="3.5"/>'
        f'{anos}</svg>')


def carregar() -> dict:
    return json.loads(RETRATO.read_text(encoding="utf-8"))


def semana_atual(retrato: dict) -> dict:
    return retrato["semanas"][max(retrato["semanas"])]


def semana_anterior(retrato: dict) -> dict | None:
    chaves = sorted(retrato["semanas"])
    return retrato["semanas"][chaves[-2]] if len(chaves) > 1 else None


def bloco_semana(semana: dict, coletado_em: str, nacional: bool) -> str:
    """O destaque da semana de referência, igual nas 28 páginas."""
    return f"""<section class="card destaque" aria-labelledby="semana-t"><h2 id="semana-t">Semana de referência</h2>
<p class="valor">{e(semana_extensa(semana))}</p>
<p>A ANP pesquisa os preços nos postos durante esta semana e publica o resultado na semana
seguinte, em geral na sexta-feira. O preço mais novo desta página tem, portanto, dias de idade:
é a média da semana indicada, não o preço de hoje. Retrato coletado pelo Observatório em
{e(data_extensa(coletado_em))}.</p>
</section>"""


def metodo_html() -> str:
    return """<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como a ANP levanta os preços</h2>
<p>O Levantamento de Preços de Combustíveis é uma pesquisa de campo: uma empresa contratada pela ANP
visita os postos e revendas de 459 localidades do país, com registro por aplicativo, e a agência
publica os resultados toda semana. As médias do Brasil e dos estados são as oficiais da pesquisa,
ponderadas pelas vendas informadas pelas distribuidoras, e são republicadas aqui exatamente como a
ANP as divulga, sem recálculo. A média é uma referência do que foi praticado na semana: o preço de
um posto específico pode ficar acima ou abaixo dela.</p>
<p>A pesquisa tem revisões e quebras que o leitor precisa conhecer. A ANP corrige planilhas já
publicadas de vez em quando, e esta coleta relê as semanas recentes para valer sempre a versão mais
nova. A abrangência mudou ao longo dos anos (a cobertura de localidades caiu de 555 para 459 em
2017) e a pesquisa parou por quase dois meses na troca de contrato em 2020, então o histórico longo
tem trechos que não são perfeitamente comparáveis. O produto óleo diesel desta seção é o diesel
B S500 comum, como a própria ANP anota nas planilhas; o diesel S10 e a gasolina aditivada são
produtos separados na pesquisa e não entram nestas páginas.</p>
</section>"""


def bloco_icms() -> str:
    """O cartão do ICMS dos combustíveis na página nacional: o imposto
    monofásico é um valor fixo por litro ou por quilo, igual no país
    inteiro, e os valores novos de 1º de fevereiro de 2027 já estão
    publicados (Convênios ICMS nº 127 e nº 128, de 2026, do Confaz). A
    tabela mostra o valor atual e o novo lado a lado, com a vigência
    escrita nas colunas, para a página continuar certa antes e depois
    da virada."""
    return """<section class="card" aria-labelledby="icms-t"><h2 id="icms-t">O ICMS dos combustíveis</h2>
<p>Além do preço que a ANP mede, cada litro e cada quilo de combustível carrega um ICMS de valor
fixo, o imposto monofásico ad rem: ele é cobrado uma única vez, no começo da cadeia, e o valor é
o mesmo no país inteiro, definido pelo Confaz, o conselho que reúne os estados e o Distrito
Federal. Como o valor é fixo, ele não acompanha o preço da bomba, e a Lei Complementar nº 192,
de 2022, manda revisar esse valor todo ano.</p>
<p>Os valores novos já estão publicados e começam a valer em 1º de fevereiro de 2027. Até 31 de
janeiro de 2027, valem os valores atuais.</p>
<div class="rolagem"><table class="tabela-hub"><caption>ICMS monofásico por combustível: valor atual e valor a partir de 1º de fevereiro de 2027</caption>
<thead><tr><th scope="col">Combustível</th><th scope="col">Até 31 de janeiro de 2027</th>
<th scope="col">A partir de 1º de fevereiro de 2027</th><th scope="col">Diferença</th></tr></thead>
<tbody>
<tr><td>Gasolina e etanol anidro</td><td class="num">R$ 1,57 por litro</td><td class="num">R$ 1,64 por litro</td><td class="num">+ R$ 0,07 por litro</td></tr>
<tr><td>Diesel e biodiesel</td><td class="num">R$ 1,17 por litro</td><td class="num">R$ 1,30 por litro</td><td class="num">+ R$ 0,13 por litro</td></tr>
<tr><td>GLP e GLGN</td><td class="num">R$ 1,47 por quilo</td><td class="num">R$ 1,54 por quilo</td><td class="num">+ R$ 0,07 por quilo</td></tr>
</tbody></table></div>
<p>No botijão de 13 quilos, o imposto embutido vai de R$ 19,11 para R$ 20,02, ou seja, 91 centavos
a mais por botijão. O etanol anidro é o que vai misturado à gasolina; o etanol hidratado, o da
bomba dos carros flex, não entra nesses convênios e segue com a regra de cada estado. O GLGN é o
gás liquefeito derivado do gás natural.</p>
<p>Imposto maior não quer dizer bomba mais cara no mesmo tamanho. O imposto é cobrado no começo
da cadeia e o preço final também responde ao petróleo, ao câmbio, aos estoques e à concorrência
entre postos e revendas, então o repasse ao preço que a ANP mede pode ser maior, menor ou mais
lento que a alta do imposto. O que está decidido e publicado é o valor do imposto; o efeito na
bomba aparece nas pesquisas semanais da ANP a partir de fevereiro, e é nelas que esta página o
acompanha.</p>
<p class="mut">Fonte: Confaz, Convênio ICMS nº 127, de 27 de outubro de 2026 (gasolina e etanol
anidro, alterando o Convênio ICMS nº 15, de 2023), e Convênio ICMS nº 128, de 27 de outubro de
2026 (diesel, biodiesel, GLP e GLGN, alterando o Convênio ICMS nº 199, de 2022), publicados no
Diário Oficial da União de 28 de outubro de 2026 pelo Despacho Confaz nº 50, com ratificação
nacional pelo Ato Declaratório nº 27, de 29 de outubro de 2026.</p>
</section>"""


def bloco_indice_ficha(retrato: dict, est: dict, indice: dict,
                       salario: float | None) -> str:
    """O bloco do ICE-UF na página do estado: a nota atual com os
    componentes e a posição, a dispersão interna da semana (que o
    desenho tirou da nota e reservou para a ficha) e a tradução de
    poder de compra. UF sem dados na edição atual aparece como sem
    dados, nunca com nota inventada; a dispersão e o poder de compra
    vêm do retrato semanal e saem mesmo assim."""
    edicao = edicao_atual(indice)
    mes = mes_extenso(edicao["mes"])
    semana = semana_atual(retrato)
    entrada = semana["estados"][est["uf"]]
    partes = [f'<section class="card" aria-labelledby="ice-t"><h2 id="ice-t">'
              f'Índice de Combustíveis por Estado (ICE-UF)</h2>']
    r = resultado_da_uf(edicao, est["uf"])
    if r is None:
        partes.append(
            f'<p><strong>Sem dados na edição de {e(mes)}.</strong> A ANP não publicou '
            f'todos os preços mensais de que a nota de {e(est["nome"])} precisa naquela '
            f'edição (um dos dois produtos do recorte faltou), e nota sem a decomposição '
            f'completa não é publicada. As edições e a metodologia estão na '
            f'<a href="/combustiveis/indice/">página do índice</a>.</p>')
    else:
        c = r["componentes"]
        n = len(ordenados(edicao))
        pos = posicao(edicao, est["uf"])
        partes.append(
            f'<p class="valor">{fmt_nota(r["nota"])}</p>'
            f'<p>Nota de {e(est["nome"])} na edição de {e(mes)} do ICE-UF, com o Brasil '
            f'valendo 100. Os componentes: nível da gasolina em {fmt_nota(c["a_gasolina"])}, '
            f'nível do botijão em {fmt_nota(c["b_glp"])} e variação em 12 meses em '
            f'{fmt_nota(c["d_variacao_12m"])}. Na ordem da maior para a menor nota, o estado '
            f'ficou na posição {pos} de {n}. A posição ordena pelo nível de preço em '
            f'relação ao país, e só por isso: não é nota de desempenho do estado nem de '
            f'gestão, porque distância de refinaria e de porto, imposto estadual e tamanho '
            f'do mercado entram no preço e o índice não separa essas causas.</p>')
    partes.append(
        '<p>O ICMS monofásico, o imposto de valor fixo que entra no preço da gasolina e do '
        'botijão, muda em 1º de fevereiro de 2027: passa de 1,57 para 1,64 real por litro na '
        'gasolina e de 1,47 para 1,54 real por quilo no GLP, pelos Convênios ICMS nº 127 e '
        'nº 128, de 2026, do Confaz. O valor é igual no país inteiro, então ele empurra os '
        'preços de todos os estados ao mesmo tempo e não explica a diferença entre eles. A '
        'tabela completa, com o diesel e o biodiesel, está na '
        '<a href="/combustiveis/">página de combustíveis</a>.</p>')
    g, glp = entrada["gasolina-comum"], entrada["glp"]
    cv_g = g["desvio"] / g["medio"] * 100 if g["medio"] else 0.0
    cv_glp = glp["desvio"] / glp["medio"] * 100 if glp["medio"] else 0.0
    dispersao = (
        f'<p>Dispersão interna na semana de {e(semana_extensa(semana))}: os preços da '
        f'gasolina variaram {fmt_num(cv_g, 1)}% em torno da média estadual '
        f'({g["postos"]} postos pesquisados) e os do botijão, {fmt_num(cv_glp, 1)}% '
        f'({glp["postos"]} revendas). A dispersão não entra na nota do índice: nos '
        f'estados de amostra semanal curta ela é ruidosa demais para pontuar, e fica '
        f'aqui como informação.</p>')
    pequenas = []
    if g["postos"] < 30:
        pequenas.append(f'a gasolina teve {g["postos"]} postos pesquisados')
    if glp["postos"] < 30:
        pequenas.append(f'o botijão teve {glp["postos"]} revendas pesquisadas')
    if pequenas:
        dispersao += (f'<p class="mut">Amostra pequena nesta semana: {" e ".join(pequenas)}. '
                      f'Com poucos postos, a média e a dispersão da semana são só uma '
                      f'referência.</p>')
    partes.append(dispersao)
    if salario:
        litros = salario / g["medio"] if g["medio"] else 0.0
        botijoes = salario / glp["medio"] if glp["medio"] else 0.0
        partes.append(
            f'<p>Na tradução de poder de compra: com o salário mínimo de '
            f'{fmt_rs(salario)}, os preços médios desta semana em {e(est["nome"])} compram '
            f'cerca de {fmt_num(litros, 0)} litros de gasolina ou '
            f'{fmt_num(botijoes, 0)} botijões de 13 kg.</p>')
    partes.append(
        f'<p><a class="pill" href="/combustiveis/indice/">O índice completo, '
        f'com o ranking e a metodologia</a></p></section>')
    return "".join(partes)


def pagina_nacional(retrato: dict, indice: dict | None = None) -> str:
    semana = semana_atual(retrato)
    anterior = semana_anterior(retrato)
    coletado_em = retrato["coletado_em"]
    mensal = retrato["mensal"]["brasil"]
    title = "Preços de combustíveis no Brasil | Observatório de Taxas"
    g = semana["brasil"]["gasolina-comum"]
    desc = (f"Os preços médios de gasolina comum, etanol, diesel, GNV e botijão de gás na semana de "
            f"{semana_extensa(semana)}, na pesquisa semanal da ANP: gasolina comum a {fmt_rs(g['medio'])} "
            f"o litro no Brasil, com o histórico mensal desde 2001 e a média de cada estado.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Preços de combustíveis", SECAO_URL)])
    lista = {
        "@context": "https://schema.org", "@type": "ItemList",
        "name": "Preços de combustíveis por estado", "url": SECAO_URL,
        "numberOfItems": len(cc.ESTADOS),
        "itemListElement": [{"@type": "ListItem", "position": i,
                             "url": f"{SECAO_URL}{cc.slug_estado(est['uf'])}/",
                             "name": f"Preços de combustíveis em {est['nome']}"}
                            for i, est in enumerate(cc.ESTADOS, 1)],
    }
    dataset = {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": "Preços médios de combustíveis e de GLP no Brasil e por estado (ANP, LPC)",
        "description": ("Preço médio semanal de revenda de gasolina comum, etanol hidratado, óleo "
                        "diesel, GNV e GLP P13 no Brasil e preço médio semanal de gasolina comum e "
                        "GLP por estado, com o histórico mensal desde 2001, do Levantamento de "
                        "Preços de Combustíveis da ANP, republicado pelo Observatório de Taxas."),
        "url": SECAO_URL,
        # A ANP não nomeia uma licença fechada para a série: o que vale é a
        # licença aberta do Decreto nº 8.777/2016 (livre utilização,
        # creditada a autoria ou a fonte, arts. 2º, III, e 4º).
        "license": "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm",
        "creator": {"@type": "Organization", "name": "Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP)",
                    "url": "https://www.gov.br/anp/"},
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": f"{BASE_URL}/data/combustiveis.json"},
            {"@type": "DataDownload", "encodingFormat": "text/csv",
             "contentUrl": f"{BASE_URL}/data/combustiveis.csv"}]}
    perguntas = [
        ("Por que a semana mostrada não é a semana atual?",
         f"Porque a ANP pesquisa os preços durante a semana e publica o resultado na semana seguinte, "
         f"em geral na sexta-feira. A semana mais recente publicada é a de {semana_extensa(semana)}, e "
         "ela fica em destaque no topo da página para o número nunca parecer mais novo do que é."),
        ("A média do Brasil é a média dos estados?",
         "Não. As médias do Brasil e dos estados são calculadas pela própria ANP e ponderadas pelas "
         "vendas informadas pelas distribuidoras. Quem tira a média simples dos estados chega a um "
         "número diferente do oficial. Esta página republica os valores oficiais, sem recalcular."),
        ("Por que o posto da minha rua cobra outro preço?",
         "Porque a média resume milhares de postos pesquisados no país inteiro, com mínimo e máximo "
         "bem distantes dela. Ela serve como referência do movimento dos preços, não como tabela: o "
         "preço de um posto depende da cidade, da bandeira e da concorrência local."),
        ("De onde sai o preço do botijão?",
         "Da mesma pesquisa: o GLP P13, o botijão de 13 kg vendido nas revendas de gás. O valor é por "
         "botijão, não por litro, e a média nacional dele aparece ao lado da dos combustíveis."),
    ]
    jsonld = (faq_ld(SECAO_URL, title, crumb_ld, perguntas) + "\n" + jsonld_script(lista) + "\n"
              + jsonld_script(dataset) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))

    cards = []
    for p in cc.PRODUTOS:
        atual = semana["brasil"][p["chave"]]
        delta = ""
        if anterior and p["chave"] in anterior["brasil"]:
            ant = anterior["brasil"][p["chave"]]["medio"]
            dif = atual["medio"] - ant
            sinal = "alta" if dif > 0 else "queda" if dif < 0 else "estável"
            delta = (f'<br><span class="mut">Semana anterior: {fmt_rs(ant)} '
                     f'({sinal} de {fmt_rs(abs(dif))})</span>') if dif else \
                    f'<br><span class="mut">Semana anterior: {fmt_rs(ant)} (sem mudança)</span>'
        cards.append(
            f'<section class="card" aria-labelledby="prod-{p["chave"]}"><h2 id="prod-{p["chave"]}">{e(p["nome"])}</h2>'
            f'<p class="valor">{fmt_rs(atual["medio"])}</p>'
            f'<p>Média nacional da semana, em {e(atual["unidade"])}. '
            f'Mínimo de {fmt_rs(atual["minimo"])} e máximo de {fmt_rs(atual["maximo"])} '
            f'em {atual["postos"]} postos e revendas pesquisados.{delta}</p>'
            f'{grafico_mensal(mensal[p["chave"]], "Preço médio mensal de " + p["nome"].lower() + " no Brasil")}'
            f'<p class="mut">Histórico mensal desde {e(mes_extenso(mensal[p["chave"]][0]["mes"]))}. '
            f'Último mês fechado: {e(mes_extenso(mensal[p["chave"]][-1]["mes"]))}, '
            f'{fmt_rs(mensal[p["chave"]][-1]["medio"])}.</p></section>')

    linhas_uf = ""
    for est in cc.ESTADOS:
        entrada = semana["estados"][est["uf"]]
        linhas_uf += (f'<tr><td><a href="/combustiveis/{cc.slug_estado(est["uf"])}/">{e(est["nome"])}</a></td>'
                      f'<td class="num">{fmt_rs(entrada["gasolina-comum"]["medio"])}</td>'
                      f'<td class="num">{fmt_rs(entrada["glp"]["medio"])}</td></tr>')

    anos: dict[str, dict[str, float]] = {}
    for p in cc.PRODUTOS:
        por_ano: dict[str, dict] = {}
        for ponto in mensal[p["chave"]]:
            por_ano[ponto["mes"][:4]] = ponto
        for ano, ponto in por_ano.items():
            anos.setdefault(ano, {})[p["chave"]] = ponto["medio"]
    linhas_anos = ""
    for ano in sorted(anos, reverse=True):
        celulas = "".join(
            f'<td class="num">{fmt_rs(anos[ano][p["chave"]]) if p["chave"] in anos[ano] else "—"}</td>'
            for p in cc.PRODUTOS)
        linhas_anos += f'<tr><td>{ano}</td>{celulas}</tr>'
    cab_anos = "".join(f'<th scope="col">{e(p["nome"])}</th>' for p in cc.PRODUTOS)

    cartao_indice = ""
    if indice:
        ed = edicao_atual(indice)
        ordem = ordenados(ed)
        maior, menor = ordem[0], ordem[-1]
        cartao_indice = f"""
<section class="card" aria-labelledby="ice-t"><h2 id="ice-t">Índice de Combustíveis por Estado (ICE-UF)</h2>
<p>Quanto a gasolina comum e o botijão pesam em cada estado em relação ao Brasil, que vale 100,
num índice calculado das médias mensais da ANP. Na edição de {e(mes_extenso(ed['mes']))}, a maior
nota é a de {e(maior['nome'])}, {fmt_nota(maior['nota'])}, e a menor, a de {e(menor['nome'])},
{fmt_nota(menor['nota'])}. A nota combina o nível de preço da gasolina (peso 45), o do botijão
(peso 35) e a variação em 12 meses (peso 20), e mede custo, não desempenho de estado.</p>
<p><a class="pill" href="/combustiveis/indice/">Ver o índice, o ranking e a metodologia</a></p>
</section>"""

    corpo = f"""<article>
<h1>Preços de combustíveis no Brasil</h1>
<p class="lead">O preço médio de revenda da gasolina comum, do etanol hidratado, do óleo diesel, do GNV
e do botijão de gás na pesquisa semanal da ANP, com o histórico mensal desde 2001 e a média de cada
estado para gasolina e botijão. Os dados também estão em <a href="/dados/">dados abertos</a>,
em JSON e CSV.</p>
{bloco_semana(semana, coletado_em, True)}
{"".join(cards)}{cartao_indice}
<section class="card" aria-labelledby="est-t"><h2 id="est-t">Gasolina e botijão por estado</h2>
<p>A média estadual oficial da mesma semana, para os dois produtos de cada página de estado.</p>
<div class="rolagem"><table class="tabela-hub"><caption>Preço médio por estado na semana de {e(semana_extensa(semana))}</caption>
<thead><tr><th scope="col">Estado</th><th scope="col">Gasolina comum (R$/l)</th>
<th scope="col">Botijão de 13 kg (R$)</th></tr></thead>
<tbody>{linhas_uf}</tbody></table></div>
</section>
<section class="card" aria-labelledby="anos-t"><h2 id="anos-t">Ano a ano</h2>
<p>O preço médio de dezembro de cada ano (ou do último mês publicado, no ano corrente), na série
mensal da ANP.</p>
<div class="rolagem"><table class="tabela-hub"><caption>Preço médio por produto no fim de cada ano</caption>
<thead><tr><th scope="col">Ano</th>{cab_anos}</tr></thead>
<tbody>{linhas_anos}</tbody></table></div>
</section>
{bloco_icms()}
{metodo_html()}
{faq_html(perguntas)}
</article>"""
    rodape = f"""
</main>
<footer>{FONTE_RODAPE}</footer>
</div></body></html>
"""
    return com_acordeao(head(title, desc, SECAO_URL, jsonld, crumb_html, [], CSS_GRAF) + corpo + rodape)


def pagina_estado(retrato: dict, est: dict, indice: dict | None = None,
                  salario: float | None = None) -> str:
    semana = semana_atual(retrato)
    coletado_em = retrato["coletado_em"]
    entrada = semana["estados"][est["uf"]]
    brasil = semana["brasil"]
    url = f"{SECAO_URL}{cc.slug_estado(est['uf'])}/"
    g, glp = entrada["gasolina-comum"], entrada["glp"]
    title = f"Gasolina e botijão em {est['nome']}: {fmt_rs(g['medio'])} o litro"
    desc = (f"Na semana de {semana_extensa(semana)}, a gasolina comum custou em média "
            f"{fmt_rs(g['medio'])} o litro e o botijão de 13 kg, {fmt_rs(glp['medio'])} em "
            f"{est['nome']}, na pesquisa semanal da ANP, com os últimos 12 meses dos dois produtos.")
    crumb_html, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Preços de combustíveis", SECAO_URL),
        (est["nome"], url)])
    perguntas = [
        (f"Qual é o preço médio da gasolina em {est['nome']}?",
         f"Na semana de {semana_extensa(semana)}, a média estadual oficial da ANP para a gasolina "
         f"comum em {est['nome']} foi de {fmt_rs(g['medio'])} por litro, com mínimo de "
         f"{fmt_rs(g['minimo'])} e máximo de {fmt_rs(g['maximo'])} nos {g['postos']} postos "
         "pesquisados no estado. É a média da semana pesquisada, não o preço de hoje."),
        (f"Quanto custa o botijão de gás em {est['nome']}?",
         f"Na mesma semana, o botijão de 13 kg (GLP P13) custou em média {fmt_rs(glp['medio'])} "
         f"em {est['nome']}, com mínimo de {fmt_rs(glp['minimo'])} e máximo de "
         f"{fmt_rs(glp['maximo'])} nas {glp['postos']} revendas pesquisadas."),
        ("Por que esta página só tem gasolina e botijão?",
         "Porque o recorte desta seção traz, por estado, os dois produtos mais procurados. Os "
         "cinco produtos da pesquisa, incluindo etanol, diesel e GNV, estão na página nacional, "
         "e a ANP publica a tabela completa de estados na planilha oficial da semana."),
    ]
    jsonld = (faq_ld(url, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    mensais = retrato["mensal"]["estados"][est["uf"]]
    ultimos = {}
    for chave in cc.PRODUTOS_ESTADO:
        ultimos[chave] = mensais[chave][-12:]
    meses = [p["mes"] for p in ultimos["gasolina-comum"]]
    por_mes = {chave: {p["mes"]: p["medio"] for p in ultimos[chave]} for chave in cc.PRODUTOS_ESTADO}
    linhas_meses = ""
    for mes in reversed(meses):
        linhas_meses += (f'<tr><td>{e(mes_extenso(mes))}</td>'
                         f'<td class="num">{fmt_rs(por_mes["gasolina-comum"][mes])}</td>'
                         f'<td class="num">{fmt_rs(por_mes["glp"][mes]) if mes in por_mes["glp"] else "—"}</td></tr>')
    outros = " · ".join(
        f'<a href="/combustiveis/{cc.slug_estado(o["uf"])}/">{e(o["nome"])}</a>'
        for o in cc.ESTADOS if o["uf"] != est["uf"])
    corpo = f"""<article>
<h1>Preços de combustíveis em {e(est['nome'])}</h1>
<p class="lead">A média estadual oficial da gasolina comum e do botijão de gás em {e(est['nome'])},
na pesquisa semanal da ANP. Os cinco produtos do país estão na
<a href="/combustiveis/">página nacional</a>.</p>
{bloco_semana(semana, coletado_em, False)}
<section class="card" aria-labelledby="g-t"><h2 id="g-t">Gasolina comum</h2>
<p class="valor">{fmt_rs(g['medio'])}</p>
<p>Média estadual da semana, em {e(g['unidade'])}. Mínimo de {fmt_rs(g['minimo'])} e máximo de
{fmt_rs(g['maximo'])} em {g['postos']} postos pesquisados no estado. A média do Brasil na mesma
semana foi de {fmt_rs(brasil['gasolina-comum']['medio'])}.</p>
</section>
<section class="card" aria-labelledby="glp-t"><h2 id="glp-t">Botijão de gás (GLP P13)</h2>
<p class="valor">{fmt_rs(glp['medio'])}</p>
<p>Média estadual da semana, por botijão de 13 kg. Mínimo de {fmt_rs(glp['minimo'])} e máximo de
{fmt_rs(glp['maximo'])} em {glp['postos']} revendas pesquisadas no estado. A média do Brasil na
mesma semana foi de {fmt_rs(brasil['glp']['medio'])}.</p>
</section>
<section class="card" aria-labelledby="meses-t"><h2 id="meses-t">Os últimos 12 meses</h2>
<div class="rolagem"><table class="tabela-hub"><caption>Preço médio mensal em {e(est['nome'])}</caption>
<thead><tr><th scope="col">Mês</th><th scope="col">Gasolina comum (R$/l)</th>
<th scope="col">Botijão de 13 kg (R$)</th></tr></thead>
<tbody>{linhas_meses}</tbody></table></div>
</section>
{bloco_indice_ficha(retrato, est, indice, salario) if indice else ""}
<section class="card" aria-labelledby="outros-t"><h2 id="outros-t">Outros estados</h2>
<p>{outros}</p>
</section>
{metodo_html()}
{faq_html(perguntas)}
</article>"""
    rodape = f"""
</main>
<footer>{FONTE_RODAPE}</footer>
</div></body></html>
"""
    return com_acordeao(head(title, desc, url, jsonld, crumb_html, [], CSS_GRAF) + corpo + rodape)


def metodologia_indice_html(indice: dict) -> str:
    """A metodologia do ICE-UF publicada na própria página, lida do
    bloco metodologia de data/indices-uf.json (a mesma fonte da conta,
    para a página e o dado nunca divergirem): fórmula, pesos, o que
    fica fora da nota, a regra de revisão e o registro de mudanças."""
    m = indice["metodologia"]
    comp = m["componentes"]
    itens = "".join(
        f'<li><strong>{rotulo} (peso {int(comp[chave]["peso"] * 100)}).</strong> '
        f'{e(comp[chave]["descricao"])}</li>'
        for rotulo, chave in (("A, nível da gasolina", "a_gasolina"),
                              ("B, nível do botijão", "b_glp"),
                              ("D, variação em 12 meses", "d_variacao_12m")))
    registro = indice.get("registro_mudancas") or []
    if registro:
        mudancas = "<ul>" + "".join(
            f'<li>{e(mes_extenso(r["mes"]))}: {e(r["nota"])}</li>' for r in registro) + "</ul>"
    else:
        mudancas = ("<p>Nenhuma mudança de metodologia nem revisão de fonte anotada "
                    "desde a versão 1.</p>")
    return f"""<section class="card" aria-labelledby="met-ice-t"><h2 id="met-ice-t">Metodologia</h2>
<p>O ICE-UF é um índice calculado, não uma auditoria de especialistas: qualquer pessoa reproduz
as notas a partir das planilhas mensais da ANP e da fórmula abaixo, que é a versão
{m['versao']} da metodologia.</p>
<p><strong>Fórmula:</strong> {e(m['formula'])}, com o Brasil valendo 100 por construção. Nota
acima de 100 significa combustível mais caro que o país no recorte do índice, e abaixo de 100,
mais barato. A normalização é a razão contra o Brasil, sem reescalar pela UF mais barata e pela
mais cara: assim a nota de um estado não muda porque outro estado se moveu.</p>
<ul>{itens}</ul>
<p>{e(m['fora_da_nota'])}</p>
<p><strong>Revisão.</strong> {e(m['regra_de_revisao'])}</p>
<p><strong>O que a nota não diz.</strong> O índice resume preço, e preço tem causa logística,
tributária e de mercado: distância de refinaria e de porto, ICMS estadual e tamanho do mercado
explicam boa parte da diferença entre estados. A nota não é avaliação de governo, de gestão nem
de política estadual, e esta página não usa essa linguagem.</p>
<h3>Registro de mudanças</h3>
{mudancas}
<p class="mut">Os dados do índice, com nota, componentes e insumos de cada edição, estão em
<a href="/data/indices-uf.json">JSON</a>, gerados do mesmo arquivo que alimenta esta página.</p>
</section>"""


def nav_edicoes_html(indice: dict, edicao: dict) -> str:
    """A navegação entre edições: na página atual, a lista das
    arquivadas; numa arquivada, o aviso de que ela não é a atual e os
    links de anterior, seguinte e edição atual."""
    meses = [ed["mes"] for ed in indice["edicoes"]]
    atual = meses[-1]
    if edicao["mes"] == atual:
        if len(meses) == 1:
            return ""
        links = " · ".join(
            f'<a href="/combustiveis/indice/{m}/">{e(mes_extenso(m))}</a>'
            for m in reversed(meses[:-1]))
        return (f'<section class="card" aria-labelledby="edicoes-t"><h2 id="edicoes-t">'
                f'Edições anteriores</h2><p>{links}</p>'
                f'<p class="mut">Cada edição arquivada fica no endereço dela, como saiu: '
                f'edição publicada não é reescrita.</p></section>')
    i = meses.index(edicao["mes"])
    partes = [f'<p>Você está vendo a edição de {e(mes_extenso(edicao["mes"]))}. '
              f'A edição atual é a de <a href="/combustiveis/indice/">{e(mes_extenso(atual))}</a>.</p>']
    vizinhos = []
    if i > 0:
        vizinhos.append(f'<a class="pill" href="/combustiveis/indice/{meses[i - 1]}/">'
                        f'Anterior: {e(mes_extenso(meses[i - 1]))}</a>')
    if i == len(meses) - 2:
        vizinhos.append(f'<a class="pill" href="/combustiveis/indice/">'
                        f'Seguinte: {e(mes_extenso(atual))} (atual)</a>')
    elif i < len(meses) - 1:
        vizinhos.append(f'<a class="pill" href="/combustiveis/indice/{meses[i + 1]}/">'
                        f'Seguinte: {e(mes_extenso(meses[i + 1]))}</a>')
    if vizinhos:
        partes.append(f'<p>{" ".join(vizinhos)}</p>')
    return (f'<section class="card" aria-labelledby="edicoes-t"><h2 id="edicoes-t">'
            f'Outras edições</h2>{"".join(partes)}</section>')


def pagina_indice_edicao(indice: dict, edicao: dict) -> str:
    """A página de uma edição do ICE-UF. A mais recente mora em
    /combustiveis/indice/; as arquivadas, em /combustiveis/indice/<mes>/."""
    atual = edicao["mes"] == indice["edicoes"][-1]["mes"]
    mes = mes_extenso(edicao["mes"])
    url = INDICE_URL if atual else f"{INDICE_URL}{edicao['mes']}/"
    ordem = ordenados(edicao)
    maior, menor = ordem[0], ordem[-1]
    coletado = data_extensa(edicao["coletado_em"])
    if atual:
        title = f"Índice de Combustíveis por Estado (ICE-UF): {mes}"
        desc = (f"O ICE-UF de {mes}: quanto a gasolina comum e o botijão pesam em cada estado "
                f"em relação ao Brasil (Brasil = 100), das médias mensais da ANP. A maior nota é "
                f"a de {maior['nome']}, {fmt_nota(maior['nota'])}, e a menor, a de "
                f"{menor['nome']}, {fmt_nota(menor['nota'])}. Metodologia pública na página.")
    else:
        title = f"ICE-UF de {mes}: índice de combustíveis por estado"
        desc = (f"Edição arquivada de {mes} do ICE-UF, o índice de combustíveis por estado do "
                f"Observatório de Taxas (Brasil = 100): a maior nota foi a de {maior['nome']}, "
                f"{fmt_nota(maior['nota'])}, e a menor, a de {menor['nome']}, "
                f"{fmt_nota(menor['nota'])}. A edição atual está na página do índice.")
    trilhas = [("Observatório de Taxas", f"{BASE_URL}/"),
               ("Preços de combustíveis", SECAO_URL),
               ("Índice de Combustíveis por Estado", INDICE_URL)]
    if not atual:
        trilhas.append((mes, url))
    crumb_html, crumb_ld = migalhas(trilhas)
    dataset = {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": "Índice de Combustíveis por Estado (ICE-UF)",
        "description": ("Nota mensal de cada estado no ICE-UF (Brasil = 100), com os três "
                        "componentes e os preços de insumo, calculada das médias mensais de "
                        "gasolina comum e GLP P13 do Levantamento de Preços de Combustíveis "
                        "da ANP pelo Observatório de Taxas."),
        "url": INDICE_URL,
        "license": "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm",
        "creator": {"@type": "Organization", "name": "Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP)",
                    "url": "https://www.gov.br/anp/"},
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "application/json",
             "contentUrl": f"{BASE_URL}/data/indices-uf.json"}]}
    perguntas = [
        ("O que o ICE-UF mede?",
         "Quanto a gasolina comum e o botijão de gás pesam em cada estado em relação ao Brasil, "
         "que vale 100. A nota combina o nível de preço da gasolina (peso 45), o nível de preço "
         "do botijão (peso 35) e a variação dos dois em 12 meses comparada com a do país "
         "(peso 20), sobre as médias mensais oficiais da ANP."),
        ("A nota diz qual estado é melhor ou pior?",
         "Não. A nota mede nível de preço, e só isso. Distância de refinaria e de porto, imposto "
         "estadual e tamanho do mercado explicam boa parte da diferença entre estados, e o "
         "índice não separa essas causas nem avalia governo ou gestão."),
        ("Por que a dispersão de preços da minha cidade não entra na nota?",
         "Porque a dispersão é medida na semana, e nos estados de amostra semanal curta ela é "
         "ruidosa demais para pontuar: há estados com menos de 20 postos pesquisados na semana. "
         "Ela aparece como informação na página de cada estado, com o número de postos."),
        ("De onde vêm os preços?",
         "Do Levantamento de Preços de Combustíveis da ANP, nas médias mensais oficiais por "
         "estado. A média mensal entra no índice porque a semana é ruidosa nas amostras curtas "
         "e porque a ANP corrige planilhas já publicadas; a edição de cada mês sai com a data "
         "da coleta estampada."),
    ]
    jsonld = jsonld_script(dataset) + "\n" + jsonld_script({"@context": "https://schema.org", **crumb_ld})
    if atual:
        jsonld = faq_ld(url, title, crumb_ld, perguntas) + "\n" + jsonld
    linhas = ""
    for i, r in enumerate(ordem, 1):
        c = r["componentes"]
        linhas += (f'<tr><td class="num">{i}</td>'
                   f'<td><a href="/combustiveis/{cc.slug_estado(r["uf"])}/">{e(r["nome"])}</a></td>'
                   f'<td class="num"><strong>{fmt_nota(r["nota"])}</strong></td>'
                   f'<td class="num">{fmt_nota(c["a_gasolina"])}</td>'
                   f'<td class="num">{fmt_nota(c["b_glp"])}</td>'
                   f'<td class="num">{fmt_nota(c["d_variacao_12m"])}</td></tr>')
    sem_dados = ""
    if edicao["sem_dados"]:
        nomes = ", ".join(cc.POR_UF[uf]["nome"] for uf in edicao["sem_dados"])
        sem_dados = (f'<p class="mut">Sem dados nesta edição: {e(nomes)}. A ANP não publicou '
                     f'todos os preços mensais de que a nota precisa, e nota sem a decomposição '
                     f'completa não é publicada.</p>')
    contexto_icms = ""
    if atual:
        contexto_icms = """
<section class="card" aria-labelledby="icms-ice-t"><h2 id="icms-ice-t">O imposto muda em fevereiro de 2027</h2>
<p>Em 1º de fevereiro de 2027, o ICMS monofásico dos combustíveis sobe no país inteiro: a
gasolina e o etanol anidro passam de 1,57 para 1,64 real por litro, o diesel e o biodiesel de
1,17 para 1,30 real por litro e o GLP de 1,47 para 1,54 real por quilo, pelos Convênios ICMS
nº 127 e nº 128, de 2026, do Confaz. A tabela completa está na
<a href="/combustiveis/">página de combustíveis</a>.</p>
<p>O imposto é um valor fixo igual em todos os estados, então ele empurra os preços de todo
mundo ao mesmo tempo, e o repasse à bomba pode variar de estado para estado, porque depende
dos estoques e da concorrência local. A metodologia do ICE-UF não muda com isso: a edição de
fevereiro de 2027 usa as médias mensais da ANP daquele mês, já com o imposto novo dentro dos
preços, e sai com este contexto escrito nela.</p>
</section>
"""
    incorporar = ""
    if atual:
        incorporar = f"""
<section class="card" aria-labelledby="incorp-t"><h2 id="incorp-t">Para publicar em outro site</h2>
<p>O quadro do ranking tem uma versão incorporável, enxuta e sem custo, que se atualiza a cada
edição nova: <a href="/embed-indice.html">embed do ICE-UF</a>. A contrapartida do uso livre é
manter a linha de crédito que acompanha o quadro. A página de
<a href="/imprensa/">imprensa</a> reúne os embeds e os pacotes da mesa de dados.</p>
</section>"""
    corpo = f"""<article>
<h1>Índice de Combustíveis por Estado (ICE-UF)</h1>
<p class="lead">Quanto a gasolina comum e o botijão de gás pesam em cada estado em relação ao
Brasil, que vale 100, num índice calculado das médias mensais oficiais da ANP. A nota resume o
nível de preço do estado no recorte dos dois produtos: ela não diz qual estado é melhor ou pior,
porque o índice mede preço, e preço tem causa que a nota não julga.</p>
<section class="card destaque" aria-labelledby="edicao-t"><h2 id="edicao-t">Edição de {e(mes)}</h2>
<p class="valor">{e(maior['nome'])}, {fmt_nota(maior['nota'])}</p>
<p>A maior nota de {e(mes)} é a de {e(maior['nome'])}, {fmt_nota(maior['nota'])}, e a menor, a de
{e(menor['nome'])}, {fmt_nota(menor['nota'])}. O Brasil vale 100 por construção: nota acima de
100 é combustível mais caro que o país no recorte do índice, e abaixo de 100, mais barato.
Retrato coletado pelo Observatório em {e(coletado)}; a edição usa as médias mensais da ANP
de {e(mes)} e dos 12 meses anteriores.</p>
</section>
<section class="card" aria-labelledby="rank-t"><h2 id="rank-t">O ranking de {e(mes)}</h2>
<div class="tabela-controles" data-tabela-controles hidden>
<p class="tabela-dica">Ordene por qualquer coluna nos cabeçalhos. A coluna Posição marca a ordem
padrão, da maior para a menor nota. A é o nível da gasolina, B o do botijão e D a variação em
12 meses, sempre contra o Brasil.</p>
</div>
<div class="rolagem"><table class="tabela-refy" data-tabela><caption>ICE-UF por estado em {e(mes)}: nota e componentes (Brasil = 100)</caption>
<thead><tr><th scope="col" data-ordem="numero" aria-sort="ascending">Posição</th><th scope="col" data-ordem="texto">Estado</th>
<th scope="col" data-ordem="numero">ICE-UF</th>
<th scope="col" data-ordem="numero">Nível da gasolina (A)</th>
<th scope="col" data-ordem="numero">Nível do botijão (B)</th>
<th scope="col" data-ordem="numero">Variação em 12 meses (D)</th></tr></thead>
<tbody>{linhas}</tbody>
</table></div>
{sem_dados}
<p class="mut">Nota sem decomposição não é publicada: cada nota aparece com os três componentes
ao lado, e quem discordar dos pesos recalcula a sua com os componentes desta tabela e os dados
em <a href="/data/indices-uf.json">JSON</a>.</p>
</section>
{contexto_icms}{nav_edicoes_html(indice, edicao)}
{metodologia_indice_html(indice)}{incorporar}
{faq_html(perguntas) if atual else ""}
</article>"""
    rodape = f"""
</main>
<footer>{FONTE_RODAPE}</footer>
</div></body></html>
"""
    return com_acordeao(head(title, desc, url, jsonld, crumb_html,
                             ["tabela.js?v=1"], TABELA_CSS) + corpo + rodape)


# ---------------------------------------------------------------------------
# Embed do índice (docs/embed-indice.html)
#
# O quadro incorporável do ranking do ICE-UF, no mesmo padrão dos demais
# embeds do site (docs/embed.html e docs/embed-correcao.html): página
# enxuta, sem chrome do site, sem trava anti-frame, CSP própria sem
# frame-ancestors, fontes de sistema e a plaquinha de crédito sempre
# visível. Os dados da edição mais recente vão embutidos no script (só
# nota e componentes, sem os insumos), então o quadro não depende de
# busca nenhuma e se atualiza quando o site é regenerado, a cada coleta.
# Parâmetros: ?tema=claro|escuro (padrão escuro) e ?uf=RR (destaca a
# linha do estado).
# ---------------------------------------------------------------------------

EMBED_INDICE_CSS = """
  :root {
    --bg: #0E1210; --tx: #E9E6DC; --mut: rgba(233,230,220,.55);
    --line: rgba(233,230,220,.14); --foco: #D9B54A;
    --plaq-bg: rgba(233,230,220,.08); --destaque-bg: rgba(217,181,74,.16);
  }
  body.claro {
    --bg: #FFFFFF; --tx: #1A1A1A; --mut: rgba(26,26,26,.66);
    --line: rgba(26,26,26,.12); --foco: #8A6D1F;
    --plaq-bg: rgba(26,26,26,.06); --destaque-bg: rgba(217,181,74,.22);
  }
  * { box-sizing: border-box; }
  html, body { height: 100%; margin: 0; }
  body {
    background: var(--bg); color: var(--tx);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    display: flex; flex-direction: column; padding: 12px 14px 10px;
    -webkit-font-smoothing: antialiased; line-height: 1.45;
  }
  :focus-visible { outline: 2px solid var(--foco); outline-offset: 1px; }
  .top { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }
  .titulo { font-size: 14px; font-weight: 700; letter-spacing: -.01em; margin: 0; line-height: 1.25; }
  .ref { font-size: 11px; color: var(--mut); white-space: nowrap; }
  .rolagem { overflow: auto; flex: 1 1 auto; min-height: 40px; margin-top: 8px; }
  table { border-collapse: collapse; width: 100%; font-size: 12px; font-variant-numeric: tabular-nums; }
  caption { text-align: left; font-weight: 700; padding: 4px 0; }
  th, td { padding: 3px 8px 3px 0; text-align: left; border-bottom: 1px solid var(--line); }
  th { color: var(--mut); font-weight: 600; position: sticky; top: 0; background: var(--bg); }
  .num { text-align: right; }
  tr.destaque td { background: var(--destaque-bg); }
  .sem { font-size: 11px; color: var(--mut); margin: 6px 0 0; }
  .foot { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-top: 8px; }
  .fonte { font-size: 10px; color: var(--mut); }
  .plaq {
    font-size: 10px; font-weight: 600; letter-spacing: .02em; text-decoration: none; color: var(--tx);
    background: var(--plaq-bg); border: 1px solid var(--line); border-radius: 999px; padding: 3px 9px;
    white-space: nowrap; opacity: .9;
  }
  .plaq:hover { opacity: 1; }
  .plaq strong { font-weight: 700; }
  .nojs { padding: 16px; text-align: center; color: var(--mut); font-size: 13px; }
  .nojs a { color: inherit; }
"""

EMBED_INDICE_JS = """
<script>
"use strict";
(function () {
  var DADOS = __DADOS_JSON__;
  var qs = new URLSearchParams(location.search);
  if (qs.get("tema") === "claro") document.body.classList.add("claro");
  var destaque = (qs.get("uf") || "").toUpperCase();
  function fmt(v) {
    return v.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  }
  document.getElementById("ref").textContent = DADOS.mes_extenso + " · Brasil = 100";
  document.getElementById("cap").textContent =
    "ICE-UF por estado em " + DADOS.mes_extenso + ": nota e componentes";
  var linhas = DADOS.resultados.slice().sort(function (a, b) {
    return b.nota - a.nota || (a.nome < b.nome ? -1 : 1);
  });
  var html = "";
  linhas.forEach(function (r, i) {
    html += "<tr" + (r.uf === destaque ? ' class="destaque"' : "") + ">" +
      '<td class="num">' + (i + 1) + "</td><td>" + r.nome + "</td>" +
      '<td class="num"><strong>' + fmt(r.nota) + "</strong></td>" +
      '<td class="num">' + fmt(r.componentes.a_gasolina) + "</td>" +
      '<td class="num">' + fmt(r.componentes.b_glp) + "</td>" +
      '<td class="num">' + fmt(r.componentes.d_variacao_12m) + "</td></tr>";
  });
  document.getElementById("linhas").innerHTML = html;
  if (DADOS.sem_dados && DADOS.sem_dados.length) {
    document.getElementById("sem").textContent =
      "Sem dados nesta edição: " + DADOS.sem_dados.join(", ") + ".";
  }
})();
</script>
"""


def embed_indice(indice: dict) -> str:
    """docs/embed-indice.html: o ranking do ICE-UF para iframe de
    parceiro, com a edição mais recente embutida."""
    edicao = edicao_atual(indice)
    dados = {
        "mes": edicao["mes"],
        "mes_extenso": mes_extenso(edicao["mes"]),
        "resultados": [
            {"uf": r["uf"], "nome": r["nome"], "nota": r["nota"],
             "componentes": r["componentes"]}
            for r in edicao["resultados"] if r["uf"] != "BR"],
        "sem_dados": [cc.POR_UF[uf]["nome"] for uf in edicao["sem_dados"]],
    }
    js = EMBED_INDICE_JS.replace(
        "__DADOS_JSON__",
        json.dumps(dados, ensure_ascii=False).replace("</", "<\\/"))
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, follow" />

<!-- Segurança: SEM frame-ancestors e SEM guard anti-frame — ser embutível é o
     produto desta página, como no embed.html do gráfico. O CSP abaixo só
     tranca o resto (self + inline próprio, que o csp_hashes.py troca por
     hashes no pipeline). -->
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'self'; object-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'" />
<meta name="referrer" content="strict-origin-when-cross-origin" />

<title>Índice de Combustíveis por Estado (ICE-UF) — Observatório de Taxas</title>
<style>{EMBED_INDICE_CSS}</style>
</head>
<body>
  <div class="top">
    <p class="titulo">Índice de Combustíveis por Estado (ICE-UF)</p>
    <span class="ref" id="ref"></span>
  </div>
  <div class="rolagem">
    <table>
      <caption id="cap">ICE-UF por estado</caption>
      <thead><tr><th scope="col" class="num">Posição</th><th scope="col">Estado</th>
      <th scope="col" class="num">ICE-UF</th><th scope="col" class="num">Gasolina (A)</th>
      <th scope="col" class="num">Botijão (B)</th><th scope="col" class="num">Variação 12m (D)</th></tr></thead>
      <tbody id="linhas"></tbody>
    </table>
    <p class="sem" id="sem"></p>
  </div>
  <div class="foot">
    <span class="fonte">Fonte: ANP, Levantamento de Preços de Combustíveis; cálculo do Observatório de Taxas</span>
    <a class="plaq" href="https://observatoriodetaxas.tec.br/combustiveis/indice/" target="_blank" rel="noopener noreferrer">dados: <strong>Observatório de Taxas</strong></a>
  </div>

  <noscript>
    <div class="nojs">
      Quadro do ICE-UF, do Observatório de Taxas.<br />
      Ative o JavaScript ou veja o ranking em
      <a href="https://observatoriodetaxas.tec.br/combustiveis/indice/" target="_blank" rel="noopener noreferrer">observatoriodetaxas.tec.br/combustiveis/indice</a>.
    </div>
  </noscript>
{js}
</body>
</html>
"""


def csv_completo(retrato: dict) -> str:
    """CSV da seção, no dialeto do site: a semana atual (Brasil e estados)
    e o histórico mensal do Brasil."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["granularidade", "abrangencia", "produto", "referencia", "unidade",
                "preco_medio", "preco_minimo", "preco_maximo", "postos_pesquisados"])
    semana = semana_atual(retrato)
    ref_semana = (f"{semana['inicio'][8:]}/{semana['inicio'][5:7]}/{semana['inicio'][:4]} a "
                  f"{semana['fim'][8:]}/{semana['fim'][5:7]}/{semana['fim'][:4]}")

    def num(v):
        return str(v).replace(".", ",") if v is not None else ""

    for p in cc.PRODUTOS:
        a = semana["brasil"][p["chave"]]
        w.writerow(["semanal", "Brasil", p["nome"], ref_semana, a["unidade"],
                    num(a["medio"]), num(a["minimo"]), num(a["maximo"]), a["postos"]])
    for est in cc.ESTADOS:
        entrada = semana["estados"][est["uf"]]
        for chave in cc.PRODUTOS_ESTADO:
            a = entrada[chave]
            w.writerow(["semanal", est["nome"], cc.POR_CHAVE[chave]["nome"], ref_semana,
                        a["unidade"], num(a["medio"]), num(a["minimo"]), num(a["maximo"]),
                        a["postos"]])
    for p in cc.PRODUTOS:
        for ponto in retrato["mensal"]["brasil"][p["chave"]]:
            w.writerow(["mensal", "Brasil", p["nome"],
                        f"{ponto['mes'][5:]}/{ponto['mes'][:4]}", p["unidade"],
                        num(ponto["medio"]), "", "", ponto["postos"]])
    return "﻿" + buf.getvalue()


def main(argv: list[str] | None = None) -> None:
    retrato = carregar()
    indice = indice_combustiveis.atualizar(retrato)
    salario = salario_minimo_vigente()
    secao = DOCS / "combustiveis"
    secao.mkdir(parents=True, exist_ok=True)
    (secao / "index.html").write_text(pagina_nacional(retrato, indice), encoding="utf-8")
    for est in cc.ESTADOS:
        out = secao / cc.slug_estado(est["uf"]) / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina_estado(retrato, est, indice, salario), encoding="utf-8")
    pasta_indice = secao / cc.PAGINA_INDICE["slug"]
    pasta_indice.mkdir(parents=True, exist_ok=True)
    (pasta_indice / "index.html").write_text(
        pagina_indice_edicao(indice, edicao_atual(indice)), encoding="utf-8")
    arquivadas = 0
    for edicao in indice["edicoes"][:-1]:
        out = pasta_indice / edicao["mes"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina_indice_edicao(indice, edicao), encoding="utf-8")
        arquivadas += 1
    (DOCS / "embed-indice.html").write_text(embed_indice(indice), encoding="utf-8")
    dados = DOCS / "data"
    dados.mkdir(parents=True, exist_ok=True)
    (dados / "combustiveis.json").write_text(
        json.dumps(retrato, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (dados / "combustiveis.csv").write_text(csv_completo(retrato), encoding="utf-8", newline="")
    (dados / "indices-uf.json").write_text(
        json.dumps(indice, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Combustíveis: página nacional + {len(cc.ESTADOS)} páginas de estado "
          f"+ página do ICE-UF com {arquivadas} edições arquivadas e o embed "
          f"+ dados abertos em docs/data/ (ICE-UF com {len(indice['edicoes'])} "
          "edições em data/indices-uf.json).")


if __name__ == "__main__":
    main()
