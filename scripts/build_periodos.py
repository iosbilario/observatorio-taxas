#!/usr/bin/env python3
"""
build_periodos.py — Páginas por mês e por ano: /indicadores/<mes>-<ano>/ e
/indicadores/<ano>/.

Cada página reúne os números fechados do período lado a lado (juros, inflação,
câmbio, atividade, crédito e fiscal), com a fonte de cada linha e link para a
página do indicador. É a busca de cauda longa que os concorrentes capturam
("índices de novembro de 2026") e casa com o histórico versionado: o mês
fechado não muda, salvo revisão do produtor, que a coleta registra.

Só entram meses fechados para os índices mensais (o mês corrente parcial fica
fora) e anos com pelo menos um mês fechado. Sem data/hora da coleta no
conteúdo.

    python scripts/build_periodos.py
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_pages import acumulado, fmt_num, jsonld_script, migalhas  # noqa: E402
from servidor_mcp import catalogo as cat  # noqa: E402

BASE_URL = bi.BASE_URL
HUB_URL = bi.HUB_URL
MESES = bi.MESES

# Séries do retrato do mês, na ordem de leitura. O valor é o da referência do
# mês (mensais) ou o último do mês (diárias).
SERIES_MES = [432, 1178, 4390, 4391, 195, 226, 256, 433, 13522, 7478, 188, 189, 190,
              1, 10813, 21619, 24369, 24363, 20714, 21082, 20539, 4513, 13621]
# Variações mensais com acumulado de 12 meses calculado na página.
COM_AC12 = {433, 7478, 188, 189, 190}
# Acumulados do ano por composição das variações mensais.
ACUMULAVEIS_ANO = [(4391, "CDI acumulado no ano"), (4390, "Selic acumulada no ano"),
                   (433, "IPCA acumulado no ano"), (188, "INPC acumulado no ano"),
                   (189, "IGP-M acumulado no ano"), (190, "IGP-DI acumulado no ano")]


def slug_mes(ano: int, mes: int) -> str:
    return f"{MESES[mes - 1]}-{ano}"


def url_mes(ano: int, mes: int) -> str:
    return f"{HUB_URL}{slug_mes(ano, mes)}/"


def url_ano(ano: int) -> str:
    return f"{HUB_URL}{ano}/"


def por_mes(pts: list[dict]) -> dict[tuple[int, int], dict]:
    """Última observação de cada mês."""
    out: dict[tuple[int, int], dict] = {}
    for p in pts:
        out[(p["dt"].year, p["dt"].month)] = p
    return out


def meses_fechados(hist: dict[int, list[dict]]) -> list[tuple[int, int]]:
    """Meses com IPCA publicado: são os meses fechados do retrato."""
    return sorted(por_mes(hist[433]).keys())


def linha(cod: int, valor_txt: str, ref_txt: str) -> str:
    m = cat.SERIES[cod]
    return (f'<tr><td><a href="{bi.url_pagina(cod)}">{bi.e(bi.PAGINAS[cod]["curto"])}</a></td>'
            f'<td class="num">{bi.e(valor_txt)}</td><td>{bi.e(ref_txt)}</td>'
            f'<td>{bi.e(m["produtor"]["sigla"])} · SGS {cod}</td></tr>')


def tabela(linhas: list[str], legenda: str) -> str:
    return (f'<div class="rolagem"><table class="tabela-hub"><caption>{legenda}</caption><thead><tr><th scope="col">Indicador</th>'
            '<th scope="col">Valor</th><th scope="col">Referência</th><th scope="col">Fonte</th></tr></thead>'
            f'<tbody>{"".join(linhas)}</tbody></table></div>')


def pagina_mes(ano: int, mes: int, hist: dict[int, list[dict]],
               meses: list[tuple[int, int]]) -> str:
    nome_mes = f"{MESES[mes - 1]} de {ano}"
    url = url_mes(ano, mes)
    linhas, destaques = [], []
    for cod in SERIES_MES:
        pts = hist[cod]
        pm = por_mes(pts)
        p = pm.get((ano, mes))
        if not p:
            continue
        ref = bi.data_ref(cod, p["dt"]) if bi.mensal(cod) else p["dt"].strftime("%d/%m/%Y")
        linhas.append(linha(cod, bi.valor(cod, p["valor"]), ref))
        if cod in COM_AC12:
            janela = [q for q in pts if q["dt"] <= p["dt"]][-12:]
            if len(janela) == 12:
                linhas.append(linha(cod, f"{fmt_num(acumulado(janela), 2)}%",
                                    f"12 meses até {nome_mes} (acumulado)"))
        if cod in (432, 433, 1):
            destaques.append(f"{bi.PAGINAS[cod]['curto']} em {bi.valor(cod, p['valor'])}")
    i = meses.index((ano, mes))
    nav = []
    if i > 0:
        a, m = meses[i - 1]
        nav.append(f'<a class="pill" href="{url_mes(a, m)}">← {MESES[m - 1]} de {a}</a>')
    nav.append(f'<a class="pill" href="{url_ano(ano)}">Índices de {ano}</a>')
    if i < len(meses) - 1:
        a, m = meses[i + 1]
        nav.append(f'<a class="pill" href="{url_mes(a, m)}">{MESES[m - 1]} de {a} →</a>')
    title = f"Índices de {nome_mes} | Observatório de Taxas"
    desc = (f"Os números fechados de {nome_mes} lado a lado: " + ", ".join(destaques)
            + ". Juros, inflação, câmbio, desemprego, crédito e dívida, com a fonte de cada número "
              "(Banco Central, IBGE, FGV e B3).")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("Indicadores", HUB_URL),
                                     (f"Índices de {nome_mes}", url)])
    jsonld = jsonld_script({"@context": "https://schema.org", **crumb_ld})
    corpo = f"""<article>
<h1>Índices de {nome_mes}</h1>
<p class="lead">Os números fechados de {nome_mes} lado a lado: {bi.e(", ".join(destaques))}.
Cada linha traz a referência exata e quem produz o número, com link para a página do indicador.</p>
<p class="mut">Nas séries diárias, o valor é o último do mês. Nas mensais, é o da referência do mês.
O acumulado de 12 meses dos índices de inflação é a composição das 12 variações mensais até {nome_mes}.</p>
{tabela(linhas, f"Índices de {nome_mes}")}
<p>{"".join(nav)}</p>
</article>"""
    return bi.head(title, desc, url, jsonld, crumb_html) + corpo + bi.rodape(
        "IPCA, IPCA-15, INPC e desocupação produzidos pelo IBGE; IGP-M e IGP-DI pela FGV IBRE; CDI pela B3; "
        "estoque de empregos formais pelo MTE (Novo CAGED); as demais séries pelo Banco Central do Brasil")


def pagina_ano(ano: int, hist: dict[int, list[dict]], meses: list[tuple[int, int]]) -> str:
    url = url_ano(ano)
    do_ano = [m for (a, m) in meses if a == ano]
    ultimo_mes = max(do_ano)
    fechado = ultimo_mes == 12
    periodo = f"{ano}" if fechado else f"{ano} até {MESES[ultimo_mes - 1]}"
    linhas, destaques = [], []
    for cod, rotulo in ACUMULAVEIS_ANO:
        pts = [p for p in hist[cod] if p["dt"].year == ano and p["dt"].month <= ultimo_mes]
        if not pts:
            continue
        ac = acumulado(pts)
        m = cat.SERIES[cod]
        linhas.append(
            f'<tr><td><a href="{bi.url_pagina(cod)}">{bi.e(rotulo)}</a></td>'
            f'<td class="num">{fmt_num(ac, 2)}%</td><td>{bi.e(periodo)}</td>'
            f'<td>{bi.e(m["produtor"]["sigla"])} · SGS {cod}</td></tr>')
        if cod in (4391, 433):
            destaques.append(f"{rotulo.split(' acumulado')[0]} de {fmt_num(ac, 2)}%")
    # Níveis no fim do período e variação do dólar no ano.
    for cod in (432, 24369, 4513, 13621):
        pm = por_mes(hist[cod])
        p = pm.get((ano, ultimo_mes)) or next(
            (pm[(ano, m)] for m in sorted(do_ano, reverse=True) if (ano, m) in pm), None)
        if p:
            ref = bi.data_ref(cod, p["dt"]) if bi.mensal(cod) else p["dt"].strftime("%d/%m/%Y")
            linhas.append(linha(cod, bi.valor(cod, p["valor"]), ref))
    pm_dolar = por_mes(hist[1])
    fim = pm_dolar.get((ano, ultimo_mes))
    ini = pm_dolar.get((ano - 1, 12))
    if fim and ini:
        var = (fim["valor"] / ini["valor"] - 1) * 100
        sinal = "+" if var > 0 else ("−" if var < 0 else "")
        linhas.append(linha(1, f"{bi.valor(1, fim['valor'])} ({sinal}{fmt_num(abs(var), 2)}% no ano)",
                            fim["dt"].strftime("%d/%m/%Y")))
        destaques.append(f"dólar a {bi.valor(1, fim['valor'])}")
    nav_meses = "".join(f'<a class="pill" href="{url_mes(ano, m)}">{MESES[m - 1]}</a>' for m in do_ano)
    title = f"Índices do ano de {ano} | Observatório de Taxas"
    desc = (f"Os acumulados de {periodo} lado a lado: " + ", ".join(destaques)
            + ". Com a fonte de cada número (Banco Central, IBGE, FGV e B3) e o retrato de cada mês.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("Indicadores", HUB_URL),
                                     (f"Índices de {ano}", url)])
    jsonld = jsonld_script({"@context": "https://schema.org", **crumb_ld})
    corpo = f"""<article>
<h1>Índices do ano de {ano}</h1>
<p class="lead">Os acumulados de {bi.e(periodo)} lado a lado: {bi.e(", ".join(destaques))}.
Cada linha traz o período exato e quem produz o número, com link para a página do indicador.</p>
<p class="mut">Os acumulados são a composição das variações mensais do período, do mesmo jeito que as
calculadoras do site fazem a conta. Os níveis, como a meta Selic e a dívida, são os do fim do período.</p>
{tabela(linhas, f"Índices do ano de {ano}")}
<h2 class="grupo">Mês a mês em {ano}</h2>
<p>{nav_meses}</p>
</article>"""
    return bi.head(title, desc, url, jsonld, crumb_html) + corpo + bi.rodape(
        "IPCA, INPC e desocupação produzidos pelo IBGE; IGP-M e IGP-DI pela FGV IBRE; CDI pela B3; "
        "estoque de empregos formais pelo MTE (Novo CAGED); as demais séries pelo Banco Central do Brasil")


def main() -> None:
    hist = {cod: bi.load_history(cod) for cod in set(SERIES_MES) | {c for c, _ in ACUMULAVEIS_ANO}}
    meses = meses_fechados(hist)
    for ano, mes in meses:
        out = bi.OUT_DIR / slug_mes(ano, mes) / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina_mes(ano, mes, hist, meses), encoding="utf-8")
    anos = sorted({a for a, _ in meses})
    for ano in anos:
        out = bi.OUT_DIR / str(ano) / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(pagina_ano(ano, hist, meses), encoding="utf-8")
    print(f"Geradas {len(meses)} páginas de mês + {len(anos)} de ano em docs/indicadores/.")


if __name__ == "__main__":
    main()
