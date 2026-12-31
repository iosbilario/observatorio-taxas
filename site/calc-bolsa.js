/* calc-bolsa.js — Preço médio e apuração mensal simplificada de ações.

   Funções puras, sem acesso ao DOM. As regras vêm de regras/bolsa.json
   (servido em /data/regras.json), nunca de constantes soltas aqui:
   alíquotas da Lei nº 11.033/2004, art. 2º (15% na operação comum e 20%
   no day trade), isenção do art. 3º, I da mesma lei (vendas de ações no
   mercado à vista até o limite mensal, só na caixa comum), IRRF
   dedo-duro (0,005% nas operações comuns e 1% no day trade) e DARF
   código 6015. Prejuízos compensam só dentro da própria caixa: perda
   comum com ganho comum, perda de day trade só com ganho de day trade,
   no próprio mês ou nos seguintes (página de compensações da Receita).

   Escopo deliberado desta peça: ações no mercado à vista, operação
   comum e day trade, entrada manual. Ficam fora eventos corporativos
   (desdobramentos, bonificações, subscrições), opções e futuros, FII,
   Fiagro, ETF e BDR, e importação de notas. Dinheiro entra e sai em
   centavos inteiros; o preço unitário entra em reais e o valor da
   operação é arredondado ao centavo, metade para cima, antes de somar
   os custos. O custo da posição fica em centavos inteiros e a baixa de
   uma venda arredonda ao centavo, com o resíduo ficando na posição.

   Convenções declaradas: a isenção é testada antes da compensação,
   sobre o total de vendas da caixa comum no mês; ganho isento não
   consome prejuízo acumulado, e prejuízo do mês acumula mesmo em mês
   isento. No day trade, compras e vendas do mês são somadas por ativo;
   compra de day trade não vendida no mês entra na posição comum ao fim
   do mês, pelo custo, sem afetar as vendas comuns do próprio mês. O
   vencimento mostrado é o último dia de semana (segunda a sexta) do mês
   seguinte ao da competência: o vencimento oficial é o último dia útil,
   e feriado nesse dia antecipa para o dia útil anterior. */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) module.exports = fabrica(require("./calc-nucleo.js"));
  else raiz.ObsCalcBolsa = fabrica(raiz.ObsCalcNucleo);
})(typeof self !== "undefined" ? self : this, function (N) {
  "use strict";

  var VALOR_MAX = 1e14; // centavos
  var RE_COMP = /^(\d{4})-(\d{2})$/;
  var RE_ATIVO = /^[A-Z]{4}[0-9]{1,2}$/;
  var MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
               "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

  function conferidoEm(regras) {
    var datas = ((regras && regras.versoes) || []).map(function (v) { return (v.fonte || {}).conferido_em || ""; });
    return datas.sort().slice(-1)[0] || "";
  }

  function naoNegativoCentavos(x) {
    return Math.floor(x) === x && x >= 0 && x <= VALOR_MAX;
  }

  /* Preço unitário pode ter mais de duas casas (lotes fracionados, leilão):
     mostra de duas a quatro casas, sem zeros à direita além da segunda. */
  function precoTxt(x) {
    var s = N.br(x, 4);
    if (s.indexOf(",") >= 0) s = s.replace(/0+$/, "").replace(/,$/, ",00");
    if (s.split(",")[1].length === 1) s += "0";
    return "R$ " + s;
  }

  /* Preço médio unitário da posição. O custo da posição fica em centavos
     inteiros, mas a divisão pela quantidade pode cair abaixo do centavo
     (custo de R$ 50.033,00 em 1.000 ações dá R$ 50,033 por ação), então a
     exibição segue a mesma régua do preço unitário, de duas a quatro
     casas: a memória mostrava R$ 50,03 onde a própria página trata o
     preço como R$ 50,033. É só exibição; o dinheiro do cálculo continua
     em centavos inteiros. */
  function precoMedioTxt(custoCentavos, quantidade) {
    return precoTxt(custoCentavos / (100 * quantidade));
  }

  function validarOperacao(op, i) {
    var rotulo = "Operação " + (i + 1);
    if (!op || (op.tipo !== "compra" && op.tipo !== "venda")) {
      return rotulo + ": tipo deve ser compra ou venda.";
    }
    var ativo = String(op.ativo || "").toUpperCase();
    if (!RE_ATIVO.test(ativo)) {
      return rotulo + ": código do ativo inválido (use o padrão da B3, como PETR4 ou VALE3).";
    }
    if (!(Math.floor(op.quantidade) === op.quantidade && op.quantidade > 0)) {
      return rotulo + ": quantidade deve ser um número inteiro positivo.";
    }
    if (!(isFinite(op.preco) && op.preco > 0)) {
      return rotulo + ": preço unitário inválido.";
    }
    if (!naoNegativoCentavos(op.custosCentavos || 0)) {
      return rotulo + ": custos inválidos.";
    }
    return null;
  }

  function valorOperacaoCentavos(op) {
    return N.centavosDe(op.quantidade * op.preco) + (op.custosCentavos || 0);
  }

  function ultimoDiaUtilEstimado(competencia) {
    var ano = +competencia.slice(0, 4), mes = +competencia.slice(5, 7);
    mes += 1; if (mes > 12) { mes = 1; ano += 1; }
    var d = new Date(Date.UTC(ano, mes, 0));
    while (d.getUTCDay() === 0 || d.getUTCDay() === 6) d.setUTCDate(d.getUTCDate() - 1);
    var iso = d.getUTCFullYear() + "-" + ("0" + (d.getUTCMonth() + 1)).slice(-2) +
      "-" + ("0" + d.getUTCDate()).slice(-2);
    return { data: iso, rotulo: d.getUTCDate() + " de " + MESES[d.getUTCMonth()] + " de " + d.getUTCFullYear() };
  }

  /* Apura o mês. Entrada:
       {competencia: "AAAA-MM",
        operacoes: [{tipo: "compra"|"venda", ativo, quantidade,
                     preco (reais), custosCentavos, dayTrade}],
        prejuizoAcumuladoCentavos: {comum, dayTrade},
        irrfCentavos: {comum, dayTrade}}
     Saída: resultado com memória de cálculo, ou {erro}. */
  function apurar(regras, entrada) {
    if (!regras || !entrada) return { erro: "Regras de bolsa indisponíveis." };
    var m = RE_COMP.exec(entrada.competencia || "");
    if (!m || +m[2] < 1 || +m[2] > 12) return { erro: "Competência inválida (use AAAA-MM)." };
    var competencia = entrada.competencia;
    var dataRef = competencia + "-01";

    var pAliq = N.parametro(regras, dataRef, "aliquotas");
    var pIsencao = N.parametro(regras, dataRef, "isencao_vendas_acoes_mes");
    var pDarf = N.parametro(regras, dataRef, "darf_codigo");
    var pDedo = N.parametro(regras, dataRef, "irrf_dedo_duro");
    if (!pAliq || !pIsencao || !pDarf || !pDedo) {
      return { erro: "Sem regra vigente para a competência informada." };
    }
    var aliqComum = pAliq.valor.comum, aliqDT = pAliq.valor.day_trade;
    var limiteCentavos = N.centavosDe(pIsencao.valor);
    var codigoDarf = String(pDarf.valor);

    var ops = entrada.operacoes || [];
    if (!Array.isArray(ops) || ops.length === 0) {
      return { erro: "Informe ao menos uma operação do mês." };
    }
    for (var i = 0; i < ops.length; i++) {
      var erroOp = validarOperacao(ops[i], i);
      if (erroOp) return { erro: erroOp };
    }
    var prejAnt = entrada.prejuizoAcumuladoCentavos || {};
    var irrfIn = entrada.irrfCentavos || {};
    var prejAntComum = prejAnt.comum || 0, prejAntDT = prejAnt.dayTrade || 0;
    var irrfComumIn = irrfIn.comum || 0, irrfDTIn = irrfIn.dayTrade || 0;
    if (!naoNegativoCentavos(prejAntComum) || !naoNegativoCentavos(prejAntDT) ||
        !naoNegativoCentavos(irrfComumIn) || !naoNegativoCentavos(irrfDTIn)) {
      return { erro: "Prejuízo acumulado e IRRF do mês devem ser valores positivos em centavos." };
    }

    var memoria = [], legislacao = [];
    var posicoes = {};   // ativo -> {quantidade, custoCentavos} (caixa comum)
    var vendas = [];     // detalhe por venda, na ordem informada
    var resultadoComum = 0, totalVendasComum = 0;

    function posicao(ativo) {
      if (!posicoes[ativo]) posicoes[ativo] = { quantidade: 0, custoCentavos: 0 };
      return posicoes[ativo];
    }

    /* Caixa comum, na ordem informada: compra recalcula o preço médio,
       venda não muda o preço médio e baixa o custo proporcional. */
    ops.forEach(function (op) {
      if (op.dayTrade) return;
      var ativo = String(op.ativo).toUpperCase();
      var pos = posicao(ativo);
      if (op.tipo === "compra") {
        var custo = valorOperacaoCentavos(op);
        pos.quantidade += op.quantidade;
        pos.custoCentavos += custo;
        memoria.push("Compra comum de " + op.quantidade + " × " + ativo + " a " +
          precoTxt(op.preco) + (op.custosCentavos ? ", com " + N.moeda(op.custosCentavos) + " de custos" : "") +
          ": custo de " + N.moeda(custo) + ". Posição em " + ativo + ": " + pos.quantidade +
          " ações por " + N.moeda(pos.custoCentavos) + ", preço médio de " +
          precoMedioTxt(pos.custoCentavos, pos.quantidade) + ".");
      } else {
        if (op.quantidade > pos.quantidade) {
          throw { erroBolsa: "Venda comum de " + op.quantidade + " × " + ativo +
            " maior que a posição formada pelas compras informadas (" + pos.quantidade +
            "). Inclua na lista as compras que formaram a posição, inclusive as de meses " +
            "anteriores, como operações comuns, para o preço médio sair certo." };
        }
        var valorVenda = N.centavosDe(op.quantidade * op.preco);
        var baixado = Math.round(pos.custoCentavos * op.quantidade / pos.quantidade);
        var resultado = valorVenda - (op.custosCentavos || 0) - baixado;
        pos.quantidade -= op.quantidade;
        pos.custoCentavos -= baixado;
        totalVendasComum += valorVenda;
        resultadoComum += resultado;
        vendas.push({ ativo: ativo, caixa: "comum", quantidade: op.quantidade,
                      valorCentavos: valorVenda, custosCentavos: op.custosCentavos || 0,
                      custoBaixadoCentavos: baixado, resultadoCentavos: resultado });
        memoria.push("Venda comum de " + op.quantidade + " × " + ativo + " a " +
          precoTxt(op.preco) + (op.custosCentavos ? ", com " + N.moeda(op.custosCentavos) + " de custos" : "") +
          ": " + N.moeda(valorVenda) + " − custos − custo médio de " + N.moeda(baixado) +
          " = " + (resultado < 0 ? "prejuízo" : "ganho") + " de " + N.moeda(Math.abs(resultado)) + ".");
      }
    });

    /* Day trade: soma de compras e de vendas do mês por ativo. Na compra,
       o valor guardado é o custo (preço mais custos); na venda, o bruto e
       os custos ficam separados, como na caixa comum. */
    var dtCompra = {}, dtVenda = {};
    ops.forEach(function (op) {
      if (!op.dayTrade) return;
      var ativo = String(op.ativo).toUpperCase();
      if (op.tipo === "compra") {
        if (!dtCompra[ativo]) dtCompra[ativo] = { quantidade: 0, valorCentavos: 0 };
        dtCompra[ativo].quantidade += op.quantidade;
        dtCompra[ativo].valorCentavos += valorOperacaoCentavos(op);
      } else {
        if (!dtVenda[ativo]) dtVenda[ativo] = { quantidade: 0, valorCentavos: 0, custosCentavos: 0 };
        dtVenda[ativo].quantidade += op.quantidade;
        dtVenda[ativo].valorCentavos += N.centavosDe(op.quantidade * op.preco);
        dtVenda[ativo].custosCentavos += op.custosCentavos || 0;
      }
    });
    var resultadoDT = 0;
    Object.keys(dtVenda).sort().forEach(function (ativo) {
      var c = dtCompra[ativo] || { quantidade: 0, valorCentavos: 0 };
      var v = dtVenda[ativo];
      if (v.quantidade > c.quantidade) {
        throw { erroBolsa: "Venda day trade de " + v.quantidade + " × " + ativo +
          " maior que as compras day trade do ativo no mês (" + c.quantidade +
          "). Venda a descoberto fica fora desta apuração simplificada." };
      }
    });
    Object.keys(dtCompra).sort().forEach(function (ativo) {
      var c = dtCompra[ativo];
      var v = dtVenda[ativo] || { quantidade: 0, valorCentavos: 0, custosCentavos: 0 };
      var baixado = v.quantidade ? Math.round(c.valorCentavos * v.quantidade / c.quantidade) : 0;
      if (v.quantidade) {
        var resultado = v.valorCentavos - v.custosCentavos - baixado;
        resultadoDT += resultado;
        vendas.push({ ativo: ativo, caixa: "day_trade", quantidade: v.quantidade,
                      valorCentavos: v.valorCentavos, custosCentavos: v.custosCentavos,
                      custoBaixadoCentavos: baixado, resultadoCentavos: resultado });
        memoria.push("Day trade em " + ativo + ": vendas de " + v.quantidade + " por " +
          N.moeda(v.valorCentavos) + " − " + N.moeda(v.custosCentavos) + " de custos − custo " +
          "das compras de " + N.moeda(baixado) + " = " + (resultado < 0 ? "prejuízo" : "ganho") +
          " de " + N.moeda(Math.abs(resultado)) + ". No day trade, a conta soma as compras e " +
          "as vendas do mês por ativo.");
      }
      var sobraQtd = c.quantidade - v.quantidade;
      if (sobraQtd > 0) {
        var sobraCusto = c.valorCentavos - baixado;
        var pos = posicao(ativo);
        pos.quantidade += sobraQtd;
        pos.custoCentavos += sobraCusto;
        memoria.push("Compra day trade de " + sobraQtd + " × " + ativo + " não vendida no mês " +
          "entra na posição comum ao fim do mês, por " + N.moeda(sobraCusto) +
          ", sem afetar as vendas comuns do próprio mês.");
      }
    });

    /* Dedo-duro estimado, só como referência para conferir o informado:
       0,005% sobre as alienações comuns (dispensado quando o total do
       mês não passa de R$ 1,00) e 1% sobre o resultado positivo do
       day trade. */
    var dedoComum = N.centavosDe(N.reais(totalVendasComum) * pDedo.valor.comum);
    if (dedoComum <= 100) dedoComum = 0;
    var dedoDT = resultadoDT > 0 ? N.centavosDe(N.reais(resultadoDT) * pDedo.valor.day_trade) : 0;

    /* Apuração da caixa comum, com a isenção antes da compensação. */
    var isencaoAplicada = totalVendasComum <= limiteCentavos && totalVendasComum > 0;
    var apComum = { resultadoCentavos: resultadoComum, prejuizoAnteriorCentavos: prejAntComum,
                    prejuizoUsadoCentavos: 0, baseCentavos: 0, aliquota: aliqComum,
                    impostoCentavos: 0, irrfCentavos: irrfComumIn, devidoCentavos: 0,
                    irrfCreditoCentavos: 0, prejuizoRestanteCentavos: prejAntComum, isento: false };
    if (resultadoComum < 0) {
      apComum.prejuizoRestanteCentavos = prejAntComum - resultadoComum;
      memoria.push("Caixa comum: prejuízo do mês de " + N.moeda(-resultadoComum) +
        " soma ao acumulado, que vai a " + N.moeda(apComum.prejuizoRestanteCentavos) +
        " para os meses seguintes.");
    } else if (resultadoComum > 0 && isencaoAplicada) {
      apComum.isento = true;
      memoria.push("Caixa comum: vendas de ações no mês de " + N.moeda(totalVendasComum) +
        ", até o limite de " + N.moeda(limiteCentavos) + ": ganho de " + N.moeda(resultadoComum) +
        " isento, sem consumir o prejuízo acumulado. Lei nº 11.033/2004, art. 3º, I.");
    } else if (resultadoComum > 0) {
      apComum.prejuizoUsadoCentavos = Math.min(prejAntComum, resultadoComum);
      apComum.baseCentavos = resultadoComum - apComum.prejuizoUsadoCentavos;
      apComum.impostoCentavos = N.centavosDe(N.reais(apComum.baseCentavos) * aliqComum);
      apComum.devidoCentavos = Math.max(apComum.impostoCentavos - irrfComumIn, 0);
      apComum.irrfCreditoCentavos = Math.max(irrfComumIn - apComum.impostoCentavos, 0);
      apComum.prejuizoRestanteCentavos = prejAntComum - apComum.prejuizoUsadoCentavos;
      memoria.push("Caixa comum: vendas de " + N.moeda(totalVendasComum) +
        (totalVendasComum > limiteCentavos
          ? ", acima do limite de " + N.moeda(limiteCentavos) + ", sem isenção"
          : "") +
        ". Ganho de " + N.moeda(resultadoComum) +
        (apComum.prejuizoUsadoCentavos
          ? " − prejuízo acumulado usado de " + N.moeda(apComum.prejuizoUsadoCentavos)
          : "") +
        " = base de " + N.moeda(apComum.baseCentavos) + ". Imposto de " +
        N.br(aliqComum * 100, 0) + "%: " + N.moeda(apComum.impostoCentavos) +
        ", menos o IRRF informado de " + N.moeda(irrfComumIn) + ": " +
        N.moeda(apComum.devidoCentavos) + " a recolher. Lei nº 11.033/2004, art. 2º.");
      if (apComum.irrfCreditoCentavos > 0) {
        memoria.push("IRRF comum maior que o imposto do mês: o crédito de " +
          N.moeda(apComum.irrfCreditoCentavos) + " pode ser compensado nos meses seguintes " +
          "do mesmo ano e na declaração anual.");
      }
    } else {
      memoria.push("Caixa comum: sem ganho nem prejuízo no mês" +
        (totalVendasComum ? " (vendas de " + N.moeda(totalVendasComum) + ")" : "") +
        "; o prejuízo acumulado de " + N.moeda(prejAntComum) + " segue para os meses seguintes.");
    }

    /* Apuração da caixa de day trade, sem isenção e sem misturar caixas. */
    var apDT = { resultadoCentavos: resultadoDT, prejuizoAnteriorCentavos: prejAntDT,
                 prejuizoUsadoCentavos: 0, baseCentavos: 0, aliquota: aliqDT,
                 impostoCentavos: 0, irrfCentavos: irrfDTIn, devidoCentavos: 0,
                 irrfCreditoCentavos: 0, prejuizoRestanteCentavos: prejAntDT, isento: false };
    if (resultadoDT < 0) {
      apDT.prejuizoRestanteCentavos = prejAntDT - resultadoDT;
      memoria.push("Day trade: prejuízo do mês de " + N.moeda(-resultadoDT) +
        " soma ao acumulado da caixa, que vai a " + N.moeda(apDT.prejuizoRestanteCentavos) +
        ". Prejuízo de day trade só compensa ganho de day trade.");
    } else if (resultadoDT > 0) {
      apDT.prejuizoUsadoCentavos = Math.min(prejAntDT, resultadoDT);
      apDT.baseCentavos = resultadoDT - apDT.prejuizoUsadoCentavos;
      apDT.impostoCentavos = N.centavosDe(N.reais(apDT.baseCentavos) * aliqDT);
      apDT.devidoCentavos = Math.max(apDT.impostoCentavos - irrfDTIn, 0);
      apDT.irrfCreditoCentavos = Math.max(irrfDTIn - apDT.impostoCentavos, 0);
      apDT.prejuizoRestanteCentavos = prejAntDT - apDT.prejuizoUsadoCentavos;
      memoria.push("Day trade: ganho de " + N.moeda(resultadoDT) +
        (apDT.prejuizoUsadoCentavos
          ? " − prejuízo acumulado da caixa usado de " + N.moeda(apDT.prejuizoUsadoCentavos)
          : "") +
        " = base de " + N.moeda(apDT.baseCentavos) + ". Imposto de " + N.br(aliqDT * 100, 0) +
        "%: " + N.moeda(apDT.impostoCentavos) + ", menos o IRRF informado de " +
        N.moeda(irrfDTIn) + ": " + N.moeda(apDT.devidoCentavos) +
        " a recolher. A caixa comum não compensa day trade, e day trade não usa a isenção " +
        "de vendas. Lei nº 11.033/2004, art. 2º.");
      if (apDT.irrfCreditoCentavos > 0) {
        memoria.push("IRRF de day trade maior que o imposto do mês: o crédito de " +
          N.moeda(apDT.irrfCreditoCentavos) + " só pode ser compensado até dezembro do " +
          "mesmo ano, segundo a Receita.");
      }
    } else if (prejAntDT > 0 || irrfDTIn > 0) {
      memoria.push("Day trade: sem ganho nem prejuízo no mês; o prejuízo acumulado da caixa " +
        "de " + N.moeda(prejAntDT) + " segue para os meses seguintes.");
    }

    var darf = apComum.devidoCentavos + apDT.devidoCentavos;
    var venc = ultimoDiaUtilEstimado(competencia);
    if (darf > 0) {
      memoria.push("DARF código " + codigoDarf + " de " + N.moeda(darf) +
        ", com vencimento no último dia útil do mês seguinte: " + venc.rotulo +
        " pela contagem de dias de semana, sem o calendário de feriados (se cair em feriado, " +
        "vale o dia útil anterior).");
    } else {
      memoria.push("Sem DARF no mês: o total a recolher é " + N.moeda(0) + ".");
    }

    legislacao.push("Lei nº 11.033/2004, art. 2º (alíquotas de 15% e 20%)");
    if (apComum.isento) legislacao.push("Lei nº 11.033/2004, art. 3º, I (isenção de vendas de ações até o limite mensal)");

    var posSaida = {};
    Object.keys(posicoes).sort().forEach(function (ativo) {
      var pos = posicoes[ativo];
      if (pos.quantidade > 0) {
        posSaida[ativo] = { quantidade: pos.quantidade, custoCentavos: pos.custoCentavos,
                            precoMedioCentavos: Math.round(pos.custoCentavos / pos.quantidade) };
      }
    });

    return {
      competencia: competencia,
      posicoes: posSaida,
      vendas: vendas,
      resultadoMesCentavos: { comum: resultadoComum, dayTrade: resultadoDT },
      totalVendasAcoesCentavos: totalVendasComum,
      isencao: { aplicada: apComum.isento, limiteCentavos: limiteCentavos },
      apuracao: { comum: apComum, dayTrade: apDT },
      irrfEstimadoCentavos: { comum: dedoComum, dayTrade: dedoDT },
      darf: { codigo: codigoDarf, valorCentavos: darf,
              vencimento: venc.data, vencimentoRotulo: venc.rotulo },
      memoria: memoria, legislacao: legislacao, avisos: avisos(regras),
    };
  }

  function apurarSeguro(regras, entrada) {
    try {
      return apurar(regras, entrada);
    } catch (e) {
      if (e && e.erroBolsa) return { erro: e.erroBolsa };
      throw e;
    }
  }

  function numeroLista(s) {
    var limpo = String(s || "").trim().replace(/\./g, "").replace(",", ".");
    if (!/^\d+(\.\d+)?$/.test(limpo)) return null;
    var v = parseFloat(limpo);
    return isFinite(v) ? v : null;
  }

  /* Lê uma lista colada, uma operação por linha:
       tipo ativo quantidade preço custos [dt]
     Tipo é compra ou venda (c e v valem), os separadores são espaços,
     tabulações ou ponto e vírgula, os números aceitam o formato
     brasileiro (1.234,56), os custos são opcionais e o marcador dt no
     fim da linha marca day trade. Devolve {operacoes} ou {erro}. */
  function interpretarLista(texto) {
    var operacoes = [];
    var linhas = String(texto || "").split(/\r?\n/);
    for (var i = 0; i < linhas.length; i++) {
      var linha = linhas[i].trim();
      if (!linha) continue;
      var rotulo = "Linha " + (i + 1);
      var partes = linha.split(/[\s;]+/).filter(Boolean);
      var dayTrade = false;
      partes = partes.filter(function (p) {
        var u = p.toLowerCase();
        if (u === "dt" || u === "daytrade" || u === "day-trade" || u === "day") {
          dayTrade = true;
          return false;
        }
        return true;
      });
      if (partes.length < 4 || partes.length > 5) {
        return { erro: rotulo + ": use o formato tipo, ativo, quantidade, preço e custos " +
          "(opcional), como em: compra PETR4 100 38,50 5,00." };
      }
      var t = partes[0].toLowerCase();
      var tipo = t === "c" || t === "compra" ? "compra" : t === "v" || t === "venda" ? "venda" : null;
      if (!tipo) return { erro: rotulo + ": o tipo deve ser compra ou venda." };
      var ativo = partes[1].toUpperCase();
      if (!RE_ATIVO.test(ativo)) {
        return { erro: rotulo + ": código do ativo inválido (padrão da B3, como PETR4)." };
      }
      var qtd = numeroLista(partes[2]);
      if (qtd === null || Math.floor(qtd) !== qtd || qtd <= 0) {
        return { erro: rotulo + ": quantidade deve ser um número inteiro positivo." };
      }
      var preco = numeroLista(partes[3]);
      if (preco === null || preco <= 0) return { erro: rotulo + ": preço inválido." };
      var custos = 0;
      if (partes.length === 5) {
        var c = numeroLista(partes[4]);
        if (c === null) return { erro: rotulo + ": custos inválidos." };
        custos = N.centavosDe(c);
      }
      operacoes.push({ tipo: tipo, ativo: ativo, quantidade: qtd, preco: preco,
                       custosCentavos: custos, dayTrade: dayTrade });
    }
    if (!operacoes.length) return { erro: "Nenhuma operação na lista colada." };
    return { operacoes: operacoes };
  }

  function avisos(regras) {
    return ["Simulação com as regras citadas, conferidas em " + conferidoEm(regras) +
      ". A apuração oficial de renda variável é o ReVar, da Receita Federal com a B3: " +
      "confira o resultado lá.",
      "Fora desta apuração simplificada: eventos corporativos (desdobramentos, bonificações " +
      "e subscrições), opções e futuros, FII, Fiagro, ETF e BDR, e venda a descoberto. " +
      "Operações desses tipos mudam a conta e pedem a apuração oficial."];
  }

  return { apurar: apurarSeguro, interpretarLista: interpretarLista, precoMedioTxt: precoMedioTxt };
});
