"""
build_multa_juros.py — Correção monetária com multa e juros de mora.

Página única em docs/correcao-monetaria-com-multa-e-juros/: corrige um valor
vencido por um índice oficial e soma multa e juros de mora pro rata die, com
a conta aberta linha a linha. Reaproveita o visual e os ajudantes de
build_correcao.py; as séries mensais vão embutidas no HTML, sem fetch.

Convenção declarada na página: a correção aplica as variações mensais dos
meses posteriores ao mês do vencimento até o mês do pagamento. A multa incide
sobre o valor corrigido. Os juros são simples, taxa mensal dividida por 30
vezes os dias de atraso, sobre a base escolhida (corrigido ou original).
Período com mês faltando na série é recusado, nunca preenchido.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from build_correcao import FOOTER, acordeao_html, com_acordeao, head, load_history, mes_ano, serie_js
from build_pages import WEBSITE_ID, jsonld_script, migalhas
from fontes import FONTES

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
BASE_URL = "https://observatoriodetaxas.tec.br"
SLUG = "correcao-monetaria-com-multa-e-juros"
URL = f"{BASE_URL}/{SLUG}/"

INDICES = {
    "ipca": {"codigo": 433, "nome": "IPCA"},
    "igpm": {"codigo": 189, "nome": "IGP-M"},
    "inpc": {"codigo": 188, "nome": "INPC"},
    "igpdi": {"codigo": 190, "nome": "IGP-DI"},
    "selic": {"codigo": 4390, "nome": "Selic acumulada no mês"},
    "taxa-legal": {"codigo": 29543, "nome": "Taxa legal (Lei 14.905/2024)"},
}


def fmt(v: float) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fator_entre(pts: list[dict], venc: date, pag: date) -> float | None:
    """Produto das variações dos meses (mês do vencimento, mês do pagamento].

    Devolve None se algum mês do caminho não estiver na série.
    """
    por_mes = {(p["dt"].year, p["dt"].month): p["valor"] for p in pts}
    ano, mes = venc.year, venc.month
    fator = 1.0
    while (ano, mes) < (pag.year, pag.month):
        mes += 1
        if mes == 13:
            ano, mes = ano + 1, 1
        if (ano, mes) not in por_mes:
            return None
        fator *= 1.0 + por_mes[(ano, mes)] / 100.0
    return fator


def conta(valor: float, fator: float, multa_pct: float, juros_mes_pct: float,
          dias: int, base_juros: str) -> dict:
    """A conta aberta. Multa sobre o corrigido; juros simples pro rata die."""
    corrigido = valor * fator
    multa = corrigido * multa_pct / 100.0
    base = corrigido if base_juros == "corrigido" else valor
    juros = base * (juros_mes_pct / 100.0) / 30.0 * dias
    return {"corrigido": corrigido, "multa": multa, "juros": juros,
            "total": corrigido + multa + juros}


def exemplo(titulo: str, valor: float, indice: str, venc: date, pag: date,
            multa_pct: float, juros_pct: float, series: dict) -> str:
    pts = series[indice]["pts_raw"]
    fator = fator_entre(pts, venc, pag)
    dias = (pag - venc).days
    nome = INDICES[indice]["nome"]
    if fator is None:
        return ""
    r = conta(valor, fator, multa_pct, juros_pct, dias, "corrigido")
    fator_txt = f"{fator:.6f}".replace(".", ",")
    return f"""
<div class="card">
<h2>{titulo}</h2>
<p>Valor de R$ {fmt(valor)} vencido em {venc.strftime('%d/%m/%Y')} e pago em
{pag.strftime('%d/%m/%Y')}, {dias} dias depois. Correção pelo {nome}, multa de
{fmt(multa_pct)}% sobre o valor corrigido e juros de mora de {fmt(juros_pct)}%
ao mês sobre o valor corrigido.</p>
<table>
<caption>Conta do exemplo, parcela por parcela</caption>
<tr><th scope="row">Valor original</th><td>R$ {fmt(valor)}</td></tr>
<tr><th scope="row">Correção pelo {nome} (fator {fator_txt})</th><td>R$ {fmt(r['corrigido'] - valor)}</td></tr>
<tr><th scope="row">Valor corrigido</th><td>R$ {fmt(r['corrigido'])}</td></tr>
<tr><th scope="row">Multa de {fmt(multa_pct)}%</th><td>R$ {fmt(r['multa'])}</td></tr>
<tr><th scope="row">Juros de {fmt(juros_pct)}% ao mês por {dias} dias</th><td>R$ {fmt(r['juros'])}</td></tr>
</table>
<p class="res">Total a pagar: <strong>R$ {fmt(r['total'])}</strong></p>
</div>"""


JS = """
<script src="../demonstrativo.js"></script>
<script>
const SERIES = __SERIES_JSON__;
function brl(v){return 'R$ '+v.toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2});}
function pct(v,d){return v.toLocaleString('pt-BR',{minimumFractionDigits:d,maximumFractionDigits:d})+'%';}
function calc(){
  var key=document.getElementById('indice').value;
  var serie=SERIES[key];
  var v=ObsDemo.parseValor(document.getElementById('valor').value);
  var res=document.getElementById('res');
  var venc=new Date(document.getElementById('venc').value+'T12:00:00');
  var pag=new Date(document.getElementById('pag').value+'T12:00:00');
  var multa=parseFloat(document.getElementById('multa').value.replace(',','.'))||0;
  var jurosMes=parseFloat(document.getElementById('juros').value.replace(',','.'))||0;
  var base=document.querySelector('input[name=base]:checked').value;
  if(v===null){res.textContent='Informe o valor original, como 1.000,00 ou 1000.';return;}
  if(isNaN(venc)||isNaN(pag)||pag<=venc){res.textContent='A data do pagamento precisa ser posterior ao vencimento.';return;}
  var porMes={};
  serie.pts.forEach(function(p){porMes[p.ano+'-'+p.mes]=p.v;});
  var ano=venc.getFullYear(), mes=venc.getMonth()+1, fator=1.0, meses=[];
  while(ano<pag.getFullYear()||(ano===pag.getFullYear()&&mes<pag.getMonth()+1)){
    mes++; if(mes===13){ano++;mes=1;}
    var k=ano+'-'+mes;
    if(!(k in porMes)){res.textContent='A série do '+serie.nome+' não tem o mês '+mes+'/'+ano+'. Sem esse dado a conta não é feita, para não inventar número.';return;}
    fator*=1+porMes[k]/100; meses.push(mes+'/'+ano);
  }
  var dias=Math.round((pag-venc)/86400000);
  var corrigido=v*fator;
  var multaV=corrigido*multa/100;
  var baseV=(base==='corrigido')?corrigido:v;
  var jurosV=baseV*(jurosMes/100)/30*dias;
  var total=corrigido+multaV+jurosV;
  // Tabela montada com nós e textContent, sem innerHTML: nome e fonte da
  // série são dados do próprio site e o resto é número formatado, mas o
  // padrão seguro dispensa a análise provar isso.
  res.textContent='';
  var tabela=document.createElement('table');
  var legenda=document.createElement('caption');
  legenda.textContent='Conta do cálculo, parcela por parcela';
  tabela.appendChild(legenda);
  function linha(rotulo,valor){
    var tr=document.createElement('tr');
    var th=document.createElement('th');
    th.scope='row'; th.textContent=rotulo;
    var td=document.createElement('td');
    td.textContent=valor;
    tr.appendChild(th); tr.appendChild(td); tabela.appendChild(tr);
  }
  linha('Valor original',brl(v));
  linha('Correção pelo '+serie.nome+' ('+pct((fator-1)*100,2)+')',brl(corrigido-v));
  linha('Valor corrigido',brl(corrigido));
  linha('Multa de '+pct(multa,2)+' sobre o corrigido',brl(multaV));
  linha('Juros de '+pct(jurosMes,2)+' ao mês por '+dias+' dias, sobre o valor '+base,brl(jurosV));
  res.appendChild(tabela);
  var pTotal=document.createElement('p');
  pTotal.className='res';
  pTotal.appendChild(document.createTextNode('Total a pagar: '));
  var forte=document.createElement('strong');
  forte.textContent=brl(total);
  pTotal.appendChild(forte);
  res.appendChild(pTotal);
  var pMut=document.createElement('p');
  pMut.className='mut';
  pMut.textContent='Fator de correção '+fator.toLocaleString('pt-BR',{minimumFractionDigits:6,maximumFractionDigits:6})
    +(meses.length?' aplicado sobre os meses '+meses.join(', '):' (mesmo mês do vencimento, sem variação aplicada)')
    +'. Fonte do índice: '+serie.fonte+'.';
  res.appendChild(pMut);
}
document.addEventListener('DOMContentLoaded',function(){
  document.getElementById('calc-form').addEventListener('submit',function(ev){ev.preventDefault();calc();});
});
</script>
"""


def build(series: dict) -> str:
    ultimos = [s["pts_raw"][-1]["dt"] for s in series.values() if s["pts_raw"]]
    ref = max(ultimos)
    seguinte = datetime(ref.year + (ref.month == 12), ref.month % 12 + 1, 1)
    title = f"Correção monetária com multa e juros de mora em {mes_ano(seguinte)}"
    if len(title) > 70:
        title = "Correção monetária com multa e juros de mora"
    desc = ("Calcule quanto vale hoje uma dívida vencida: correção pelo IPCA, IGP-M, INPC, IGP-DI, "
            "Selic ou taxa legal, mais multa e juros de mora pro rata die, com a conta aberta "
            "linha a linha e a fonte de cada índice. Gratuito e sem cadastro.")

    perguntas = [
        ("Como calcular correção monetária com multa e juros de mora?",
         "Primeiro o valor original é corrigido pelo índice do contrato ou da decisão, aplicando de forma "
         "composta a variação mensal dos meses posteriores ao vencimento até o pagamento. Sobre o valor "
         "corrigido incide a multa percentual. Os juros de mora são simples: taxa mensal dividida por 30, "
         "vezes os dias de atraso, sobre a base combinada. A calculadora mostra cada parcela separada."),
        ("A multa incide sobre o valor original ou o corrigido?",
         "Nesta calculadora, sobre o valor corrigido, que é a convenção mais comum em contrato e em "
         "cobrança de condomínio. Se o seu contrato diz outra coisa, ajuste o percentual até reproduzir "
         "a cláusula e confira a conta linha a linha."),
        ("Juros de mora de 1% ao mês por 45 dias são quanto?",
         "Juros simples pro rata die: 1% dividido por 30 dias, vezes 45, dá 1,5% sobre a base. Num valor "
         "corrigido de R$ 1.000,00, são R$ 15,00 de juros no período."),
        ("Posso usar a Selic ou a taxa legal como índice de correção?",
         "Pode, as duas estão na calculadora. Só atenção para não contar duas vezes: se a correção já é "
         "pela Selic ou pela taxa legal, que embutem juros, somar juros de mora por cima pode duplicar "
         "o encargo. Confira o que o contrato ou a decisão determina."),
        ("Isso substitui o cálculo do contador ou do advogado?",
         "Não. É uma simulação com hipóteses declaradas na página, feita com índices oficiais. Contrato, "
         "convenção de condomínio e decisão judicial podem definir índice, multa e juros diferentes, "
         "e é essa definição que vale."),
    ]
    crumb, crumb_ld = migalhas([
        ("Observatório de Taxas", f"{BASE_URL}/"),
        ("Correção monetária", f"{BASE_URL}/correcao/"),
        ("Multa e juros de mora", URL),
    ])
    ld = jsonld_script({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebApplication", "name": "Correção monetária com multa e juros de mora",
             "url": URL, "applicationCategory": "FinanceApplication", "operatingSystem": "Web",
             "inLanguage": "pt-BR", "isAccessibleForFree": True,
             "offers": {"@type": "Offer", "price": "0", "priceCurrency": "BRL"},
             "isPartOf": {"@id": WEBSITE_ID}, "breadcrumb": crumb_ld},
            {"@type": "FAQPage", "url": URL, "name": title, "inLanguage": "pt-BR",
             "isPartOf": {"@id": WEBSITE_ID},
             "mainEntity": [
                 {"@type": "Question", "name": q,
                  "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in perguntas]},
        ],
    })

    opts = "".join(f'<option value="{k}">{i["nome"]}</option>' for k, i in INDICES.items() if k in series)
    # Exemplos ancorados no mês mais recente do IPCA, para nunca pedir
    # variação de mês ainda não publicado.
    ultimo = series["ipca"]["pts_raw"][-1]["dt"]
    pag = date(ultimo.year, ultimo.month, 12)
    def meses_antes(n, dia):
        ano, mes = ultimo.year, ultimo.month - n
        while mes <= 0:
            ano, mes = ano - 1, mes + 12
        return date(ano, mes, dia)
    exemplos = (
        exemplo("Exemplo de condomínio atrasado", 850.0, "ipca",
                meses_antes(4, 10), pag, 2.0, 1.0, series)
        + exemplo("Exemplo de boleto atrasado", 1299.90, "inpc",
                  meses_antes(2, 15), pag, 2.0, 1.0, series)
        + exemplo("Exemplo de contrato com multa maior", 20000.0, "igpm",
                  meses_antes(9, 1), pag, 10.0, 1.0, series)
    )
    faq = acordeao_html(perguntas)
    series_js = {
        k: {"nome": INDICES[k]["nome"],
            "fonte": (f"{FONTES[INDICES[k]['codigo']]['nome_completo']}, série {INDICES[k]['codigo']} do SGS do Banco Central"
                      if INDICES[k]['codigo'] in FONTES else
                      f"{INDICES[k]['nome']}, série {INDICES[k]['codigo']} do SGS do Banco Central"),
            "pts": [{"ano": p["dt"].year, "mes": p["dt"].month, "v": p["valor"]}
                    for p in s["pts_raw"]]}
        for k, s in series.items()
    }
    js = JS.replace("__SERIES_JSON__", json.dumps(series_js, ensure_ascii=False))

    html = head(title, desc, URL, ld, crumb) + f"""
<h1>Correção monetária com multa e juros de mora</h1>
<p>Quanto vale hoje uma dívida que venceu meses atrás? Informe o valor, as datas e as
regras do seu contrato. A conta sai aberta, parcela por parcela, com índice oficial e
a hipótese de cada encargo declarada.</p>
<div class="card">
<h2>Calcule o valor atualizado</h2>
<form id="calc-form">
<label for="valor">Valor original (R$)</label>
<input id="valor" type="text" inputmode="decimal" placeholder="1.000,00"/>
<label for="indice">Índice de correção</label>
<select id="indice">{opts}</select>
<div class="grid">
<div><label for="venc">Data do vencimento</label><input id="venc" type="date"/></div>
<div><label for="pag">Data do pagamento</label><input id="pag" type="date"/></div>
</div>
<div class="grid">
<div><label for="multa">Multa (%)</label><input id="multa" type="text" inputmode="decimal" value="2"/></div>
<div><label for="juros">Juros de mora (% ao mês)</label><input id="juros" type="text" inputmode="decimal" value="1"/></div>
</div>
<fieldset style="border:0;padding:0;margin:12px 0 0">
<legend class="mut">Juros calculados sobre</legend>
<label style="display:inline-block;text-transform:none;letter-spacing:0;font-size:.95rem;margin-right:1rem">
<input type="radio" name="base" value="corrigido" checked style="width:auto"/> valor corrigido</label>
<label style="display:inline-block;text-transform:none;letter-spacing:0;font-size:.95rem">
<input type="radio" name="base" value="original" style="width:auto"/> valor original</label>
</fieldset>
<button type="submit">Calcular total</button>
</form>
<div id="res" aria-live="polite"></div>
<p class="mut">Convenção desta calculadora: a correção aplica a variação mensal do índice dos
meses posteriores ao mês do vencimento até o mês do pagamento. A multa incide sobre o valor
corrigido. Os juros são simples, taxa mensal dividida por 30 vezes os dias de atraso.</p>
</div>
{exemplos}
<div class="card">
<h2>A fórmula, sem mistério</h2>
<p>Valor corrigido é o valor original vezes o fator do índice no período. Multa é o valor
corrigido vezes o percentual da multa. Juros são a base escolhida vezes a taxa mensal,
dividida por 30 e multiplicada pelos dias de atraso. O total é a soma do valor corrigido
com a multa e os juros.</p>
<p class="mut">Se a correção for pela Selic ou pela taxa legal, cuidado para não somar juros
de mora por cima sem conferir o contrato, porque esses índices já embutem juros.</p>
</div>
<section class="card faq" aria-labelledby="faq-t"><h2 id="faq-t">Perguntas e respostas</h2>{faq}</section>
<div class="card"><h2>Só precisa corrigir, sem multa nem juros?</h2>
<p class="mut">Use a <a href="{BASE_URL}/correcao/">calculadora de correção monetária</a> entre
datas livres, ou a <a href="{BASE_URL}/reajuste/">calculadora de reajuste</a> para o reajuste
anual fechado de contrato.</p></div>
{js}
""" + FOOTER
    return com_acordeao(html)


def main() -> None:
    series = {}
    for key, info in INDICES.items():
        pts = load_history(info["codigo"])
        if len(pts) >= 2:
            series[key] = {"pts_raw": pts}
    out = DOCS_DIR / SLUG / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(series), encoding="utf-8")
    print(f"Gerada a página de multa e juros com {len(series)} índices.")


if __name__ == "__main__":
    main()
