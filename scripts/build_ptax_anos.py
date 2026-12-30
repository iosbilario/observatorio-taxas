#!/usr/bin/env python3
"""
build_ptax_anos.py — PTAX do ano, mês a mês (/ptax/ e /ptax/<ano>/).

Para cada ano desde 1994, uma página com a tabela dos meses: para o dólar
PTAX de venda (série 1) e o euro PTAX de venda (série 21619), o valor do
último dia útil do mês, a média dos boletins do mês, a máxima e a mínima.
Os números saem das mesmas séries montadas por build_ptax.montar_series()
(trecho profundo de data/ptax_historico.json mais os históricos vivos), em
forma parseada, nunca do texto formatado.

O euro só tem boletim a partir de 31/12/1998: nos anos anteriores as células
dele ficam com travessão, sem valor inventado. 1994 começa em julho, o
primeiro mês do real.

Chamado por build_ptax.main(), no mesmo passo da consulta por data.

    python scripts/build_ptax_anos.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_ferramentas import e, head  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402
import build_ptax  # noqa: E402

DOCS = ROOT / "docs"
BASE_URL = build_ptax.BASE_URL
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

RODAPE = """
</main>
<footer>Dados: boletins PTAX do Banco Central do Brasil, séries 1 e 21619 do SGS. O Observatório obtém as séries
na <a href="https://www3.bcb.gov.br/sgspub/">API pública do SGS</a> e não altera os valores. Médias, máximas e
mínimas são calculadas dos boletins de cada mês, como descrito na metodologia de cada página.
</footer>
</div></body></html>
"""


def resumo_mensal(pontos: list[list[str]]) -> dict[str, dict]:
    """{aaaa-mm: {ultimo, media, maxima, minima, dias}} de uma série [[iso, valor], ...]."""
    meses: dict[str, list[tuple[str, float]]] = {}
    for iso, valor in pontos:
        meses.setdefault(iso[:7], []).append((iso, float(valor)))
    saida = {}
    for mes, itens in meses.items():
        valores = [v for _d, v in itens]
        saida[mes] = {"ultimo": itens[-1][1], "media": sum(valores) / len(valores),
                      "maxima": max(valores), "minima": min(valores), "dias": len(itens)}
    return saida


def _celula(v: float | None) -> str:
    return f'<td class="num">R$ {fmt_num(v, 4)}</td>' if v is not None else '<td class="num">—</td>'


def pagina_ano(ano: int, anos: list[int], dolar: dict, euro: dict) -> str:
    url = f"{BASE_URL}/ptax/{ano}/"
    meses_ano = [m for m in sorted(dolar) if m.startswith(f"{ano}-")]
    ult = dolar[meses_ano[-1]]
    prim = dolar[meses_ano[0]]
    title = f"PTAX {ano}: dólar e euro mês a mês"
    desc = (f"Dólar e euro PTAX mês a mês em {ano}: último dia útil, média, máxima e mínima de cada mês. "
            f"O ano fechou com o dólar a R$ {fmt_num(ult['ultimo'], 4)} (boletins oficiais do Banco Central).")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("PTAX ano a ano", f"{BASE_URL}/ptax/"),
                                     (f"PTAX {ano}", url)])
    perguntas = [
        (f"Quanto fechou o dólar PTAX em {ano}?",
         f"O ano fechou em {MESES[int(meses_ano[-1][5:7]) - 1]} com o dólar PTAX de venda a "
         f"R$ {fmt_num(ult['ultimo'], 4)}. No primeiro mês da tabela, o fechamento foi "
         f"R$ {fmt_num(prim['ultimo'], 4)}."),
        ("Como a média do mês é calculada?",
         "É a média aritmética simples dos boletins PTAX publicados no mês, um por dia útil. A máxima e a "
         "mínima são o maior e o menor boletim do mês. Nada é estimado: mês sem boletim não entra na tabela."),
        ("Por que alguns meses não têm euro?",
         "O euro só passou a ter boletim PTAX em 31/12/1998. Antes disso, as células do euro ficam vazias de "
         "propósito."),
    ]
    jsonld = (faq_ld(url, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    linhas = ""
    for m in meses_ano:
        d, eu = dolar[m], euro.get(m)
        nome = f"{MESES[int(m[5:7]) - 1]}"
        linhas += (f'<tr><td>{nome}</td>'
                   + _celula(d["ultimo"]) + _celula(d["media"]) + _celula(d["maxima"]) + _celula(d["minima"])
                   + _celula(eu["ultimo"] if eu else None) + _celula(eu["media"] if eu else None)
                   + _celula(eu["maxima"] if eu else None) + _celula(eu["minima"] if eu else None)
                   + f'<td class="num">{d["dias"]}</td></tr>')
    nav = []
    if ano - 1 in anos:
        nav.append(f'<a class="pill" href="/ptax/{ano - 1}/">← PTAX {ano - 1}</a>')
    nav.append('<a class="pill" href="/ptax/">Todos os anos</a>')
    if ano + 1 in anos:
        nav.append(f'<a class="pill" href="/ptax/{ano + 1}/">PTAX {ano + 1} →</a>')
    corpo = f"""<article>
<h1>PTAX {ano} mês a mês</h1>
<p class="lead">O dólar e o euro PTAX em {ano}, mês a mês: fechamento do último dia útil, média dos boletins,
máxima e mínima, direto dos boletins do Banco Central.</p>
<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Dólar e euro em {ano}</h2>
<div class="rolagem"><table><caption>PTAX de venda por mês em {ano} (R$ por unidade)</caption>
<thead><tr><th scope="col">Mês</th><th scope="col">Dólar, último dia</th><th scope="col">Dólar, média</th>
<th scope="col">Dólar, máxima</th><th scope="col">Dólar, mínima</th><th scope="col">Euro, último dia</th>
<th scope="col">Euro, média</th><th scope="col">Euro, máxima</th><th scope="col">Euro, mínima</th>
<th scope="col">Boletins</th></tr></thead>
<tbody>{linhas}</tbody></table></div>
<p class="aviso">Média é a média aritmética dos boletins do mês. Máxima e mínima são boletins de verdade, não
estimativas. A coluna de boletins conta os dias úteis com PTAX de dólar no mês.</p>
</section>
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Metodologia</h2>
<p>Cada linha resume os boletins PTAX publicados naquele mês nas séries 1 (dólar, venda) e 21619 (euro, venda)
do SGS do Banco Central. O fechamento do mês é o boletim do último dia útil. Para consultar um dia específico,
use a <a href="/ptax-por-data/">consulta da PTAX por data</a>.</p>
</section>
{faq_html(perguntas)}
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Veja também</h2>
<p>{''.join(nav)}</p></section>
</article>"""
    return com_acordeao(head(title, desc, url, jsonld, crumb_html, []) + corpo + RODAPE)


def pagina_hub(anos: list[int], dolar: dict) -> str:
    url = f"{BASE_URL}/ptax/"
    title = "PTAX ano a ano: dólar e euro mês a mês desde 1994"
    desc = ("O dólar e o euro PTAX ano a ano desde 1994: para cada ano, a página com o fechamento, a média, a "
            "máxima e a mínima de cada mês, dos boletins oficiais do Banco Central.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("PTAX ano a ano", url)])
    jsonld = jsonld_script({"@context": "https://schema.org", **crumb_ld})
    linhas = ""
    for ano in anos[::-1]:
        meses_ano = [m for m in sorted(dolar) if m.startswith(f"{ano}-")]
        ult = dolar[meses_ano[-1]]["ultimo"]
        mx = max(dolar[m]["maxima"] for m in meses_ano)
        mn = min(dolar[m]["minima"] for m in meses_ano)
        linhas += (f'<tr><td><a href="/ptax/{ano}/">{ano}</a></td>'
                   f'<td class="num">R$ {fmt_num(ult, 4)}</td>'
                   f'<td class="num">R$ {fmt_num(mx, 4)}</td>'
                   f'<td class="num">R$ {fmt_num(mn, 4)}</td></tr>')
    corpo = f"""<article>
<h1>PTAX ano a ano</h1>
<p class="lead">Cada ano com a sua página: o dólar e o euro PTAX mês a mês, com fechamento, média, máxima e
mínima de cada mês, desde 1994.</p>
<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Os anos</h2>
<div class="rolagem"><table><caption>Dólar PTAX de venda por ano: fechamento, máxima e mínima do ano</caption>
<thead><tr><th scope="col">Ano</th><th scope="col">Fechamento do ano</th><th scope="col">Máxima do ano</th>
<th scope="col">Mínima do ano</th></tr></thead>
<tbody>{linhas}</tbody></table></div>
<p class="aviso">1994 começa em julho, o primeiro mês do real. Para um dia específico, use a
<a href="/ptax-por-data/">consulta da PTAX por data</a>.</p>
</section>
</article>"""
    return head(title, desc, url, jsonld, crumb_html, []) + corpo + RODAPE


def main(series: dict | None = None) -> None:
    series = series or build_ptax.montar_series()
    dolar = resumo_mensal(series["1"])
    euro = resumo_mensal(series["21619"])
    anos = sorted({int(m[:4]) for m in dolar})
    for ano in anos:
        out = DOCS / "ptax" / str(ano) / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina_ano(ano, anos, dolar, euro), encoding="utf-8")
    hub = DOCS / "ptax" / "index.html"
    hub.parent.mkdir(parents=True, exist_ok=True)
    hub.write_text(pagina_hub(anos, dolar), encoding="utf-8")
    print(f"PTAX ano a ano: hub + {len(anos)} páginas de ano ({anos[0]} a {anos[-1]}).")


if __name__ == "__main__":
    main()
