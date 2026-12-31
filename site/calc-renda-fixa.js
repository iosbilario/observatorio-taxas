/* calc-renda-fixa.js — Comparador de renda fixa (CDB, Tesouro Direto, LCI e LCA).

   Funções puras, sem acesso ao DOM. As regras vêm de regras/renda-fixa.json
   (servido em /data/regras.json), nunca de constantes soltas aqui: tabela
   regressiva de IR e tabela de IOF (CDB e Tesouro), regime de LCI e LCA pela
   data de emissão e integralização (isento até 31/12/2026; IRRF de 5% nas
   emissões novas, Lei 15.588/2026) e custódia da B3 no Tesouro Direto.

   Convenções (travadas pelos testes): rendimento bruto arredondado ao
   centavo, metade para cima, antes dos impostos; IOF sobre o rendimento
   arredondado; IR sobre o rendimento menos o IOF, também arredondado.
   Dinheiro entra e sai em centavos inteiros. */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) module.exports = fabrica(require("./calc-nucleo.js"));
  else raiz.ObsCalcRendaFixa = fabrica(raiz.ObsCalcNucleo);
})(typeof self !== "undefined" ? self : this, function (N) {
  "use strict";

  var PRODUTOS = ["cdb", "tesouro", "lci", "lca"];
  var NOMES = { cdb: "CDB", tesouro: "Tesouro Direto prefixado", lci: "LCI", lca: "LCA" };
  var VALOR_MAX = 1e14; // centavos

  function faixasIR(regras, dataFato) {
    var p = N.parametro(regras, dataFato, "ir_rendimento_faixas");
    return p ? p.valor : null;
  }

  function aliquotaIR(regras, dataFato, dias) {
    var faixas = faixasIR(regras, dataFato);
    if (!faixas) return null;
    for (var i = 0; i < faixas.length; i++) {
      if (faixas[i].ate_dias === null || dias <= faixas[i].ate_dias) return faixas[i].aliquota;
    }
    return null;
  }

  function percentualIOF(regras, dataFato, dias) {
    var p = N.parametro(regras, dataFato, "iof_rendimento_percentuais");
    if (!p) return null;
    if (dias < 1 || dias >= p.valor.length) return 0;
    return p.valor[dias];
  }

  /* Regime de LCI e LCA: a data que decide é a de emissão e integralização.
     Até 31/12/2026, isento. A partir de 01/01/2027, IRRF da regra vigente. */
  function regimeLetras(regras, dataEmissao) {
    var corte = null, irrf = 0, versao = null;
    var vs = (regras && regras.versoes) || [];
    for (var i = 0; i < vs.length; i++) {
      var p = vs[i].parametros || {};
      if (p.lci_lca_cri_cra_lig) {
        corte = p.lci_lca_cri_cra_lig.isentos_se_emitidos_ate;
        irrf = p.lci_lca_cri_cra_lig.irrf;
        versao = vs[i];
      }
    }
    if (corte && dataEmissao <= corte) {
      return { isento: true, aliquota: 0, versao: versao, motivo: "emitida e integralizada até " + corte };
    }
    if (corte) return { isento: false, aliquota: irrf, versao: versao, motivo: "emitida e integralizada a partir de 2027" };
    return { isento: true, aliquota: 0, versao: null, motivo: "regra anterior à Lei 15.588/2026" };
  }

  function custodiaTesouro(regras, dataFato, valorCentavos, dias) {
    var p = N.parametro(regras, dataFato, "tesouro_custodia_b3");
    if (!p) return null;
    return N.centavosDe(N.reais(valorCentavos) * p.valor.aliquota_anual * dias / 365);
  }

  /* Taxa anual efetiva a partir da entrada: ou taxa prefixada anual, ou
     percentual do CDI com o CDI anual de referência informado. No segundo
     caso, o percentual é aplicado ao fator do CDI no período, a mesma
     leitura do caso de equivalência do plano. */
  function taxaAnualDe(entrada) {
    if (typeof entrada.taxaAnual === "number") return entrada.taxaAnual;
    if (typeof entrada.percentualCDI === "number" && typeof entrada.cdiAnual === "number") {
      return Math.pow(1 + entrada.cdiAnual, entrada.percentualCDI / 100) - 1;
    }
    return null;
  }

  /* Compara um produto. Entrada:
       {produto, valorCentavos, dias, taxaAnual | percentualCDI+cdiAnual,
        dataAplicacao, dataEmissao (lci/lca), inflacaoPeriodo (decimal, opcional)}
     Saída: resultado com memória de cálculo, ou {erro}. */
  function comparar(regras, entrada) {
    if (!regras || !entrada) return { erro: "Regras de renda fixa indisponíveis." };
    var produto = entrada.produto;
    if (PRODUTOS.indexOf(produto) < 0) return { erro: "Produto não atendido por esta calculadora." };
    var valor = entrada.valorCentavos;
    if (!(Math.floor(valor) === valor && valor > 0 && valor <= VALOR_MAX)) {
      return { erro: "Valor inicial inválido." };
    }
    var dias = entrada.dias;
    if (!(Math.floor(dias) === dias && dias >= 1 && dias <= 36500)) return { erro: "Prazo inválido." };
    if (!N.diaValido(entrada.dataAplicacao)) return { erro: "Data de aplicação inválida." };
    var taxa = taxaAnualDe(entrada);
    if (taxa === null || !(taxa > -1 && taxa <= 10)) return { erro: "Taxa inválida." };

    var memoria = [], legislacao = [];
    var bruto = N.centavosDe(N.reais(valor) * (Math.pow(1 + taxa, dias / 365) - 1));
    memoria.push("Rendimento bruto: " + N.moeda(valor) + " a " + N.br(taxa * 100, 4) + "% ao ano por " +
      dias + " dias = " + N.moeda(bruto) + " (fator (1 + taxa) ^ (dias / 365), arredondado ao centavo).");

    var iof = 0, ir = 0, custodia = 0, aliqIR = 0, aliqIOF = 0, regime = null;
    if (produto === "cdb" || produto === "tesouro") {
      aliqIOF = percentualIOF(regras, entrada.dataAplicacao, dias);
      aliqIR = aliquotaIR(regras, entrada.dataAplicacao, dias);
      if (aliqIOF === null || aliqIR === null) {
        return { erro: "Sem regra vigente para a data de aplicação informada." };
      }
      if (bruto > 0) {
        iof = N.centavosDe(N.reais(bruto) * aliqIOF / 100);
        ir = N.centavosDe(N.reais(bruto - iof) * aliqIR);
      }
      memoria.push("IOF de " + N.br(aliqIOF, 0) + "% sobre o rendimento (resgate em " + dias +
        " dias): " + N.moeda(iof) + ". Decreto nº 6.306/2007, art. 32 e Anexo.");
      memoria.push("IR de " + N.br(aliqIR * 100, 1) + "% sobre o rendimento menos o IOF (" +
        N.moeda(bruto - iof) + "): " + N.moeda(ir) + ". Lei nº 11.033/2004, art. 1º.");
      legislacao.push("Lei nº 11.033/2004, art. 1º", "Decreto nº 6.306/2007, art. 32 e Anexo");
      if (produto === "tesouro") {
        custodia = custodiaTesouro(regras, entrada.dataAplicacao, valor, dias);
        if (custodia === null) return { erro: "Sem a tarifa de custódia da B3 nas regras." };
        memoria.push("Custódia da B3 de 0,20% ao ano, aproximada de forma proporcional sobre o valor " +
          "aplicado por " + dias + " dias: " + N.moeda(custodia) + ". É tarifa, não imposto, e não entra na base do IR.");
        legislacao.push("Taxa de custódia da B3 (Tesouro Direto)");
      }
    } else {
      if (!N.diaValido(entrada.dataEmissao)) {
        return { erro: "Informe a data de emissão e integralização do título: é ela que decide o regime." };
      }
      regime = regimeLetras(regras, entrada.dataEmissao);
      aliqIR = regime.aliquota;
      if (bruto > 0 && aliqIR > 0) ir = N.centavosDe(N.reais(bruto) * aliqIR);
      if (regime.isento) {
        memoria.push("LCI/LCA " + regime.motivo + ": sem IRRF sobre o rendimento. Lei nº 15.588/2026, art. 38.");
      } else {
        memoria.push("LCI/LCA " + regime.motivo + ": IRRF de " + N.br(aliqIR * 100, 0) +
          "% sobre o rendimento: " + N.moeda(ir) + ". Lei nº 15.588/2026, art. 36.");
      }
      legislacao.push("Lei nº 15.588/2026, arts. 36 e 38");
    }

    var liquido = valor + bruto - iof - ir - custodia;
    var rendLiquido = liquido - valor;
    var saida = {
      produto: produto, nome: NOMES[produto], valorCentavos: valor, dias: dias, taxaAnual: taxa,
      rendimentoBrutoCentavos: bruto, iofCentavos: iof, irCentavos: ir, custodiaCentavos: custodia,
      valorLiquidoCentavos: liquido, rendimentoLiquidoCentavos: rendLiquido,
      aliquotaIR: aliqIR, aliquotaIOF: aliqIOF, isento: produto === "lci" || produto === "lca" ? regime.isento : false,
      memoria: memoria, legislacao: legislacao,
      avisos: ["Simulação com as regras citadas, conferidas em " + conferidoEm(regras) +
        ". Não é consultoria fiscal nem recomendação de investimento."],
    };
    if (typeof entrada.inflacaoPeriodo === "number" && entrada.inflacaoPeriodo > -1) {
      var nominal = rendLiquido / valor;
      var real = (1 + nominal) / (1 + entrada.inflacaoPeriodo) - 1;
      saida.rentabilidadeReal = real;
      saida.memoria.push("Rentabilidade real: (1 + " + N.br(nominal * 100, 4) + "%) / (1 + " +
        N.br(entrada.inflacaoPeriodo * 100, 4) + "% de inflação no período) - 1 = " + N.br(real * 100, 4) + "%.");
    }
    return saida;
  }

  function conferidoEm(regras) {
    var datas = ((regras && regras.versoes) || []).map(function (v) { return (v.fonte || {}).conferido_em || ""; });
    return datas.sort().slice(-1)[0] || "";
  }

  /* Quanto um CDB precisa render (taxa anual) para empatar com a taxa de
     um título isento no mesmo prazo: taxa / (1 - alíquota do prazo). */
  function taxaCDBEquivalente(regras, dataFato, taxaIsenta, dias) {
    var a = aliquotaIR(regras, dataFato, dias);
    if (a === null) return null;
    return taxaIsenta / (1 - a);
  }

  /* O mesmo em percentual do CDI: pct / (1 - alíquota do prazo). */
  function percentualCDIEquivalente(regras, dataFato, percentualIsento, dias) {
    var a = aliquotaIR(regras, dataFato, dias);
    if (a === null) return null;
    return percentualIsento / (1 - a);
  }

  return {
    PRODUTOS: PRODUTOS, NOMES: NOMES,
    aliquotaIR: aliquotaIR, percentualIOF: percentualIOF, regimeLetras: regimeLetras,
    custodiaTesouro: custodiaTesouro, comparar: comparar,
    taxaCDBEquivalente: taxaCDBEquivalente, percentualCDIEquivalente: percentualCDIEquivalente,
  };
});
