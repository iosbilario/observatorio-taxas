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
    oficial da semana, a comparação com a média nacional e os últimos
    12 meses dos dois produtos;
  - docs/data/combustiveis.json e docs/data/combustiveis.csv: os dados
    abertos da seção;
  - data/indices-uf.json: o ICE-UF (scripts/indice_combustiveis.py),
    calculado das médias mensais do retrato, sem página nesta etapa.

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


def pagina_nacional(retrato: dict) -> str:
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

    corpo = f"""<article>
<h1>Preços de combustíveis no Brasil</h1>
<p class="lead">O preço médio de revenda da gasolina comum, do etanol hidratado, do óleo diesel, do GNV
e do botijão de gás na pesquisa semanal da ANP, com o histórico mensal desde 2001 e a média de cada
estado para gasolina e botijão. Os dados também estão em <a href="/dados/">dados abertos</a>,
em JSON e CSV.</p>
{bloco_semana(semana, coletado_em, True)}
{"".join(cards)}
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
{metodo_html()}
{faq_html(perguntas)}
</article>"""
    rodape = f"""
</main>
<footer>{FONTE_RODAPE}</footer>
</div></body></html>
"""
    return com_acordeao(head(title, desc, SECAO_URL, jsonld, crumb_html, [], CSS_GRAF) + corpo + rodape)


def pagina_estado(retrato: dict, est: dict) -> str:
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
    secao = DOCS / "combustiveis"
    secao.mkdir(parents=True, exist_ok=True)
    (secao / "index.html").write_text(pagina_nacional(retrato), encoding="utf-8")
    for est in cc.ESTADOS:
        out = secao / cc.slug_estado(est["uf"]) / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina_estado(retrato, est), encoding="utf-8")
    dados = DOCS / "data"
    dados.mkdir(parents=True, exist_ok=True)
    (dados / "combustiveis.json").write_text(
        json.dumps(retrato, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (dados / "combustiveis.csv").write_text(csv_completo(retrato), encoding="utf-8", newline="")
    import indice_combustiveis
    indice = indice_combustiveis.atualizar(retrato)
    print(f"Combustíveis: página nacional + {len(cc.ESTADOS)} páginas de estado "
          f"+ dados abertos em docs/data/ + ICE-UF com {len(indice['edicoes'])} "
          "edições em data/indices-uf.json.")


if __name__ == "__main__":
    main()
