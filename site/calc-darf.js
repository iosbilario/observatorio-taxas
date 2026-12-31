/* calc-darf.js — DARF em atraso: multa e juros da Lei nº 9.430/1996, art. 61.

   Funções puras, sem acesso ao DOM. As regras vêm de regras/darf-atraso.json
   (servido em /data/regras.json), nunca de constantes soltas aqui: multa de
   mora de 0,33% por dia de atraso, limitada a 20%, e juros pela Selic
   acumulada mensalmente (série 4390 do SGS, a mesma que o site coleta) dos
   meses depois do vencimento até o mês anterior ao do pagamento, mais 1% no
   mês do pagamento. Pagamento no próprio mês do vencimento não tem juros.

   Convenções (travadas pelos testes): dias de atraso contados do primeiro
   dia depois do vencimento até o pagamento; multa e juros calculados sobre
   o valor do tributo e arredondados ao centavo, metade para cima, cada um
   na sua linha. Dinheiro entra e sai em centavos inteiros. Mês sem taxa na
   série 4390 no meio do caminho é recusa com explicação, nunca estimativa:
   a calculadora não inventa Selic que o Banco Central ainda não publicou. */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) module.exports = fabrica(require("./calc-nucleo.js"));
  else raiz.ObsCalcDarf = fabrica(raiz.ObsCalcNucleo);
})(typeof self !== "undefined" ? self : this, function (N) {
  "use strict";

  var VALOR_MAX = 1e14; // centavos
  var MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
               "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
  var RE_DIA = /^(\d{4})-(\d{2})-(\d{2})$/;
  var RE_HIST = /^(\d{2})\/(\d{2})\/(\d{4})$/;

  function partes(s) {
    var m = RE_DIA.exec(s || "");
    if (!m) return null;
    return { ano: +m[1], mes: +m[2], dia: +m[3] };
  }

  function utc(p) { return Date.UTC(p.ano, p.mes - 1, p.dia); }

  function diasEntre(a, b) { return Math.round((utc(b) - utc(a)) / 86400000); }

  function chave(ano, mes) { return ano + "-" + ("0" + mes).slice(-2); }

  function rotuloMes(ano, mes) { return MESES[mes - 1] + " de " + ano; }

  function brData(p) {
    return ("0" + p.dia).slice(-2) + "/" + ("0" + p.mes).slice(-2) + "/" + p.ano;
  }

  /* Índice da série 4390 publicada (lista de {data: "01/MM/AAAA", valor:
     "1,10"}) virando mapa "AAAA-MM" -> taxa percentual do mês. */
  function indiceSelic(historico) {
    var idx = {};
    (historico || []).forEach(function (p) {
      var m = RE_HIST.exec((p && p.data) || "");
      if (!m) return;
      var taxa = parseFloat(p.valor);
      if (isFinite(taxa)) idx[m[3] + "-" + m[2]] = taxa;
    });
    return idx;
  }

  function conferidoEm(regras) {
    var datas = ((regras && regras.versoes) || []).map(function (v) { return (v.fonte || {}).conferido_em || ""; });
    return datas.sort().slice(-1)[0] || "";
  }

  /* Calcula os acréscimos de um DARF vencido. Entrada:
       {valorCentavos, vencimento: "AAAA-MM-DD", pagamento: "AAAA-MM-DD",
        selic: histórico publicado da série 4390 (lista de {data, valor})}
     Saída: resultado com memória de cálculo, ou {erro}. */
  function calcular(regras, entrada) {
    if (!regras || !entrada) return { erro: "Regras de DARF em atraso indisponíveis." };
    var valor = entrada.valorCentavos;
    if (!(Math.floor(valor) === valor && valor > 0 && valor <= VALOR_MAX)) {
      return { erro: "Valor do tributo inválido." };
    }
    if (!N.diaValido(entrada.vencimento)) return { erro: "Data de vencimento inválida." };
    if (!N.diaValido(entrada.pagamento)) return { erro: "Data de pagamento inválida." };
    var venc = partes(entrada.vencimento), pag = partes(entrada.pagamento);

    var pDiaria = N.parametro(regras, entrada.vencimento, "multa_mora_diaria");
    var pTeto = N.parametro(regras, entrada.vencimento, "multa_mora_teto");
    var pMesPag = N.parametro(regras, entrada.vencimento, "juros_mes_pagamento");
    if (!pDiaria || !pTeto || !pMesPag) {
      return { erro: "Sem regra vigente para a data de vencimento informada." };
    }
    var diaria = pDiaria.valor, teto = pTeto.valor, taxaMesPagamento = pMesPag.valor;

    var memoria = [], legislacao = ["Lei nº 9.430/1996, art. 61"];
    var dias = diasEntre(venc, pag);
    if (dias <= 0) {
      memoria.push("Pagamento em " + brData(pag) + ", no vencimento (" + brData(venc) +
        ") ou antes dele: sem dias de atraso, sem multa e sem juros.");
      return {
        valorCentavos: valor, vencimento: entrada.vencimento, pagamento: entrada.pagamento,
        diasAtraso: 0, multaPercentual: 0, multaPercentualBruta: 0, tetoAplicado: false,
        multaCentavos: 0, jurosPercentual: 0, jurosCentavos: 0, jurosMeses: [],
        jurosMesPagamentoPercentual: 0, totalCentavos: valor,
        memoria: memoria, legislacao: legislacao, avisos: avisos(regras),
      };
    }

    memoria.push("Dias de atraso: do dia seguinte ao vencimento (" + brData(venc) + ") até o " +
      "pagamento (" + brData(pag) + ") são " + dias + " dias.");

    var pctBruta = diaria * dias;
    var pctMulta = Math.min(pctBruta, teto);
    var multa = N.centavosDe(N.reais(valor) * pctMulta);
    memoria.push("Multa de mora: " + N.br(diaria * 100, 2) + "% por dia × " + dias + " dias = " +
      N.br(pctBruta * 100, 2) + "%" +
      (pctMulta < pctBruta ? ", limitada ao teto de " + N.br(teto * 100, 0) + "%" : "") +
      " sobre " + N.moeda(valor) + " = " + N.moeda(multa) + ". Lei nº 9.430/1996, art. 61.");

    var jurosMeses = [], somaSelic = 0, jurosPct = 0, mesPagPct = 0;
    var mesmoMes = venc.ano === pag.ano && venc.mes === pag.mes;
    if (mesmoMes) {
      memoria.push("Juros: o pagamento cai no próprio mês do vencimento, e nesse caso não há " +
        "juros. Lei nº 9.430/1996, art. 61.");
    } else {
      var idx = indiceSelic(entrada.selic);
      var chaves = Object.keys(idx).sort();
      var cobertura = chaves.length
        ? " A série publicada cobre de " + chaves[0] + " a " + chaves[chaves.length - 1] + "."
        : "";
      var ano = venc.ano, mes = venc.mes;
      for (;;) {
        mes += 1; if (mes > 12) { mes = 1; ano += 1; }
        if (ano === pag.ano && mes === pag.mes) break;
        var taxa = idx[chave(ano, mes)];
        if (taxa === undefined) {
          return { erro: "A série da Selic mensal (4390 do SGS) não traz " + rotuloMes(ano, mes) +
            ", e sem esse mês a conta ficaria incompleta. Esta calculadora não estima taxa que o " +
            "Banco Central ainda não publicou." + cobertura + " Confira o valor no Sicalc, da Receita Federal." };
        }
        jurosMeses.push({ mes: chave(ano, mes), rotulo: rotuloMes(ano, mes), taxa: taxa });
        somaSelic += taxa;
      }
      mesPagPct = taxaMesPagamento * 100;
      jurosPct = somaSelic + mesPagPct;
      var detalhe = jurosMeses.length === 0
        ? "nenhum mês inteiro entre o vencimento e o pagamento"
        : jurosMeses.length <= 6
          ? jurosMeses.map(function (j) { return j.rotulo + " (" + N.br(j.taxa, 2) + "%)"; }).join(" + ")
          : "Selic acumulada de " + jurosMeses[0].rotulo + " a " +
            jurosMeses[jurosMeses.length - 1].rotulo + " (" + jurosMeses.length + " meses): " +
            N.br(somaSelic, 2) + "%";
      memoria.push("Juros: " + detalhe + " + " + N.br(mesPagPct, 0) +
        "% do mês do pagamento = " + N.br(jurosPct, 2) + "% sobre " + N.moeda(valor) + " = " +
        N.moeda(N.centavosDe(N.reais(valor) * jurosPct / 100)) +
        ". Lei nº 9.430/1996, art. 61. A Selic é a acumulada no mês, série 4390 do SGS (Banco Central).");
    }
    var juros = N.centavosDe(N.reais(valor) * jurosPct / 100);
    var total = valor + multa + juros;
    memoria.push("Total: " + N.moeda(valor) + " + " + N.moeda(multa) + " de multa + " +
      N.moeda(juros) + " de juros = " + N.moeda(total) + ".");

    return {
      valorCentavos: valor, vencimento: entrada.vencimento, pagamento: entrada.pagamento,
      diasAtraso: dias, multaPercentual: pctMulta, multaPercentualBruta: pctBruta,
      tetoAplicado: pctMulta < pctBruta, multaCentavos: multa,
      jurosPercentual: jurosPct, jurosCentavos: juros, jurosMeses: jurosMeses,
      jurosMesPagamentoPercentual: mesPagPct, totalCentavos: total,
      memoria: memoria, legislacao: legislacao, avisos: avisos(regras),
    };
  }

  function avisos(regras) {
    return ["Simulação com as regras citadas, conferidas em " + conferidoEm(regras) +
      ". O cálculo oficial de tributo federal em atraso é o do Sicalc, da Receita Federal: " +
      "confira o valor lá antes de emitir e pagar o DARF."];
  }

  return { indiceSelic: indiceSelic, calcular: calcular };
});

