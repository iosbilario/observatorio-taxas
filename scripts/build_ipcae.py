#!/usr/bin/env python3
"""
build_ipcae.py — a página do IPCA-E (/ipca-e/).

O IPCA-E não é uma série nova: pela metodologia do IBGE, ele é o IPCA-15
acumulado no trimestre. A página deriva cada trimestre fechado compondo os
três meses do IPCA-15 (série 7478 do SGS, que o site já coleta), em forma
parseada. Nenhuma série entra no catálogo.

Conferência da derivação (27/12/2026): o 3º trimestre de 2026 derivado da
série 7478 dá 0,36%, o mesmo valor da divulgação do IBGE ("O IPCA-E, que se
constitui no IPCA-15 acumulado trimestralmente, ficou em 0,36%"); o 4º
trimestre de 2026 dá 1,21%, o acumulado que o próprio IBGE usa ao divulgar
o IPCA-15 de dezembro.

Chamado por build_indicadores.main().

    python scripts/build_ipcae.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_ferramentas import e, head  # noqa: E402
from build_indicadores import load_history  # noqa: E402
from build_pages import fmt_num, jsonld_script, migalhas  # noqa: E402


def fmt_pct(v: float) -> str:
    return f"{fmt_num(v, 2)}%"

DOCS = ROOT / "docs"
BASE_URL = "https://observatoriodetaxas.tec.br"
CODIGO_IPCA15 = 7478
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
TRIMESTRES = {1: "1º trimestre", 2: "2º trimestre", 3: "3º trimestre", 4: "4º trimestre"}


def compor(valores: list[float]) -> float:
    """Acumulado percentual composto de variações mensais em %."""
    f = 1.0
    for v in valores:
        f *= 1 + v / 100
    return (f - 1) * 100


def mensal() -> dict[str, float]:
    """{aaaa-mm: variação do IPCA-15 no mês} da série 7478."""
    return {p["dt"].strftime("%Y-%m"): p["valor"] for p in load_history(CODIGO_IPCA15)}


def trimestres(meses: dict[str, float]) -> list[dict]:
    """Trimestres fechados, do mais antigo ao mais recente.

    Cada item: ano, trimestre (1 a 4), meses [(aaaa-mm, valor)], valor
    (acumulado do trimestre) e ano_acum (acumulado no ano até esse
    trimestre, compondo os trimestres do mesmo ano). Trimestre com mês
    faltando não entra: o IPCA-E só existe com os três meses divulgados.
    """
    saida: list[dict] = []
    fator_ano: dict[int, float] = {}
    for ano in sorted({int(m[:4]) for m in meses}):
        for tri in (1, 2, 3, 4):
            chaves = [f"{ano}-{(tri - 1) * 3 + i:02d}" for i in (1, 2, 3)]
            if not all(c in meses for c in chaves):
                continue
            valor = compor([meses[c] for c in chaves])
            fator_ano[ano] = fator_ano.get(ano, 1.0) * (1 + valor / 100)
            saida.append({"ano": ano, "tri": tri,
                          "meses": [(c, meses[c]) for c in chaves],
                          "valor": valor,
                          "ano_acum": (fator_ano[ano] - 1) * 100})
    return saida


def _nome_mes(chave: str) -> str:
    return f"{MESES[int(chave[5:7]) - 1]} de {chave[:4]}"


def main(argv: list[str] | None = None) -> None:
    tris = trimestres(mensal())
    ult = tris[-1]
    ult_txt = fmt_pct(ult["valor"])
    meses_ult = ", ".join(f"{MESES[int(c[5:7]) - 1]} ({fmt_pct(v)})" for c, v in ult["meses"])
    url = f"{BASE_URL}/ipca-e/"
    title = f"IPCA-E: {ult_txt} no {TRIMESTRES[ult['tri']]} de {ult['ano']}"
    desc = (f"O IPCA-E é o IPCA-15 acumulado no trimestre. No {TRIMESTRES[ult['tri']]} de {ult['ano']}, "
            f"fechou em {ult_txt}, com os três meses que o formam e a tabela de trimestres desde 2015, "
            f"derivada da série oficial do IBGE.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), ("IPCA-E", url)])
    perguntas = [
        ("O que é o IPCA-E?",
         "É o IPCA-15 acumulado no trimestre, pela metodologia do IBGE. O IBGE divulga o IPCA-E ao fechar "
         "cada trimestre civil (março, junho, setembro e dezembro), junto com o IPCA-15 daquele mês. Ele usa "
         "a mesma cesta e o mesmo método do IPCA-15, só muda o período de acumulação."),
        (f"Qual foi o IPCA-E mais recente?",
         f"O {TRIMESTRES[ult['tri']]} de {ult['ano']} fechou em {ult_txt}. Os três meses do trimestre foram "
         f"{meses_ult}, e o acumulado no ano até esse trimestre é {fmt_pct(ult['ano_acum'])}."),
        ("Por que o Observatório não coleta o IPCA-E como série?",
         "Porque ele não é uma coleta separada: é uma conta sobre o IPCA-15, que o site já coleta na série "
         "7478 do SGS. A página compõe os três meses de cada trimestre e mostra os meses ao lado do "
         "resultado, para a conta ser conferível. No 3º trimestre de 2026, a composição dá 0,36%, o valor da "
         "divulgação do IBGE."),
        ("IPCA-E e IPCA são a mesma coisa?",
         "Não. O IPCA é o índice cheio do mês, com coleta ao longo do mês de referência. O IPCA-E vem do "
         "IPCA-15, cuja coleta vai do dia 16 do mês anterior ao dia 15 do mês de referência. São janelas "
         "diferentes, então os acumulados não coincidem centavo a centavo."),
    ]
    jsonld = (faq_ld(url, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    linhas = ""
    for t in tris[::-1]:
        meses_txt = " · ".join(f"{MESES[int(c[5:7]) - 1]} {fmt_pct(v)}" for c, v in t["meses"])
        linhas += (f'<tr><td>{TRIMESTRES[t["tri"]]} de {t["ano"]}</td>'
                   f'<td>{meses_txt}</td>'
                   f'<td class="num">{fmt_pct(t["valor"])}</td>'
                   f'<td class="num">{fmt_pct(t["ano_acum"])}</td></tr>')
    corpo = f"""<article>
<h1>IPCA-E, o IPCA-15 acumulado no trimestre</h1>
<p class="lead">O IBGE divulga o IPCA-E ao fechar cada trimestre. Ele não é uma coleta nova: é o IPCA-15 dos
três meses do trimestre, acumulado. Esta página faz essa conta sobre a série oficial e mostra os três meses ao
lado de cada resultado.</p>
<section class="card destaque" aria-labelledby="agora-t"><h2 id="agora-t">O trimestre mais recente</h2>
<p class="valor">{e(ult_txt)}</p>
<p>{e(TRIMESTRES[ult['tri']])} de {ult['ano']}, formado por {e(meses_ult)}. No ano, o acumulado até esse
trimestre é {e(fmt_pct(ult['ano_acum']))}.</p>
<p><a class="pill" href="/indicadores/ipca-15/">A ficha do IPCA-15</a>
<a class="pill" href="/qual-o-ipca-acumulado/">Qual o IPCA acumulado</a></p></section>
<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Os trimestres</h2>
<div class="rolagem"><table><caption>IPCA-E por trimestre, com os meses do IPCA-15 que formam cada um</caption>
<thead><tr><th scope="col">Trimestre</th><th scope="col">Meses do IPCA-15</th><th scope="col">IPCA-E</th>
<th scope="col">Acumulado no ano</th></tr></thead>
<tbody>{linhas}</tbody></table></div>
</section>
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como esta página calcula</h2>
<p>O Observatório coleta o IPCA-15 na série 7478 do SGS do Banco Central, que reproduz a divulgação do IBGE.
Para cada trimestre civil fechado, a página compõe os três meses: (1 + mês 1) vezes (1 + mês 2) vezes
(1 + mês 3), menos 1. Trimestre com algum mês ainda não divulgado não entra na tabela. A conferência com a
divulgação do IBGE de setembro de 2026 bate: IPCA-E do 3º trimestre em 0,36%.</p>
</section>
{faq_html(perguntas)}
</article>"""
    rodape = """
</main>
<footer>Fonte dos meses: IPCA-15 do IBGE, série 7478 do <a href="https://www3.bcb.gov.br/sgspub/">SGS do Banco
Central</a>. O IPCA-E é a acumulação trimestral dessa série, pela metodologia do próprio IBGE; esta página
mostra a conta, não uma série coletada à parte.
</footer>
</div></body></html>
"""
    out = DOCS / "ipca-e" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(com_acordeao(head(title, desc, url, jsonld, crumb_html, []) + corpo + rodape), encoding="utf-8")
    print(f"IPCA-E: {len(tris)} trimestres, último {TRIMESTRES[ult['tri']]}/{ult['ano']} em {ult_txt}.")


if __name__ == "__main__":
    main()
