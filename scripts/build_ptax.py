#!/usr/bin/env python3
"""
build_ptax.py — Consulta da PTAX por data (/ptax-por-data/).

A ferramenta responde quanto valeu o dólar ou o euro PTAX em qualquer dia
desde 01/07/1994, o primeiro dia do real. O dado servido à página é
docs/data/ptax.json, montado aqui a cada geração juntando:

  - data/ptax_historico.json: o trecho profundo (1994 a 2014), carregado uma
    vez por scripts/backfill_ptax.py direto do SGS;
  - data/<codigo>_history.json: os históricos vivos (2015 em diante), que a
    coleta horária mantém. Em caso de sobreposição, o histórico vivo vence.

Antes de 01/07/1994 o SGS expressa a PTAX em cruzeiros reais, por isso a
consulta começa no real (a página explica). O euro só tem boletim a partir
de 31/12/1998. Sem JavaScript, a página mostra o último boletim e a tabela
dos dez mais recentes.

Chamado por build_ferramentas.main(), no mesmo passo do comparador e do
simulador.

    python scripts/build_ptax.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_ferramentas import app_ld, e, head  # noqa: E402
from build_indicadores import load_history  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402

DATA = ROOT / "data"
DOCS = ROOT / "docs"
BASE_URL = "https://observatoriodetaxas.tec.br"
URL_PAGINA = f"{BASE_URL}/ptax-por-data/"
INICIO = "1994-07-01"

MOEDAS = [
    (1, "Dólar PTAX de venda", "US$"),
    (10813, "Dólar PTAX de compra", "US$"),
    (21619, "Euro PTAX de venda", "€"),
]


def _iso(data_br: str) -> str:
    d, m, a = data_br.split("/")
    return f"{a}-{m}-{d}"


def _br(iso: str) -> str:
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def montar_series() -> dict[str, list[list[str]]]:
    """{codigo: [[iso, valor], ...]} juntando o trecho profundo e o vivo."""
    profundo = json.loads((DATA / "ptax_historico.json").read_text(encoding="utf-8"))
    saida: dict[str, list[list[str]]] = {}
    for cod, _nome, _simbolo in MOEDAS:
        por_data: dict[str, str] = {}
        for iso, valor in profundo["series"].get(str(cod), []):
            por_data[iso] = valor
        for p in load_history(cod):
            por_data[_iso(p["dt"].strftime("%d/%m/%Y"))] = str(p["bruto"])
        saida[str(cod)] = [[d, por_data[d]] for d in sorted(por_data)]
    return saida


def variacao_pct(atual: float, anterior: float) -> float:
    return (atual / anterior - 1) * 100


def pagina(series: dict[str, list[list[str]]]) -> str:
    dolar = series["1"]
    ult_iso, ult_valor = dolar[-1]
    ant_iso, ant_valor = dolar[-2]
    var = variacao_pct(float(ult_valor), float(ant_valor))
    var_txt = f"{'+' if var > 0 else '−' if var < 0 else ''}{fmt_num(abs(var), 2)}%"
    title = "PTAX por data: quanto valia o dólar ou o euro em qualquer dia"
    desc = (f"Consulte a PTAX oficial do Banco Central em qualquer data desde 1994: dólar de venda, dólar de "
            f"compra e euro de venda. Último boletim, de {_br(ult_iso)}: dólar a R$ {fmt_num(float(ult_valor), 4)}.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("PTAX por data", URL_PAGINA)])
    perguntas = [
        ("O que é a PTAX?",
         "É a taxa de câmbio oficial calculada pelo Banco Central a partir das cotações do dólar e do euro no "
         "mercado interbancário. Sai em boletim nos dias úteis e é a referência de contratos, contabilidade e "
         "obrigações em moeda estrangeira no Brasil."),
        ("Por que o dia que eu escolhi pode mostrar outro dia?",
         "A PTAX só existe em dia útil. Se a data escolhida cair num fim de semana ou feriado, a ferramenta "
         "mostra o boletim do último dia útil antes dela, que é o valor que vale para aquele dia, e avisa que "
         "fez isso."),
        ("Desde quando a consulta alcança?",
         "Desde 01/07/1994, o primeiro dia do real, quando o dólar PTAX fechou em R$ 1,0000. Antes disso, o "
         "Banco Central expressa a série em cruzeiros reais (em 30/06/1994, o valor era 2750,0000), e misturar "
         "as duas moedas na mesma consulta mostraria um número que não é em reais. O euro entra em 31/12/1998, "
         "véspera do lançamento da moeda."),
        ("Qual a diferença entre PTAX de compra e de venda?",
         "A de venda é o preço a que o mercado vende a moeda no fechamento do boletim; a de compra, o preço a "
         "que compra. Contratos costumam citar a PTAX de venda do dólar, que é a que o Observatório destaca."),
        ("De onde vêm os números?",
         "Das séries 1 (dólar, venda), 10813 (dólar, compra) e 21619 (euro, venda) do SGS, o sistema de séries "
         "temporais do Banco Central. O Observatório não altera nenhum valor."),
    ]
    jsonld = (jsonld_script(app_ld("Consulta da PTAX por data", URL_PAGINA, desc)) + "\n"
              + faq_ld(URL_PAGINA, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    opcoes = "".join(f'<option value="{cod}"{" selected" if cod == 1 else ""}>{e(nome)}</option>'
                     for cod, nome, _s in MOEDAS)
    linhas = "".join(
        f'<tr><td>{_br(iso)}</td><td class="num">R$ {fmt_num(float(v), 4)}</td></tr>'
        for iso, v in dolar[-10:][::-1])
    padrao = e(json.dumps({"ultima": ult_iso, "primeira": INICIO}, separators=(",", ":")))
    corpo = f"""<article id="ptax-por-data" data-padrao="{padrao}">
<h1>PTAX por data</h1>
<p class="lead">Quanto valeu o dólar ou o euro no dia que você escolher, pelo boletim oficial do Banco Central,
de 1994 até hoje.</p>
<section class="card" aria-labelledby="ctrl-t"><h2 id="ctrl-t">Escolha a moeda e o dia</h2>
<form id="form-ptax" class="ctrl" novalidate>
<div><label for="moeda">Moeda</label><select id="moeda" name="moeda">{opcoes}</select></div>
<div><label for="dia">Data</label><input id="dia" name="dia" type="date" value="{ult_iso}" min="{INICIO}" max="{ult_iso}"/></div>
<p class="enviar"><button type="submit">Consultar</button></p>
</form>
<noscript><p class="aviso">A consulta precisa de JavaScript. Sem ele, a página mostra o último boletim e os dez mais recentes, abaixo.</p></noscript>
</section>
<section class="card" aria-labelledby="res-t"><h2 id="res-t">Resultado</h2>
<div id="resultado" aria-live="polite">
<p class="resultado">Dólar PTAX de venda em {_br(ult_iso)}: <strong>R$ {fmt_num(float(ult_valor), 4)}</strong></p>
<p class="aviso">No dia útil anterior ({_br(ant_iso)}), era R$ {fmt_num(float(ant_valor), 4)}: variação de {var_txt} no dia.</p>
</div>
</section>
<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Últimos boletins do dólar (venda)</h2>
<div class="rolagem"><table><caption>Os dez boletins PTAX mais recentes do dólar de venda</caption>
<thead><tr><th scope="col">Data</th><th scope="col">Dólar PTAX de venda</th></tr></thead>
<tbody>{linhas}</tbody></table></div>
</section>
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como a consulta funciona</h2>
<p>A PTAX é publicada em boletim, só em dia útil. Para o dia escolhido, a ferramenta procura o boletim daquele
dia; se não houver (fim de semana ou feriado), usa o do último dia útil anterior e avisa. Se o dia for posterior
ao último boletim, mostra o último e avisa. Nenhum valor é estimado ou interpolado: cada resposta é um boletim
que o Banco Central publicou.</p>
<p>A cobertura começa em 01/07/1994 para o dólar. Antes do real, a mesma série do Banco Central é expressa em
cruzeiros reais, então ela fica fora da consulta. O euro começa em 31/12/1998, quando a moeda foi lançada.</p>
</section>
{faq_html(perguntas)}
<section class="card" aria-labelledby="fontes-t"><h2 id="fontes-t">Fontes oficiais</h2>
<ul>
<li><a href="/indicadores/dolar/">Dólar PTAX de venda</a>, série 1 do SGS (Banco Central)</li>
<li><a href="/indicadores/dolar-compra/">Dólar PTAX de compra</a>, série 10813 do SGS (Banco Central)</li>
<li><a href="/indicadores/euro/">Euro PTAX de venda</a>, série 21619 do SGS (Banco Central)</li>
<li>Histórico completo usado pela consulta: <a href="/data/ptax.json">ptax.json</a></li>
</ul></section>
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Veja também</h2>
<p><a class="pill" href="/quanto-vale-o-dolar-hoje/">Quanto vale o dólar hoje</a><a class="pill" href="/ptax/">PTAX ano a ano</a>
<a class="pill" href="/comparador/">Comparador Selic, CDI e IPCA</a><a class="pill" href="/indicadores/">Todos os indicadores</a></p></section>
</article>"""
    rodape = """
</main>
<footer>Dados: boletins PTAX do Banco Central do Brasil, séries 1, 10813 e 21619 do SGS. O Observatório obtém as
séries na <a href="https://www3.bcb.gov.br/sgspub/">API pública do SGS</a> e não altera os valores. A consulta é
informativa e não substitui o boletim oficial para fins de contrato.
</footer>
</div></body></html>
"""
    return com_acordeao(head(title, desc, URL_PAGINA, jsonld, crumb_html, ["ptax.js"]) + corpo + rodape)


def main() -> None:
    series = montar_series()
    asset = {"series": series}
    out_json = DOCS / "data" / "ptax.json"
    out_json.write_text(json.dumps(asset, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    out = DOCS / "ptax-por-data" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(pagina(series), encoding="utf-8")
    total = sum(len(v) for v in series.values())
    print(f"PTAX por data: {total} boletins em docs/data/ptax.json e página gerada.")
    # As páginas de ano (mês a mês) saem das mesmas séries montadas aqui.
    import build_ptax_anos
    build_ptax_anos.main(series)


if __name__ == "__main__":
    main()
