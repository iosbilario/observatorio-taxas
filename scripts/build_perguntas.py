#!/usr/bin/env python3
"""
build_perguntas.py — Páginas-pergunta de rendimento, com a conta aberta.

Quatro páginas que respondem direto, com as taxas atuais das séries que o site
já coleta e a fórmula à vista:
  /quanto-rende-a-poupanca/        rendimento da poupança em valores e prazos
  /quanto-rende-o-cdi/             idem para 100% do CDI
  /em-quanto-tempo-o-dinheiro-dobra/  conta exata e regra de 72
  /juro-real-hoje/                 Selic e CDI descontados do IPCA (Fisher)

Tudo é simulação com a taxa de hoje mantida constante, dito na página, sem
recomendação de investimento e sem imposto, salvo onde a conta mostra o
efeito. Sem data/hora da coleta: a página muda quando a taxa muda.

    python scripts/build_perguntas.py
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_indicadores as bi  # noqa: E402
from build_correcao import faq_html, faq_ld  # noqa: E402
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
    return ('<div class="rolagem"><table class="tabela-hub"><thead><tr>'
            f'<th scope="col">Valor aplicado</th>{cab}</tr></thead>'
            f'<tbody>{"".join(linhas)}</tbody></table></div>')


def pagina(slug: str, title: str, desc: str, h1: str, lead: str, corpo: str,
           perguntas: list[tuple[str, str]], fontes: str) -> str:
    url = f"{BASE_URL}/{slug}/"
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"), (h1, url)])
    jsonld = faq_ld(url, title, crumb_ld, perguntas)
    html = f"""<article>
<h1>{bi.e(h1)}</h1>
<p class="lead">{lead}</p>
{corpo}
{faq_html(perguntas)}
<p class="mut">Outras contas com as taxas de hoje: <a href="{BASE_URL}/quanto-rende-a-poupanca/">quanto rende a poupança</a>,
<a href="{BASE_URL}/quanto-rende-o-cdi/">quanto rende o CDI</a>,
<a href="{BASE_URL}/em-quanto-tempo-o-dinheiro-dobra/">em quanto tempo o dinheiro dobra</a>,
<a href="{BASE_URL}/juro-real-hoje/">juro real hoje</a> e o
<a href="{BASE_URL}/simulador-cdi/">simulador de CDI</a> com o seu valor e prazo.</p>
</article>"""
    return bi.head(title, desc, url, jsonld, crumb_html) + html + bi.rodape(fontes)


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
        f"A poupança rende <b>{fmt_num(t['poup_mes'], 4)}% no mês</b> no período iniciado em {poup_ref} "
        f"(depósitos a partir de 04/05/2012, série 195 do SGS). Repetida por 12 meses, essa taxa dá "
        f"<b>{fmt_num(t['poup_ano'], 2)}% ao ano</b>: R$ 1.000 viram {reais(r1000_12)} em 12 meses.",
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
        f"O CDI está em <b>{fmt_num(t['cdi'], 2)}% ao ano</b> (taxa DI de {cdi_ref}, série 4389 do SGS). "
        f"A 100% do CDI, R$ 1.000 viram <b>{reais(r1000_cdi)}</b> em 12 meses, antes do Imposto de Renda.",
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
        f"Em quanto tempo o dinheiro dobra hoje: {fmt_num(anos_para_dobrar(t['cdi']), 1)} anos a 100% do CDI "
        "| Observatório de Taxas",
        f"A 100% do CDI, {fmt_num(t['cdi'], 2)}% ao ano, o dinheiro dobra em "
        f"{fmt_num(anos_para_dobrar(t['cdi']), 2)} anos pela conta exata. Na poupança, "
        f"{fmt_num(anos_para_dobrar(t['poup_ano']), 2)} anos. Conta exata, regra de 72 e o prazo em poder "
        "de compra, descontada a inflação.",
        "Em quanto tempo o dinheiro dobra?",
        f"A 100% do CDI, com a taxa de hoje de {fmt_num(t['cdi'], 2)}% ao ano, o dinheiro dobra em "
        f"<b>{fmt_num(anos_para_dobrar(t['cdi']), 2)} anos</b> pela conta exata, antes do Imposto de Renda. "
        f"Na poupança, {fmt_num(t['poup_ano'], 2)}% ao ano, são "
        f"<b>{fmt_num(anos_para_dobrar(t['poup_ano']), 2)} anos</b>.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Prazo para dobrar, por taxa</h2>
<div class="rolagem"><table class="tabela-hub"><thead><tr><th scope="col">Taxa</th><th scope="col">Ao ano</th>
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
        f"O juro real de hoje é de <b>{fmt_num(juro_real_selic, 2)}% ao ano</b>: a meta Selic de "
        f"{fmt_num(t['selic'], 2)}% ao ano descontada do IPCA de {fmt_num(t['ipca12'], 2)}% em 12 meses "
        f"até {ipca_ref}, pela fórmula de Fisher.",
        f"""<section class="card" aria-labelledby="tab-t"><h2 id="tab-t">Taxa nominal e juro real</h2>
<div class="rolagem"><table class="tabela-hub"><thead><tr><th scope="col">Taxa</th>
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
    return out


def main() -> None:
    for slug, html in paginas(taxas()).items():
        out = ROOT / "docs" / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
    print("Geradas 4 páginas-pergunta de rendimento.")


if __name__ == "__main__":
    main()
