#!/usr/bin/env python3
"""
build_perguntas.py — Páginas-pergunta de rendimento, com a conta aberta.

Páginas que respondem direto, com os números atuais das séries que o site
já coleta e a fórmula à vista:
  /quanto-rende-a-poupanca/        rendimento da poupança em valores e prazos
  /quanto-rende-o-cdi/             idem para 100% do CDI
  /em-quanto-tempo-o-dinheiro-dobra/  conta exata e regra de 72
  /juro-real-hoje/                 Selic e CDI descontados do IPCA (Fisher)
  /quanto-rende-o-tesouro-selic/   Tesouro Selic com taxa e preço do arquivo oficial
  /qual-a-selic-hoje/              meta e Selic efetiva, com a última decisão
  /qual-o-ipca-acumulado/          IPCA do mês, do ano e de 12 meses
  /quanto-vale-o-dolar-hoje/       PTAX de compra e venda do último fechamento
  /qual-o-salario-minimo-hoje/     valor vigente e tabela histórica
  /copom/                          próxima reunião, última decisão, Focus e histórico
  /quanto-custa-o-credito/         taxa média do crédito e a conta de uma dívida
  /quanto-era-a-selic-em-AAAA/     portas históricas do Rebobinar, por ano desde 2015
  /quanto-valia-o-dolar-em-AAAA/   idem, dólar PTAX
  /qual-foi-o-ipca-em-AAAA/        idem, IPCA do ano
  /quanto-era-o-salario-minimo-em-AAAA/  idem, salário mínimo

Tudo é simulação com a taxa de hoje mantida constante, dito na página, sem
recomendação de investimento e sem imposto, salvo onde a conta mostra o
efeito. Sem data/hora da coleta: a página muda quando a taxa muda.

    python scripts/build_perguntas.py
"""

from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_pages import fmt_num, migalhas  # noqa: E402

BASE_URL = bi.BASE_URL
VALORES = [1_000, 10_000, 100_000]
PRAZOS = [(1, "1 mês"), (6, "6 meses"), (12, "12 meses"), (24, "24 meses")]


def ultimo(cod: int) -> dict:
    pts, _ = bi.completos(cod, bi.load_history(cod))
    return pts[-1]


def reais(v: float) -> str:
    return f"R$ {fmt_num(v, 2)}"


def taxas() -> dict:
    poup = ultimo(195)          # % no período de um mês
    cdi = ultimo(4389)          # % a.a.
    selic = ultimo(432)         # % a.a. (meta)
    ipca12 = ultimo(13522)      # % em 12 meses
    return {
        "poup_mes": poup["valor"], "poup_ref": poup["dt"],
        "poup_ano": ((1 + poup["valor"] / 100) ** 12 - 1) * 100,
        "cdi": cdi["valor"], "cdi_ref": cdi["dt"],
        "selic": selic["valor"], "selic_ref": selic["dt"],
        "ipca12": ipca12["valor"], "ipca_ref": ipca12["dt"],
    }


def tabela_rendimento(taxa_ano: float) -> str:
    cab = "".join(f'<th scope="col">{rotulo}</th>' for _, rotulo in PRAZOS)
    linhas = []
    for valor in VALORES:
        celulas = "".join(
            f'<td class="num">{reais(valor * (1 + taxa_ano / 100) ** (meses / 12))}</td>'
            for meses, _ in PRAZOS)
        linhas.append(f'<tr><td class="num">{reais(valor)}</td>{celulas}</tr>')
    return ('<div class="rolagem"><table class="tabela-hub">'
            f'<caption>Valor final de cada valor aplicado, à taxa de {fmt_num(taxa_ano, 2)}% ao ano, por prazo</caption>'
            '<thead><tr>'
            f'<th scope="col">Valor aplicado</th>{cab}</tr></thead>'
            f'<tbody>{"".join(linhas)}</tbody></table></div>')


def pagina(slug: str, title: str, desc: str, h1: str, lead: str, corpo: str,
           perguntas: list[tuple[str, str]], fontes: str) -> str:
    url = f"{BASE_URL}/{slug}/"
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), (h1, url)])
    jsonld = faq_ld(url, title, crumb_ld, perguntas)
    html = f"""<article>
<h1>{bi.e(h1)}</h1>
<section class="resposta-rapida" aria-label="Resposta rápida">
<span class="rotulo">Resposta rápida</span>
<p class="lead">{lead}</p>
</section>
{corpo}
{faq_html(perguntas)}
<p class="mut">Outras respostas com os números de hoje: <a href="{BASE_URL}/qual-a-selic-hoje/">qual a Selic hoje</a>,
<a href="{BASE_URL}/copom/">Copom, próxima reunião e última decisão</a>,
<a href="{BASE_URL}/qual-o-ipca-acumulado/">qual o IPCA acumulado</a>,
<a href="{BASE_URL}/quanto-vale-o-dolar-hoje/">quanto vale o dólar hoje</a>,
<a href="{BASE_URL}/qual-o-salario-minimo-hoje/">qual o salário mínimo hoje</a>,
<a href="{BASE_URL}/quanto-rende-a-poupanca/">quanto rende a poupança</a>,
<a href="{BASE_URL}/quanto-rende-o-cdi/">quanto rende o CDI</a>,
<a href="{BASE_URL}/quanto-rende-o-tesouro-selic/">quanto rende o Tesouro Selic</a>,
<a href="{BASE_URL}/em-quanto-tempo-o-dinheiro-dobra/">em quanto tempo o dinheiro dobra</a> e
<a href="{BASE_URL}/juro-real-hoje/">juro real hoje</a> e
<a href="{BASE_URL}/quanto-custa-o-credito/">quanto custa o crédito</a>.</p>
</article>"""
    return com_acordeao(bi.head(title, desc, url, jsonld, crumb_html) + html + bi.rodape(fontes))


def serie(cod: int) -> list[dict]:
    pts, _ = bi.completos(cod, bi.load_history(cod))
    return pts


def hoje_dos_dados() -> date:
    """Mesma régua do calendário: a data da última coleta, não o relógio."""
    try:
        v = json.loads((ROOT / "docs" / "data" / "versao.json").read_text(encoding="utf-8"))
        return datetime.fromisoformat(v["data"].replace("Z", "+00:00")).astimezone(
            timezone(timedelta(hours=-3))).date()
    except Exception:
        return date(1970, 1, 1)


def dia_txt(iso: str) -> str:
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")


def copom_dados() -> dict:
    cal = json.loads((ROOT / "data" / "calendario_copom.json").read_text(encoding="utf-8"))
    fontes = json.loads((ROOT / "data" / "calendario_fontes.json").read_text(encoding="utf-8"))
    decisoes = (fontes.get("copom_decisoes") or {}).get("itens", [])
    feitas = {d["data"] for d in decisoes}
    hoje = hoje_dos_dados()
    proximas = [r for r in cal.get("reunioes", [])
                if r["dias"][-1] >= hoje.isoformat() and r["dias"][-1] not in feitas]
    return {"calendario": cal, "decisoes": decisoes,
            "decisoes_conferidas_em": (fontes.get("copom_decisoes") or {}).get("conferido_em"),
            "proxima": proximas[0] if proximas else None,
            "seguintes": proximas[1:5]}


def focus_selic() -> tuple[dict, dict]:
    f = json.loads((ROOT / "data" / "focus.json").read_text(encoding="utf-8"))
    regs = {r["DataReferencia"]: r for r in f.get("registros", []) if r["Indicador"] == "Selic"}
    return f, regs



def _fim_de_mes(pts: list[dict]) -> list[dict]:
    """Última observação de cada mês, para a tabela das páginas históricas."""
    por_mes: dict[tuple[int, int], dict] = {}
    for p in pts:
        por_mes[(p["dt"].year, p["dt"].month)] = p
    return [por_mes[k] for k in sorted(por_mes)]


def _tabela_ano(rotulo: str, linhas: list[tuple[str, str]]) -> str:
    corpo = "".join(f'<tr><td>{bi.e(m)}</td><td class="num">{bi.e(v)}</td></tr>'
                    for m, v in linhas)
    return ('<div class="rolagem" tabindex="0" role="region" '
            f'aria-label="Tabela de {bi.e(rotulo)} mês a mês"><table class="tabela-hub">'
            f'<caption>{bi.e(rotulo)} mês a mês, na fonte oficial</caption>'
            '<thead><tr><th scope="col">Mês</th><th scope="col">Valor</th></tr></thead>'
            f'<tbody>{corpo}</tbody></table></div>')


def _nav_anos(prefixo: str, ano: int, anos: list[int]) -> str:
    links = []
    if ano - 1 in anos:
        links.append(f'<a href="{BASE_URL}/{prefixo}-{ano - 1}/">ano anterior, {ano - 1}</a>')
    if ano + 1 in anos:
        links.append(f'<a href="{BASE_URL}/{prefixo}-{ano + 1}/">ano seguinte, {ano + 1}</a>')
    return ("<p>Outros anos: " + " e ".join(links) + ".</p>") if links else ""


def paginas_historicas() -> dict[str, str]:
    """Portas de entrada do Rebobinar com a pergunta no título.

    Uma página por ano, desde 2015, para as séries com busca histórica real:
    Selic, dólar, IPCA e salário mínimo. Cada página traz a tabela do ano,
    mínimo, máximo e fechamento quando fazem sentido, a comparação com hoje
    e o link para o Rebobinar. O Rebobinar não aceita parâmetro de período
    na URL, então o link é simples, dito na página.
    """
    out: dict[str, str] = {}
    rebobinar = (f'<p>Para ver este ano no meio da história inteira, mês a mês e com os outros '
                 f'indicadores do mesmo mês, abra o <a href="{BASE_URL}/rebobinar.html">Rebobinar</a> '
                 f'e volte até o período. A ferramenta ainda não aceita o período no endereço, '
                 f'então o link abre na data mais recente.</p>')

    # Selic (meta, diária): fim de cada mês, mínimo, máximo e fechamento.
    pts = serie(432)
    anos = sorted({p["dt"].year for p in pts})
    hoje = pts[-1]
    for ano in anos:
        do_ano = [p for p in pts if p["dt"].year == ano]
        meses = _fim_de_mes(do_ano)
        minimo = min(p["valor"] for p in do_ano)
        maximo = max(p["valor"] for p in do_ano)
        fecho = do_ano[-1]
        parcial = ano == anos[-1]
        quando = f"até {bi.MESES[fecho['dt'].month - 1]} de {ano}" if parcial else f"em {ano}"
        linhas = [(f"{bi.MESES[p['dt'].month - 1]} de {ano}", f"{fmt_num(p['valor'], 2)}% ao ano")
                  for p in meses]
        out[f"quanto-era-a-selic-em-{ano}"] = pagina(
            f"quanto-era-a-selic-em-{ano}",
            f"Quanto era a Selic em {ano} | Observatório de Taxas",
            f"A meta Selic fechou {ano} em {fmt_num(fecho['valor'], 2)}% ao ano, com mínima de "
            f"{fmt_num(minimo, 2)}% e máxima de {fmt_num(maximo, 2)}% no ano. Tabela mês a mês da "
            "série 432 do SGS, com a fonte do Banco Central.",
            f"Quanto era a Selic em {ano}?",
            f"A meta Selic fechou {quando} em <strong>{fmt_num(fecho['valor'], 2)}% ao ano</strong> "
            f"(série 432 do SGS). No ano, a mínima foi {fmt_num(minimo, 2)}% ao ano e a máxima, "
            f"{fmt_num(maximo, 2)}% ao ano. Hoje a meta está em {fmt_num(hoje['valor'], 2)}% ao ano.",
            f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">A Selic em {ano}, mês a mês</h2>
{_tabela_ano(f"Meta Selic em {ano}", linhas)}
<p class="mut">Valor da meta no fim de cada mês. A meta só muda nas reuniões do Copom, então meses
seguidos com o mesmo valor são meses sem mudança de decisão.</p>
{_nav_anos("quanto-era-a-selic-em", ano, anos)}
<p>Histórico completo e gráfico na página da <a href="{bi.url_pagina(432)}">meta Selic</a>. Para a
resposta de hoje, veja <a href="{BASE_URL}/qual-a-selic-hoje/">qual a Selic hoje</a>.</p>
{rebobinar}
<p>Fonte: Banco Central do Brasil, série 432 do SGS.</p></section>""",
            [(f"Quanto era a Selic em {ano}?",
              f"A meta fechou {quando} em {fmt_num(fecho['valor'], 2)}% ao ano, com mínima de "
              f"{fmt_num(minimo, 2)}% e máxima de {fmt_num(maximo, 2)}% ao ano no período, pela "
              "série 432 do SGS do Banco Central."),
             ("Quem define a Selic?",
              "O Copom, o Comitê de Política Monetária do Banco Central, em reuniões a cada seis "
              "semanas, aproximadamente.")],
            "Meta Selic produzida pelo Banco Central do Brasil")

    # Dólar PTAX de venda (diária): fim de mês, mínimo, máximo, fechamento.
    pts = serie(1)
    anos = sorted({p["dt"].year for p in pts})
    hoje = pts[-1]
    fechos = {}
    for ano in anos:
        fechos[ano] = [p for p in pts if p["dt"].year == ano][-1]
    for ano in anos:
        do_ano = [p for p in pts if p["dt"].year == ano]
        meses = _fim_de_mes(do_ano)
        p_min = min(do_ano, key=lambda p: p["valor"])
        p_max = max(do_ano, key=lambda p: p["valor"])
        fecho = fechos[ano]
        parcial = ano == anos[-1]
        quando = f"até {fecho['dt'].strftime('%d/%m/%Y')}" if parcial else f"em {ano}"
        variacao = ""
        if ano - 1 in fechos:
            var = (fecho["valor"] / fechos[ano - 1]["valor"] - 1) * 100
            variacao = (f" Contra o fechamento de {ano - 1}, "
                        f"R$ {fmt_num(fechos[ano - 1]['valor'], 4)}, a variação foi de "
                        f"{fmt_num(var, 2)}%.")
        linhas = [(f"{bi.MESES[p['dt'].month - 1]} de {ano}", f"R$ {fmt_num(p['valor'], 4)}")
                  for p in meses]
        out[f"quanto-valia-o-dolar-em-{ano}"] = pagina(
            f"quanto-valia-o-dolar-em-{ano}",
            f"Quanto valia o dólar em {ano} | Observatório de Taxas",
            f"O dólar PTAX de venda fechou {ano} em R$ {fmt_num(fecho['valor'], 4)}, com mínima de "
            f"R$ {fmt_num(p_min['valor'], 4)} e máxima de R$ {fmt_num(p_max['valor'], 4)} no ano. "
            "Tabela mês a mês da série 1 do SGS, taxa oficial do Banco Central.",
            f"Quanto valia o dólar em {ano}?",
            f"O dólar PTAX de venda fechou {quando} em <strong>R$ {fmt_num(fecho['valor'], 4)}</strong> "
            f"(série 1 do SGS). No ano, a mínima foi R$ {fmt_num(p_min['valor'], 4)} em "
            f"{p_min['dt'].strftime('%d/%m/%Y')} e a máxima, R$ {fmt_num(p_max['valor'], 4)} em "
            f"{p_max['dt'].strftime('%d/%m/%Y')}.{variacao} O último fechamento é "
            f"R$ {fmt_num(hoje['valor'], 4)}, em {hoje['dt'].strftime('%d/%m/%Y')}.",
            f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">O dólar em {ano}, mês a mês</h2>
{_tabela_ano(f"Dólar PTAX de venda em {ano}", linhas)}
<p class="mut">Fechamento do último dia útil de cada mês. É a PTAX oficial do Banco Central, não a
cotação de balcão de casa de câmbio.</p>
{_nav_anos("quanto-valia-o-dolar-em", ano, anos)}
<p>Histórico completo e gráfico na página do <a href="{bi.url_pagina(1)}">dólar</a>. Para a resposta
de hoje, veja <a href="{BASE_URL}/quanto-vale-o-dolar-hoje/">quanto vale o dólar hoje</a>.</p>
{rebobinar}
<p>Fonte: Banco Central do Brasil, série 1 do SGS.</p></section>""",
            [(f"Quanto valia o dólar em {ano}?",
              f"A PTAX de venda fechou {quando} em R$ {fmt_num(fecho['valor'], 4)}, com mínima de "
              f"R$ {fmt_num(p_min['valor'], 4)} e máxima de R$ {fmt_num(p_max['valor'], 4)} no ano, "
              "pela série 1 do SGS do Banco Central."),
             ("O que é a PTAX?",
              "É a taxa de câmbio oficial do Banco Central para o dia, calculada das operações do "
              "mercado interbancário.")],
            "Dólar PTAX de venda produzido pelo Banco Central do Brasil")

    # IPCA (mensal): tabela do ano e acumulado composto.
    pts = serie(433)
    anos = sorted({p["dt"].year for p in pts})
    for ano in anos:
        do_ano = [p for p in pts if p["dt"].year == ano]
        acumulado = (math.prod(1 + p["valor"] / 100 for p in do_ano) - 1) * 100
        p_max = max(do_ano, key=lambda p: p["valor"])
        parcial = ano == anos[-1] and len(do_ano) < 12
        quando = (f"de janeiro a {bi.MESES[do_ano[-1]['dt'].month - 1]} de {ano}"
                  if parcial else f"em {ano}")
        linhas = [(f"{bi.MESES[p['dt'].month - 1]} de {ano}", f"{fmt_num(p['valor'], 2)}%")
                  for p in do_ano]
        out[f"qual-foi-o-ipca-em-{ano}"] = pagina(
            f"qual-foi-o-ipca-em-{ano}",
            f"Qual foi o IPCA em {ano}: {fmt_num(acumulado, 2)}% | Observatório de Taxas",
            f"O IPCA acumulado {quando} foi {fmt_num(acumulado, 2)}%, com o maior mês em "
            f"{bi.MESES[p_max['dt'].month - 1]}, {fmt_num(p_max['valor'], 2)}%. Tabela mês a mês da "
            "série 433 do SGS, com dados do IBGE.",
            f"Qual foi o IPCA em {ano}?",
            f"O IPCA acumulado {quando} foi <strong>{fmt_num(acumulado, 2)}%</strong> (série 433 do SGS, "
            f"produzida pelo IBGE). O maior mês do período foi {bi.MESES[p_max['dt'].month - 1]}, "
            f"com {fmt_num(p_max['valor'], 2)}%.",
            f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">O IPCA em {ano}, mês a mês</h2>
{_tabela_ano(f"IPCA em {ano}", linhas)}
<p class="mut">O acumulado compõe os meses multiplicando os fatores, não somando os percentuais:
{' × '.join(f"(1 + {fmt_num(p['valor'], 2)} ÷ 100)" for p in do_ano[:3])} e assim por diante, menos 1,
dá {fmt_num(acumulado, 2)}%.</p>
{_nav_anos("qual-foi-o-ipca-em", ano, anos)}
<p>Para corrigir um valor por este período, use a <a href="{BASE_URL}/correcao/">correção
monetária</a>. Histórico completo na página do <a href="{bi.url_pagina(433)}">IPCA</a> e a resposta
de hoje em <a href="{BASE_URL}/qual-o-ipca-acumulado/">qual o IPCA acumulado</a>.</p>
{rebobinar}
<p>Fonte: IBGE, distribuído pelo Banco Central na série 433 do SGS.</p></section>""",
            [(f"Qual foi o IPCA em {ano}?",
              f"O acumulado {quando} foi {fmt_num(acumulado, 2)}%, compondo os meses divulgados da "
              "série 433 do SGS, com dados do IBGE."),
             ("Quem mede o IPCA?",
              "O IBGE. O Banco Central distribui o número nas séries do SGS, mas a coleta de preços "
              "e o cálculo são do IBGE.")],
            "IPCA produzido pelo IBGE e distribuído pelo Banco Central do Brasil")

    # Salário mínimo (mensal): valor do ano e reajuste.
    pts = serie(1619)
    anos = sorted({p["dt"].year for p in pts})
    hoje = pts[-1]
    for ano in anos:
        do_ano = [p for p in pts if p["dt"].year == ano]
        ini, fim = do_ano[0], do_ano[-1]
        parcial = ano == anos[-1]
        faixa = (reais(ini["valor"]) if ini["valor"] == fim["valor"]
                 else f"{reais(ini['valor'])} a {reais(fim['valor'])}")
        reajuste = ""
        anterior = [p for p in pts if p["dt"].year == ano - 1]
        if anterior:
            var = (fim["valor"] / anterior[-1]["valor"] - 1) * 100
            reajuste = (f" Contra o fim de {ano - 1}, {reais(anterior[-1]['valor'])}, "
                        f"o reajuste foi de {fmt_num(var, 2)}%.")
        linhas = [(f"{bi.MESES[p['dt'].month - 1]} de {ano}", reais(p["valor"])) for p in do_ano]
        out[f"quanto-era-o-salario-minimo-em-{ano}"] = pagina(
            f"quanto-era-o-salario-minimo-em-{ano}",
            f"Salário mínimo em {ano}: {faixa}" + ("" if " a " in faixa else " | Observatório de Taxas"),
            f"O salário mínimo em {ano} foi {faixa} por mês, pela série 1619 do SGS. Tabela mês a "
            "mês, reajuste sobre o ano anterior e comparação com o valor de hoje.",
            f"Quanto era o salário mínimo em {ano}?",
            f"O salário mínimo em {ano} foi <strong>{faixa}</strong> por mês (série 1619 do SGS)."
            f"{reajuste} Hoje o valor vigente é {reais(hoje['valor'])}.",
            f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">O salário mínimo em {ano}, mês a mês</h2>
{_tabela_ano(f"Salário mínimo em {ano}", linhas)}
<p class="mut">Valor mensal vigente em cada mês. Em ano com reajuste no meio, a tabela mostra a
mudança no mês em que ela entrou em vigor.</p>
{_nav_anos("quanto-era-o-salario-minimo-em", ano, anos)}
<p>Tabela histórica completa e valor por dia e por hora em
<a href="{BASE_URL}/qual-o-salario-minimo-hoje/">qual o salário mínimo hoje</a>. Histórico e gráfico
na página do <a href="{bi.url_pagina(1619)}">salário mínimo</a>.</p>
{rebobinar}
<p>Fonte: Banco Central do Brasil, série 1619 do SGS, a partir do valor fixado em lei.</p></section>""",
            [(f"Quanto era o salário mínimo em {ano}?",
              f"Foi {faixa} por mês em {ano}, pela série 1619 do SGS do Banco Central."),
             ("Quando o salário mínimo muda?",
              "Em regra uma vez por ano, com vigência a partir de janeiro, por lei ou medida "
              "provisória.")],
            "Salário mínimo distribuído pelo Banco Central do Brasil na série 1619 do SGS")
    return out


def paginas(t: dict) -> dict[str, str]:
    poup_ref = t["poup_ref"].strftime("%d/%m/%Y")
    cdi_ref = t["cdi_ref"].strftime("%d/%m/%Y")
    ipca_ref = bi.data_ref(13522, t["ipca_ref"])
    out: dict[str, str] = {}

    # ---------------------------------------------------------- poupança
    r1000_12 = 1000 * (1 + t["poup_ano"] / 100)
    out["quanto-rende-a-poupanca"] = pagina(
        "quanto-rende-a-poupanca",
        f"Quanto rende a poupança hoje: {fmt_num(t['poup_mes'], 4)}% no mês | Observatório de Taxas",
        f"A poupança rende {fmt_num(t['poup_mes'], 4)}% no período iniciado em {poup_ref}, o que dá "
        f"{fmt_num(t['poup_ano'], 2)}% ao ano se a taxa se repetir. Veja quanto rendem R$ 1.000, R$ 10.000 e "
        "R$ 100.000 em 1, 6, 12 e 24 meses, com a conta aberta e a fonte.",
        "Quanto rende a poupança hoje?",
        f"A poupança rende <strong>{fmt_num(t['poup_mes'], 4)}% no mês</strong> no período iniciado em {poup_ref} "
        f"(depósitos a partir de 04/05/2012, série 195 do SGS). Repetida por 12 meses, essa taxa dá "
        f"<strong>{fmt_num(t['poup_ano'], 2)}% ao ano</strong>: R$ 1.000 viram {reais(r1000_12)} em 12 meses.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Quanto rende, por valor e prazo</h2>
{tabela_rendimento(t['poup_ano'])}
<p class="mut">Simulação com a taxa do período atual repetida em todos os meses. A poupança credita o
rendimento na data de aniversário de cada depósito, e a taxa muda quando a meta Selic ou a TR mudam.
A poupança é isenta de Imposto de Renda para pessoa física.</p></section>
<section class="card" aria-labelledby="conta-t"><h2 id="conta-t">A conta</h2>
<p>Taxa ao ano = (1 + taxa do mês ÷ 100)<sup>12</sup> − 1 = (1 + {fmt_num(t['poup_mes'], 4)} ÷ 100)<sup>12</sup> − 1
= {fmt_num(t['poup_ano'], 2)}% ao ano. Valor final = valor aplicado × (1 + taxa ao ano ÷ 100)<sup>meses ÷ 12</sup>.</p>
<p>Pela regra atual, com a meta Selic acima de 8,5% ao ano, a poupança rende 0,5% ao mês mais a TR; com a
meta em 8,5% ou menos, rende 70% da Selic mais a TR. A meta hoje é {fmt_num(t['selic'], 2)}% ao ano
(referência {t['selic_ref'].strftime('%d/%m/%Y')}, série 432 do SGS).</p>
<p>Fonte: Banco Central do Brasil, série 195 do SGS, na página do
<a href="{bi.url_pagina(195)}">rendimento da poupança</a>.</p></section>""",
        [("Quanto rende R$ 1.000 na poupança em 12 meses?",
          f"Com a taxa do período iniciado em {poup_ref}, {fmt_num(t['poup_mes'], 4)}% ao mês repetida por "
          f"12 meses, R$ 1.000 viram {reais(r1000_12)}. É simulação: a taxa muda com a Selic e a TR."),
         ("A poupança paga Imposto de Renda?",
          "Para pessoa física, não. O rendimento da poupança é isento de Imposto de Renda."),
         ("Quando o rendimento cai na conta?",
          "Na data de aniversário de cada depósito, uma vez por mês. Saque antes do aniversário perde o "
          "rendimento daquele mês.")],
        "Rendimento da poupança e meta Selic produzidos pelo Banco Central do Brasil")

    # --------------------------------------------------------------- CDI
    r1000_cdi = 1000 * (1 + t["cdi"] / 100)
    out["quanto-rende-o-cdi"] = pagina(
        "quanto-rende-o-cdi",
        f"Quanto rende 100% do CDI hoje: {fmt_num(t['cdi'], 2)}% ao ano | Observatório de Taxas",
        f"O CDI está em {fmt_num(t['cdi'], 2)}% ao ano (taxa DI de {cdi_ref}, série 4389 do SGS). Veja quanto "
        "rendem R$ 1.000, R$ 10.000 e R$ 100.000 a 100% do CDI em 1, 6, 12 e 24 meses, antes do Imposto de "
        "Renda, com a conta aberta e a fonte.",
        "Quanto rende 100% do CDI hoje?",
        f"O CDI está em <strong>{fmt_num(t['cdi'], 2)}% ao ano</strong> (taxa DI de {cdi_ref}, série 4389 do SGS). "
        f"A 100% do CDI, R$ 1.000 viram <strong>{reais(r1000_cdi)}</strong> em 12 meses, antes do Imposto de Renda.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Quanto rende, por valor e prazo</h2>
{tabela_rendimento(t['cdi'])}
<p class="mut">Simulação com o CDI de hoje mantido constante e sem Imposto de Renda. CDBs e fundos de renda
fixa pagam IR regressivo sobre o rendimento, de 22,5% até 180 dias a 15% acima de 720 dias, então o valor
líquido é menor. LCI e LCA são isentas para pessoa física, mas costumam pagar um percentual menor do CDI.</p>
</section>
<section class="card" aria-labelledby="conta-t"><h2 id="conta-t">A conta</h2>
<p>Valor final = valor aplicado × (1 + CDI ÷ 100)<sup>meses ÷ 12</sup>, com o CDI de
{fmt_num(t['cdi'], 2)}% ao ano. Para outro percentual, multiplique a taxa: 110% do CDI são
{fmt_num(t['cdi'] * 1.1, 2)}% ao ano nas taxas de hoje. O
<a href="{BASE_URL}/simulador-cdi/">simulador de CDI</a> faz a conta com o seu valor, percentual e prazo,
já com o IR.</p>
<p>Fonte: B3, taxa DI distribuída pelo Banco Central na série 4389 do SGS, na página do
<a href="{bi.url_pagina(4389)}">CDI hoje</a>.</p></section>""",
        [("Quanto rende R$ 1.000 a 100% do CDI em 12 meses?",
          f"Com o CDI de {fmt_num(t['cdi'], 2)}% ao ano mantido constante, R$ 1.000 viram {reais(r1000_cdi)} "
          "antes do Imposto de Renda. Com IR de 17,5%, a alíquota de 12 meses, o rendimento cai para "
          f"{reais(1000 + (r1000_cdi - 1000) * 0.825)}."),
         ("O CDI muda todo dia?",
          "A taxa DI é calculada pela B3 em cada dia útil e acompanha a meta Selic de perto. A simulação "
          "mantém a taxa de hoje só para mostrar a ordem de grandeza."),
         ("100% do CDI é o mesmo que a Selic?",
          f"Quase. Hoje o CDI está em {fmt_num(t['cdi'], 2)}% ao ano e a meta Selic em "
          f"{fmt_num(t['selic'], 2)}% ao ano. São taxas diferentes, de mercados diferentes, que andam juntas.")],
        "CDI produzido pela B3 e meta Selic pelo Banco Central do Brasil")

    # -------------------------------------------------------------- dobra
    def anos_para_dobrar(taxa_ano: float) -> float:
        return math.log(2) / math.log(1 + taxa_ano / 100)

    juro_real_cdi = ((1 + t["cdi"] / 100) / (1 + t["ipca12"] / 100) - 1) * 100
    juro_real_poup = ((1 + t["poup_ano"] / 100) / (1 + t["ipca12"] / 100) - 1) * 100
    linhas = []
    for rotulo, taxa in [("Poupança", t["poup_ano"]), ("100% do CDI, antes do IR", t["cdi"]),
                         ("Meta Selic", t["selic"]),
                         ("100% do CDI, em poder de compra", juro_real_cdi),
                         ("Poupança, em poder de compra", juro_real_poup)]:
        exato = anos_para_dobrar(taxa)
        regra = 72 / taxa
        linhas.append(f"<tr><td>{bi.e(rotulo)}</td><td class=\"num\">{fmt_num(taxa, 2)}% ao ano</td>"
                      f"<td class=\"num\">{fmt_num(exato, 2)} anos</td>"
                      f"<td class=\"num\">{fmt_num(regra, 2)} anos</td></tr>")
    out["em-quanto-tempo-o-dinheiro-dobra"] = pagina(
        "em-quanto-tempo-o-dinheiro-dobra",
        "Em quanto tempo o dinheiro dobra hoje | Observatório de Taxas",
        f"A 100% do CDI, {fmt_num(t['cdi'], 2)}% ao ano, o dinheiro dobra em "
        f"{fmt_num(anos_para_dobrar(t['cdi']), 2)} anos pela conta exata. Na poupança, "
        f"{fmt_num(anos_para_dobrar(t['poup_ano']), 2)} anos. Conta exata, regra de 72 e o prazo em poder "
        "de compra, descontada a inflação.",
        "Em quanto tempo o dinheiro dobra?",
        f"A 100% do CDI, com a taxa de hoje de {fmt_num(t['cdi'], 2)}% ao ano, o dinheiro dobra em "
        f"<strong>{fmt_num(anos_para_dobrar(t['cdi']), 2)} anos</strong> pela conta exata, antes do Imposto de Renda. "
        f"Na poupança, {fmt_num(t['poup_ano'], 2)}% ao ano, são "
        f"<strong>{fmt_num(anos_para_dobrar(t['poup_ano']), 2)} anos</strong>.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Prazo para dobrar, por taxa</h2>
<div class="rolagem"><table class="tabela-hub"><caption>Prazo para dobrar, por taxa</caption><thead><tr><th scope="col">Taxa</th><th scope="col">Ao ano</th>
<th scope="col">Conta exata</th><th scope="col">Regra de 72</th></tr></thead>
<tbody>{"".join(linhas)}</tbody></table></div>
<p class="mut">Simulação com as taxas de hoje mantidas constantes. As linhas em poder de compra descontam o
IPCA de {fmt_num(t['ipca12'], 2)}% em 12 meses até {ipca_ref}: dobrar em reais é mais rápido do que dobrar o
que o dinheiro compra.</p></section>
<section class="card" aria-labelledby="conta-t"><h2 id="conta-t">A conta</h2>
<p>Conta exata: anos = ln 2 ÷ ln(1 + taxa ÷ 100). Para o CDI de hoje, ln 2 ÷ ln(1 + {fmt_num(t['cdi'], 2)} ÷ 100)
= {fmt_num(anos_para_dobrar(t['cdi']), 2)} anos. A regra de 72 aproxima dividindo 72 pela taxa:
72 ÷ {fmt_num(t['cdi'], 2)} = {fmt_num(72 / t['cdi'], 2)} anos, perto o bastante para uma estimativa rápida.</p>
<p>Fontes: CDI da B3 (série 4389, {cdi_ref}), poupança e meta Selic do Banco Central (séries 195 e 432),
IPCA do IBGE (série 13522, {ipca_ref}).</p></section>""",
        [("Em quanto tempo R$ 10.000 viram R$ 20.000 na poupança?",
          f"Com a taxa atual da poupança, {fmt_num(t['poup_ano'], 2)}% ao ano repetida, em "
          f"{fmt_num(anos_para_dobrar(t['poup_ano']), 2)} anos. Em poder de compra, descontada a inflação "
          f"de 12 meses, são {fmt_num(anos_para_dobrar(juro_real_poup), 2)} anos."),
         ("A regra de 72 funciona?",
          "Como aproximação, sim. Ela divide 72 pela taxa anual e erra por poucos meses nas taxas brasileiras "
          "de hoje, como a tabela mostra lado a lado com a conta exata.")],
        "CDI produzido pela B3, poupança e meta Selic pelo Banco Central, IPCA pelo IBGE")

    # ----------------------------------------------------------- juro real
    juro_real_selic = ((1 + t["selic"] / 100) / (1 + t["ipca12"] / 100) - 1) * 100
    linhas = []
    for rotulo, taxa in [("Meta Selic", t["selic"]), ("100% do CDI", t["cdi"]),
                         ("Poupança", t["poup_ano"])]:
        real = ((1 + taxa / 100) / (1 + t["ipca12"] / 100) - 1) * 100
        linhas.append(f"<tr><td>{bi.e(rotulo)}</td><td class=\"num\">{fmt_num(taxa, 2)}% ao ano</td>"
                      f"<td class=\"num\">{fmt_num(real, 2)}% ao ano</td></tr>")
    out["juro-real-hoje"] = pagina(
        "juro-real-hoje",
        f"Juro real hoje: {fmt_num(juro_real_selic, 2)}% ao ano acima do IPCA | Observatório de Taxas",
        f"Com a meta Selic em {fmt_num(t['selic'], 2)}% ao ano e o IPCA em {fmt_num(t['ipca12'], 2)}% em "
        f"12 meses até {ipca_ref}, o juro real é de {fmt_num(juro_real_selic, 2)}% ao ano pela fórmula de "
        "Fisher. Veja também o CDI e a poupança descontados da inflação, com a conta aberta.",
        "Juro real hoje: quanto sobra acima da inflação?",
        f"O juro real de hoje é de <strong>{fmt_num(juro_real_selic, 2)}% ao ano</strong>: a meta Selic de "
        f"{fmt_num(t['selic'], 2)}% ao ano descontada do IPCA de {fmt_num(t['ipca12'], 2)}% em 12 meses "
        f"até {ipca_ref}, pela fórmula de Fisher.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Taxa nominal e juro real</h2>
<div class="rolagem"><table class="tabela-hub"><caption>Taxa nominal e juro real</caption><thead><tr><th scope="col">Taxa</th>
<th scope="col">Nominal</th><th scope="col">Acima do IPCA de 12 meses</th></tr></thead>
<tbody>{"".join(linhas)}</tbody></table></div>
<p class="mut">Antes de Imposto de Renda. A poupança é isenta para pessoa física; CDBs e fundos pagam IR
regressivo sobre o rendimento, o que reduz o juro real líquido.</p></section>
<section class="card" aria-labelledby="conta-t"><h2 id="conta-t">A conta</h2>
<p>Juro real não é subtração. Pela fórmula de Fisher, dividem-se os fatores:
(1 + {fmt_num(t['selic'], 2)} ÷ 100) ÷ (1 + {fmt_num(t['ipca12'], 2)} ÷ 100) − 1
= {fmt_num(juro_real_selic, 2)}% ao ano. A subtração simples daria
{fmt_num(t['selic'] - t['ipca12'], 2)}% ao ano, um pouco acima do valor certo.</p>
<p>O IPCA usado é o dos últimos 12 meses já divulgados, não uma projeção. Para o que o mercado espera da
inflação e da Selic, veja o <a href="{BASE_URL}/focus/">Boletim Focus</a>.</p>
<p>Fontes: meta Selic e poupança do Banco Central (séries 432 e 195), CDI da B3 (série 4389, {cdi_ref}),
IPCA do IBGE (série 13522, {ipca_ref}).</p></section>""",
        [("O que é juro real?",
          "É o rendimento que sobra depois de descontar a inflação do período. Mede o ganho de poder de "
          "compra, e não só o crescimento do saldo em reais."),
         ("Por que não subtrair a inflação da Selic?",
          "Porque os percentuais incidem sobre bases diferentes. O certo é dividir os fatores, como na "
          "fórmula de Fisher mostrada na página. A subtração aproxima, mas superestima o juro real.")],
        "Meta Selic e poupança produzidas pelo Banco Central, CDI pela B3, IPCA pelo IBGE")

    # ------------------------------------------------------- Tesouro Selic
    tes = json.loads((ROOT / "data" / "tesouro.json").read_text(encoding="utf-8"))
    selic_titulos = [x for x in tes["titulos"] if x["titulo"] == "Tesouro Selic"]
    efetiva = ultimo(1178)
    curto = selic_titulos[0]
    taxa_ts = efetiva["valor"] + curto["taxa_compra"]
    r1000_ts = 1000 * (1 + taxa_ts / 100)
    linhas_ts = "".join(
        f'<tr><td>{bi.e(x["vencimento"])}</td><td class="num">{reais(x["pu_compra"])}</td>'
        f'<td class="num">{reais(x["pu_venda"])}</td>'
        f'<td class="num">Selic + {fmt_num(x["taxa_compra"], 2)}% ao ano</td></tr>'
        for x in selic_titulos)
    out["quanto-rende-o-tesouro-selic"] = pagina(
        "quanto-rende-o-tesouro-selic",
        "Quanto rende o Tesouro Selic hoje | Observatório de Taxas",
        f"O Tesouro Selic rende a Selic efetiva, {fmt_num(efetiva['valor'], 2)}% ao ano em "
        f"{efetiva['dt'].strftime('%d/%m/%Y')}, mais a taxa do título. Veja taxas e preços de compra e venda "
        f"de cada vencimento na data-base {tes['data_base']}, a conta de rendimento e o efeito de imposto e "
        "custódia, sem recomendação de compra.",
        "Quanto rende o Tesouro Selic hoje?",
        f"O Tesouro Selic rende a <strong>Selic efetiva, {fmt_num(efetiva['valor'], 2)}% ao ano</strong> em "
        f"{efetiva['dt'].strftime('%d/%m/%Y')} (série 1178 do SGS), mais a taxa do vencimento escolhido. "
        f"No vencimento mais curto, {curto['vencimento']}, a taxa de compra é Selic + "
        f"{fmt_num(curto['taxa_compra'], 2)}% ao ano, o que dá cerca de <strong>{fmt_num(taxa_ts, 2)}% ao ano</strong>: "
        f"R$ 1.000 viram {reais(r1000_ts)} em 12 meses, antes de imposto e custódia.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Taxas e preços por vencimento</h2>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela de taxas e preços do Tesouro Selic"><table class="tabela-hub">
<caption>Tesouro Selic na data-base {tes['data_base']}, arquivo oficial do Tesouro Transparente</caption>
<thead><tr><th scope="col">Vencimento</th><th scope="col">Preço de compra</th>
<th scope="col">Preço de venda</th><th scope="col">Taxa de compra</th></tr></thead>
<tbody>{linhas_ts}</tbody></table></div>
<p class="mut">Preço por título inteiro. Dá para comprar fração, a partir de cerca de 1% do título. A lista
completa, com prefixados e IPCA+, está na página do <a href="{BASE_URL}/tesouro-direto/">Tesouro Direto</a>.</p>
</section>
<section class="card" aria-labelledby="conta-t"><h2 id="conta-t">A conta, com imposto e custódia</h2>
{tabela_rendimento(taxa_ts)}
<p class="mut">Simulação com a Selic efetiva de hoje e a taxa do vencimento {curto['vencimento']} mantidas
constantes, antes de imposto e custódia. O rendimento real acompanha a Selic de cada dia, então muda quando
o Copom muda a meta.</p>
<p>O Imposto de Renda é regressivo sobre o rendimento: 22,5% até 180 dias, 20% de 181 a 360 dias, 17,5% de
361 a 720 dias e 15% acima de 720 dias. Em 12 meses, com IR de 17,5%, os {reais(r1000_ts)} de R$ 1.000
viram {reais(1000 + (r1000_ts - 1000) * 0.825)}, ainda antes da custódia.</p>
<p>A taxa de custódia da B3 é de 0,20% ao ano sobre o saldo, com isenção para saldos de até R$ 10.000 no
Tesouro Selic. Confira a regra vigente no Tesouro Direto antes de aplicar, porque ela pode mudar. Esta página
mostra a conta, não recomenda compra.</p>
<p>Fontes: Tesouro Nacional, arquivo de taxas e preços do Tesouro Transparente, data-base {tes['data_base']};
Selic efetiva do Banco Central, série 1178 do SGS, na página da
<a href="{bi.url_pagina(1178)}">Selic efetiva</a>.</p></section>""",
        [("Quanto rende R$ 1.000 no Tesouro Selic em 12 meses?",
          f"Com a Selic efetiva de {fmt_num(efetiva['valor'], 2)}% ao ano e a taxa do vencimento "
          f"{curto['vencimento']} mantidas constantes, cerca de {reais(r1000_ts)} antes de imposto e "
          f"custódia, e {reais(1000 + (r1000_ts - 1000) * 0.825)} depois do IR de 17,5% de 12 meses."),
         ("Tesouro Selic é o mesmo que a meta Selic?",
          f"Não exatamente. O título rende a Selic efetiva, a taxa que o Banco Central apura nas operações "
          f"de um dia, hoje {fmt_num(efetiva['valor'], 2)}% ao ano, um pouco abaixo da meta de "
          f"{fmt_num(t['selic'], 2)}% ao ano. Por cima entra a taxa do vencimento, que pode ser ágio ou "
          "deságio."),
         ("Posso vender antes do vencimento?",
          "Pode, pelo preço de venda do dia. No Tesouro Selic esse preço acompanha a Selic acumulada de "
          "perto, e a diferença para o preço de compra aparece na tabela desta página.")],
        "Taxas e preços do Tesouro Nacional, Selic efetiva do Banco Central do Brasil")

    # ------------------------------------------------------------ Selic hoje
    cop = copom_dados()
    meta_pts = serie(432)
    desde = meta_pts[-1]["dt"]
    for p in reversed(meta_pts):
        if p["valor"] != t["selic"]:
            break
        desde = p["dt"]
    ult_dec = cop["decisoes"][-1] if cop["decisoes"] else None
    prox = cop["proxima"]
    prox_txt = (f"{dia_txt(prox['dias'][0])} e {dia_txt(prox['dias'][-1])}" if prox else "a confirmar")
    linhas_dec = "".join(
        f'<tr><td>{dia_txt(d["data"])}</td><td>{d["reuniao"]}ª</td><td>{bi.e(d["titulo"].split(" - ", 1)[-1])}</td></tr>'
        for d in reversed(cop["decisoes"][-8:]))
    out["qual-a-selic-hoje"] = pagina(
        "qual-a-selic-hoje",
        f"Qual a Selic hoje: {fmt_num(t['selic'], 2)}% ao ano | Observatório de Taxas",
        f"A meta Selic está em {fmt_num(t['selic'], 2)}% ao ano desde {desde.strftime('%d/%m/%Y')}, e a Selic "
        f"efetiva em {fmt_num(efetiva['valor'], 2)}% ao ano em {efetiva['dt'].strftime('%d/%m/%Y')}. Veja a "
        "última decisão do Copom, a próxima reunião e as decisões recentes, com a fonte.",
        "Qual a Selic hoje?",
        f"A meta Selic está em <strong>{fmt_num(t['selic'], 2)}% ao ano</strong> desde {desde.strftime('%d/%m/%Y')} "
        f"(série 432 do SGS). A Selic efetiva, a taxa apurada nas operações de um dia, está em "
        f"<strong>{fmt_num(efetiva['valor'], 2)}% ao ano</strong> em {efetiva['dt'].strftime('%d/%m/%Y')} "
        f"(série 1178 do SGS).",
        f"""<section class="card" aria-labelledby="dec-t"><h2 id="dec-t">Última decisão e próxima reunião</h2>
<p>{bi.e(ult_dec['titulo']) if ult_dec else 'Sem decisão registrada na fonte.'}
{f"Comunicado de {dia_txt(ult_dec['data'])}." if ult_dec else ''} A próxima reunião do Copom é em
<strong>{prox_txt}</strong>. Datas, expectativa do mercado e histórico estão na página do
<a href="{BASE_URL}/copom/">Copom</a>.</p>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela das decisões recentes do Copom"><table class="tabela-hub">
<caption>Decisões recentes do Copom, comunicados oficiais do Banco Central</caption>
<thead><tr><th scope="col">Data</th><th scope="col">Reunião</th><th scope="col">Decisão</th></tr></thead>
<tbody>{linhas_dec}</tbody></table></div>
<p>Histórico completo, gráfico e dados para baixar na página da
<a href="{bi.url_pagina(432)}">meta Selic</a> e da <a href="{bi.url_pagina(1178)}">Selic efetiva</a>.
Para o que a taxa rende acima da inflação, veja o <a href="{BASE_URL}/juro-real-hoje/">juro real hoje</a> e
<a href="{BASE_URL}/quanto-custa-o-credito/">quanto custa o crédito</a>.</p>
<p>Fonte: Banco Central do Brasil, séries 432 e 1178 do SGS e comunicados do Copom.</p></section>""",
        [("Qual a diferença entre meta Selic e Selic efetiva?",
          f"A meta é a taxa que o Copom define, hoje {fmt_num(t['selic'], 2)}% ao ano. A efetiva é a taxa "
          f"que o Banco Central apura no mercado de um dia para manter a meta, hoje "
          f"{fmt_num(efetiva['valor'], 2)}% ao ano. Investimentos atrelados à Selic rendem pela efetiva."),
         ("Quando o Copom se reúne de novo?",
          f"A próxima reunião é em {prox_txt}, pelo calendário oficial do Banco Central. A decisão sai no "
          "segundo dia, e a página do Copom acompanha.")],
        "Meta Selic, Selic efetiva e comunicados do Copom produzidos pelo Banco Central do Brasil")

    # ------------------------------------------------------- IPCA acumulado
    ipca_pts = serie(433)
    ult_ipca = ipca_pts[-1]
    ano_pts = [p for p in ipca_pts if p["dt"].year == ult_ipca["dt"].year]
    ac_ano = (math.prod(1 + p["valor"] / 100 for p in ano_pts) - 1) * 100
    ult12 = ipca_pts[-12:]
    ac12_calc = (math.prod(1 + p["valor"] / 100 for p in ult12) - 1) * 100
    linhas_ipca = "".join(
        f'<tr><td>{bi.MESES[p["dt"].month - 1]} de {p["dt"].year}</td>'
        f'<td class="num">{fmt_num(p["valor"], 2)}%</td></tr>' for p in reversed(ult12))
    mes_ref = f"{bi.MESES[ult_ipca['dt'].month - 1]} de {ult_ipca['dt'].year}"
    out["qual-o-ipca-acumulado"] = pagina(
        "qual-o-ipca-acumulado",
        f"IPCA acumulado: {fmt_num(t['ipca12'], 2)}% em 12 meses | Observatório de Taxas",
        f"O IPCA de {mes_ref} foi {fmt_num(ult_ipca['valor'], 2)}%, o acumulado de {ult_ipca['dt'].year} até "
        f"aqui é {fmt_num(ac_ano, 2)}% e o de 12 meses é {fmt_num(t['ipca12'], 2)}%. Veja a tabela dos "
        "últimos 12 meses e como o acumulado é calculado, com a fonte do IBGE.",
        "Qual o IPCA acumulado?",
        f"O IPCA acumula <strong>{fmt_num(t['ipca12'], 2)}% em 12 meses</strong> até {mes_ref} (série 13522 do SGS, "
        f"produzida pelo IBGE). No mês de {mes_ref} a variação foi {fmt_num(ult_ipca['valor'], 2)}%, e o "
        f"acumulado de {ult_ipca['dt'].year} até aqui é <strong>{fmt_num(ac_ano, 2)}%</strong>.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Os últimos 12 meses</h2>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela do IPCA dos últimos 12 meses"><table class="tabela-hub">
<caption>IPCA mensal dos últimos 12 meses divulgados, IBGE</caption>
<thead><tr><th scope="col">Mês</th><th scope="col">Variação</th></tr></thead>
<tbody>{linhas_ipca}</tbody></table></div>
<p class="mut">Compondo os 12 meses da tabela, o acumulado dá {fmt_num(ac12_calc, 2)}%, o mesmo número da
série oficial de 12 meses, {fmt_num(t['ipca12'], 2)}%, a menos de arredondamento.</p></section>
<section class="card" aria-labelledby="conta-t"><h2 id="conta-t">A conta</h2>
<p>Acumulado não é soma. Multiplicam-se os fatores de cada mês: (1 + mês 1 ÷ 100) × (1 + mês 2 ÷ 100) × …
− 1. Para {ult_ipca['dt'].year}, os {len(ano_pts)} meses divulgados compõem {fmt_num(ac_ano, 2)}%. Somar os
percentuais direto subestima o acumulado quando os meses são positivos.</p>
<p>Para corrigir um valor pelo IPCA entre dois meses, use a
<a href="{BASE_URL}/correcao/">correção monetária</a>. Para reajuste de contrato, a página de
<a href="{BASE_URL}/reajuste/">reajuste</a> compara IPCA e IGP-M. Histórico e gráfico na página do
<a href="{bi.url_pagina(433)}">IPCA</a> e do <a href="{bi.url_pagina(13522)}">IPCA em 12 meses</a>.</p>
<p>Fonte: IBGE, distribuído pelo Banco Central nas séries 433 e 13522 do SGS.</p></section>""",
        [("Qual o IPCA dos últimos 12 meses?",
          f"{fmt_num(t['ipca12'], 2)}% até {mes_ref}, pela série 13522 do SGS com dados do IBGE."),
         ("Qual o IPCA acumulado do ano?",
          f"De janeiro a {mes_ref}, {fmt_num(ac_ano, 2)}%, compondo os {len(ano_pts)} meses já divulgados "
          "de " + str(ult_ipca['dt'].year) + "."),
         ("Quem mede o IPCA?",
          "O IBGE. O Banco Central distribui o número nas séries do SGS, mas a coleta de preços e o cálculo "
          "são do IBGE.")],
        "IPCA produzido pelo IBGE e distribuído pelo Banco Central do Brasil")

    # ------------------------------------------------------------- dólar hoje
    venda_pts, compra_pts = serie(1), serie(10813)
    venda, compra = venda_pts[-1], compra_pts[-1]
    spread = venda["valor"] - compra["valor"]
    linhas_dolar = "".join(
        f'<tr><td>{p["dt"].strftime("%d/%m/%Y")}</td><td class="num">R$ {fmt_num(p["valor"], 4)}</td></tr>'
        for p in reversed(venda_pts[-10:]))
    out["quanto-vale-o-dolar-hoje"] = pagina(
        "quanto-vale-o-dolar-hoje",
        f"Quanto vale o dólar hoje: R$ {fmt_num(venda['valor'], 4)} | Observatório de Taxas",
        f"O dólar PTAX de venda fechou em R$ {fmt_num(venda['valor'], 4)} em "
        f"{venda['dt'].strftime('%d/%m/%Y')}, e o de compra em R$ {fmt_num(compra['valor'], 4)}. É a taxa "
        "oficial do Banco Central, não a cotação comercial de casa de câmbio. Veja os últimos fechamentos.",
        "Quanto vale o dólar hoje?",
        f"O dólar PTAX de venda fechou em <strong>R$ {fmt_num(venda['valor'], 4)}</strong> em "
        f"{venda['dt'].strftime('%d/%m/%Y')} (série 1 do SGS), e o de compra em "
        f"<strong>R$ {fmt_num(compra['valor'], 4)}</strong> (série 10813 do SGS). É a taxa oficial do Banco Central "
        f"para o dia, calculada das operações do mercado, não a cotação que uma casa de câmbio cobra no balcão.",
        f"""<section class="card" aria-labelledby="conv-t"><h2 id="conv-t">Conversão pela PTAX de venda</h2>
<p>US$ 100 valem <strong>{reais(100 * venda['valor'])}</strong> e US$ 1.000 valem <strong>{reais(1000 * venda['valor'])}</strong>
pela PTAX de venda de {venda['dt'].strftime('%d/%m/%Y')}. No caminho contrário, R$ 1.000 compram
<strong>US$ {fmt_num(1000 / venda['valor'], 2)}</strong> por essa taxa. A diferença entre compra e venda da PTAX é de
R$ {fmt_num(spread, 4)}, bem menor que o spread de balcão, que embute o lucro de quem vende a moeda.</p>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela dos últimos fechamentos do dólar PTAX"><table class="tabela-hub">
<caption>Últimos fechamentos do dólar PTAX de venda, Banco Central</caption>
<thead><tr><th scope="col">Data</th><th scope="col">PTAX de venda</th></tr></thead>
<tbody>{linhas_dolar}</tbody></table></div>
<p>Histórico desde 2015, gráfico e dados para baixar na página do
<a href="{bi.url_pagina(1)}">dólar</a> e do <a href="{bi.url_pagina(10813)}">dólar de compra</a>.</p>
<p>Fonte: Banco Central do Brasil, séries 1 e 10813 do SGS.</p></section>""",
        [("O que é a PTAX?",
          "É a taxa de câmbio oficial do Banco Central para o dia, calculada a partir das operações do "
          "mercado interbancário. Contratos, declarações e conversões oficiais usam a PTAX."),
         ("Por que a casa de câmbio cobra outro valor?",
          "Porque a cotação de balcão embute o spread de quem vende, impostos e custos. A PTAX é a "
          "referência oficial, não um preço de varejo."),
         ("A PTAX sai em fim de semana e feriado?",
          "Não. Ela é calculada em dia útil, então o fechamento mais recente pode ser de dias atrás, como "
          "a data no topo desta página mostra.")],
        "Dólar PTAX de compra e venda produzido pelo Banco Central do Brasil")

    # ------------------------------------------------------- salário mínimo
    sal_pts = serie(1619)
    sal = sal_pts[-1]
    sal_desde = sal["dt"]
    for p in reversed(sal_pts):
        if float(p["valor"]) != float(sal["valor"]):
            break
        sal_desde = p["dt"]
    por_ano: dict[int, list[dict]] = {}
    for p in sal_pts:
        por_ano.setdefault(p["dt"].year, []).append(p)
    anos = sorted(por_ano)[-12:]
    linhas_sal = []
    for ano in reversed(anos):
        pts_ano = por_ano[ano]
        ini, fim = pts_ano[0]["valor"], pts_ano[-1]["valor"]
        valor = reais(ini) if ini == fim else f"{reais(ini)} a {reais(fim)}"
        anterior = por_ano.get(ano - 1)
        var = (f"{fmt_num((fim / anterior[-1]['valor'] - 1) * 100, 2)}%"
               if anterior else "sem ano anterior na tabela")
        linhas_sal.append(f'<tr><td>{ano}</td><td class="num">{valor}</td>'
                          f'<td class="num">{var}</td></tr>')
    out["qual-o-salario-minimo-hoje"] = pagina(
        "qual-o-salario-minimo-hoje",
        f"Salário mínimo hoje: {reais(sal['valor'])} | Observatório de Taxas",
        f"O salário mínimo vigente é {reais(sal['valor'])}, desde "
        f"{bi.MESES[sal_desde.month - 1]} de {sal_desde.year}. Veja o valor por dia e por hora e a tabela "
        "histórica dos últimos anos, da série 1619 do SGS.",
        "Qual o salário mínimo hoje?",
        f"O salário mínimo vigente é <strong>{reais(sal['valor'])}</strong>, desde "
        f"{bi.MESES[sal_desde.month - 1]} de {sal_desde.year} (série 1619 do SGS). Por dia são "
        f"{reais(sal['valor'] / 30)} e por hora {reais(sal['valor'] / 220)}, nas contas usuais de 30 dias "
        f"e 220 horas mensais.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Tabela histórica</h2>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela histórica do salário mínimo"><table class="tabela-hub">
<caption>Salário mínimo por ano, série 1619 do SGS</caption>
<thead><tr><th scope="col">Ano</th><th scope="col">Valor mensal</th>
<th scope="col">Reajuste sobre o ano anterior</th></tr></thead>
<tbody>{"".join(linhas_sal)}</tbody></table></div>
<p class="mut">Em ano com reajuste no meio, a tabela mostra a faixa do ano e o reajuste compara o valor
final com o final do ano anterior. Histórico completo desde 2015 na página do
<a href="{bi.url_pagina(1619)}">salário mínimo</a>.</p>
<p>Fonte: Banco Central do Brasil, série 1619 do SGS, a partir do valor fixado em lei.</p></section>""",
        [("Desde quando vale o salário mínimo atual?",
          f"Desde {bi.MESES[sal_desde.month - 1]} de {sal_desde.year}, no valor de {reais(sal['valor'])}."),
         ("Quanto é o salário mínimo por dia e por hora?",
          f"{reais(sal['valor'] / 30)} por dia e {reais(sal['valor'] / 220)} por hora, dividindo o valor "
          "mensal por 30 dias e por 220 horas."),
         ("Quando o salário mínimo muda?",
          "Em regra uma vez por ano, com vigência a partir de janeiro, por lei ou medida provisória. O "
          "valor novo aparece nesta página quando entra na série oficial.")],
        "Salário mínimo distribuído pelo Banco Central do Brasil na série 1619 do SGS")

    # ---------------------------------------------------------------- Copom
    focus, focus_regs = focus_selic()
    ano_atual = str(hoje_dos_dados().year)
    f_atual = focus_regs.get(ano_atual)
    f_seguinte = focus_regs.get(str(hoje_dos_dados().year + 1))
    linhas_hist = "".join(
        f'<tr><td>{dia_txt(d["data"])}</td><td>{d["reuniao"]}ª</td><td>{bi.e(d["titulo"].split(" - ", 1)[-1])}</td></tr>'
        for d in reversed(cop["decisoes"][-10:]))
    proximas_txt = ""
    if cop["seguintes"]:
        itens = "".join(
            f"<li>{dia_txt(r['dias'][0])} e {dia_txt(r['dias'][-1])}, {r['ordem']}ª reunião de {r['ano']}</li>"
            for r in cop["seguintes"])
        proximas_txt = f"<p>Depois dessa:</p><ul>{itens}</ul>"
    focus_txt = ""
    if f_atual and f_seguinte:
        focus_txt = (f"<p>No Boletim Focus com estatística de {dia_txt(focus['data_estatistica'])}, a mediana "
                     f"das projeções para a Selic no fim de {ano_atual} é "
                     f"<strong>{fmt_num(f_atual['Mediana'], 2)}% ao ano</strong>, com {f_atual['numeroRespondentes']} "
                     f"respondentes, e para o fim de {int(ano_atual) + 1} é "
                     f"<strong>{fmt_num(f_seguinte['Mediana'], 2)}% ao ano</strong>, com "
                     f"{f_seguinte['numeroRespondentes']} respondentes. É projeção do mercado consultado pelo "
                     f"Banco Central, não promessa do Copom. A tabela completa está no "
                     f"<a href=\"{BASE_URL}/focus/\">Boletim Focus</a>.</p>")
    out["copom"] = pagina(
        "copom",
        "Copom: próxima reunião e última decisão | Observatório de Taxas",
        f"A próxima reunião do Copom é em {prox_txt}, e a meta Selic está em "
        f"{fmt_num(t['selic'], 2)}% ao ano. Veja a última decisão, a expectativa do Focus e o histórico das "
        "decisões recentes, "
        "com o calendário oficial do Banco Central.",
        "Copom: próxima reunião e última decisão",
        f"A próxima reunião do Copom é em <strong>{prox_txt}</strong>, pelo calendário oficial do Banco Central. "
        f"{bi.e(ult_dec['titulo']) if ult_dec else ''} A meta Selic está em "
        f"<strong>{fmt_num(t['selic'], 2)}% ao ano</strong> desde {desde.strftime('%d/%m/%Y')}.",
        f"""<section class="card" aria-labelledby="prox-t"><h2 id="prox-t">Próxima reunião</h2>
<p>O Copom se reúne em dois dias, e a decisão sai no comunicado do segundo dia. A próxima reunião é em
<strong>{prox_txt}</strong>{f", a {prox['ordem']}ª de {prox['ano']}" if prox else ''}.</p>
{proximas_txt}
<p>Calendário conferido nas notas oficiais do Banco Central
{f"em {dia_txt(cop['calendario']['conferido_em'])}" if cop['calendario'].get('conferido_em') else ''}, com
cobertura até {dia_txt(cop['calendario']['cobertura']['fim'])}. O
<a href="{BASE_URL}/calendario/">calendário de divulgações</a> junta Copom, IPCA e IPCA-15.</p></section>
<section class="card" aria-labelledby="focus-t"><h2 id="focus-t">O que o mercado espera</h2>
{focus_txt}</section>
<section class="card" aria-labelledby="hist-t"><h2 id="hist-t">Decisões recentes</h2>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela das decisões recentes do Copom"><table class="tabela-hub">
<caption>Últimas decisões do Copom, comunicados oficiais do Banco Central</caption>
<thead><tr><th scope="col">Data</th><th scope="col">Reunião</th><th scope="col">Decisão</th></tr></thead>
<tbody>{linhas_hist}</tbody></table></div>
<p>A meta resultante de cada decisão, com gráfico e histórico desde 2015, está na página da
<a href="{bi.url_pagina(432)}">meta Selic</a>. Para a resposta curta de hoje, veja
<a href="{BASE_URL}/qual-a-selic-hoje/">qual a Selic hoje</a>.</p>
<p>Fontes: Banco Central do Brasil, calendário de reuniões e comunicados do Copom, série 432 do SGS e
Boletim Focus.</p></section>""",
        [("Quando é a próxima reunião do Copom?",
          f"Em {prox_txt}, pelo calendário oficial do Banco Central. A decisão é comunicada no segundo dia."),
         ("Qual foi a última decisão do Copom?",
          f"{ult_dec['titulo'] if ult_dec else 'Sem decisão registrada na fonte.'} "
          f"{'Comunicado de ' + dia_txt(ult_dec['data']) + '.' if ult_dec else ''}"),
         ("O que o Focus projeta para a Selic?",
          (f"Mediana de {fmt_num(f_atual['Mediana'], 2)}% ao ano para o fim de {ano_atual} e "
           f"{fmt_num(f_seguinte['Mediana'], 2)}% ao ano para o fim de {int(ano_atual) + 1}, na estatística "
           f"de {dia_txt(focus['data_estatistica'])}. É projeção de mercado, não decisão antecipada."
           if f_atual and f_seguinte else "Veja o Boletim Focus do Observatório."))],
        "Calendário, comunicados e Focus produzidos pelo Banco Central do Brasil")

    # --------------------------------------------------------- custo do crédito
    juros_pts = serie(20714)
    juros = juros_pts[-1]
    inad = ultimo(21082)
    taxa_mes = ((1 + juros["valor"] / 100) ** (1 / 12) - 1) * 100
    ref_juros = bi.data_ref(20714, juros["dt"])
    linhas_divida = []
    for valor in VALORES:
        celulas = "".join(
            f'<td class="num">{reais(valor * (1 + juros["valor"] / 100) ** (meses / 12))}</td>'
            for meses in (1, 3, 6, 12))
        linhas_divida.append(f'<tr><td class="num">{reais(valor)}</td>{celulas}</tr>')
    linhas_hist_juros = "".join(
        f'<tr><td>{bi.MESES[p["dt"].month - 1]} de {p["dt"].year}</td>'
        f'<td class="num">{fmt_num(p["valor"], 2)}% ao ano</td></tr>'
        for p in reversed(juros_pts[-12:]))
    out["quanto-custa-o-credito"] = pagina(
        "quanto-custa-o-credito",
        f"Quanto custa o crédito hoje: {fmt_num(juros['valor'], 2)}% ao ano | Observatório de Taxas",
        f"A taxa média de juros das novas operações de crédito foi {fmt_num(juros['valor'], 2)}% ao ano "
        f"em {ref_juros}, série 20714 do SGS. Veja quanto uma dívida cresce a essa taxa em 1, 3, 6 e 12 "
        "meses, e o que a média não mostra sobre cartão e empréstimo pessoal.",
        "Quanto custa o crédito hoje?",
        f"A taxa média de juros das novas operações de crédito foi <strong>{fmt_num(juros['valor'], 2)}% ao "
        f"ano</strong> em {ref_juros} (série 20714 do SGS), o equivalente a cerca de "
        f"<strong>{fmt_num(taxa_mes, 2)}% ao mês</strong>. É a média ponderada de tudo que foi contratado no mês, "
        f"não uma oferta: a taxa do seu contrato pode ficar muito acima ou muito abaixo dela.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Quanto uma dívida cresce a esta taxa</h2>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela de crescimento de uma dívida à taxa média do crédito"><table class="tabela-hub">
<caption>Dívida sem nenhum pagamento, à taxa média de {fmt_num(juros['valor'], 2)}% ao ano de {ref_juros}</caption>
<thead><tr><th scope="col">Valor devido</th><th scope="col">1 mês</th><th scope="col">3 meses</th>
<th scope="col">6 meses</th><th scope="col">12 meses</th></tr></thead>
<tbody>{"".join(linhas_divida)}</tbody></table></div>
<p class="mut">Conta de juros compostos com a taxa média mantida constante e nenhum pagamento no
período. Valor final = valor devido × (1 + {fmt_num(juros['valor'], 2)} ÷ 100)<sup>meses ÷ 12</sup>.
Uma dívida de R$ 1.000 parada por 12 meses vira {reais(1000 * (1 + juros['valor'] / 100))} só de juros
a esta taxa. Multa, mora e encargos do contrato entram por cima e não estão nesta conta.</p></section>
<section class="card" aria-labelledby="media-t"><h2 id="media-t">O que a média mostra e o que ela esconde</h2>
<p>A série 20714 é a taxa média de todas as novas operações de crédito do Sistema Financeiro Nacional,
ponderada pelo valor contratado. Ela não separa cartão de crédito de empréstimo pessoal, nem pessoa
física de empresa, nem crédito livre de crédito direcionado. Por isso esta página não responde quanto
custa rolar a fatura do cartão nem qual é a taxa do empréstimo pessoal: o dado coletado não tem esse
recorte, e inventar um número seria pior do que declarar o limite.</p>
<p>O que a média serve para mostrar é a ordem de grandeza do crédito no país e para onde ele anda. A
taxa do seu contrato está no documento que você assinou, e é ela que vale na conta. Para comparar com
o rendimento de quem empresta para o banco, a meta Selic está em {fmt_num(t['selic'], 2)}% ao ano e o
CDI em {fmt_num(t['cdi'], 2)}% ao ano.</p>
<p>A inadimplência da carteira, parcela com atraso acima de 90 dias, está em
{fmt_num(inad['valor'], 2)}% em {bi.data_ref(21082, inad['dt'])} (série 21082 do SGS), na página da
<a href="{bi.url_pagina(21082)}">inadimplência do crédito</a>. Histórico e gráfico da taxa média na
página dos <a href="{bi.url_pagina(20714)}">juros médios do crédito</a>.</p></section>
<section class="card" aria-labelledby="hist-t"><h2 id="hist-t">A taxa média nos últimos 12 meses</h2>
<div class="rolagem" tabindex="0" role="region" aria-label="Tabela da taxa média de juros do crédito nos últimos 12 meses"><table class="tabela-hub">
<caption>Taxa média de juros das novas operações de crédito, série 20714 do SGS</caption>
<thead><tr><th scope="col">Mês</th><th scope="col">Taxa média</th></tr></thead>
<tbody>{linhas_hist_juros}</tbody></table></div>
<p>Fonte: Banco Central do Brasil, séries 20714 e 21082 do SGS. Esta página mostra a conta com a taxa
média oficial, sem recomendar produto ou instituição.</p></section>""",
        [("Qual a taxa média de juros do crédito hoje?",
          f"{fmt_num(juros['valor'], 2)}% ao ano em {ref_juros}, cerca de {fmt_num(taxa_mes, 2)}% ao "
          "mês, pela série 20714 do SGS do Banco Central. É média de todas as novas operações, não "
          "oferta de nenhum banco."),
         ("Quanto custa rolar a fatura do cartão?",
          "A série coletada não separa o cartão rotativo do resto do crédito, então esta página não "
          "traz esse número. A taxa do rotativo está no contrato do seu cartão, e a conta é a mesma "
          "da tabela: valor devido vezes (1 + taxa) elevado aos meses."),
         ("Qual a taxa média do empréstimo pessoal?",
          "Também não sai da série 20714, que junta todas as modalidades numa média só. O que dá para "
          f"afirmar com a fonte é a média geral, {fmt_num(juros['valor'], 2)}% ao ano em {ref_juros}.")],
        "Taxa média de juros e inadimplência do crédito produzidas pelo Banco Central do Brasil")
    out.update(paginas_historicas())
    return out


def main() -> None:
    geradas = paginas(taxas())
    for slug, html in geradas.items():
        out = ROOT / "docs" / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
    print(f"Geradas {len(geradas)} páginas-pergunta.")


if __name__ == "__main__":
    main()
