#!/usr/bin/env python3
"""
build_calculadoras.py — Família de calculadoras tributárias e financeiras.

Gera o hub /calculadoras/, o Comparador de renda fixa
(/comparador-renda-fixa/), a calculadora de DARF em atraso
(/darf-em-atraso/), o simulador de empréstimos e financiamentos
(/emprestimos-e-financiamentos/) e a apuração simplificada de ações
(/preco-medio/), e assa as regras de regras/*.json em
docs/data/regras.json.

As regras fiscais moram em regras/ (fonte única, com vigência e fonte
oficial por versão; ver regras/FONTES.md). O cálculo interativo roda no
navegador (docs/calc-nucleo.js + docs/calc-renda-fixa.js +
docs/comparador-renda-fixa.js, docs/calc-darf.js + docs/darf-em-atraso.js,
docs/calc-credito.js + docs/emprestimos-e-financiamentos.js e
docs/calc-bolsa.js + docs/preco-medio.js).
Os exemplos assados das páginas são calculados aqui, em Decimal, lendo as
mesmas regras e as mesmas séries, e o teste cruzado garante que o Python
e o JS concordam.

    python scripts/build_calculadoras.py
"""

from __future__ import annotations

import calendar
import html
import json
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, getcontext
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

from build_correcao import com_acordeao, faq_html, faq_ld  # noqa: E402
from build_ferramentas import FERR_CSS, app_ld, head, marca_citacao  # noqa: E402
from build_indicadores import load_history  # noqa: E402
from build_pages import BASE_URL, fmt_num, jsonld_script, migalhas  # noqa: E402

getcontext().prec = 50
DOCS = ROOT / "docs"
URL_HUB = f"{BASE_URL}/calculadoras/"
URL_RF = f"{BASE_URL}/comparador-renda-fixa/"
URL_DARF = f"{BASE_URL}/darf-em-atraso/"
URL_CREDITO = f"{BASE_URL}/emprestimos-e-financiamentos/"
URL_BOLSA = f"{BASE_URL}/preco-medio/"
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


# ------------------------------------------------- apuração de ações
def _ultimo_dia_util_estimado(competencia: str) -> date:
    ano, mes = int(competencia[:4]), int(competencia[5:7])
    mes += 1
    if mes > 12:
        mes, ano = 1, ano + 1
    d = date(ano, mes, calendar.monthrange(ano, mes)[1])
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _meio_para_cima(x: Decimal) -> int:
    return int(x.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def apuracao_bolsa_espelho(regras_familia: dict, entrada: dict) -> dict:
    """Mesma conta de docs/calc-bolsa.js, em Decimal, para o exemplo assado.

    Entrada: {"competencia": "AAAA-MM", "operacoes": [{"tipo", "ativo",
    "quantidade", "preco" (Decimal, em reais), "custos" (centavos),
    "day_trade"}], "prejuizo": {"comum", "day_trade"} em centavos,
    "irrf": {"comum", "day_trade"} em centavos}. Devolve centavos
    inteiros, nos mesmos campos do núcleo JS."""
    comp = entrada["competencia"]
    data_ref = comp + "-01"
    aliq = _param(regras_familia, data_ref, "aliquotas")
    limite = _centavos(Decimal(str(_param(regras_familia, data_ref,
                                           "isencao_vendas_acoes_mes"))))
    dedo = _param(regras_familia, data_ref, "irrf_dedo_duro")
    codigo = str(_param(regras_familia, data_ref, "darf_codigo"))
    posicoes: dict = {}
    resultado_comum = 0
    total_vendas = 0

    def posicao(ativo):
        return posicoes.setdefault(ativo, {"quantidade": 0, "custo": 0})

    for op in entrada["operacoes"]:
        if op["day_trade"]:
            continue
        pos = posicao(op["ativo"])
        bruto = _centavos(Decimal(op["quantidade"]) * op["preco"])
        if op["tipo"] == "compra":
            pos["quantidade"] += op["quantidade"]
            pos["custo"] += bruto + op["custos"]
        else:
            baixado = _meio_para_cima(Decimal(pos["custo"] * op["quantidade"])
                                      / pos["quantidade"])
            resultado_comum += bruto - op["custos"] - baixado
            total_vendas += bruto
            pos["quantidade"] -= op["quantidade"]
            pos["custo"] -= baixado

    dt_compra: dict = {}
    dt_venda: dict = {}
    for op in entrada["operacoes"]:
        if not op["day_trade"]:
            continue
        bruto = _centavos(Decimal(op["quantidade"]) * op["preco"])
        if op["tipo"] == "compra":
            d = dt_compra.setdefault(op["ativo"], {"quantidade": 0, "custo": 0})
            d["quantidade"] += op["quantidade"]
            d["custo"] += bruto + op["custos"]
        else:
            d = dt_venda.setdefault(op["ativo"], {"quantidade": 0, "bruto": 0, "custos": 0})
            d["quantidade"] += op["quantidade"]
            d["bruto"] += bruto
            d["custos"] += op["custos"]
    resultado_dt = 0
    for ativo in sorted(dt_compra):
        c = dt_compra[ativo]
        v = dt_venda.get(ativo, {"quantidade": 0, "bruto": 0, "custos": 0})
        baixado = (_meio_para_cima(Decimal(c["custo"] * v["quantidade"]) / c["quantidade"])
                   if v["quantidade"] else 0)
        if v["quantidade"]:
            resultado_dt += v["bruto"] - v["custos"] - baixado
        sobra = c["quantidade"] - v["quantidade"]
        if sobra > 0:
            pos = posicao(ativo)
            pos["quantidade"] += sobra
            pos["custo"] += c["custo"] - baixado

    dedo_comum = _centavos(Decimal(total_vendas) / 100 * Decimal(str(dedo["comum"])))
    if dedo_comum <= 100:
        dedo_comum = 0
    dedo_dt = (_centavos(Decimal(resultado_dt) / 100 * Decimal(str(dedo["day_trade"])))
               if resultado_dt > 0 else 0)

    def apurar_caixa(resultado, prej_ant, irrf_in, aliquota, isento):
        ap = {"resultado": resultado, "prejuizo_anterior": prej_ant, "prejuizo_usado": 0,
              "base": 0, "aliquota": aliquota, "imposto": 0, "irrf": irrf_in,
              "devido": 0, "prejuizo_restante": prej_ant, "isento": False}
        if resultado < 0:
            ap["prejuizo_restante"] = prej_ant - resultado
        elif resultado > 0 and isento:
            ap["isento"] = True
        elif resultado > 0:
            ap["prejuizo_usado"] = min(prej_ant, resultado)
            ap["base"] = resultado - ap["prejuizo_usado"]
            ap["imposto"] = _centavos(Decimal(ap["base"]) / 100 * Decimal(str(aliquota)))
            ap["devido"] = max(ap["imposto"] - irrf_in, 0)
            ap["prejuizo_restante"] = prej_ant - ap["prejuizo_usado"]
        return ap

    isencao = 0 < total_vendas <= limite
    ap_comum = apurar_caixa(resultado_comum, entrada["prejuizo"]["comum"],
                            entrada["irrf"]["comum"], Decimal(str(aliq["comum"])),
                            isencao and resultado_comum > 0)
    ap_comum["isento"] = bool(isencao and resultado_comum > 0)
    ap_dt = apurar_caixa(resultado_dt, entrada["prejuizo"]["day_trade"],
                         entrada["irrf"]["day_trade"], Decimal(str(aliq["day_trade"])), False)
    pos_saida = {a: {"quantidade": p["quantidade"], "custo": p["custo"],
                     "preco_medio": _meio_para_cima(Decimal(p["custo"]) / p["quantidade"])}
                 for a, p in sorted(posicoes.items()) if p["quantidade"] > 0}
    return {"posicoes": pos_saida,
            "resultado": {"comum": resultado_comum, "day_trade": resultado_dt},
            "total_vendas": total_vendas,
            "isencao": {"aplicada": ap_comum["isento"], "limite": limite},
            "apuracao": {"comum": ap_comum, "day_trade": ap_dt},
            "irrf_estimado": {"comum": dedo_comum, "day_trade": dedo_dt},
            "darf": {"codigo": codigo,
                     "valor": ap_comum["devido"] + ap_dt["devido"],
                     "vencimento": _ultimo_dia_util_estimado(comp)}}


def exemplo_bolsa() -> dict:
    """O caso de ouro da Receita (seção 3.2 do plano): venda de
    R$ 60.000,00 com ganho líquido de R$ 9.967,00. A compra que forma o
    ganho é de 1.000 ações a R$ 50,033, sem custos, e o ativo é
    ilustrativo."""
    return {"competencia": "2026-11",
            "operacoes": [
                {"tipo": "compra", "ativo": "XXXX3", "quantidade": 1000,
                 "preco": Decimal("50.033"), "custos": 0, "day_trade": False},
                {"tipo": "venda", "ativo": "XXXX3", "quantidade": 1000,
                 "preco": Decimal("60.00"), "custos": 0, "day_trade": False}],
            "prejuizo": {"comum": 0, "day_trade": 0},
            "irrf": {"comum": 300, "day_trade": 0}}


def exemplo_preco_medio() -> dict:
    """Preço médio com custos (caso T6 do plano): duas compras com custos
    e uma venda parcial."""
    return {"competencia": "2026-11",
            "operacoes": [
                {"tipo": "compra", "ativo": "XXXX3", "quantidade": 100,
                 "preco": Decimal("20.00"), "custos": 1000, "day_trade": False},
                {"tipo": "compra", "ativo": "XXXX3", "quantidade": 100,
                 "preco": Decimal("30.00"), "custos": 1000, "day_trade": False},
                {"tipo": "venda", "ativo": "XXXX3", "quantidade": 100,
                 "preco": Decimal("34.00"), "custos": 1000, "day_trade": False}],
            "prejuizo": {"comum": 0, "day_trade": 0},
            "irrf": {"comum": 0, "day_trade": 0}}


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
    produtos = ("cdb", "tesouro", "lci", "lca")
    resultados = {}
    for produto in produtos:
        resultados[produto] = comparar_espelho(rf, produto, pad["valor_cent"], pad["dias"],
                                               pad["taxa"], pad["data"], pad["data"])
    # Tabela do resultado no padrão da família ComparisonTable do Refy
    # Design (refy_component, @refy-design/web 1.43.0): opções lado a lado
    # nas colunas, um critério por linha, caption como título acessível e,
    # em tela estreita, rolagem lateral com a coluna do critério fixa
    # (docs/comparacao.css) e setas ←/→ rolando a região focada
    # (docs/comparacao.js). A família prevê um `highlight` para a opção
    # recomendada, com selo; aqui o site não recomenda produto, então o
    # destaque marca só quem tem o maior valor líquido, com o critério
    # escrito no selo, e empates no maior líquido destacam juntos (no
    # exemplo assado, LCI e LCA empatam). O JavaScript da página
    # (docs/comparador-renda-fixa.js) reconstrói a mesma estrutura.
    maior = max(resultados[p]["liquido"] for p in produtos)
    selo = '<span class="comp-selo">Maior valor líquido nesta simulação</span>'
    cab = ['<th scope="col">Critério</th>']
    for p in produtos:
        if resultados[p]["liquido"] == maior:
            cab.append(f'<th scope="col" class="comp-destaque">{NOMES[p]}{selo}</th>')
        else:
            cab.append(f'<th scope="col">{NOMES[p]}</th>')
    criterios = [
        ("Rendimento bruto", "", lambda r: reais(r["bruto"])),
        ("IOF", "", lambda r: reais(r["iof"])),
        ("IR", "", lambda r: reais(r["ir"])),
        ("Custódia B3", "Cobrada só no Tesouro Direto", lambda r: reais(r["custodia"])),
        ("Valor líquido", "", lambda r: f"<strong>{reais(r['liquido'])}</strong>"),
        ("Rendimento líquido", "",
         lambda r: pct_br((r["liquido"] - pad["valor_cent"]) / pad["valor_cent"] * 100)),
    ]
    linhas = []
    for rotulo, dica, valor in criterios:
        dica_html = f'<span class="comp-dica">{dica}</span>' if dica else ""
        celulas = []
        for p in produtos:
            cls = "num comp-destaque" if resultados[p]["liquido"] == maior else "num"
            celulas.append(f'<td class="{cls}">{valor(resultados[p])}</td>')
        linhas.append(f'<tr><th scope="row">{rotulo}{dica_html}</th>{"".join(celulas)}</tr>')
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
    cabecalho = "".join(cab)
    cit1 = marca_citacao(
        1, "Lei nº 11.033/2004, art. 1º: tabela regressiva do IR",
        "Sobre o rendimento de aplicações financeiras: 22,5 por cento até 180 dias, 20 por "
        "cento de 181 a 360 dias, 17,5 por cento de 361 a 720 dias e 15 por cento acima de "
        "720 dias.",
        "https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l11033compilado.htm",
        "Planalto")
    cit2 = marca_citacao(
        2, "Decreto nº 6.306/2007, art. 32 e Anexo: tabela do IOF",
        "IOF sobre o rendimento em resgates com menos de 30 dias, regressivo de 96 por cento "
        "no primeiro dia a 3 por cento no dia 29; do dia 30 em diante, zero.",
        "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306compilado.htm",
        "Planalto")
    cit3 = marca_citacao(
        3, "Lei nº 15.588/2026, arts. 36 e 38: o regime novo de LCI e LCA",
        "Títulos emitidos e integralizados a partir de 1º de janeiro de 2027 pagam IRRF de "
        "5 por cento sobre o rendimento da pessoa física; os emitidos até 31 de dezembro de "
        "2026 seguem isentos.",
        "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15588.htm",
        "Planalto")
    cit4 = marca_citacao(
        4, "SGS, série 4389: taxa DI anualizada",
        "A taxa DI anualizada publicada pelo Banco Central, calculada pela B3, é o CDI de "
        "referência que pré-preenche o comparador.",
        "/indicadores/cdi/", "Banco Central do Brasil")
    cit5 = marca_citacao(
        5, "SGS, série 433: IPCA, variação mensal",
        "A variação mensal do IPCA, produzido pelo IBGE, é a inflação de referência para a "
        "rentabilidade real da comparação.",
        "/indicadores/ipca/", "Banco Central do Brasil")
    cit6 = marca_citacao(
        6, "Custódia do Tesouro Direto: 0,20 por cento ao ano",
        "A B3 cobra 0,20 por cento ao ano de custódia no Tesouro Direto, percentual em "
        "vigor desde 1º de janeiro de 2022; é tarifa, não imposto.",
        "https://www.tesourodireto.com.br/conheca/custos-e-tributos",
        "Tesouro Direto")
    corpo = f"""<article id="comparador-renda-fixa" data-padrao="{dados}">
<h1>Comparador de renda fixa: CDB, Tesouro, LCI e LCA líquidos</h1>
<p class="lead">A mesma taxa e o mesmo prazo nos quatro produtos. A diferença que aparece é o imposto
e a custódia, com a memória de cálculo aberta e a lei de cada número.</p>
<p class="aviso warn" role="note">Simulação com as regras citadas, conferidas em {conferido_br}. Não é consultoria fiscal
nem recomendação de investimento.</p>
<section class="card" aria-labelledby="ctrl-t"><h2 id="ctrl-t">Comparação</h2>
<form id="form-rf" class="ctrl fcalc" novalidate>
<div><label for="valor">Valor inicial</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="valor" name="valor" type="text" inputmode="decimal" value="10.000,00" autocomplete="off"/></span></div>
<div><label for="dias">Prazo (dias corridos)</label><input id="dias" name="dias" type="number" inputmode="numeric" min="1" max="36500" step="1" value="365"/>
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
<div class="form-rodape"><button type="submit">Comparar</button><button type="button" id="copiar-rf" class="copiar">Copiar link desta comparação</button><a id="link-rf" href="?">link desta comparação</a></div>
</form>
<noscript><p class="aviso">Os controles precisam de JavaScript. Sem ele, a página mostra o exemplo assado abaixo.</p></noscript>
</section>
<section class="card" aria-labelledby="res-t"><h2 id="res-t">Resultado</h2>
<div id="resultado-rf" aria-live="polite">
<p class="resultado">{frase}</p>
<div class="rolagem comp-rolagem" tabindex="0" role="region" aria-label="Resultado da comparação"><table class="comp"><caption>Exemplo calculado na geração da página: R$ 10.000,00 a 12% ao ano, 365 dias, letra emitida em {pad['data']}.</caption>
<thead><tr>{cabecalho}</tr></thead>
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
<li>{cit1}Lei nº 11.033/2004, art. 1º (tabela regressiva): <a href="https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l11033compilado.htm">texto no Planalto</a></li>
<li>{cit2}Decreto nº 6.306/2007, art. 32 e Anexo (IOF): <a href="https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306compilado.htm">texto no Planalto</a></li>
<li>{cit3}Lei nº 15.588/2026, arts. 36, 38 e 40, IV (LCI, LCA, CRI, CRA e LIG): <a href="https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/lei/l15588.htm">texto no Planalto</a></li>
<li>{cit4}CDI de referência: taxa DI anualizada, série <a href="/indicadores/cdi/">4389 do SGS</a> (B3)</li>
<li>{cit5}IPCA de referência: variação mensal, série <a href="/indicadores/ipca/">433 do SGS</a> (IBGE)</li>
<li>{cit6}Custódia do Tesouro Direto: <a href="https://www.tesourodireto.com.br/conheca/custos-e-tributos">custos e tributos no Tesouro Direto</a> (B3)</li>
</ul></section>
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Veja também</h2>
<p><a class="pill" href="/calculadoras/">Todas as calculadoras</a><a class="pill" href="/simulador-cdi/">Simulador de CDI</a>
<a class="pill" href="/comparador/">Comparador Selic, CDI e IPCA</a><a class="pill" href="/tesouro-direto/">Tesouro Direto</a>
<a class="pill" href="/quanto-rende-o-cdi/">Quanto rende o CDI</a></p></section>
</article>"""
    pagina = head(title, desc, URL_RF, jsonld, crumb_html,
                  ["calc-nucleo.js", "calc-renda-fixa.js", "comparador-renda-fixa.js",
                   "comparacao.js", "citacao.js"])
    # Padrões do Refy que vivem só nesta página: a folha da citação (PR
    # piloto) e a folha da tabela comparativa (ComparisonTable) entram só
    # aqui, para não mudar a folha compartilhada do site inteiro.
    pagina = pagina.replace(
        "</head>", '<link rel="stylesheet" href="/citacao.css"/>\n'
                   '<link rel="stylesheet" href="/comparacao.css"/>\n</head>', 1)
    return com_acordeao(pagina + corpo + RODAPE)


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
<p class="aviso warn" role="note">Simulação com as regras citadas, conferidas em {conferido_br}. Não é consultoria
fiscal. O cálculo oficial é o do Sicalc, da Receita Federal, e é lá que o DARF é emitido.</p>
<section class="card" aria-labelledby="ctrl-t"><h2 id="ctrl-t">Cálculo</h2>
<form id="form-darf" class="ctrl fcalc" novalidate>
<div><label for="valor">Valor do tributo</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="valor" name="valor" type="text" inputmode="decimal" value="{fmt_num(pad['valor_cent'] / 100, 2)}" autocomplete="off"/></span></div>
<div><label for="codigo">Código da receita (opcional)</label><input id="codigo" name="codigo" type="text" inputmode="numeric" maxlength="4" value="" autocomplete="off"/>
<p class="aviso">Só identifica o seu DARF no resultado. A conta é a mesma para qualquer código de receita federal.</p></div>
<div><label for="vencimento">Data de vencimento</label><input id="vencimento" name="vencimento" type="date" value="{pad['vencimento'].isoformat()}"/></div>
<div><label for="pagamento">Data de pagamento</label><input id="pagamento" name="pagamento" type="date" value="{pad['pagamento'].isoformat()}"/></div>
<div class="form-rodape"><button type="submit">Calcular</button><button type="button" id="copiar-darf" class="copiar">Copiar link deste cálculo</button><a id="link-darf" href="?">link deste cálculo</a></div>
</form>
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
    return com_acordeao(head(title, desc, URL_DARF, jsonld, crumb_html,
                             ["calc-nucleo.js", "calc-darf.js", "darf-em-atraso.js"]) + corpo + RODAPE)


# --------------------------------------- empréstimos e financiamentos
def _somar_meses(d: date, k: int) -> date:
    total = d.year * 12 + (d.month - 1) + k
    ano, mes = total // 12, total % 12 + 1
    ultimo = 31 if mes == 12 else (date(ano, mes + 1, 1) - date(ano, mes, 1)).days
    return date(ano, mes, min(d.day, ultimo))


def _cronograma_espelho(saldo_cent: int, taxa: Decimal, n: int, sistema: str,
                        carencia: int, modo: str, lib: date) -> list:
    """Mesma conta de docs/calc-credito.js: linhas (tipo, data, juros,
    amortização, parcela, saldo) em centavos inteiros."""
    linhas, saldo = [], saldo_cent
    for g in range(1, carencia + 1):
        juros = _centavos(Decimal(saldo) / 100 * taxa)
        if modo == "capitaliza":
            saldo += juros
            linhas.append(("carencia", _somar_meses(lib, g), juros, 0, 0, saldo))
        else:
            linhas.append(("carencia", _somar_meses(lib, g), juros, 0, juros, saldo))
    if sistema == "price":
        fixa = (_centavos(Decimal(saldo) / 100 / n) if taxa == 0 else
                _centavos(Decimal(saldo) / 100 * taxa / (1 - (1 + taxa) ** (-n))))
    else:
        fixa = _centavos(Decimal(saldo) / 100 / n)
    for k in range(1, n + 1):
        juros = _centavos(Decimal(saldo) / 100 * taxa)
        if k == n:
            amort, parc = saldo, saldo + juros
        elif sistema == "price":
            parc, amort = fixa, fixa - juros
        else:
            amort, parc = fixa, fixa + juros
        saldo -= amort
        linhas.append(("parcela", _somar_meses(lib, carencia + k), juros, amort, parc, saldo))
    return linhas


def _cet_espelho(fc0_cent: int, fluxos: list) -> float:
    """CET anual pela fórmula do art. 4º da Resolução CMN 4.881/2020,
    bisseção sobre os fluxos (dias corridos, valor em centavos)."""
    alvo = fc0_cent / 100.0

    def npv(r: float) -> float:
        return sum(v / 100.0 / (1 + r) ** (d / 365.0) for d, v in fluxos)

    lo, hi = -0.999999, 1.0
    while npv(hi) > alvo:
        hi *= 2
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(mid) > alvo:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def simular_credito_espelho(regras_familia: dict, entrada: dict) -> dict:
    """Mesma conta de docs/calc-credito.js (simular), em Decimal, para o
    exemplo assado. Entrada com as mesmas chaves do motor JS."""
    iof = _param(regras_familia, entrada["dataLiberacao"], "iof_credito_pf")
    valor = entrada["valorCentavos"]
    taxa = Decimal(str(entrada["taxaMensal"]))
    n, sistema = entrada["parcelas"], entrada["sistema"]
    car = entrada.get("carenciaMeses") or 0
    modo = entrada.get("carenciaModo") or "juros"
    tarifa = entrada.get("tarifaCentavos") or 0
    seguro = entrada.get("seguroMensalCentavos") or 0
    lib = date.fromisoformat(entrada["dataLiberacao"])
    base = _cronograma_espelho(valor, taxa, n, sistema, car, modo, lib)
    soma = Decimal(0)
    teto_dias = False
    for tipo, data_v, _j, amort, _p, _s in base:
        if tipo != "parcela":
            continue
        dias = (data_v - lib).days
        if dias > iof["teto_dias"]:
            teto_dias = True
        soma += Decimal(amort) / 100 * Decimal(str(iof["diaria"])) * min(dias, iof["teto_dias"])
    diario = _centavos(soma)
    adicional = _centavos(Decimal(valor) / 100 * Decimal(str(iof["adicional"])))
    teto = _centavos(Decimal(valor) / 100 * Decimal(str(iof["carga_maxima"])))
    total_iof = min(diario + adicional, teto)
    if entrada["iofTratamento"] == "nenhum":
        diario = adicional = total_iof = 0
    saldo_fin = valor + total_iof if entrada["iofTratamento"] == "financiado" else valor
    fin = _cronograma_espelho(saldo_fin, taxa, n, sistema, car, modo, lib)
    liquido = valor - (total_iof if entrada["iofTratamento"] == "descontado" else 0) - tarifa
    fluxos = [((data_v - lib).days, parc + seguro) for _t, data_v, _j, _a, parc, _s in fin]
    cet_anual = _cet_espelho(liquido, fluxos)
    parcelas = [l for l in fin if l[0] == "parcela"]
    return {
        "iof": {"diario": diario, "adicional": adicional, "total": total_iof,
                "teto": teto_dias or total_iof < diario + adicional},
        "saldo_financiado": saldo_fin, "liquido": liquido,
        "parcela_price": parcelas[0][4] if sistema == "price" else None,
        "amort_sac": parcelas[0][3] if sistema == "sac" else None,
        "primeira": parcelas[0][4], "ultima": parcelas[-1][4],
        "cronograma": fin,
        "total_juros": sum(l[2] for l in fin),
        "total_parcelas": sum(l[4] for l in fin),
        "total_seguro": seguro * len(fin),
        "total_pago": sum(l[4] for l in fin) + seguro * len(fin) + tarifa,
        "cet_anual": cet_anual, "cet_mensal": (1 + cet_anual) ** (1 / 12) - 1,
    }


MODALIDADES_SIMULADOR = {
    "credito-pessoal-nao-consignado": "Crédito pessoal não consignado",
    "credito-consignado-inss": "Crédito consignado INSS",
    "credito-consignado-privado": "Crédito consignado privado",
    "credito-consignado-publico": "Crédito consignado público",
    "financiamento-de-veiculos": "Financiamento de veículos",
    "aquisicao-de-outros-bens": "Aquisição de outros bens",
    "arrendamento-mercantil-de-veiculos": "Arrendamento mercantil de veículos",
    "cartao-de-credito-parcelado-pessoa-fisica": "Cartão de crédito parcelado",
}


def medianas_modalidades() -> tuple:
    """Medianas ao mês das modalidades de crédito à pessoa física com
    principal definido, do mesmo retrato da seção /taxas-de-juros/
    (data/taxas_juros.json), com a mesma conta de build_juros.resumo."""
    retrato = json.loads((ROOT / "data" / "taxas_juros.json").read_text(encoding="utf-8"))
    saida = []
    for m in retrato["modalidades"]:
        if m["slug"] not in MODALIDADES_SIMULADOR or m["tipo"] != "diaria":
            continue
        taxas = [i["taxa_mes"] for i in m["instituicoes"]]
        saida.append({"slug": m["slug"], "nome": MODALIDADES_SIMULADOR[m["slug"]],
                      "mediana": median(taxas), "n": len(taxas),
                      "inicio": m["inicio"], "fim": m["fim"]})
    return saida, retrato["coletado_em"]


def padrao_credito() -> dict:
    """Exemplo padrão da página: o caso T13 do plano (Price com IOF
    financiado, R$ 10.000,00 a 2% ao mês em 12 meses, liberação em
    04/01/2027), para a página nascer com a memória dele assada."""
    return {"valorCentavos": 1_000_000, "taxaMensal": 0.02, "parcelas": 12,
            "sistema": "price", "dataLiberacao": "2027-01-04", "carenciaMeses": 0,
            "carenciaModo": "juros", "iofTratamento": "financiado",
            "tarifaCentavos": 0, "seguroMensalCentavos": 0}


def pagina_credito(regras: dict, modalidades: list, coletado_em: str) -> str:
    fam = regras["familias"]["credito"]
    pad = padrao_credito()
    r = simular_credito_espelho(fam, pad)
    conferido = max(v["fonte"]["conferido_em"] for v in fam["versoes"])
    dia, mes, ano = conferido.split("-")[2], conferido.split("-")[1], conferido.split("-")[0]
    conferido_br = f"{dia}/{mes}/{ano}"
    coleta_br = data_br(date.fromisoformat(coletado_em))
    lib = date.fromisoformat(pad["dataLiberacao"])
    linhas_cron = "".join(
        f'<tr><td class="num">{i}</td><td>{data_br(dv)}</td>'
        f'<td class="num">{reais(j)}</td><td class="num">{reais(am)}</td>'
        f'<td class="num">{reais(pc)}</td><td class="num">{reais(sd)}</td></tr>'
        for i, (_t, dv, j, am, pc, sd) in enumerate(r["cronograma"], 1))
    frase = (f"Empréstimo de {reais(pad['valorCentavos'])} a 2% ao mês em 12 parcelas pela Tabela "
             f"Price, com o IOF financiado: parcela de {reais(r['parcela_price'])}, total pago de "
             f"{reais(r['total_pago'])}, com {reais(r['total_juros'])} de juros e "
             f"{reais(r['iof']['total'])} de IOF, e CET de {pct_br(r['cet_anual'] * 100)} ao ano.")
    opcoes = ['<option value="">Sem modalidade (taxa livre)</option>'] + [
        f'<option value="{m["slug"]}">{e(m["nome"])} (mediana de {pct_br(m["mediana"])})</option>'
        for m in modalidades]
    dados = e(json.dumps({"modalidades": modalidades, "coleta": coletado_em},
                         separators=(",", ":")))
    perguntas = [
        ("Qual a diferença entre Price e SAC?",
         "Na Tabela Price a parcela é fixa e a amortização cresce mês a mês, porque os juros caem "
         "com o saldo. No SAC a amortização é fixa e a parcela cai mês a mês. Com o mesmo valor, a "
         "mesma taxa e o mesmo prazo, o SAC paga menos juros no total, porque devolve o principal "
         "mais rápido no começo. A calculadora mostra os dois cronogramas para a mesma entrada."),
        ("O que é o CET e por que ele passa da taxa de juros?",
         "O CET (Custo Efetivo Total) é a taxa anual que iguala o valor líquido liberado ao valor "
         "presente de todos os pagamentos, pela fórmula da Resolução CMN 4.881/2020. Ele junta "
         "juros, IOF, tarifas e seguros no mesmo número, e por isso fica acima da taxa de juros "
         "quando há encargos. É pelo CET, e não pela taxa nem pela parcela, que propostas de "
         "instituições diferentes se comparam."),
        ("Como o IOF entra no empréstimo?",
         "O IOF do crédito à pessoa física tem duas partes (Decreto 6.306/2007, art. 7º): 0,0082% "
         "ao dia sobre o principal de cada parcela, contados da liberação ao vencimento dela e com "
         "teto de 365 dias por parcela, e 0,38% sobre o valor da operação. A carga máxima é de "
         "3,373% do valor. Se o IOF é financiado, ele soma ao saldo e rende juros junto; se é "
         "descontado, ele sai do valor que entra na conta."),
        ("A taxa que a calculadora sugere é a que eu vou pagar?",
         "Não. A sugestão é a mediana das instituições na modalidade escolhida, calculada sobre "
         "contratos já fechados e publicada pelo Banco Central na seção de juros por banco deste "
         "site. Ela serve de ponto de partida editável. A taxa de um contrato novo depende do "
         "perfil de quem pede, do prazo, do valor e das garantias, e a comparação entre propostas "
         "é pelo CET de cada uma."),
        ("Esta página é uma oferta de crédito?",
         "Não. É uma simulação pública e gratuita, sem cadastro, que roda no seu navegador e não "
         "guarda nada do que você digita. O Observatório não é instituição financeira, não indica "
         "instituição nem operação e não promete aprovação de crédito."),
        ("Por que o CET da minha proposta é maior que o da simulação?",
         "Porque a proposta real soma as tarifas e os seguros daquela instituição, que variam de "
         "uma para outra. Sem informar tarifa e seguro, o CET da simulação é um piso do CET da "
         "proposta. O CET que vale é o do demonstrativo que a instituição apresenta antes da "
         "contratação."),
    ]
    title = "Simulador de empréstimos e financiamentos: Price, SAC, IOF e CET"
    desc = (f"Simule empréstimo e financiamento em Price ou SAC com o IOF do crédito à pessoa física "
            f"e o CET pela fórmula oficial, com a tabela de amortização completa. No exemplo assado, "
            f"{frase}")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Calculadoras", URL_HUB),
                                     ("Empréstimos e financiamentos", URL_CREDITO)])
    jsonld = (jsonld_script(app_ld("Empréstimos e financiamentos", URL_CREDITO, desc)) + "\n"
              + faq_ld(URL_CREDITO, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    corpo = f"""<article id="emprestimos-e-financiamentos" data-modalidades="{dados}">
<h1>Empréstimos e financiamentos: Price, SAC, IOF e CET</h1>
<p class="lead">O valor, a taxa e o prazo. A página devolve a parcela nos dois sistemas, o IOF do
crédito à pessoa física aberto nas duas partes, o CET pela fórmula oficial e a tabela de
amortização completa, com a memória de cálculo aberta.</p>
<p class="aviso warn" role="note">Simulação de custo com as regras citadas, conferidas em {conferido_br}. Não é oferta
de crédito, não é análise de crédito e não recomenda instituição nem operação. O CET que vale é o
do demonstrativo da instituição na proposta real.</p>
<section class="card" aria-labelledby="ctrl-t"><h2 id="ctrl-t">Simulação</h2>
<form id="form-credito" class="ctrl fcalc" novalidate>
<div><label for="valor">Valor do empréstimo</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="valor" name="valor" type="text" inputmode="decimal" value="10.000,00" autocomplete="off"/></span></div>
<div><label for="modalidade">Modalidade de referência (seção de juros por banco)</label>
<select id="modalidade" name="modalidade">{''.join(opcoes)}</select>
<p class="aviso" id="nota-modalidade">Escolher uma modalidade preenche a taxa com a mediana das instituições nela, dos contratos apurados pelo Banco Central (coleta de {coleta_br}). A taxa segue editável.</p></div>
<div><label for="taxa">Taxa de juros</label><input id="taxa" name="taxa" type="text" inputmode="decimal" value="2" autocomplete="off"/></div>
<div><label for="periodo-taxa">A taxa informada é</label>
<select id="periodo-taxa" name="periodo-taxa"><option value="mes" selected>ao mês</option><option value="ano">ao ano</option></select>
<p class="aviso">A conversão entre mês e ano é por taxa efetiva, (1 + taxa) ^ 12, e não por divisão simples.</p></div>
<div><label for="parcelas">Número de parcelas</label><input id="parcelas" name="parcelas" type="number" inputmode="numeric" min="1" max="420" step="1" value="12"/></div>
<div><label for="sistema">Sistema de amortização</label>
<select id="sistema" name="sistema"><option value="price" selected>Tabela Price (parcela fixa)</option><option value="sac">SAC (amortização fixa)</option></select></div>
<div><label for="liberacao">Data de liberação</label><input id="liberacao" name="liberacao" type="date" value="{pad['dataLiberacao']}"/>
<p class="aviso">Os vencimentos caem no mesmo dia da liberação, mês a mês. É dessas datas que saem os dias de cada parcela para o IOF e para o CET.</p></div>
<div><label for="carencia">Carência (meses)</label><input id="carencia" name="carencia" type="number" inputmode="numeric" min="0" max="60" step="1" value="0"/></div>
<div><label for="carencia-modo">Na carência</label>
<select id="carencia-modo" name="carencia-modo"><option value="juros" selected>pago os juros de cada mês</option><option value="capitaliza">os juros capitalizam no saldo</option></select></div>
<div><label for="iof">IOF do crédito</label>
<select id="iof" name="iof"><option value="financiado" selected>financiado (soma ao saldo)</option><option value="descontado">descontado na liberação</option><option value="nenhum">sem IOF (só juros)</option></select></div>
<div><label for="tarifa">Tarifa inicial (opcional)</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="tarifa" name="tarifa" type="text" inputmode="decimal" value="" autocomplete="off"/></span></div>
<div><label for="seguro">Seguro mensal (opcional)</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="seguro" name="seguro" type="text" inputmode="decimal" value="" autocomplete="off"/></span></div>
<div class="form-rodape"><button type="submit">Simular</button><button type="button" id="copiar-credito" class="copiar">Copiar link desta simulação</button><a id="link-credito" href="?">link desta simulação</a></div>
</form>
<noscript><p class="aviso">Os controles precisam de JavaScript. Sem ele, a página mostra o exemplo assado abaixo.</p></noscript>
</section>
<section class="card" aria-labelledby="res-t"><h2 id="res-t">Resultado</h2>
<div id="resultado-credito" aria-live="polite">
<p class="resultado">{frase}</p>
<div class="rolagem"><table><caption>Exemplo calculado na geração da página: R$ 10.000,00 a 2% ao mês, 12 meses, Price, IOF financiado, liberação em {data_br(lib)}.</caption>
<thead><tr><th scope="col">Parcela</th><th scope="col">Vencimento</th><th scope="col">Juros</th><th scope="col">Amortização</th><th scope="col">Parcela</th><th scope="col">Saldo</th></tr></thead>
<tbody>{linhas_cron}</tbody></table></div>
</div>
<div id="memoria-credito"></div>
</section>
<section class="card" aria-labelledby="antecipa-t"><h2 id="antecipa-t">Amortização antecipada</h2>
<p>Com a simulação acima calculada, informe depois de qual parcela o aporte acontece e quanto ele
é. A página mostra os dois caminhos com os números lado a lado: reduzir o prazo mantendo a parcela
(ou a amortização, no SAC) e reduzir a parcela mantendo o prazo. Mostrar os dois é o papel da
calculadora; a escolha é de quem tem o empréstimo.</p>
<form id="form-antecipa" class="ctrl fcalc" novalidate>
<div><label for="apos">Depois da parcela nº</label><input id="apos" name="apos" type="number" inputmode="numeric" min="1" max="420" step="1" value="6"/></div>
<div><label for="aporte">Valor do aporte</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="aporte" name="aporte" type="text" inputmode="decimal" value="" autocomplete="off"/></span></div>
<p class="enviar"><button type="submit">Comparar os dois caminhos</button></p>
</form>
<div id="resultado-antecipa" aria-live="polite"></div>
</section>
<section class="card" aria-labelledby="compara-t"><h2 id="compara-t">Comparar duas ofertas</h2>
<p>A mesma liberação e o mesmo tratamento do IOF da simulação principal, com valor, taxa, prazo e
sistema próprios. A comparação que decide é a do CET, que junta juros, IOF e encargos no mesmo
número.</p>
<form id="form-compara" class="ctrl fcalc" novalidate>
<div><label for="valor-b">Valor da oferta B</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="valor-b" name="valor-b" type="text" inputmode="decimal" value="10.000,00" autocomplete="off"/></span></div>
<div><label for="taxa-b">Taxa de juros da oferta B</label><input id="taxa-b" name="taxa-b" type="text" inputmode="decimal" value="" autocomplete="off"/></div>
<div><label for="periodo-taxa-b">A taxa da oferta B é</label>
<select id="periodo-taxa-b" name="periodo-taxa-b"><option value="mes" selected>ao mês</option><option value="ano">ao ano</option></select></div>
<div><label for="parcelas-b">Parcelas da oferta B</label><input id="parcelas-b" name="parcelas-b" type="number" inputmode="numeric" min="1" max="420" step="1" value="12"/></div>
<div><label for="sistema-b">Sistema da oferta B</label>
<select id="sistema-b" name="sistema-b"><option value="price" selected>Tabela Price (parcela fixa)</option><option value="sac">SAC (amortização fixa)</option></select></div>
<p class="enviar"><button type="submit">Comparar A e B</button></p>
</form>
<div id="resultado-compara" aria-live="polite"></div>
</section>
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como a conta é feita</h2>
<p>Price: <span class="num">parcela = S × i / (1 − (1 + i) ^ (−n))</span>, com S o saldo financiado.
SAC: <span class="num">amortização = S / n</span> e <span class="num">parcela = amortização + i ×
saldo</span>. Nos dois, os juros de cada mês incidem sobre o saldo e são arredondados ao centavo; a
última parcela quita o saldo restante com os juros do mês. A âncora oficial do Price é o exemplo
resolvido da Calculadora do Cidadão do Banco Central: R$ 1.290,00 a 1,99% ao mês em 4 meses dá
prestação de R$ 338,70.</p>
<p>O IOF do crédito à pessoa física (Decreto 6.306/2007, art. 7º) tem duas partes: a diária, de
0,0082% ao dia sobre o principal de cada parcela pelos dias da liberação ao vencimento dela, com
teto de 365 dias por parcela, e a adicional, de 0,38% sobre o valor. A parte diária é somada sem
arredondamento por parcela e arredondada ao centavo no total, e a carga máxima é de 3,373% do
valor. Neste exemplo: {reais(r['iof']['diario'])} de parte diária e {reais(r['iof']['adicional'])}
de adicional, {reais(r['iof']['total'])} de IOF, que financiado leva o saldo a
{reais(r['saldo_financiado'])} e a parcela a {reais(r['parcela_price'])} (a última sai por
{reais(r['ultima'])}, pelo ajuste do saldo).</p>
<p>O CET é a taxa anual que iguala o valor líquido liberado ao valor presente dos pagamentos, com
os intervalos contados em dias corridos sobre 365 (Resolução CMN 4.881/2020, art. 4º), resolvida
por bisseção. Neste exemplo, {pct_br(r['cet_mensal'] * 100)} ao mês e {pct_br(r['cet_anual'] * 100)}
ao ano: sem o IOF, os 2% ao mês puros equivaleriam a 26,82% ao ano, e a diferença é o imposto
financiado rendendo juros no fluxo. O CET desta página cobre juros, IOF e os encargos que você
informar; sem tarifa e seguro informados, ele é um piso do CET de uma proposta real.</p>
<p>Cheque especial e cartão rotativo ficam fora: são crédito sem principal definido, com IOF
sobre os saldos devedores diários, e não um cronograma fechado de parcelas. Financiamento de
veículo e de imóvel têm regras e seguros próprios e entram como páginas filhas desta, em fase
seguinte. Regras conferidas em {conferido_br}, com vigência e fonte em
<a href="/data/regras.json">/data/regras.json</a>.</p>
</section>
{faq_html(perguntas)}
<section class="card" aria-labelledby="fontes-t"><h2 id="fontes-t">Fontes oficiais</h2>
<ul>
<li>Decreto nº 6.306/2007, art. 7º (IOF sobre operações de crédito): <a href="https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2007/decreto/d6306compilado.htm">texto compilado no Planalto</a></li>
<li>Resolução CMN nº 4.881/2020, arts. 3º e 4º (CET): <a href="https://www.bcb.gov.br/content/estabilidadefinanceira/especialnor/Resolu%C3%A7%C3%A3o4881.pdf">texto no Banco Central</a></li>
<li>Calculadora do Cidadão, financiamento com prestações fixas (âncora do Price): <a href="https://www.bcb.gov.br/pec/calculo/calc_financiamento/Default.asp?frame=1">módulo no Banco Central</a></li>
<li>Código de Defesa do Consumidor, art. 52 (informação prévia do custo efetivo total): <a href="https://www.planalto.gov.br/ccivil_03/leis/l8078.htm">texto no Planalto</a></li>
<li>Medianas por modalidade: seção <a href="/taxas-de-juros/">juros por banco</a> deste site, dos dados abertos do Banco Central (coleta de {coleta_br})</li>
</ul></section>
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Veja também</h2>
<p><a class="pill" href="/calculadoras/">Todas as calculadoras</a><a class="pill" href="/taxas-de-juros/">Juros por banco</a>
<a class="pill" href="/quanto-custa-o-credito/">Quanto custa o crédito</a><a class="pill" href="/comparador-renda-fixa/">Comparador de renda fixa</a>
<a class="pill" href="/darf-em-atraso/">DARF em atraso</a></p></section>
</article>"""
    return com_acordeao(head(title, desc, URL_CREDITO, jsonld, crumb_html,
                             ["calc-nucleo.js", "calc-credito.js", "emprestimos-e-financiamentos.js"]) + corpo + RODAPE)


def _preco_br(preco: Decimal) -> str:
    casas = 3 if -preco.as_tuple().exponent > 2 else 2
    return fmt_num(float(preco), casas)


def _linha_op_html(op: dict) -> str:
    sel_c = " selected" if op["tipo"] == "compra" else ""
    sel_v = " selected" if op["tipo"] == "venda" else ""
    dt = " checked" if op["day_trade"] else ""
    # A mesma estrutura sai do JS (criarLinha em docs/preco-medio.js):
    # cada célula carrega o rótulo em data-rotulo para o layout empilhado
    # do celular, e Preço e Custos levam o prefixo R$ dentro do campo.
    return (
        f'<tr><td data-rotulo="Tipo"><select class="op-tipo" aria-label="Tipo da operação">'
        f'<option value="compra"{sel_c}>Compra</option><option value="venda"{sel_v}>Venda</option></select></td>'
        f'<td data-rotulo="Ativo"><input class="op-ativo" type="text" aria-label="Ativo" autocomplete="off" maxlength="6" value="{op["ativo"]}"/></td>'
        f'<td data-rotulo="Quantidade"><input class="op-qtd" type="text" inputmode="numeric" aria-label="Quantidade" autocomplete="off" value="{op["quantidade"]}"/></td>'
        f'<td data-rotulo="Preço"><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span>'
        f'<input class="op-preco" type="text" inputmode="decimal" aria-label="Preço unitário" autocomplete="off" value="{_preco_br(op["preco"])}"/></span></td>'
        f'<td data-rotulo="Custos"><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span>'
        f'<input class="op-custos" type="text" inputmode="decimal" aria-label="Custos da operação" autocomplete="off" value="{fmt_num(op["custos"] / 100, 2)}"/></span></td>'
        f'<td data-rotulo="Day trade" class="op-dt-cel"><input class="op-dt" type="checkbox" aria-label="Day trade"{dt}/></td>'
        f'<td class="op-rem-cel"><button type="button" class="op-remover" aria-label="Remover operação">×</button></td></tr>')


def _linha_caixa_html(nome: str, ap: dict) -> str:
    return (f'<tr><td>{nome}</td><td class="num">{reais(ap["resultado"])}</td>'
            f'<td class="num">{reais(ap["prejuizo_usado"])}</td>'
            f'<td class="num">{reais(ap["base"])}</td>'
            f'<td class="num">{reais(ap["imposto"])}</td>'
            f'<td class="num">{reais(ap["irrf"])}</td>'
            f'<td class="num">{reais(ap["devido"])}</td>'
            f'<td class="num">{reais(ap["prejuizo_restante"])}</td></tr>')


# CSS próprio da página de preço médio: o formulário redesenhado de
# 30/12/2026 (protótipo v2, régua do Refy Design). O formulário deixa a
# grade .ctrl e vira blocos com título de seção; as operações são um
# editor de linhas (régua KeyValueEditor) e, abaixo de 860px, cada
# operação vira um bloco empilhado com os rótulos de data-rotulo
# visíveis, porque a grade de 7 colunas não cabe sem espremer. A régua
# compartilhada de campo, botão e dica mora em FERR_CSS (.fcalc).
# O seletor de tipo: a largura mínima tem de caber o rótulo ("Compra",
# 53px na Archivo de 16px), os 32px de padding horizontal e a faixa da
# seta nativa do <select>. Com 6.5rem (104px) sobravam só ~37px depois
# do texto e a seta dos navegadores do macOS, mais larga, escondia o
# fim do rótulo ("Compr"). Com 8.5rem (136px) sobram ~67px depois do
# texto: a seta e uma folga de verdade. No empilhado, o seletor ganha a
# largura da linha e a mínima sai.
BOLSA_CSS = """#form-bolsa{display:block}
#form-bolsa .op-tipo{min-width:8.5rem}
#form-bolsa .campo-comp{max-width:16rem}
#form-bolsa .form-bloco{margin-top:1.5rem}
#form-bolsa .form-bloco-t{font-family:"Fraunces",Georgia,serif;font-weight:600;font-size:1.08rem;letter-spacing:-.01em;margin:0}
#form-bolsa .form-desc{color:var(--papel-45);font-size:.86rem;margin:.35rem 0 .8rem;max-width:72ch}
#form-bolsa .form-bloco-cab{display:flex;align-items:center;justify-content:space-between;gap:.4rem 1rem;flex-wrap:wrap}
#form-bolsa .form-grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:.4rem 1rem;margin-top:.4rem}
#form-bolsa .ops-tabela{min-width:0}
#form-bolsa .ops-tabela th{text-align:left}
#form-bolsa .ops-tabela th.dt{text-align:center}
#form-bolsa .ops-tabela td{vertical-align:middle}
#form-bolsa .op-dt-cel{text-align:center}
#form-bolsa .op-remover{width:2.75rem;min-width:2.75rem;height:2.75rem;min-height:2.75rem;padding:0;margin:0;background:transparent;border:1px solid var(--linha);border-radius:50%;color:var(--papel-70);font-size:1.1rem;line-height:1}
#form-bolsa .op-remover:hover{filter:none;color:var(--papel);border-color:var(--papel-45)}
#form-bolsa textarea{background:var(--campo);border:1px solid var(--linha);border-radius:8px;color:var(--papel);padding:.6rem .7rem;font:inherit;font-size:1rem;width:100%}
#form-bolsa .colar-box{margin-top:.8rem}
#form-bolsa .so{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
@media(max-width:860px){
#form-bolsa .ops-rolagem{overflow-x:visible}
#form-bolsa .ops-tabela,#form-bolsa .ops-tabela tbody,#form-bolsa .ops-tabela tr,#form-bolsa .ops-tabela td{display:block;width:100%}
#form-bolsa .ops-tabela thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
#form-bolsa .ops-tabela tr{border:1px solid var(--linha);border-radius:10px;padding:.55rem .8rem .7rem;margin:0 0 .7rem}
#form-bolsa .ops-tabela td{border-bottom:0;padding:.22rem 0;text-align:left}
#form-bolsa .ops-tabela td::before{content:attr(data-rotulo);display:block;font-family:"IBM Plex Mono",monospace;font-size:.64rem;letter-spacing:.1em;text-transform:uppercase;color:var(--papel-45);margin:0 0 .25rem}
#form-bolsa .ops-tabela td.op-dt-cel{text-align:left}
#form-bolsa .ops-tabela td.op-rem-cel{text-align:right}
#form-bolsa .ops-tabela td.op-rem-cel::before{content:none}
#form-bolsa .op-tipo{min-width:0}
}
"""


def pagina_preco_medio(regras: dict) -> str:
    fam = regras["familias"]["bolsa"]
    ex = exemplo_bolsa()
    r = apuracao_bolsa_espelho(fam, ex)
    t6 = apuracao_bolsa_espelho(fam, exemplo_preco_medio())
    so_compras = exemplo_preco_medio()
    so_compras["operacoes"] = so_compras["operacoes"][:2]
    pos6 = apuracao_bolsa_espelho(fam, so_compras)["posicoes"]["XXXX3"]
    conferido = max(v["fonte"]["conferido_em"] for v in fam["versoes"])
    dia, mes, ano = conferido.split("-")[2], conferido.split("-")[1], conferido.split("-")[0]
    conferido_br = f"{dia}/{mes}/{ano}"
    venc = r["darf"]["vencimento"]
    venc_rotulo = f"{venc.day} de {MESES[venc.month - 1]} de {venc.year}"
    frase = (f"No exemplo da própria Receita Federal, a venda de {reais(r['total_vendas'])} com ganho "
             f"líquido de {reais(r['resultado']['comum'])} gera imposto de "
             f"{reais(r['apuracao']['comum']['imposto'])} e, menos o IRRF de "
             f"{reais(r['apuracao']['comum']['irrf'])}, um DARF 6015 de {reais(r['darf']['valor'])}, "
             f"com vencimento em {venc_rotulo}.")
    linhas_ops = "".join(_linha_op_html(op) for op in ex["operacoes"])
    perguntas = [
        ("Como o preço médio é calculado?",
         "É o custo total da posição dividido pela quantidade: soma de quantidade vezes preço de cada "
         "compra, mais os custos das compras (corretagem e emolumentos), dividido pelo total de ações. "
         "A venda não muda o preço médio; ela baixa a posição pelo custo médio e apura o resultado "
         "contra o preço de venda, já descontados os custos da venda."),
        ("Quando a venda de ações é isenta de imposto?",
         "Quando o total de vendas de ações no mercado à vista no mês não passa de R$ 20.000,00, o ganho "
         "da caixa comum é isento (Lei 11.033/2004, art. 3º, I). Passou do limite, o ganho inteiro do "
         "mês é tributado, e não só a parte que excede. A isenção não vale para day trade, nem para "
         "FII, Fiagro, ETF ou BDR."),
        ("Prejuízo de um mês compensa o ganho de outro?",
         "Compensa, dentro da mesma caixa e nos meses seguintes: prejuízo de operação comum com ganho "
         "de operação comum, e prejuízo de day trade só com ganho de day trade. Prejuízo não compensa "
         "ganho de mês anterior. É o que a página de compensações da Receita Federal descreve, e é por "
         "isso que a calculadora pede o prejuízo acumulado de cada caixa em separado."),
        ("O que é o IRRF dedo-duro?",
         "É a retenção na fonte sobre as operações: 0,005% sobre o valor das alienações nas operações "
         "comuns (dispensada quando o total do mês não passa de R$ 1,00) e 1% sobre o resultado do "
         "day trade. Ele é compensado com o imposto do mês, então entra como crédito na apuração. "
         "Informe o valor retido no mês; o botão de estimativa calcula o esperado pelas operações "
         "para você conferir."),
        ("Esta calculadora substitui o ReVar?",
         "Não. A apuração oficial de renda variável é o ReVar, da Receita Federal com a B3, que recebe "
         "os dados da bolsa e emite o DARF. Esta página é uma simulação simplificada, com a memória de "
         "cálculo aberta, para conferir a conta e entender de onde vem cada número."),
        ("O que fica fora desta apuração?",
         "Eventos corporativos (desdobramentos, bonificações e subscrições), opções e futuros, FII, "
         "Fiagro, ETF e BDR, venda a descoberto e importação de notas de corretagem. Quem tem operação "
         "desses tipos precisa da apuração oficial, porque as regras e as caixas de prejuízo mudam."),
    ]
    title = "Preço médio e apuração de ações: DARF 6015 estimado"
    desc = (f"Preço médio com custos, resultado do mês por caixa (comum e day trade), isenção de "
            f"R$ 20 mil, compensação de prejuízos e o DARF 6015 estimado, com a memória de cálculo "
            f"aberta. No exemplo assado, o caso da própria Receita: {frase}")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Calculadoras", URL_HUB),
                                     ("Preço médio e apuração de ações", URL_BOLSA)])
    jsonld = (jsonld_script(app_ld("Preço médio e apuração de ações", URL_BOLSA, desc)) + "\n"
              + faq_ld(URL_BOLSA, title, crumb_ld, perguntas) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    corpo = f"""<article id="preco-medio">
<h1>Preço médio e apuração de ações</h1>
<p class="lead">As compras e as vendas do mês, com os custos de cada operação. A página devolve o
preço médio por ativo, o resultado de cada caixa (comum e day trade), a isenção de R$ 20 mil quando
ela se aplica, a compensação de prejuízos e o DARF 6015 estimado, com a memória de cálculo aberta.</p>
<p class="aviso warn" role="note">Simulação com as regras citadas, conferidas em {conferido_br}. Não é consultoria
fiscal. A apuração oficial de renda variável é o ReVar, da Receita Federal com a B3.</p>
<section class="card" aria-labelledby="ctrl-t"><h2 id="ctrl-t">Apuração</h2>
<form id="form-bolsa" class="ctrl fcalc" novalidate>
<div class="campo-comp"><label for="competencia">Competência</label><input id="competencia" name="competencia" type="month" value="{ex['competencia']}"/></div>
<section class="form-bloco" aria-labelledby="ops-t">
<h3 id="ops-t" class="form-bloco-t">Operações do mês</h3>
<p class="form-desc">Uma linha por operação, na ordem em que aconteceram. Se vendeu ação comprada em mês
anterior, inclua a compra original na lista, como operação comum, para o preço médio sair certo.</p>
<div class="rolagem ops-rolagem"><table class="ops-tabela"><caption class="so">Operações do mês, uma linha por operação</caption>
<thead><tr><th scope="col">Tipo</th><th scope="col">Ativo</th><th scope="col">Quantidade</th><th scope="col">Preço</th><th scope="col">Custos</th><th scope="col" class="dt">Day trade</th><th scope="col"><span class="so">Remover</span></th></tr></thead>
<tbody id="ops-corpo">{linhas_ops}</tbody></table></div>
<div class="acoes form-acoes"><button type="button" id="add-op">Adicionar operação</button>
<button type="button" id="colar-toggle" class="btn-leve" aria-expanded="false" aria-controls="colar-box">Colar uma lista</button></div>
<div class="colar-box" id="colar-box" hidden>
<label for="lista">Lista de operações</label><textarea id="lista" name="lista" rows="4" autocomplete="off"
placeholder="compra PETR4 100 38,50 5,00"></textarea>
<p class="aviso">Uma operação por linha: tipo (compra ou venda), ativo, quantidade, preço e custos (opcionais),
com dt no fim da linha quando for day trade. Cada linha vira uma operação da lista acima, no lugar das atuais.</p>
<p class="acoes form-acoes"><button type="button" id="importar-lista">Importar</button></p>
</div>
</section>
<section class="form-bloco" aria-labelledby="saldos-t">
<div class="form-bloco-cab"><h3 id="saldos-t" class="form-bloco-t">Prejuízos acumulados e IRRF</h3>
<button type="button" id="estimar-irrf" class="btn-leve">Preencher o IRRF com a estimativa</button></div>
<div class="form-grade">
<div><label for="prejuizo-comum">Prejuízo comum</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="prejuizo-comum" name="prejuizo-comum" type="text" inputmode="decimal" value="0,00" autocomplete="off"/></span>
<p class="aviso">Saldo acumulado de meses anteriores.</p></div>
<div><label for="prejuizo-dt">Prejuízo day trade</label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="prejuizo-dt" name="prejuizo-dt" type="text" inputmode="decimal" value="0,00" autocomplete="off"/></span>
<p class="aviso">Saldo acumulado de meses anteriores.</p></div>
<div><label for="irrf-comum">IRRF comum <span class="ajuda" aria-hidden="true">?</span></label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="irrf-comum" name="irrf-comum" type="text" inputmode="decimal" value="{fmt_num(ex['irrf']['comum'] / 100, 2)}" autocomplete="off" aria-describedby="ajuda-irrf-comum"/></span>
<p class="aviso" id="ajuda-irrf-comum">É o dedo-duro de 0,005% que a corretora reteve nas vendas do mês. Se não souber, use a estimativa e confira com o informe da corretora.</p></div>
<div><label for="irrf-dt">IRRF day trade <span class="ajuda" aria-hidden="true">?</span></label><span class="campo-rs"><span class="prefixo" aria-hidden="true">R$</span><input id="irrf-dt" name="irrf-dt" type="text" inputmode="decimal" value="0,00" autocomplete="off" aria-describedby="ajuda-irrf-dt"/></span>
<p class="aviso" id="ajuda-irrf-dt">É o dedo-duro de 1% que a corretora reteve nas operações day trade do mês. Se não souber, use a estimativa e confira com o informe da corretora.</p></div>
</div>
</section>
<div class="form-rodape"><button type="submit">Apurar o mês</button><button type="button" id="copiar-bolsa" class="copiar">Copiar link desta apuração</button><a id="link-bolsa" href="?">link desta apuração</a></div>
</form>
<noscript><p class="aviso">Os controles precisam de JavaScript. Sem ele, a página mostra o exemplo assado abaixo.</p></noscript>
</section>
<section class="card" aria-labelledby="res-t"><h2 id="res-t">Resultado</h2>
<div id="resultado-bolsa" aria-live="polite">
<p class="resultado">{frase}</p>
<div class="rolagem"><table><caption>Exemplo calculado na geração da página: o caso de ouro da Receita Federal (venda de
R$ 60.000,00 e ganho de R$ 9.967,00), com a compra de 1.000 ações a R$ 50,033 que forma esse ganho.
O código do ativo é ilustrativo.</caption>
<thead><tr><th scope="col">Caixa</th><th scope="col">Resultado do mês</th><th scope="col">Prejuízo usado</th><th scope="col">Base</th><th scope="col">Imposto</th><th scope="col">IRRF</th><th scope="col">A recolher</th><th scope="col">Prejuízo que fica</th></tr></thead>
<tbody>{_linha_caixa_html("Comum (15%)", r['apuracao']['comum'])}{_linha_caixa_html("Day trade (20%)", r['apuracao']['day_trade'])}</tbody></table></div>
</div>
<div id="memoria-bolsa"></div>
</section>
<section class="card" aria-labelledby="met-t"><h2 id="met-t">Como a conta é feita</h2>
<p>Preço médio: <span class="num">soma(quantidade × preço + custos de compra) / soma(quantidade)</span>,
recalculado a cada compra e sem mudar nas vendas. O resultado de cada venda é
<span class="num">quantidade × preço de venda − custos da venda − quantidade × preço médio</span>.
Exemplo com custos: compras de 100 a R$ 20,00 com R$ 10,00 de custos e de 100 a R$ 30,00 com
R$ 10,00 de custos somam {reais(pos6['custo'])} de custo para 200 ações, com preço médio de
{reais(pos6['preco_medio'])}; a venda de 100 a R$ 34,00 com R$ 10,00 de custos dá
{reais(t6['resultado']['comum'])} de resultado.</p>
<p>A apuração do mês roda por caixa, e as caixas não se misturam:</p>
<ul>
<li>Caixa comum: se o total de vendas de ações no mês não passa de R$ 20.000,00, o ganho é isento
(Lei 11.033/2004, art. 3º, I) e não consome prejuízo acumulado. Acima do limite, a base é
<span class="num">resultado do mês − prejuízo acumulado da caixa</span>, com imposto de 15% menos
o IRRF do mês.</li>
<li>Day trade: sem isenção. A base é o resultado do mês menos o prejuízo acumulado só de day
trade, com imposto de 20% menos o IRRF do mês. No day trade, a calculadora soma as compras e as
vendas do mês por ativo; compra de day trade não vendida no mês entra na posição comum ao fim do
mês, pelo custo.</li>
</ul>
<p>O DARF é o código 6015, soma do que as duas caixas têm a recolher, com vencimento no último
dia útil do mês seguinte ao da apuração. A data mostrada conta os dias de semana, sem o
calendário de feriados: se o último dia cair em feriado, vale o dia útil anterior. Regras
conferidas em {conferido_br}, com vigência e fonte em <a href="/data/regras.json">/data/regras.json</a>.</p>
</section>
{faq_html(perguntas)}
<section class="card" aria-labelledby="fontes-t"><h2 id="fontes-t">Fontes oficiais</h2>
<ul>
<li>Lei nº 11.033/2004, arts. 2º e 3º, I (alíquotas e isenção): <a href="https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l11033compilado.htm">texto no Planalto</a></li>
<li>Receita Federal, cálculo e pagamento do imposto em bolsa: <a href="https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/pagamento/renda-variavel/bolsa-de-valores-1/calculo-e-pagamento-do-imposto">página do cálculo e pagamento</a></li>
<li>Receita Federal, compensação de prejuízos: <a href="https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/pagamento/renda-variavel/bolsa-de-valores-1/compensacoes">página de compensações</a></li>
<li>Receita Federal, retenções (o dedo-duro): <a href="https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/pagamento/renda-variavel/bolsa-de-valores-1/retencoes">página de retenções</a></li>
</ul></section>
<section class="card" aria-labelledby="rel-t"><h2 id="rel-t">Veja também</h2>
<p><a class="pill" href="/calculadoras/">Todas as calculadoras</a><a class="pill" href="/darf-em-atraso/">DARF em atraso</a>
<a class="pill" href="/comparador-renda-fixa/">Comparador de renda fixa</a><a class="pill" href="/correcao-monetaria-com-multa-e-juros/">Correção com multa e juros</a></p></section>
</article>"""
    return com_acordeao(head(title, desc, URL_BOLSA, jsonld, crumb_html,
                             ["calc-nucleo.js", "calc-bolsa.js", "preco-medio.js"],
                             css_extra=BOLSA_CSS) + corpo + RODAPE)


def pagina_hub() -> str:
    title = "Calculadoras financeiras e tributárias"
    desc = ("Calculadoras públicas e gratuitas do Observatório de Taxas, sem cadastro e com a memória de "
            "cálculo aberta: renda fixa líquida de impostos, DARF em atraso, empréstimos e "
            "financiamentos com IOF e CET, preço médio e apuração de ações, correção "
            "monetária, reajuste de contratos, multa e juros e rendimento do CDI.")
    crumb_html, crumb_ld = migalhas([("Observatório de Taxas", f"{BASE_URL}/"),
                                     ("Calculadoras", URL_HUB)])
    jsonld = (jsonld_script(app_ld("Calculadoras do Observatório de Taxas", URL_HUB, desc)) + "\n"
              + jsonld_script({"@context": "https://schema.org", **crumb_ld}))
    itens = [
        ("/comparador-renda-fixa/", "Comparador de renda fixa",
         "CDB, Tesouro Direto, LCI e LCA com a mesma taxa e o mesmo prazo, líquidos de IR, IOF e custódia, com o regime de 2027 das letras."),
        ("/darf-em-atraso/", "DARF em atraso",
         "Multa de mora de 0,33% ao dia até 20% e juros pela Selic mensal mais 1% no mês do pagamento, pela Lei 9.430/1996, com a memória aberta e a conferência no Sicalc."),
        ("/emprestimos-e-financiamentos/", "Empréstimos e financiamentos",
         "Price e SAC com o IOF do crédito à pessoa física embutido e o CET pela fórmula oficial, tabela de amortização completa, amortização antecipada nos dois modos e comparação de duas ofertas, com a taxa inicial nas medianas da seção de juros por banco."),
        ("/preco-medio/", "Preço médio e apuração de ações",
         "Preço médio com custos, resultado do mês por caixa (comum e day trade), isenção de R$ 20 mil nas vendas, compensação de prejuízos e o DARF 6015 estimado, pela Lei 11.033/2004, com a memória aberta e a conferência no ReVar."),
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
<p class="aviso warn" role="note">As calculadoras tributárias são simulações com as regras citadas em cada página, e não
consultoria fiscal nem apuração oficial.</p>
{cards}
</article>"""
    return head(title, desc, URL_HUB, jsonld, crumb_html, []) + corpo + RODAPE


def main() -> None:
    regras = assar_regras()
    pad = padrao(regras)
    selic = serie_selic_mensal()
    modalidades, coletado_em = medianas_modalidades()
    for slug, texto in (("calculadoras", pagina_hub()),
                        ("comparador-renda-fixa", pagina_comparador(regras, pad)),
                        ("darf-em-atraso", pagina_darf(regras, selic)),
                        ("emprestimos-e-financiamentos",
                         pagina_credito(regras, modalidades, coletado_em)),
                        ("preco-medio", pagina_preco_medio(regras))):
        out = DOCS / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(texto, encoding="utf-8")
    print(f"Hub de calculadoras, comparador de renda fixa, DARF em atraso, empréstimos e "
          f"apuração de ações gerados "
          f"(padrão: {pad['data']}, CDI {pad['cdi_anual']}, IPCA 12m {pad['inflacao_pct']:.2f}%).")


if __name__ == "__main__":
    main()
