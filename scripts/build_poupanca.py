#!/usr/bin/env python3
"""
build_poupanca.py — Poupança mês a mês (/poupanca-mes-a-mes/).

A tabela dos últimos 24 meses com o rendimento da poupança nova (série
195), a TR do mesmo mês (226) e o CDI acumulado no mês (4391), as três
séries que o site já coleta. A extração mensal reaproveita
build_periodos.por_mes (última observação de cada mês), a mesma convenção
das páginas de período do site. Nada de série nova.

Chamado por build_indicadores.main().

    python scripts/build_poupanca.py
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
from build_periodos import por_mes  # noqa: E402

DOCS = ROOT / "docs"
BASE_URL = "https://observatoriodetaxas.tec.br"
COD_POUP, COD_TR, COD_CDI = 195, 226, 4391
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]
N_MESES = 24


def tabela_meses(n: int = N_MESES) -> list[dict]:
    """Últimos n meses presentes nas três séries, do mais antigo ao recente."""
    poup = por_mes(load_history(COD_POUP))
    tr = por_mes(load_history(COD_TR))
    cdi = por_mes(load_history(COD_CDI))
    comuns = sorted(set(poup) & set(tr) & set(cdi))[-n:]
    return [{"ano": a, "mes": m, "poupanca": poup[(a, m)]["valor"],
             "tr": tr[(a, m)]["valor"], "cdi": cdi[(a, m)]["valor"]}
            for a, m in comuns]


def _pct(v: float, casas: int) -> str:
    return f"{fmt_num(v, casas)}%"


def main(argv: list[str] | None = None) -> None:
    linhas_tab = tabela_meses()
    ult = linhas_tab[-1]
    ult_nome = f"{MESES[ult['mes'] - 1]} de {ult['ano']}"
    url = f"{BASE_URL}/poupanca-mes-a-mes/"
    title = f"Poupança mês a mês: {ult_nome} rendeu {_pct(ult['poupanca'], 4)}"
    desc = (f"O rendimento da poupança mês a mês, com a TR e o CDI do mesmo mês, nos últimos 24 meses. "
            f"Em {ult_nome}: poupança {_pct(ult['poupanca'], 4)}, TR {_pct(ult['tr'], 4)} e "
            f"CDI {_pct(ult['cdi'], 2)}, séries oficiais do Banco Central.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Poupança mês a mês", url)])
    perguntas = [
        (f"Quanto rendeu a poupança em {ult_nome}?",
         f"Rendeu {_pct(ult['poupanca'], 4)} no mês, com a TR em {_pct(ult['tr'], 4)}. No mesmo mês, o CDI "
         f"acumulou {_pct(ult['cdi'], 2)}. Os três números são as séries 195, 226 e 4391 do SGS do Banco "
         f"Central."),
        ("Como o rendimento da poupança é formado?",
         "Na regra atual (depósitos a partir de 4 de maio de 2012), a poupança rende 0,5% ao mês mais a TR "
         "quando a Selic está acima de 8,5% ao ano. Com a Selic em 13,75% ao ano, vale essa regra, e é por "
         "isso que o rendimento do mês anda perto de 0,5% mais a TR do período."),
        ("Por que comparar com a TR e o CDI do mesmo mês?",
         "A TR é parte do rendimento da poupança, então as duas andam juntas. O CDI do mesmo mês mostra o "
         "que uma aplicação atrelada a ele rendeu no período, antes de impostos e taxas, e é a comparação "
         "que falta quando a poupança é olhada sozinha."),
    ]
    jsonld = (faq_ld(url, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    linhas = ""
    for r in linhas_tab[::-1]:
        linhas += (f'<tr><td>{MESES[r["mes"] - 1]} de {r["ano"]}</td>'
                   f'<td class="num">{_pct(r["poupanca"], 4)}</td>'
                   f'<td class="num">{_pct(r["tr"], 4)}</td>'
                   f'<td class="num">{_pct(r["cdi"], 2)}</td></tr>')
    corpo = f"""<article>
<h1>Poupança mês a mês</h1>
<p class="lead">O rendimento da poupança nos últimos 24 meses, com a TR e o CDI de cada mês ao lado. As três
séries são oficiais do Banco Central, e a tabela se atualiza a cada coleta.</p>
<section class="card destaque" aria-labelledby="agora-t"><h2 id="agora-t">O mês mais recente</h2>
<p class="valor">{e(_pct(ult['poupanca'], 4))}</p>
<p>Poupança em {e(ult_nome)}, com a TR em {e(_pct(ult['tr'], 4))} e o CDI do mês em
{e(_pct(ult['cdi'], 2))}.</p>
<p><a class="pill" href="/quanto-rende-a-poupanca/">Quanto rende a poupança</a>
<a class="pill" href="/simulador-cdi/">Simulador de CDI</a>
<a class="pill" href="/indicadores/poupanca/">A ficha da poupança</a></p></section>
<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Os últimos 24 meses</h2>
<div class="rolagem"><table><caption>Rendimento mensal da poupança, TR e CDI acumulado no mês</caption>
<thead><tr><th scope="col">Mês</th><th scope="col">Poupança</th><th scope="col">TR</th>
<th scope="col">CDI no mês</th></tr></thead>
<tbody>{linhas}</tbody></table></div>
<p class="aviso">O valor de cada mês é a última observação publicada da série naquele mês, a mesma convenção
das páginas de período do Observatório. O CDI é o rendimento bruto do índice no mês, antes de imposto de
renda e de taxas da aplicação.</p>
</section>
{faq_html(perguntas)}
</article>"""
    rodape = """
</main>
<footer>Fontes: séries 195 (poupança), 226 (TR) e 4391 (CDI) do
<a href="https://www3.bcb.gov.br/sgspub/">SGS do Banco Central do Brasil</a>, coletadas pelo Observatório sem
alteração dos valores.
</footer>
</div></body></html>
"""
    out = DOCS / "poupanca-mes-a-mes" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(com_acordeao(head(title, desc, url, jsonld, crumb_html, []) + corpo + rodape), encoding="utf-8")
    print(f"Poupança mês a mês: {len(linhas_tab)} meses, último {ult_nome}.")


if __name__ == "__main__":
    main()
