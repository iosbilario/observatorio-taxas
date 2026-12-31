/* emprestimos-e-financiamentos.js — Interface do simulador de
   empréstimos e financiamentos.

   O cálculo é de calc-credito.js (núcleo puro), com as regras de
   /data/regras.json (assadas de regras/credito.json). As medianas por
   modalidade vêm assadas na página, do mesmo retrato da seção
   /taxas-de-juros/. Nada digitado sai do navegador. */
(function () {
  "use strict";
  var raiz = document.getElementById("emprestimos-e-financiamentos");
  var C = window.ObsCalcCredito, N = window.ObsCalcNucleo;
  if (!C || !N || !raiz || !window.fetch) return;

  var form = document.getElementById("form-credito");
  var res = document.getElementById("resultado-credito");
  var mem = document.getElementById("memoria-credito");
  var formAnt = document.getElementById("form-antecipa");
  var resAnt = document.getElementById("resultado-antecipa");
  var formCmp = document.getElementById("form-compara");
  var resCmp = document.getElementById("resultado-compara");

  var dadosPagina = {};
  try { dadosPagina = JSON.parse(raiz.dataset.modalidades || "{}"); } catch (e) { dadosPagina = {}; }
  var modalidades = dadosPagina.modalidades || [];
  var notaModalidade = document.getElementById("nota-modalidade");
  var notaPadrao = notaModalidade ? notaModalidade.textContent : "";

  function campo(id) { return document.getElementById(id); }
  function numeroBR(s) {
    var limpo = String(s || "").trim();
    if (!/^[\d.,]{1,16}$/.test(limpo)) return null;
    if (limpo.indexOf(",") >= 0) limpo = limpo.replace(/\./g, "").replace(",", ".");
    var v = parseFloat(limpo);
    return isFinite(v) ? v : null;
  }
  function valorMonetario(s) {
    var v = numeroBR(s);
    return v !== null && v > 0 ? Math.round(v * 100) : null;
  }
  function valorOpcional(s) {
    if (!String(s || "").trim()) return 0;
    var v = numeroBR(s);
    return v !== null && v >= 0 ? Math.round(v * 100) : null;
  }
  function brData(iso) {
    var p = String(iso || "").split("-");
    return p.length === 3 ? p[2] + "/" + p[1] + "/" + p[0] : iso;
  }
  function taxaMensalDe(taxaStr, periodo) {
    var pct = numeroBR(taxaStr);
    if (pct === null || pct < 0) return null;
    return periodo === "ano" ? C.taxaMensalDeAnual(pct / 100) : pct / 100;
  }

  /* Textos que nascem do que o usuário digitou ou da memória do motor
     entram na página como texto (textContent), nunca como HTML: o
     innerHTML fica só para as tabelas, cujos valores são números e
     datas formatados pelo núcleo e pelo motor. */
  function mostrarErro(destino, texto) {
    var p = document.createElement("p");
    p.className = "erro";
    p.textContent = texto;
    destino.textContent = "";
    destino.appendChild(p);
  }
  function paragrafo(texto, classe) {
    var p = document.createElement("p");
    if (classe) p.className = classe;
    p.textContent = texto;
    return p;
  }

  var regras = null, ultimo = null;
  fetch("/data/regras.json").then(function (r) {
    if (!r.ok) throw new Error("regras");
    return r.json();
  }).then(function (dados) {
    regras = dados.familias && dados.familias.credito;
    if (!regras) throw new Error("regras");
    calcular();
  }).catch(function () {
    mostrarErro(res, "Não foi possível carregar as regras do cálculo. Recarregue a página.");
  });

  function entradaPrincipal() {
    var valorCent = valorMonetario(campo("valor").value);
    if (valorCent === null) return { erro: "Informe o valor do empréstimo." };
    var taxa = taxaMensalDe(campo("taxa").value, campo("periodo-taxa").value);
    if (taxa === null) return { erro: "Informe a taxa de juros." };
    var liberacao = campo("liberacao").value;
    if (!liberacao) return { erro: "Informe a data de liberação." };
    var tarifa = valorOpcional(campo("tarifa").value);
    if (tarifa === null) return { erro: "Tarifa inicial inválida." };
    var seguro = valorOpcional(campo("seguro").value);
    if (seguro === null) return { erro: "Seguro mensal inválido." };
    return {
      valorCentavos: valorCent, taxaMensal: taxa,
      parcelas: parseInt(campo("parcelas").value, 10),
      sistema: campo("sistema").value, dataLiberacao: liberacao,
      carenciaMeses: parseInt(campo("carencia").value, 10) || 0,
      carenciaModo: campo("carencia-modo").value,
      iofTratamento: campo("iof").value,
      tarifaCentavos: tarifa, seguroMensalCentavos: seguro,
    };
  }

  function tabelaCronograma(r) {
    var linhas = r.cronograma.map(function (l, i) {
      var rotulo = l.tipo === "carencia" ? "Carência" : String(i + 1 - r.carenciaMeses);
      return "<tr><td class=\"num\">" + rotulo + "</td><td>" + brData(l.data) + "</td>" +
        "<td class=\"num\">" + N.moeda(l.jurosCentavos) + "</td>" +
        "<td class=\"num\">" + N.moeda(l.amortizacaoCentavos) + "</td>" +
        "<td class=\"num\">" + N.moeda(l.pagamentoCentavos) + "</td>" +
        "<td class=\"num\">" + N.moeda(l.saldoCentavos) + "</td></tr>";
    }).join("");
    return "<table><caption>Cronograma completo da simulação" +
      (r.seguroMensalCentavos ? ", com o seguro somado em cada pagamento" : "") +
      ".</caption><thead><tr><th scope=\"col\">Nº</th><th scope=\"col\">Vencimento</th>" +
      "<th scope=\"col\">Juros</th><th scope=\"col\">Amortização</th><th scope=\"col\">Pagamento</th>" +
      "<th scope=\"col\">Saldo</th></tr></thead><tbody>" + linhas + "</tbody></table>";
  }

  function calcular() {
    if (!regras) return;
    var e = entradaPrincipal();
    if (e.erro) { mostrarErro(res, e.erro); mem.textContent = ""; return; }
    var r = C.simular(regras, e);
    if (r.erro) { mostrarErro(res, r.erro); mem.textContent = ""; return; }
    ultimo = r;
    r.seguroMensalCentavos = e.seguroMensalCentavos;

    var fraseParcela = r.sistema === "price"
      ? "parcela de " + N.moeda(r.parcelaPriceCentavos) +
        (r.ultimaParcelaCentavos !== r.parcelaPriceCentavos
          ? " (a última, de " + N.moeda(r.ultimaParcelaCentavos) + ", quita o saldo)" : "")
      : "parcelas de " + N.moeda(r.primeiraParcelaCentavos) + " a " +
        N.moeda(r.ultimaParcelaCentavos) + ", caindo mês a mês";
    res.textContent = "";
    var p = document.createElement("p");
    p.className = "resultado";
    p.appendChild(document.createTextNode(
      "Empréstimo de " + N.moeda(r.valorCentavos) + " a " + N.br(r.taxaMensal * 100, 2) +
      "% ao mês, " + fraseParcela + ": "));
    var forte = document.createElement("strong");
    forte.textContent = N.moeda(r.totalPagoCentavos);
    p.appendChild(forte);
    p.appendChild(document.createTextNode(
      " no total, com " + N.moeda(r.totalJurosCentavos) + " de juros" +
      (r.iof.totalCentavos ? " e " + N.moeda(r.iof.totalCentavos) + " de IOF" : "") +
      ". CET de " + N.br(r.cet.mensal * 100, 2) + "% ao mês, " +
      N.br(r.cet.anual * 100, 2) + "% ao ano."));
    res.appendChild(p);
    var rol = document.createElement("div");
    rol.className = "rolagem";
    rol.innerHTML =
      "<table><caption>Resumo da simulação.</caption>" +
      "<thead><tr><th scope=\"col\">Item</th><th scope=\"col\">Valor</th></tr></thead><tbody>" +
      "<tr><td>Valor pedido</td><td class=\"num\">" + N.moeda(r.valorCentavos) + "</td></tr>" +
      "<tr><td>IOF (diária de " + N.moeda(r.iof.diarioCentavos) + " + adicional de " +
      N.moeda(r.iof.adicionalCentavos) + ")</td><td class=\"num\">" + N.moeda(r.iof.totalCentavos) + "</td></tr>" +
      "<tr><td>Saldo financiado</td><td class=\"num\">" + N.moeda(r.saldoFinanciadoCentavos) + "</td></tr>" +
      "<tr><td>Valor líquido liberado</td><td class=\"num\">" + N.moeda(r.liquidoLiberadoCentavos) + "</td></tr>" +
      "<tr><td>Total de juros</td><td class=\"num\">" + N.moeda(r.totalJurosCentavos) + "</td></tr>" +
      (r.totalSeguroCentavos
        ? "<tr><td>Total de seguro</td><td class=\"num\">" + N.moeda(r.totalSeguroCentavos) + "</td></tr>" : "") +
      (r.tarifaCentavos
        ? "<tr><td>Tarifa inicial</td><td class=\"num\">" + N.moeda(r.tarifaCentavos) + "</td></tr>" : "") +
      "<tr><td><strong>Total pago</strong></td><td class=\"num\"><strong>" +
      N.moeda(r.totalPagoCentavos) + "</strong></td></tr>" +
      "<tr><td>CET</td><td class=\"num\">" + N.br(r.cet.mensal * 100, 2) + "% ao mês, " +
      N.br(r.cet.anual * 100, 2) + "% ao ano</td></tr>" +
      "</tbody></table>";
    res.appendChild(rol);
    var rolCron = document.createElement("div");
    rolCron.className = "rolagem";
    rolCron.innerHTML = tabelaCronograma(r);
    res.appendChild(rolCron);

    mem.textContent = "";
    var det = document.createElement("details");
    det.open = true;
    var sum = document.createElement("summary");
    sum.textContent = "Memória de cálculo";
    det.appendChild(sum);
    var ol = document.createElement("ol");
    r.memoria.forEach(function (m) {
      var li = document.createElement("li");
      li.textContent = m;
      ol.appendChild(li);
    });
    det.appendChild(ol);
    det.appendChild(paragrafo("Legislação aplicada: " + r.legislacao.join("; ") + ".", "aviso"));
    r.avisos.forEach(function (a) { det.appendChild(paragrafo(a, "aviso")); });
    mem.appendChild(det);

    var amort = r.cronograma.filter(function (l) { return l.tipo === "parcela"; }).length;
    var apos = campo("apos");
    if (parseInt(apos.value, 10) > amort) apos.value = String(Math.max(1, Math.floor(amort / 2)));
    atualizarLink(e);
  }

  function antecipar() {
    if (!ultimo) { mostrarErro(resAnt, "Calcule a simulação principal primeiro."); return; }
    var r = ultimo;
    var parcelas = r.cronograma.filter(function (l) { return l.tipo === "parcela"; });
    var k = parseInt(campo("apos").value, 10);
    if (!(k >= 1 && k <= parcelas.length)) {
      mostrarErro(resAnt, "Informe depois de qual parcela o aporte acontece (de 1 a " +
        parcelas.length + ").");
      return;
    }
    var aporte = valorMonetario(campo("aporte").value);
    if (aporte === null) { mostrarErro(resAnt, "Informe o valor do aporte."); return; }
    var linha = parcelas[k - 1];
    var restantes = parcelas.length - k;
    if (restantes === 0) {
      mostrarErro(resAnt, "Depois da última parcela não há saldo para antecipar.");
      return;
    }
    var base = {
      saldoCentavos: linha.saldoCentavos, taxaMensal: r.taxaMensal, sistema: r.sistema,
      restantes: restantes, aporteCentavos: aporte, dataBase: linha.data,
    };
    if (r.sistema === "price") base.parcelaCentavos = r.parcelaPriceCentavos;
    else base.amortizacaoCentavos = parcelas[k].amortizacaoCentavos;
    var prazo = C.antecipar(Object.assign({}, base, { modo: "prazo" }));
    if (prazo.erro) { mostrarErro(resAnt, prazo.erro); return; }
    var parcela = C.antecipar(Object.assign({}, base, { modo: "parcela" }));
    if (parcela.erro) { mostrarErro(resAnt, parcela.erro); return; }

    resAnt.textContent = "";
    resAnt.appendChild(paragrafo(
      "Saldo depois da parcela " + k + ": " + N.moeda(linha.saldoCentavos) + ". Com o aporte de " +
      N.moeda(aporte) + ", ele cai para " + N.moeda(prazo.novoSaldoCentavos) + "."));
    function bloco(titulo, resultado) {
      var det = document.createElement("details");
      det.open = true;
      var sum = document.createElement("summary");
      sum.textContent = titulo;
      det.appendChild(sum);
      det.appendChild(paragrafo(
        resultado.parcelasRestantes + (resultado.parcelasRestantes === 1 ? " parcela restante" : " parcelas restantes") +
        ", " + N.moeda(resultado.totalJurosCentavos) + " de juros restantes e " +
        N.moeda(resultado.totalPagoCentavos) + " a pagar."));
      var rol = document.createElement("div");
      rol.className = "rolagem";
      rol.innerHTML = "<table><caption>" + titulo + ".</caption>" +
        "<thead><tr><th scope=\"col\">Nº</th><th scope=\"col\">Vencimento</th>" +
        "<th scope=\"col\">Juros</th><th scope=\"col\">Amortização</th><th scope=\"col\">Parcela</th>" +
        "<th scope=\"col\">Saldo</th></tr></thead><tbody>" +
        resultado.cronograma.map(function (l) {
          return "<tr><td class=\"num\">" + l.numero + "</td><td>" + brData(l.data) + "</td>" +
            "<td class=\"num\">" + N.moeda(l.jurosCentavos) + "</td>" +
            "<td class=\"num\">" + N.moeda(l.amortizacaoCentavos) + "</td>" +
            "<td class=\"num\">" + N.moeda(l.parcelaCentavos) + "</td>" +
            "<td class=\"num\">" + N.moeda(l.saldoCentavos) + "</td></tr>";
        }).join("") + "</tbody></table>";
      det.appendChild(rol);
      return det;
    }
    resAnt.appendChild(bloco("Reduzir o prazo", prazo));
    resAnt.appendChild(bloco("Reduzir a parcela", parcela));
    var dif = parcela.totalJurosCentavos - prazo.totalJurosCentavos;
    resAnt.appendChild(paragrafo(dif > 0
      ? "Neste caso, reduzir o prazo paga " + N.moeda(dif) + " a menos de juros do que reduzir a " +
        "parcela. A calculadora mostra os dois caminhos; a escolha é de quem tem o empréstimo."
      : dif < 0
        ? "Neste caso, reduzir a parcela paga " + N.moeda(-dif) + " a menos de juros do que " +
          "reduzir o prazo. A calculadora mostra os dois caminhos; a escolha é de quem tem o empréstimo."
        : "Os dois caminhos pagam o mesmo total de juros neste caso.",
      "aviso"));
    if (r.totalSeguroCentavos) {
      resAnt.appendChild(paragrafo(
        "O seguro mensal da simulação principal não entra nestas contas e continua sendo cobrado " +
        "enquanto houver parcelas.", "aviso"));
    }
  }

  function comparar() {
    if (!regras || !ultimo) { mostrarErro(resCmp, "Calcule a simulação principal primeiro."); return; }
    var valorB = valorMonetario(campo("valor-b").value);
    if (valorB === null) { mostrarErro(resCmp, "Informe o valor da oferta B."); return; }
    var taxaB = taxaMensalDe(campo("taxa-b").value, campo("periodo-taxa-b").value);
    if (taxaB === null) { mostrarErro(resCmp, "Informe a taxa da oferta B."); return; }
    var eB = {
      valorCentavos: valorB, taxaMensal: taxaB,
      parcelas: parseInt(campo("parcelas-b").value, 10),
      sistema: campo("sistema-b").value, dataLiberacao: ultimo.dataLiberacao,
      carenciaMeses: 0, carenciaModo: "juros", iofTratamento: ultimo.iofTratamento,
      tarifaCentavos: 0, seguroMensalCentavos: 0,
    };
    var rB = C.simular(regras, eB);
    if (rB.erro) { mostrarErro(resCmp, rB.erro); return; }
    var rA = ultimo;
    function celula(rotulo, a, b) {
      return "<tr><td>" + rotulo + "</td><td class=\"num\">" + a + "</td>" +
        "<td class=\"num\">" + b + "</td></tr>";
    }
    function parcelaDe(r) {
      return r.sistema === "price" ? N.moeda(r.parcelaPriceCentavos)
        : N.moeda(r.primeiraParcelaCentavos) + " a " + N.moeda(r.ultimaParcelaCentavos);
    }
    /* O sistema entra na tabela por este mapa de lista fechada, e nunca
       como o texto que veio do formulário. */
    function rotuloSistema(s) { return s === "sac" ? "SAC" : "Price"; }
    resCmp.textContent = "";
    var rol = document.createElement("div");
    rol.className = "rolagem";
    rol.innerHTML = "<table><caption>Oferta A é a simulação principal; oferta B, a deste formulário. " +
      "Mesma data de liberação e mesmo tratamento do IOF.</caption>" +
      "<thead><tr><th scope=\"col\">Item</th><th scope=\"col\">Oferta A</th>" +
      "<th scope=\"col\">Oferta B</th></tr></thead><tbody>" +
      celula("Valor", N.moeda(rA.valorCentavos), N.moeda(rB.valorCentavos)) +
      celula("Taxa", N.br(rA.taxaMensal * 100, 2) + "% ao mês", N.br(rB.taxaMensal * 100, 2) + "% ao mês") +
      celula("Parcelas", String(rA.parcelas) + " (" + rotuloSistema(rA.sistema) + ")", String(rB.parcelas) + " (" + rotuloSistema(rB.sistema) + ")") +
      celula("Parcela", parcelaDe(rA), parcelaDe(rB)) +
      celula("IOF", N.moeda(rA.iof.totalCentavos), N.moeda(rB.iof.totalCentavos)) +
      celula("Total de juros", N.moeda(rA.totalJurosCentavos), N.moeda(rB.totalJurosCentavos)) +
      celula("Total pago", N.moeda(rA.totalPagoCentavos), N.moeda(rB.totalPagoCentavos)) +
      celula("CET", N.br(rA.cet.anual * 100, 2) + "% ao ano", N.br(rB.cet.anual * 100, 2) + "% ao ano") +
      "</tbody></table>";
    resCmp.appendChild(rol);
    var menor = rA.cet.anual <= rB.cet.anual ? "A" : "B";
    resCmp.appendChild(paragrafo(
      "Pelo CET, a oferta " + menor + " custa menos por ano nesta simulação. Tarifa e seguro da " +
      "simulação principal não entram na oferta B; some os da proposta real antes de decidir.",
      "aviso"));
  }

  function atualizarLink(e) {
    var q = new URLSearchParams();
    q.set("valor", String(e.valorCentavos / 100));
    q.set("taxa", campo("taxa").value.replace(".", ","));
    q.set("periodo", campo("periodo-taxa").value);
    q.set("parcelas", String(e.parcelas));
    q.set("sistema", e.sistema);
    q.set("liberacao", e.dataLiberacao);
    q.set("carencia", String(e.carenciaMeses));
    q.set("cmodo", e.carenciaModo);
    q.set("iof", e.iofTratamento);
    var mod = campo("modalidade").value;
    if (mod) q.set("modalidade", mod);
    if (e.tarifaCentavos) q.set("tarifa", String(e.tarifaCentavos / 100));
    if (e.seguroMensalCentavos) q.set("seguro", String(e.seguroMensalCentavos / 100));
    history.replaceState(null, "", "?" + q.toString());
    var a = document.getElementById("link-credito");
    if (a) a.href = "?" + q.toString();
  }

  function aplicarParams() {
    var qs = new URLSearchParams(location.search);
    var v;
    if ((v = qs.get("valor")) && /^\d{1,13}([.,]\d{1,2})?$/.test(v)) campo("valor").value = v.replace(".", ",");
    if ((v = qs.get("taxa")) && /^\d{1,6}([.,]\d{1,4})?$/.test(v)) campo("taxa").value = v;
    if ((v = qs.get("periodo")) && ["mes", "ano"].indexOf(v) >= 0) campo("periodo-taxa").value = v;
    if ((v = qs.get("parcelas")) && /^\d{1,3}$/.test(v)) campo("parcelas").value = v;
    if ((v = qs.get("sistema")) && ["price", "sac"].indexOf(v) >= 0) campo("sistema").value = v;
    if ((v = qs.get("liberacao")) && /^\d{4}-\d{2}-\d{2}$/.test(v)) campo("liberacao").value = v;
    if ((v = qs.get("carencia")) && /^\d{1,2}$/.test(v)) campo("carencia").value = v;
    if ((v = qs.get("cmodo")) && ["juros", "capitaliza"].indexOf(v) >= 0) campo("carencia-modo").value = v;
    if ((v = qs.get("iof")) && ["financiado", "descontado", "nenhum"].indexOf(v) >= 0) campo("iof").value = v;
    if ((v = qs.get("modalidade")) && modalidades.some(function (m) { return m.slug === v; })) {
      campo("modalidade").value = v;
    }
    if ((v = qs.get("tarifa")) && /^\d{1,13}([.,]\d{1,2})?$/.test(v)) campo("tarifa").value = v.replace(".", ",");
    if ((v = qs.get("seguro")) && /^\d{1,13}([.,]\d{1,2})?$/.test(v)) campo("seguro").value = v.replace(".", ",");
  }

  campo("modalidade").addEventListener("change", function () {
    var slug = campo("modalidade").value;
    var m = modalidades.filter(function (x) { return x.slug === slug; })[0];
    if (!m) { if (notaModalidade) notaModalidade.textContent = notaPadrao; return; }
    campo("taxa").value = N.br(m.mediana, 2);
    campo("periodo-taxa").value = "mes";
    if (notaModalidade) {
      notaModalidade.textContent = "Mediana de " + N.br(m.mediana, 2) + "% ao mês em " + m.nome +
        ", de " + m.n + " instituições, nos contratos de " + brData(m.inicio) + " a " +
        brData(m.fim) + " (coleta de " + brData(dadosPagina.coleta) + "). A taxa segue editável.";
    }
  });

  form.addEventListener("submit", function (ev) { ev.preventDefault(); calcular(); });
  formAnt.addEventListener("submit", function (ev) { ev.preventDefault(); antecipar(); });
  formCmp.addEventListener("submit", function (ev) { ev.preventDefault(); comparar(); });
  var copiar = document.getElementById("copiar-credito");
  if (copiar) copiar.addEventListener("click", function () {
    if (!window.ObservatorioToast) return;
    window.ObservatorioToast.copiar(location.href, "Link copiado.").then(function (deu) {
      if (!deu) return;
      copiar.textContent = "Link copiado";
      setTimeout(function () { copiar.textContent = "Copiar link desta simulação"; }, 2000);
    });
  });
  aplicarParams();
})();
