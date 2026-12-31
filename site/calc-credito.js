/* calc-credito.js — Empréstimos e financiamentos: Price, SAC, IOF e CET.

   Funções puras, sem acesso ao DOM. As regras vêm de regras/credito.json
   (servido em /data/regras.json), nunca de constantes soltas aqui: IOF do
   crédito à pessoa física do Decreto nº 6.306/2007, art. 7º, I, "b",
   item 2 (0,0082% ao dia sobre o principal de cada parcela, pelos dias da
   liberação ao vencimento, com teto de 365 dias por parcela do § 1º) e
   § 15 (adicional de 0,38%), e CET pela fórmula do art. 4º da Resolução
   CMN nº 4.881/2020, resolvido por bisseção.

   Convenções (travadas pelos testes, casos T11 a T16 do plano):
   - Juros do mês sobre o saldo, arredondados ao centavo (metade para
     cima); a amortização é a parcela menos os juros; a última parcela
     quita o saldo restante com os juros do mês.
   - O IOF é apurado sobre o cronograma de amortização do valor
     solicitado (sem o próprio IOF), com a parte diária somada em
     precisão cheia e arredondada ao centavo só no total. Financiado, o
     IOF soma ao saldo inicial e rende juros junto, sem novo IOF sobre o
     IOF; descontado, ele reduz o valor líquido liberado, que é o FC0
     do CET.
   - Carência: com pagamento de juros, a parcela da carência é só os
     juros do mês e o saldo não muda; com capitalização, não há
     pagamento e os juros somam ao saldo mês a mês.
   - Dinheiro entra e sai em centavos inteiros. */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) module.exports = fabrica(require("./calc-nucleo.js"));
  else raiz.ObsCalcCredito = fabrica(raiz.ObsCalcNucleo);
})(typeof self !== "undefined" ? self : this, function (N) {
  "use strict";

  var VALOR_MAX = 1e14; // centavos
  var TAXA_MAX = 1; // 100% ao mês
  var PARCELAS_MAX = 420;
  var CARENCIA_MAX = 60;
  var MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho",
               "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
  var RE_DIA = /^(\d{4})-(\d{2})-(\d{2})$/;

  function partes(s) {
    var m = RE_DIA.exec(s || "");
    if (!m) return null;
    return { ano: +m[1], mes: +m[2], dia: +m[3] };
  }

  function ultimoDia(ano, mes) { return new Date(Date.UTC(ano, mes, 0)).getUTCDate(); }

  function somarMeses(p, k) {
    var total = p.ano * 12 + (p.mes - 1) + k;
    var ano = Math.floor(total / 12), mes = total % 12 + 1;
    return { ano: ano, mes: mes, dia: Math.min(p.dia, ultimoDia(ano, mes)) };
  }

  function iso(p) {
    return p.ano + "-" + ("0" + p.mes).slice(-2) + "-" + ("0" + p.dia).slice(-2);
  }

  function brData(p) {
    return ("0" + p.dia).slice(-2) + "/" + ("0" + p.mes).slice(-2) + "/" + p.ano;
  }

  function diasEntre(a, b) {
    return Math.round((Date.UTC(b.ano, b.mes - 1, b.dia) - Date.UTC(a.ano, a.mes - 1, a.dia)) / 86400000);
  }

  function conferidoEm(regras) {
    var datas = ((regras && regras.versoes) || []).map(function (v) { return (v.fonte || {}).conferido_em || ""; });
    return datas.sort().slice(-1)[0] || "";
  }

  function taxaAnualDeMensal(i) { return Math.pow(1 + i, 12) - 1; }
  function taxaMensalDeAnual(ia) { return Math.pow(1 + ia, 1 / 12) - 1; }

  /* Cronograma completo (carência + amortização) sobre um saldo inicial.
     Devolve {linhas, parcelaPriceCent, amortSacCent} ou null quando a
     parcela não cobre os juros do mês. Cada linha: {tipo, data, dias,
     jurosCent, amortCent, parcelaCent, saldoCent}. */
  function montarCronograma(saldoInicial, taxa, n, sistema, carenciaMeses, carenciaModo, lib) {
    var linhas = [], saldo = saldoInicial, g;
    for (g = 1; g <= carenciaMeses; g++) {
      var jurosC = N.centavosDe(N.reais(saldo) * taxa);
      var dataC = somarMeses(lib, g);
      if (carenciaModo === "capitaliza") {
        saldo += jurosC;
        linhas.push({ tipo: "carencia", data: iso(dataC), dias: diasEntre(lib, dataC),
                      jurosCent: jurosC, amortCent: 0, parcelaCent: 0, saldoCent: saldo });
      } else {
        linhas.push({ tipo: "carencia", data: iso(dataC), dias: diasEntre(lib, dataC),
                      jurosCent: jurosC, amortCent: 0, parcelaCent: jurosC, saldoCent: saldo });
      }
    }
    var parcelaPrice = null, amortSac = null;
    if (sistema === "price") {
      parcelaPrice = taxa === 0
        ? N.centavosDe(N.reais(saldo) / n)
        : N.centavosDe(N.reais(saldo) * taxa / (1 - Math.pow(1 + taxa, -n)));
    } else {
      amortSac = N.centavosDe(N.reais(saldo) / n);
    }
    for (var k = 1; k <= n; k++) {
      var juros = N.centavosDe(N.reais(saldo) * taxa);
      var amort, parc;
      if (k === n) { amort = saldo; parc = saldo + juros; }
      else if (sistema === "price") { parc = parcelaPrice; amort = parc - juros; }
      else { amort = amortSac; parc = amort + juros; }
      if (amort <= 0) return null;
      saldo -= amort;
      var data = somarMeses(lib, carenciaMeses + k);
      linhas.push({ tipo: "parcela", data: iso(data), dias: diasEntre(lib, data),
                    jurosCent: juros, amortCent: amort, parcelaCent: parc, saldoCent: saldo });
    }
    return { linhas: linhas, parcelaPriceCent: parcelaPrice, amortSacCent: amortSac };
  }

  /* CET: a taxa anual que iguala o FC0 ao valor presente dos fluxos,
     com os intervalos em dias corridos sobre 365 (Resolução CMN
     nº 4.881/2020, art. 4º). Bisseção: o valor presente cai quando a
     taxa sobe. */
  function resolverCet(fc0Cent, fluxos) {
    var alvo = N.reais(fc0Cent);
    function npv(r) {
      var s = 0;
      for (var i = 0; i < fluxos.length; i++) {
        s += N.reais(fluxos[i].valorCent) / Math.pow(1 + r, fluxos[i].dias / 365);
      }
      return s;
    }
    var lo = -0.999999, hi = 1;
    while (npv(hi) > alvo && hi < 1e12) hi *= 2;
    for (var it = 0; it < 200; it++) {
      var mid = (lo + hi) / 2;
      if (npv(mid) > alvo) lo = mid; else hi = mid;
    }
    return (lo + hi) / 2;
  }

  function validarBase(entrada) {
    var valor = entrada.valorCentavos;
    if (!(Math.floor(valor) === valor && valor > 0 && valor <= VALOR_MAX)) {
      return "Valor do empréstimo inválido.";
    }
    var taxa = entrada.taxaMensal;
    if (!(isFinite(taxa) && taxa >= 0 && taxa <= TAXA_MAX)) return "Taxa de juros inválida.";
    var n = entrada.parcelas;
    if (!(Math.floor(n) === n && n >= 1 && n <= PARCELAS_MAX)) {
      return "Número de parcelas inválido (de 1 a " + PARCELAS_MAX + ").";
    }
    if (["price", "sac"].indexOf(entrada.sistema) < 0) return "Sistema de amortização inválido.";
    if (!N.diaValido(entrada.dataLiberacao)) return "Data de liberação inválida.";
    var car = entrada.carenciaMeses || 0;
    if (!(Math.floor(car) === car && car >= 0 && car <= CARENCIA_MAX)) {
      return "Carência inválida (de 0 a " + CARENCIA_MAX + " meses).";
    }
    if (car > 0 && ["juros", "capitaliza"].indexOf(entrada.carenciaModo) < 0) {
      return "Modo da carência inválido.";
    }
    if (["financiado", "descontado", "nenhum"].indexOf(entrada.iofTratamento) < 0) {
      return "Tratamento do IOF inválido.";
    }
    var tarifa = entrada.tarifaCentavos || 0, seguro = entrada.seguroMensalCentavos || 0;
    if (!(Math.floor(tarifa) === tarifa && tarifa >= 0 && tarifa <= VALOR_MAX)) return "Tarifa inválida.";
    if (!(Math.floor(seguro) === seguro && seguro >= 0 && seguro <= VALOR_MAX)) return "Seguro inválido.";
    return null;
  }

  /* Simula o empréstimo. Entrada:
       {valorCentavos, taxaMensal, parcelas, sistema, dataLiberacao,
        carenciaMeses, carenciaModo, iofTratamento,
        tarifaCentavos, seguroMensalCentavos}
     Saída: resultado com cronograma e memória, ou {erro}. */
  function simular(regras, entrada) {
    if (!regras || !entrada) return { erro: "Regras de crédito indisponíveis." };
    var erro = validarBase(entrada);
    if (erro) return { erro: erro };
    var pIof = N.parametro(regras, entrada.dataLiberacao, "iof_credito_pf");
    var pCet = N.parametro(regras, entrada.dataLiberacao, "cet");
    if (!pIof || !pCet) {
      return { erro: "Sem regra vigente para a data de liberação informada. Os parâmetros do IOF " +
        "do crédito à pessoa física valem desde 22/01/2015 (Decreto nº 8.392/2015)." };
    }
    var iof = pIof.valor, valor = entrada.valorCentavos, taxa = entrada.taxaMensal;
    var n = entrada.parcelas, sistema = entrada.sistema;
    var car = entrada.carenciaMeses || 0, carModo = entrada.carenciaModo || "juros";
    var tarifa = entrada.tarifaCentavos || 0, seguro = entrada.seguroMensalCentavos || 0;
    var lib = partes(entrada.dataLiberacao);
    var memoria = [], legislacao = [
      "Decreto nº 6.306/2007, art. 7º, I, \"b\", item 2, § 1º e § 15",
      "Resolução CMN nº 4.881/2020, arts. 3º e 4º",
    ];

    var base = montarCronograma(valor, taxa, n, sistema, car, carModo, lib);
    if (!base) return { erro: "Com esta taxa e este prazo, a parcela não cobre os juros do mês." };

    /* IOF sobre o cronograma-base (o valor solicitado, sem o IOF). */
    var somaDiaria = 0, tetoDiasAplicado = false;
    base.linhas.forEach(function (l) {
      if (l.tipo !== "parcela") return;
      var dias = Math.min(l.dias, iof.teto_dias);
      if (dias < l.dias) tetoDiasAplicado = true;
      somaDiaria += N.reais(l.amortCent) * iof.diaria * dias;
    });
    var iofDiario = N.centavosDe(somaDiaria);
    var iofAdicional = N.centavosDe(N.reais(valor) * iof.adicional);
    var iofTeto = N.centavosDe(N.reais(valor) * iof.carga_maxima);
    var iofTotal = Math.min(iofDiario + iofAdicional, iofTeto);
    var tetoAplicado = tetoDiasAplicado || iofTotal < iofDiario + iofAdicional;
    if (entrada.iofTratamento === "nenhum") { iofDiario = 0; iofAdicional = 0; iofTotal = 0; }

    var saldoFinanciado = entrada.iofTratamento === "financiado" ? valor + iofTotal : valor;
    var fin = montarCronograma(saldoFinanciado, taxa, n, sistema, car, carModo, lib);
    if (!fin) return { erro: "Com esta taxa e este prazo, a parcela não cobre os juros do mês." };

    var liquido = valor - (entrada.iofTratamento === "descontado" ? iofTotal : 0) - tarifa;
    if (liquido <= 0) {
      return { erro: "O IOF descontado e a tarifa somam mais do que o valor pedido; nada seria liberado." };
    }

    var fluxos = fin.linhas.map(function (l) {
      return { dias: l.dias, valorCent: l.parcelaCent + seguro };
    });
    var cetAnual = resolverCet(liquido, fluxos);
    var cetMensal = Math.pow(1 + cetAnual, 1 / 12) - 1;

    var totalJuros = 0, totalParcelas = 0;
    fin.linhas.forEach(function (l) { totalJuros += l.jurosCent; totalParcelas += l.parcelaCent; });
    var totalSeguro = seguro * fin.linhas.length;
    var totalPago = totalParcelas + totalSeguro + tarifa;
    var parcelasFin = fin.linhas.filter(function (l) { return l.tipo === "parcela"; });

    memoria.push("Valor de " + N.moeda(valor) + ", liberado em " + brData(lib) + ", a " +
      N.br(taxa * 100, 2) + "% ao mês (equivalente a " + N.br(taxaAnualDeMensal(taxa) * 100, 2) +
      "% ao ano, por taxa efetiva).");
    if (sistema === "price") {
      memoria.push("Tabela Price: parcela fixa de " + N.moeda(fin.parcelaPriceCent) +
        " = saldo financiado × taxa / (1 − (1 + taxa) ^ −" + n + "), com os juros de cada mês " +
        "sobre o saldo, arredondados ao centavo, e a última parcela quitando o saldo restante.");
    } else {
      memoria.push("SAC: amortização constante de " + N.moeda(fin.amortSacCent) +
        " por mês; os juros caem com o saldo, e a parcela cai junto, da primeira de " +
        N.moeda(parcelasFin[0].parcelaCent) + " à última de " +
        N.moeda(parcelasFin[parcelasFin.length - 1].parcelaCent) + ".");
    }
    if (car > 0 && carModo === "juros") {
      memoria.push("Carência de " + car + (car === 1 ? " mês" : " meses") +
        " pagando só os juros de cada mês; o saldo não muda durante a carência.");
    } else if (car > 0) {
      memoria.push("Carência de " + car + (car === 1 ? " mês" : " meses") +
        " com juros capitalizados: sem pagamento na carência, e o saldo sobe mês a mês até o " +
        "início das parcelas.");
    }
    if (entrada.iofTratamento === "nenhum") {
      memoria.push("Sem IOF nesta simulação, para comparar com a conta só de juros.");
    } else {
      memoria.push("IOF (Decreto nº 6.306/2007, art. 7º): parte diária de " +
        N.br(iof.diaria * 100, 4) + "% ao dia sobre o principal de cada parcela, pelos dias da " +
        "liberação ao vencimento de cada uma, com teto de " + iof.teto_dias + " dias por parcela: " +
        N.moeda(iofDiario) + ". Adicional de " + N.br(iof.adicional * 100, 2) + "% sobre o valor: " +
        N.moeda(iofAdicional) + ". IOF total: " + N.moeda(iofTotal) +
        (tetoAplicado ? " (o teto de " + N.br(iof.carga_maxima * 100, 3) + "% do valor foi aplicado)" : "") + ".");
      if (entrada.iofTratamento === "financiado") {
        memoria.push("IOF financiado: ele soma ao saldo inicial, " + N.moeda(valor) + " + " +
          N.moeda(iofTotal) + " = " + N.moeda(saldoFinanciado) + ", e rende juros junto, sem novo " +
          "IOF sobre o IOF.");
      } else {
        memoria.push("IOF descontado na liberação: o valor que entra na conta é " + N.moeda(valor) +
          " − " + N.moeda(iofTotal) + " = " + N.moeda(valor - iofTotal) +
          (tarifa ? ", menos a tarifa de " + N.moeda(tarifa) : "") + ".");
      }
    }
    if (tarifa || seguro) {
      memoria.push("Encargos informados por você: " +
        (tarifa ? "tarifa inicial de " + N.moeda(tarifa) + ", paga na liberação" : "") +
        (tarifa && seguro ? "; " : "") +
        (seguro ? "seguro de " + N.moeda(seguro) + " por mês, somado a cada pagamento" : "") +
        ". Eles entram no CET e no total pago, e não amortizam o saldo.");
    }
    memoria.push("CET (Resolução CMN nº 4.881/2020, art. 4º): a taxa anual que iguala o valor " +
      "líquido liberado, " + N.moeda(liquido) + ", ao valor presente dos pagamentos nas datas de " +
      "vencimento: " + N.br(cetMensal * 100, 2) + "% ao mês, " + N.br(cetAnual * 100, 2) +
      "% ao ano. Sem IOF nem encargos, a taxa de " + N.br(taxa * 100, 2) + "% ao mês equivaleria a " +
      N.br(taxaAnualDeMensal(taxa) * 100, 2) + "% ao ano; a diferença é o custo do imposto e dos " +
      "encargos no fluxo.");
    memoria.push("Total: " + N.moeda(totalPago) + " pagos, sendo " + N.moeda(totalJuros) +
      " de juros" + (iofTotal ? ", " + N.moeda(iofTotal) + " de IOF" : "") +
      (totalSeguro ? ", " + N.moeda(totalSeguro) + " de seguro" : "") +
      (tarifa ? " e " + N.moeda(tarifa) + " de tarifa" : "") + ".");

    return {
      valorCentavos: valor, taxaMensal: taxa, parcelas: n, sistema: sistema,
      dataLiberacao: entrada.dataLiberacao, carenciaMeses: car, carenciaModo: carModo,
      iofTratamento: entrada.iofTratamento,
      iof: { diarioCentavos: iofDiario, adicionalCentavos: iofAdicional,
             totalCentavos: iofTotal, tetoAplicado: tetoAplicado },
      saldoFinanciadoCentavos: saldoFinanciado, liquidoLiberadoCentavos: liquido,
      parcelaPriceCentavos: fin.parcelaPriceCent, amortSacCentavos: fin.amortSacCent,
      primeiraParcelaCentavos: parcelasFin[0].parcelaCent,
      ultimaParcelaCentavos: parcelasFin[parcelasFin.length - 1].parcelaCent,
      cronograma: fin.linhas.map(function (l) {
        return { tipo: l.tipo, data: l.data, dias: l.dias, jurosCentavos: l.jurosCent,
                 amortizacaoCentavos: l.amortCent, parcelaCentavos: l.parcelaCent,
                 seguroCentavos: seguro, pagamentoCentavos: l.parcelaCent + seguro,
                 saldoCentavos: l.saldoCent };
      }),
      totalJurosCentavos: totalJuros, totalParcelasCentavos: totalParcelas,
      totalSeguroCentavos: totalSeguro, tarifaCentavos: tarifa, totalPagoCentavos: totalPago,
      cet: { mensal: cetMensal, anual: cetAnual },
      memoria: memoria, legislacao: legislacao, avisos: avisos(regras),
    };
  }

  /* Amortização antecipada sobre um saldo já em curso. Entrada:
       {saldoCentavos, taxaMensal, sistema, restantes,
        parcelaCentavos (price) ou amortizacaoCentavos (sac),
        aporteCentavos, modo: "prazo" | "parcela", dataBase}
     A dataBase é a do último vencimento pago; os novos vencimentos
     seguem mês a mês dela. Sem novo IOF: antecipar não é operação nova. */
  function antecipar(entrada) {
    if (!entrada) return { erro: "Dados da amortização antecipada indisponíveis." };
    var saldo = entrada.saldoCentavos;
    if (!(Math.floor(saldo) === saldo && saldo > 0 && saldo <= VALOR_MAX)) {
      return { erro: "Saldo inválido." };
    }
    var taxa = entrada.taxaMensal;
    if (!(isFinite(taxa) && taxa >= 0 && taxa <= TAXA_MAX)) return { erro: "Taxa de juros inválida." };
    var restantes = entrada.restantes;
    if (!(Math.floor(restantes) === restantes && restantes >= 1 && restantes <= PARCELAS_MAX)) {
      return { erro: "Parcelas restantes inválidas." };
    }
    if (["price", "sac"].indexOf(entrada.sistema) < 0) return { erro: "Sistema de amortização inválido." };
    if (["prazo", "parcela"].indexOf(entrada.modo) < 0) return { erro: "Modo da antecipação inválido." };
    if (!N.diaValido(entrada.dataBase)) return { erro: "Data base inválida." };
    var aporte = entrada.aporteCentavos;
    if (!(Math.floor(aporte) === aporte && aporte > 0)) return { erro: "Informe o valor do aporte." };
    if (aporte > saldo) return { erro: "O aporte é maior do que o saldo; para quitar tudo, o valor é o do próprio saldo." };
    var base = partes(entrada.dataBase);
    var novoSaldo = saldo - aporte;
    var memoria = ["Saldo de " + N.moeda(saldo) + " e aporte de " + N.moeda(aporte) +
      " no mesmo vencimento: o saldo cai para " + N.moeda(novoSaldo) +
      ". Amortização antecipada não é operação nova e não gera IOF novo."];
    if (novoSaldo === 0) {
      memoria.push("O aporte quita o empréstimo: não restam parcelas nem juros.");
      return { novoSaldoCentavos: 0, cronograma: [], totalJurosCentavos: 0,
               totalPagoCentavos: 0, parcelasRestantes: 0, memoria: memoria };
    }
    var linhas = [], s = novoSaldo, totalJuros = 0, totalPago = 0;
    function linha(k, juros, amort, parc) {
      s -= amort;
      totalJuros += juros; totalPago += parc;
      var d = somarMeses(base, k);
      linhas.push({ numero: k, data: iso(d), jurosCentavos: juros, amortizacaoCentavos: amort,
                    parcelaCentavos: parc, saldoCentavos: s });
    }
    var k;
    if (entrada.modo === "prazo" && entrada.sistema === "sac") {
      var amortFixa = entrada.amortizacaoCentavos;
      if (!(amortFixa > 0)) return { erro: "Amortização atual inválida." };
      for (k = 1; s > 0; k++) {
        var j1 = N.centavosDe(N.reais(s) * taxa);
        var a1 = Math.min(amortFixa, s);
        linha(k, j1, a1, a1 + j1);
      }
      memoria.push("Reduzir o prazo: mantida a amortização de " + N.moeda(amortFixa) +
        " por mês, restam " + linhas.length + (linhas.length === 1 ? " parcela" : " parcelas") +
        " e " + N.moeda(totalJuros) + " de juros.");
    } else if (entrada.modo === "prazo") {
      var parcelaFixa = entrada.parcelaCentavos;
      if (!(parcelaFixa > 0)) return { erro: "Parcela atual inválida." };
      for (k = 1; s > 0; k++) {
        var j2 = N.centavosDe(N.reais(s) * taxa);
        if (parcelaFixa <= j2) {
          return { erro: "A parcela atual não cobre os juros do mês sobre o saldo novo." };
        }
        var a2 = Math.min(parcelaFixa - j2, s);
        linha(k, j2, a2, a2 + j2);
      }
      memoria.push("Reduzir o prazo: mantida a parcela de " + N.moeda(parcelaFixa) +
        ", restam " + linhas.length + (linhas.length === 1 ? " parcela" : " parcelas") +
        " e " + N.moeda(totalJuros) + " de juros.");
    } else if (entrada.sistema === "sac") {
      var amortNova = N.centavosDe(N.reais(novoSaldo) / restantes);
      for (k = 1; k <= restantes; k++) {
        var j3 = N.centavosDe(N.reais(s) * taxa);
        var a3 = k === restantes ? s : amortNova;
        linha(k, j3, a3, a3 + j3);
      }
      memoria.push("Reduzir a parcela: mantidas as " + restantes + " parcelas, a amortização cai " +
        "para " + N.moeda(amortNova) + " por mês e os juros restantes são " +
        N.moeda(totalJuros) + ".");
    } else {
      var parcelaNova = taxa === 0
        ? N.centavosDe(N.reais(novoSaldo) / restantes)
        : N.centavosDe(N.reais(novoSaldo) * taxa / (1 - Math.pow(1 + taxa, -restantes)));
      for (k = 1; k <= restantes; k++) {
        var j4 = N.centavosDe(N.reais(s) * taxa);
        var a4 = k === restantes ? s : parcelaNova - j4;
        if (a4 <= 0) return { erro: "A parcela nova não cobre os juros do mês." };
        linha(k, j4, a4, k === restantes ? s + j4 : parcelaNova);
      }
      memoria.push("Reduzir a parcela: mantidas as " + restantes + " parcelas, a parcela cai " +
        "para " + N.moeda(parcelaNova) + " e os juros restantes são " + N.moeda(totalJuros) + ".");
    }
    return { novoSaldoCentavos: novoSaldo, cronograma: linhas,
             totalJurosCentavos: totalJuros, totalPagoCentavos: totalPago,
             parcelasRestantes: linhas.length, memoria: memoria };
  }

  function avisos(regras) {
    return [
      "Simulação de custo com as regras citadas, conferidas em " + conferidoEm(regras) +
        ". Não é oferta de crédito, não é análise de crédito e não recomenda instituição nem operação.",
      "O CET que vale é o do demonstrativo da instituição na proposta real, com as tarifas e os " +
        "seguros dela. Sem tarifa e seguro informados, o CET desta simulação é um piso do CET da proposta.",
      "Cheque especial e cartão rotativo ficam fora desta calculadora: são crédito sem principal " +
        "definido, com IOF sobre os saldos devedores diários, e não um cronograma fechado de parcelas.",
    ];
  }

  return {
    taxaAnualDeMensal: taxaAnualDeMensal,
    taxaMensalDeAnual: taxaMensalDeAnual,
    resolverCet: resolverCet,
    simular: simular,
    antecipar: antecipar,
  };
});
