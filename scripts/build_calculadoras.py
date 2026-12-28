#!/usr/bin/env python3
"""
build_calculadoras.py — Família de calculadoras tributárias e financeiras.

Gera o hub /calculadoras/, o Comparador de renda fixa
(/comparador-renda-fixa/) e a calculadora de DARF em atraso
(/darf-em-atraso/), e assa as regras de regras/*.json em
docs/data/regras.json.

As regras fiscais moram em regras/ (fonte única, com vigência e fonte
oficial por versão; ver regras/FONTES.md). O cálculo interativo roda no
navegador (docs/calc-nucleo.js + docs/calc-renda-fixa.js +
docs/comparador-renda-fixa.js, e docs/calc-darf.js + docs/darf-em-atraso.js).
Os exemplos assados das páginas são calculados aqui, em Decimal, lendo as
mesmas regras e as mesmas séries, e o teste cruzado garante que o Python
e o JS concordam.

    python scripts/build_calculadoras.py
"""

from __future__ import annotations

import html
import json
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from build_correcao import faq_html, faq_ld  # noqa: E402
from build_ferramentas import FERR_CSS, app_ld, head  # noqa: E402
from build_indicadores import load_history  # noqa: E402
from build_pages import BASE_URL, fmt_num, jsonld_script, migalhas  # noqa: E402

getcontext().prec = 50
DOCS = ROOT / "docs"
URL_HUB = f"{BASE_URL}/calculadoras/"
URL_RF = f"{BASE_URL}/comparador-renda-fixa/"
URL_DARF = f"{BASE_URL}/darf-em-atraso/"
CENT = Decimal("0.01")
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]

NOMES = {"cdb": "CDB", "tesouro": "Tesouro Direto prefixado", "lci": "LCI", "lca": "LCA"}


# ------------------------------------------------------------------ regras
def carregar_regras() -> dict:
    familias = {}
    for arq in sorted((ROOT / "regras").glob("*.json")):
        dados = json.loads(arq.read_text(encoding="utf-8"))
        familias[dados["familia"]] = dados
    return {"familias": familias}


def assar_regras() -> dict:
    regras = carregar_regras()
    out = DOCS / "data" / "regras.json"
    out.write_text(json.dumps(regras, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return regras


def _param(regras_familia: dict, data: str, nome: str):
    for v in regras_familia["versoes"]:
        vig = v["vigencia"]
        if (not vig["de"] or vig["de"] <= data) and (not vig["ate"] or data <= vig["ate"]):
            if nome in (v.get("parametros") or {}):
                return v["parametros"][nome]
    return None


def _centavos(x: Decimal) -> int:
    return int((x * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


# ------------------------------------------------- espelho do núcleo (build)
def comparar_espelho(regras_familia: dict, produto: str, valor_cent: int, dias: int,
                     taxa: Decimal, data_aplicacao: str, data_emissao: str) -> dict:
    """Mesma conta de docs/calc-renda-fixa.js, em Decimal, para o exemplo assado."""
    valor = Decimal(valor_cent) / 100
    bruto = _centavos(valor * ((1 + taxa) ** (Decimal(dias) / 365) - 1))
    iof = ir = custodia = 0
    if produto in ("cdb", "tesouro"):
        tabela = _param(regras_familia, data_aplicacao, "iof_rendimento_percentuais")
        aliq_iof = Decimal(tabela[dias]) if 1 <= dias < len(tabela) else Decimal(0)
        faixas = _param(regras_familia, data_aplicacao, "ir_rendimento_faixas")
        aliq_ir = next(Decimal(str(f["aliquota"])) for f in faixas
                       if f["ate_dias"] is None or dias <= f["ate_dias"])
        if bruto > 0:
            iof = _centavos(Decimal(bruto) / 100 * aliq_iof / 100)
            ir = _centavos(Decimal(bruto - iof) / 100 * aliq_ir)
        if produto == "tesouro":
            cust = _param(regras_familia, data_aplicacao, "tesouro_custodia_b3")
            custodia = _centavos(valor * Decimal(str(cust["aliquota_anual"])) * dias / 365)
    else:
        regra = None
        for v in regras_familia["versoes"]:
            p = v.get("parametros") or {}
            if "lci_lca_cri_cra_lig" in p:
                regra = p["lci_lca_cri_cra_lig"]
        isento = regra is None or data_emissao <= regra["isentos_se_emitidos_ate"]
        if bruto > 0 and not isento:
            ir = _centavos(Decimal(bruto) / 100 * Decimal(str(regra["irrf"])))
    liquido = valor_cent + bruto - iof - ir - custodia
    return {"produto": produto, "bruto": bruto, "iof": iof, "ir": ir,
            "custodia": custodia, "liquido": liquido}


def padrao(regras: dict) -> dict:
    """Entradas padrão da página, ancoradas nos dados publicados."""
    di = load_history(4389)
    ultimo = di[-1]["dt"].date()
    cdi_anual = float(di[-1]["valor"])
    mensais = {}
    for p in load_history(433):
        mensais[(p["dt"].year, p["dt"].month)] = p["valor"]
    chaves = sorted(mensais)[-12:]
    fator = 1.0
    for k in chaves:
        fator *= 1 + mensais[k] / 100
    return {"valor_cent": 1_000_000, "dias": 365, "taxa": Decimal("0.12"),
            "data": ultimo.isoformat(), "cdi_anual": cdi_anual,
            "inflacao_pct": (fator - 1) * 100}


# ------------------------------------------------------- DARF em atraso
def serie_selic_mensal() -> dict:
    """Selic acumulada no mês (série 4390): {(ano, mês): Decimal percentual}."""
    return {(p["dt"].year, p["dt"].month): Decimal(str(p["valor"]))
            for p in load_history(4390)}


def _rotulo_mes(ano: int, mes: int) -> str:
    return f"{MESES[mes - 1]} de {ano}"


def calcular_darf_espelho(regras_familia: dict, valor_cent: int, vencimento: date,
                          pagamento: date, selic: dict) -> dict:
    """Mesma conta de docs/calc-darf.js, em Decimal, para o exemplo assado.

    Devolve centavos inteiros e percentuais em Decimal. Mês sem taxa na
    série no meio do caminho levanta KeyError de propósito: o gerador não
    assa exemplo com conta incompleta."""
    vcto = vencimento.isoformat()
    diaria = Decimal(str(_param(regras_familia, vcto, "multa_mora_diaria")))
    teto = Decimal(str(_param(regras_familia, vcto, "multa_mora_teto")))
    mes_pag = Decimal(str(_param(regras_familia, vcto, "juros_mes_pagamento")))
    valor = Decimal(valor_cent) / 100
    dias = (pagamento - vencimento).days
    r = {"valor": valor_cent, "dias": max(dias, 0), "multa_pct": Decimal(0),
         "multa_pct_bruta": Decimal(0), "multa": 0, "juros_pct": Decimal(0),
         "juros": 0, "juros_meses": [], "mes_pag_pct": Decimal(0),
         "total": valor_cent}
    if dias <= 0:
        return r
    bruta = diaria * dias
    pct = min(bruta, teto)
    multa = _centavos(valor * pct)
    juros_meses, soma = [], Decimal(0)
    if (vencimento.year, vencimento.month) != (pagamento.year, pagamento.month):
        ano, mes = vencimento.year, vencimento.month
        while True:
            mes += 1
            if mes > 12:
                mes, ano = 1, ano + 1
            if (ano, mes) == (pagamento.year, pagamento.month):
                break
            taxa = selic[(ano, mes)]
            juros_meses.append((_rotulo_mes(ano, mes), taxa))
            soma += taxa
        r["mes_pag_pct"] = mes_pag * 100
        r["juros_pct"] = soma + r["mes_pag_pct"]
        r["juros"] = _centavos(valor * r["juros_pct"] / 100)
        r["juros_meses"] = juros_meses
    r["multa_pct"], r["multa_pct_bruta"], r["multa"] = pct, bruta, multa
    r["total"] = valor_cent + multa + r["juros"]
    return r


def padrao_darf(selic: dict) -> dict:
    """Exemplo padrão ancorado no último mês da série 4390: DARF de
    R$ 1.000,00 vencido no fim do mês retrasado e pago no dia 20 do mês
    mais recente, para a página nascer com multa e juros de verdade."""
    ano, mes = sorted(selic)[-1]
    pagamento = date(ano, mes, 20)
    total_meses = ano * 12 + (mes - 1) - 2
    ano_v, mes_v = total_meses // 12, total_meses % 12 + 1
    vencimento = date(ano_v, mes_v, 28 if mes_v == 2 else 30)
    return {"valor_cent": 100_000, "vencimento": vencimento, "pagamento": pagamento}


def e(s: str) -> str:
    return html.escape(str(s), quote=True)


def reais(cent: int) -> str:
    return f"R$ {fmt_num(cent / 100, 2)}"


def pct_br(v: float, casas: int = 2) -> str:
    return f"{fmt_num(v, casas)}%"


RODAPE = """
</main>
<footer>Simulações informativas, com as regras fiscais citadas em cada memória de cálculo e conferidas nas
fontes oficiais indicadas. Não são consultoria fiscal nem recomendação de investimento. As regras ficam em
<a href="https://github.com/iosbilario/observatorio-taxas/tree/main/regras">regras/</a> no repositório, com
vigência e fonte de cada versão, e são servidas em <a href="/data/regras.json">/data/regras.json</a>.
</footer>
</div></body></html>
"""


def pagina_comparador(regras: dict, pad: dict) -> str:
    rf = regras["familias"]["renda-fixa"]
    linhas = []
    resultados = {}
    for produto in ("cdb", "tesouro", "lci", "lca"):
        r = comparar_espelho(rf, produto, pad["valor_cent"], pad["dias"], pad["taxa"],
                             pad["data"], pad["data"])
        resultados[produto] = r
        liq_pct = (r["liquido"] - pad["valor_cent"]) / pad["valor_cent"] * 100
        linhas.append(
            f'<tr><td>{NOMES[produto]}</td><td class="num">{reais(r["bruto"])}</td>'
            f'<td class="num">{reais(r["iof"])}</td><td class="num">{reais(r["ir"])}</td>'
            f'<td class="num">{reais(r["custodia"])}</td>'
            f'<td class="num"><strong>{reais(r["liquido"])}</strong></td>'
            f'<td class="num">{pct_br(liq_pct)}</td></tr>')
    cdb, lci = resultados["cdb"], resultados["lci"]
    frase = (f"Com R$ 10.000,00 a 12% ao ano por 365 dias, o CDB entrega {reais(cdb['liquido'])} líquidos "
             f"e a LCI emitida até 31/12/2026, {reais(lci['liquido'])}: a diferença é o IR de "
             f"{reais(cdb['ir'])} do CDB, porque a letra segue isenta nesse regime.")
    conferido = max(v["fonte"]["conferido_em"] for v in rf["versoes"])
    dia, mes, ano = conferido.split("-")[2], conferido.split("-")[1], conferido.split("-")[0]
    conferido_br = f"{dia}/{mes}/{ano}"
    perguntas = [
        ("CDB ou LCI: qual rende mais líquido?",
         "Depende da taxa e do prazo. A LCI emitida e integralizada até 31/12/2026 é isenta de IR para "
         "pessoa física; o CDB paga IR regressivo sobre o rendimento (22,5% até 180 dias, 20% de 181 a 360, "
         "17,5% de 361 a 720 e 15% acima de 720 dias). Com a mesma taxa, a letra fica na frente; a pergunta "
         "útil é quanto o CDB precisa pagar a mais para empatar, e o comparador mostra esse número."),
        ("LCI e LCA vão ser tributadas a partir de 2027?",
         "Os títulos emitidos e integralizados a partir de 01/01/2027 passam a ter IRRF de 5% sobre o "
         "rendimento da pessoa física, pela Lei 15.588/2026 (art. 36). Os emitidos e integralizados até "
         "31/12/2026 seguem isentos, inclusive se vendidos depois no mercado secundário (art. 38). Quem "
         "decide o regime é a data de emissão e integralização, não a do resgate."),
        ("O que é o IOF do CDB?",
         "Em resgates com menos de 30 dias, o IOF fica com uma parte do rendimento: 96% no primeiro dia, "
         "caindo até 3% no dia 29, pela tabela do Decreto 6.306/2007. Do dia 30 em diante, é zero. O IR é "
         "calculado sobre o rendimento que sobra depois do IOF."),
        ("A custódia da B3 entra na conta do Tesouro Direto?",
         "Entra. A B3 cobra 0,20% ao ano de custódia no Tesouro Direto, percentual em vigor desde "
         "01/01/2022. É tarifa, não imposto, e não muda a base do IR. Nesta calculadora ela é aproximada "
         "de forma proporcional aos dias sobre o valor aplicado; a cobrança real é provisionada por dia "
         "sobre o saldo e cobrada em eventos como resgate, vencimento ou pagamento de juros. A isenção de custódia do Tesouro Selic "
         "para saldos de até R$ 10 mil por CPF não é aplicada aqui, porque a peça simula título prefixado."),
        ("Esta calculadora substitui a apuração do banco ou do contador?",
         "Não. É uma simulação com as regras citadas e a memória aberta, para comparar produtos em pé de "
         "igualdade. Cada instituição informa o rendimento e os tributos da aplicação real no extrato, e é "
         "esse documento que vale."),
    ]
    title = "Comparador de renda fixa: CDB, Tesouro, LCI e LCA líquidos de IR"
    desc = (f"Compare CDB, Tesouro Direto, LCI e LCA com a mesma taxa e o mesmo prazo, líquidos de IR, IOF "
            f"e custódia. No exemplo assado, R$ 10.000 a 12% ao ano por 365 dias: CDB {reais(cdb['liquido'])} "
            f"e LCI {reais(lci['liquido'])}. Com o regime de 2027 da Lei 15.588/2026 para LCI e LCA.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Calculadoras", URL_HUB),
                                     ("Comparador de renda fixa", URL_RF)])
    jsonld = (jsonld_script(app_ld("Comparador de renda fixa", URL_RF, desc)) + "\n"
              + faq_ld(URL_RF, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    dados = e(json.dumps({"cdiAnual": pad["cdi_anual"], "inflacaoPct": round(pad["inflacao_pct"], 4)},
                         separators=(",", ":")))
    tabela = "".join(linhas)
    corpo = f"""<article id="comparador-renda-fixa" data-padrao="{dados}">
<h1>Comparador de renda fixa: CDB, Tesouro, LCI e LCA líquidos</h1>
<p class="lead">A mesma taxa e o mesmo prazo nos quatro produtos. A diferença que aparece é o imposto
e a custódia, com a memória de cálculo aberta e a lei de cada número.</p>
<p class="aviso">Simulação com as regras citadas, conferidas em {conferido_br}. Não é consultoria fiscal
nem recomendação de investimento.</p>
<section class="card" aria-labelledby="ctrl-t"><h2 id="ctrl-t">Comparação</h2>
<form id="form-rf" class="ctrl" novalidate>
<div><label for="valor">Valor inicial (R$)</label><input id="valor" name="valor" type="text" inputmode="decimal" value="10.000,00" autocomplete="off"/></div>
<div><label for="dias">Prazo (dias corridos)</label><input id="dias" name="dias" type="number" min="1" max="36500" step="1" value="365"/>
<div class="chips" role="group" aria-label="Prazos sugeridos"><button type="button" data-dias="90">90 dias</button><button type="button" data-dias="180">180 dias</button><button type="button" data-dias="365">1 ano</button><button type="button" data-dias="730">2 anos</button></div></div>
<fieldset><legend>Tipo de taxa</legend>
<label><input type="radio" name="modo" value="prefixada" checked/> Prefixada (% ao ano)</label>
<label><input type="radio" name="modo" value="cdi"/> Percentual do CDI</label></fieldset>
<div><label for="taxa" id="rotulo-taxa">Taxa (% ao ano)</label><input id="taxa" name="taxa" type="text" inputmode="decimal" value="12" autocomplete="off"/></div>
<div id="linha-cdi" hidden><label for="cdi">CDI de referência (% ao ano)</label><input id="cdi" name="cdi" type="text" inputmode="decimal" value="{fmt_num(pad['cdi_anual'], 2)}" autocomplete="off"/>
<p class="aviso">Pré-preenchido com a última taxa DI anualizada publicada (série 4389 do SGS). É uma premissa sua: edite se quiser projetar outro CDI.</p></div>
<div><label for="aplicacao">Data da aplicação</label><input id="aplicacao" name="aplicacao" type="date" value="{pad['data']}"/></div>
<div><label for="emissao">Emissão e integralização da LCI/LCA</label><input id="emissao" name="emissao" type="date" value="{pad['data']}"/>
<p class="aviso">É esta data que decide o regime da letra: até 31/12/2026, isenta; a partir de 01/01/2027, IRRF de 5%.</p></div>
<div><label for="inflacao">Inflação no período (%)</label><input id="inflacao" name="inflacao" type="text" inputmode="decimal" value="{fmt_num(pad['inflacao_pct'], 2)}" autocomplete="off"/>
<p class="aviso">Pré-preenchido com o IPCA acumulado nos últimos 12 meses fechados, só para a rentabilidade real. Edite para projetar outra inflação.</p></div>
<p class="enviar"><button type="submit">Comparar</button></p>
</form>
<div class="acoes"><button type="button" id="copiar-rf">Copiar link desta comparação</button><a id="link-rf" href="?">link desta comparação</a></div>
<noscript><p class="aviso">Os controles precisam de JavaScript. Sem ele, a página mostra o exemplo assado abaixo.</p></noscript>
</section>
<section class="card" aria-labelledby="res-t"><h2 id="res-t">Resultado</h2>
<div id="resultado-rf" aria-live="polite">
<p class="resultado">{frase}</p>
<div class="rolagem"><table><caption>Exemplo calculado na geração da página: R$ 10.000,00 a 12% ao ano, 365 dias, letra emitida em {pad['data']}.</caption>
<thead><tr><th scope="col">Produto</th><th scope="col">Rendimento bruto</th><th scope="col">IOF</th><th scope="col">IR</th><th scope="col">Custódia B3</th><th scope="col">Valor líquido</th><th scope="col">Rendimento líquido</th></tr></thead>
<tbody>{tabela}</tbody></table></div>
</div>
<div id="equivalencia-rf"></div>
<div id="memoria-rf"></div>
</section>
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como a conta é feita</h2>
<p>Rendimento bruto de taxa prefixada anual: <span class="num">valor × ((1 + taxa) ^ (dias / 365) − 1)</span>,
arredondado ao centavo antes dos impostos. No modo percentual do CDI, o percentual é aplicado ao fator do
CDI de referência no período. O IOF sai da tabela do Decreto 6.306/2007 e o IR, das faixas da Lei
11.033/2004, sobre o rendimento menos o IOF:</p>
<div class="rolagem"><table><caption>Tabela regressiva de IR sobre o rendimento (Lei 11.033/2004, art. 1º)</caption>
<thead><tr><th scope="col">Prazo</th><th scope="col">Alíquota</th></tr></thead>
<tbody><tr><td>Até 180 dias</td><td class="num">22,5%</td></tr><tr><td>De 181 a 360 dias</td><td class="num">20%</td></tr>
<tr><td>De 361 a 720 dias</td><td class="num">17,5%</td></tr><tr><td>Acima de 720 dias</td><td class="num">15%</td></tr></tbody></table></div>
<p>Para LCI e LCA, quem decide o regime é a data de emissão e integralização do título: emitidos até
31/12/2026, isentos; emitidos a partir de 01/01/2027, IRRF de 5% sobre o rendimento (Lei 15.588/2026,
arts. 36 e 38). A equivalência mostrada no resultado responde quanto um CDB precisa pagar para empatar
com a letra: <span class="num">taxa da letra × (1 − IR da letra) / (1 − IR do CDB no prazo)</span>.</p>
<p>A rentabilidade real é <span class="num">(1 + rendimento líquido) / (1 + inflação do período) − 1</span>,
com a inflação que você informar. Regras conferidas em {conferido_br}, com vigência e fonte em
<a href="/data/regras.json">/data/regras.json</a>.</p>
</section>
{faq_html(perguntas)}
<section class="card" aria-labelledby="fontes-t"><h2 id="fontes-t">Fontes oficiais</h2>
<ul>
<li>Lei nº 11.033/2004, art. 1º (tabela regressiva): <a href="https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l11033compilado.htm">texto no Planalto</a></li>
<li>Decreto nº 6.306/2007, art. 32 e Anexo (IOF): <a href="https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306compilado.htm">texto no Planalto</a></li>
<li>Lei nº 15.588/2026, arts. 36, 38 e 40, IV (LCI, LCA, CRI, CRA e LIG): <a href="https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15588.htm">texto no Planalto</a></li>
<li>CDI de referência: taxa DI anualizada, série <a href="/indicadores/cdi/">4389 do SGS</a> (B3)</li>
<li>IPCA de referência: variação mensal, série <a href="/indicadores/ipca/">433 do SGS</a> (IBGE)</li>
<li>Custódia do Tesouro Direto: <a href="https://www.tesourodireto.com.br/conheca/custos-e-tributos">custos e tributos no Tesouro Direto</a> (B3)</li>
</ul></section>
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Veja também</h2>
<p><a class="pill" href="/calculadoras/">Todas as calculadoras</a><a class="pill" href="/simulador-cdi/">Simulador de CDI</a>
<a class="pill" href="/comparador/">Comparador Selic, CDI e IPCA</a><a class="pill" href="/tesouro-direto/">Tesouro Direto</a>
<a class="pill" href="/quanto-rende-o-cdi/">Quanto rende o CDI</a></p></section>
</article>"""
    return head(title, desc, URL_RF, jsonld, crumb_html,
                ["calc-nucleo.js", "calc-renda-fixa.js", "comparador-renda-fixa.js"]) + corpo + RODAPE


def data_br(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def pagina_darf(regras: dict, selic: dict) -> str:
    fam = regras["familias"]["darf-atraso"]
    pad = padrao_darf(selic)
    r = calcular_darf_espelho(fam, pad["valor_cent"], pad["vencimento"], pad["pagamento"], selic)
    conferido = max(v["fonte"]["conferido_em"] for v in fam["versoes"])
    dia, mes, ano = conferido.split("-")[2], conferido.split("-")[1], conferido.split("-")[0]
    conferido_br = f"{dia}/{mes}/{ano}"
    chaves = sorted(selic)
    cobertura = (f"{_rotulo_mes(*chaves[0])} a {_rotulo_mes(*chaves[-1])}")
    meses_txt = " + ".join(f"{rot} ({pct_br(float(t), 2)})" for rot, t in r["juros_meses"])
    teto_txt = (f", limitada ao teto de {pct_br(float(r['multa_pct']) * 100, 0)}"
                if r["multa_pct"] < r["multa_pct_bruta"] else "")
    frase = (f"DARF de {reais(pad['valor_cent'])} vencido em {data_br(pad['vencimento'])} e pago em "
             f"{data_br(pad['pagamento'])}: {reais(r['total'])} no total, com {reais(r['multa'])} de "
             f"multa e {reais(r['juros'])} de juros.")
    perguntas = [
        ("Como é calculada a multa de um DARF em atraso?",
         "A multa de mora é de 0,33% por dia de atraso, contados do dia seguinte ao vencimento até o "
         "pagamento, limitada a 20% do valor do tributo (Lei 9.430/1996, art. 61). Na prática, um atraso "
         "de 61 dias ou mais já bate no teto de 20%."),
        ("E os juros de um DARF em atraso?",
         "Os juros são a Selic acumulada mensalmente: a soma das taxas mensais dos meses depois do "
         "vencimento até o mês anterior ao do pagamento, mais 1% no mês do pagamento. Se o pagamento "
         "cai no próprio mês do vencimento, não há juros, só a multa dos dias de atraso."),
        ("Qual Selic esta calculadora usa?",
         "A Selic acumulada no mês, série 4390 do SGS do Banco Central, a mesma que este site coleta e "
         "publica. A memória de cálculo mostra a taxa de cada mês que entrou na conta, e a página do "
         "indicador traz a série completa."),
        ("Vale para qualquer DARF?",
         "Os acréscimos do art. 61 da Lei 9.430/1996 valem para os tributos federais recolhidos por "
         "DARF. Tributos estaduais e municipais, FGTS e outros recolhimentos seguem regras próprias e "
         "não entram nesta conta."),
        ("Esta calculadora substitui o Sicalc?",
         "Não. O cálculo oficial de tributo federal em atraso é o do Sicalc, da Receita Federal. Esta "
         "página é uma simulação com a memória aberta, para conferir a conta e entender de onde vem "
         "cada parcela. Se houver diferença, vale o Sicalc."),
    ]
    title = "DARF em atraso: multa e juros pela Selic (Lei 9.430/1996)"
    desc = (f"Calcule a multa de mora (0,33% ao dia, até 20%) e os juros pela Selic mensal de um DARF "
            f"vencido, com a memória de cálculo aberta. No exemplo assado, {frase}")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Calculadoras", URL_HUB),
                                     ("DARF em atraso", URL_DARF)])
    jsonld = (jsonld_script(app_ld("DARF em atraso", URL_DARF, desc)) + "\n"
              + faq_ld(URL_DARF, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    corpo = f"""<article id="darf-em-atraso">
<h1>DARF em atraso: multa e juros</h1>
<p class="lead">O valor do tributo, o vencimento e a data do pagamento. A página devolve a multa de
mora e os juros pela Selic mensal, com a memória de cálculo aberta e a lei de cada número.</p>
<p class="aviso">Simulação com as regras citadas, conferidas em {conferido_br}. Não é consultoria
fiscal. O cálculo oficial é o do Sicalc, da Receita Federal, e é lá que o DARF é emitido.</p>
<section class="card" aria-labelledby="ctrl-t"><h2 id="ctrl-t">Cálculo</h2>
<form id="form-darf" class="ctrl" novalidate>
<div><label for="valor">Valor do tributo (R$)</label><input id="valor" name="valor" type="text" inputmode="decimal" value="{fmt_num(pad['valor_cent'] / 100, 2)}" autocomplete="off"/></div>
<div><label for="codigo">Código da receita (opcional)</label><input id="codigo" name="codigo" type="text" inputmode="numeric" maxlength="4" value="" autocomplete="off"/>
<p class="aviso">Só identifica o seu DARF no resultado. A conta é a mesma para qualquer código de receita federal.</p></div>
<div><label for="vencimento">Data de vencimento</label><input id="vencimento" name="vencimento" type="date" value="{pad['vencimento'].isoformat()}"/></div>
<div><label for="pagamento">Data de pagamento</label><input id="pagamento" name="pagamento" type="date" value="{pad['pagamento'].isoformat()}"/></div>
<p class="enviar"><button type="submit">Calcular</button></p>
</form>
<div class="acoes"><button type="button" id="copiar-darf">Copiar link deste cálculo</button><a id="link-darf" href="?">link deste cálculo</a></div>
<noscript><p class="aviso">Os controles precisam de JavaScript. Sem ele, a página mostra o exemplo assado abaixo.</p></noscript>
</section>
<section class="card" aria-labelledby="res-t"><h2 id="res-t">Resultado</h2>
<div id="resultado-darf" aria-live="polite">
<p class="resultado">{frase}</p>
<div class="rolagem"><table><caption>Exemplo calculado na geração da página, com a Selic mensal publicada (série 4390).</caption>
<thead><tr><th scope="col">Parcela</th><th scope="col">Percentual</th><th scope="col">Valor</th></tr></thead>
<tbody><tr><td>Valor do tributo</td><td class="num"></td><td class="num">{reais(r['valor'])}</td></tr>
<tr><td>Multa de mora ({r['dias']} dias de atraso)</td><td class="num">{pct_br(float(r['multa_pct']) * 100, 2)}</td><td class="num">{reais(r['multa'])}</td></tr>
<tr><td>Juros (Selic acumulada + 1% do mês do pagamento)</td><td class="num">{pct_br(float(r['juros_pct']), 2)}</td><td class="num">{reais(r['juros'])}</td></tr>
<tr><td><strong>Total a pagar</strong></td><td class="num"></td><td class="num"><strong>{reais(r['total'])}</strong></td></tr></tbody></table></div>
</div>
<div id="memoria-darf"></div>
</section>
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como a conta é feita</h2>
<p>Os acréscimos são os do art. 61 da Lei 9.430/1996, sobre o valor do tributo, sem juros sobre a
multa:</p>
<ul>
<li>Multa de mora: <span class="num">valor × min(0,33% × dias de atraso, 20%)</span>, com os dias
contados do dia seguinte ao vencimento até o pagamento.</li>
<li>Juros: <span class="num">valor × (soma da Selic mensal dos meses depois do vencimento até o mês
anterior ao do pagamento + 1% no mês do pagamento)</span>. Pagamento no próprio mês do vencimento
não tem juros.</li>
</ul>
<p>No exemplo assado: {r['dias']} dias de atraso dão multa de {pct_br(float(r['multa_pct_bruta']) * 100, 2)}
a 0,33% ao dia{teto_txt}: {reais(r['multa'])}. Os juros somam {meses_txt} e o 1% de
{MESES[pad['pagamento'].month - 1]}, o mês do pagamento: {pct_br(float(r['juros_pct']), 2)}, ou
{reais(r['juros'])}. Total de {reais(r['total'])}.</p>
<p>A Selic é a acumulada no mês da série 4390 do SGS, que este site coleta do Banco Central e que
cobre, na última leitura, de {cobertura}. Se algum mês do caminho ainda não foi publicado, a
calculadora avisa e não estima a taxa. Regras conferidas em {conferido_br}, com vigência e fonte em
<a href="/data/regras.json">/data/regras.json</a>.</p>
</section>
{faq_html(perguntas)}
<section class="card" aria-labelledby="fontes-t"><h2 id="fontes-t">Fontes oficiais</h2>
<ul>
<li>Lei nº 9.430/1996, art. 61 (multa e juros de mora): <a href="https://www.planalto.gov.br/ccivil_03/leis/l9430.htm">texto no Planalto</a></li>
<li>Sicalc, o cálculo oficial da Receita Federal: <a href="https://www.gov.br/receitafederal/pt-br/assuntos/orientacao-tributaria/pagamentos-e-parcelamentos/darf-calculo-e-impressao-programa-sicalc-1/informacoes-uteis-sobre-o-sicalc">informações úteis sobre o Sicalc</a></li>
<li>Selic acumulada no mês: série <a href="/indicadores/selic-acumulada-no-mes/">4390 do SGS</a> (Banco Central)</li>
</ul></section>
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Veja também</h2>
<p><a class="pill" href="/calculadoras/">Todas as calculadoras</a><a class="pill" href="/correcao-monetaria-com-multa-e-juros/">Correção com multa e juros</a>
<a class="pill" href="/comparador-renda-fixa/">Comparador de renda fixa</a><a class="pill" href="/indicadores/selic-acumulada-no-mes/">Selic acumulada no mês</a>
<a class="pill" href="/qual-a-selic-hoje/">Qual a Selic hoje</a></p></section>
</article>"""
    return head(title, desc, URL_DARF, jsonld, crumb_html,
                ["calc-nucleo.js", "calc-darf.js", "darf-em-atraso.js"]) + corpo + RODAPE


def pagina_hub() -> str:
    title = "Calculadoras financeiras e tributárias"
    desc = ("Calculadoras públicas e gratuitas do Observatório de Taxas, sem cadastro e com a memória de "
            "cálculo aberta: renda fixa líquida de impostos, DARF em atraso, correção monetária, "
            "reajuste de contratos, multa e juros e rendimento do CDI.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Calculadoras", URL_HUB)])
    jsonld = (jsonld_script(app_ld("Calculadoras do Observatório de Taxas", URL_HUB, desc)) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    itens = [
        ("/comparador-renda-fixa/", "Comparador de renda fixa",
         "CDB, Tesouro Direto, LCI e LCA com a mesma taxa e o mesmo prazo, líquidos de IR, IOF e custódia, com o regime de 2027 das letras."),
        ("/darf-em-atraso/", "DARF em atraso",
         "Multa de mora de 0,33% ao dia até 20% e juros pela Selic mensal mais 1% no mês do pagamento, pela Lei 9.430/1996, com a memória aberta e a conferência no Sicalc."),
        ("/correcao/", "Correção monetária", "Atualize um valor entre datas por IPCA, IGP-M, INPC ou IGP-DI."),
        ("/reajuste/", "Reajuste de contratos", "Reajuste anual de aluguel e contratos pelo índice e pelo mês do contrato."),
        ("/correcao-monetaria-com-multa-e-juros/", "Correção com multa e juros de mora",
         "Dívida vencida com índice, multa e juros, com a conta aberta linha a linha."),
        ("/simulador-cdi/", "Simulador de CDI", "Quanto rende um percentual do CDI, dia a dia, bruto e líquido num CDB."),
        ("/comparador/", "Comparador Selic, CDI e IPCA", "Acumulado dos indicadores em qualquer período, mês a mês."),
        ("/poupanca-mes-a-mes/", "Poupança mês a mês", "O rendimento da poupança mês a mês, com a regra de cada período."),
        ("/ptax-por-data/", "PTAX por data", "A cotação do dólar PTAX de uma data, com compra e venda."),
    ]
    cards = "".join(
        f'<section class="card"><h2><a href="{url}">{nome}</a></h2><p>{txt}</p></section>'
        for url, nome, txt in itens)
    corpo = f"""<article>
<h1>Calculadoras</h1>
<p class="lead">Ferramentas públicas e gratuitas, sem cadastro, que rodam no seu navegador e mostram a
memória de cálculo. Nada do que você digita é guardado.</p>
<p class="aviso">As calculadoras tributárias são simulações com as regras citadas em cada página, e não
consultoria fiscal nem apuração oficial.</p>
{cards}
</article>"""
    return head(title, desc, URL_HUB, jsonld, crumb_html, []) + corpo + RODAPE


def main() -> None:
    regras = assar_regras()
    pad = padrao(regras)
    selic = serie_selic_mensal()
    for slug, texto in (("calculadoras", pagina_hub()),
                        ("comparador-renda-fixa", pagina_comparador(regras, pad)),
                        ("darf-em-atraso", pagina_darf(regras, selic))):
        out = DOCS / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(texto, encoding="utf-8")
    print(f"Hub de calculadoras, comparador de renda fixa e DARF em atraso gerados (padrão: {pad['data']}, "
          f"CDI {pad['cdi_anual']}, IPCA 12m {pad['inflacao_pct']:.2f}%).")


if __name__ == "__main__":
    main()
