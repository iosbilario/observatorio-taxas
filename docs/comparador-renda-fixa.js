/* comparador-renda-fixa.js — Interface do Comparador de renda fixa.

   O cálculo é de calc-renda-fixa.js (núcleo puro) com as regras de
   /data/regras.json (assadas de regras/renda-fixa.json). A mesma taxa
   informada vale para os quatro produtos, para a comparação isolar o
   efeito do imposto e da custódia. Nada digitado sai do navegador. */
(function () {
  "use strict";
  var raiz = document.getElementById("comparador-renda-fixa");
  var RF = window.ObsCalcRendaFixa, N = window.ObsCalcNucleo;
  if (!RF || !N || !raiz || !window.fetch) return;
  var padrao = {};
  try { padrao = JSON.parse(raiz.getAttribute("data-padrao") || "{}"); } catch (e) { padrao = {}; }

  var form = document.getElementById("form-rf");
  var res = document.getElementById("resultado-rf");
  var mem = document.getElementById("memoria-rf");
  var eq = document.getElementById("equivalencia-rf");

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
  function modo() {
    var r = form.querySelector("input[name=modo]:checked");
    return r ? r.value : "prefixada";
  }

  var regras = null;
  fetch("/data/regras.json").then(function (r) { if (!r.ok) throw new Error("regras"); return r.json(); })
    .then(function (j) { regras = j.familias && j.familias["renda-fixa"]; if (regras) calcular(); })
    .catch(function () { res.innerHTML = "<p class=\"erro\">Não foi possível carregar as regras. Recarregue a página.</p>"; });

  function entradaBase() {
    var valorCent = valorMonetario(campo("valor").value);
    var dias = parseInt(campo("dias").value, 10);
    var taxaPct = numeroBR(campo("taxa").value);
    if (valorCent === null) return { erro: "Informe o valor inicial." };
    if (!(dias >= 1 && dias <= 36500)) return { erro: "Informe o prazo em dias corridos." };
    if (taxaPct === null) return { erro: "Informe a taxa." };
    var e = {
      valorCentavos: valorCent, dias: dias,
      dataAplicacao: campo("aplicacao").value,
      dataEmissao: campo("emissao").value,
    };
    if (modo() === "cdi") {
      var cdiPct = numeroBR(campo("cdi").value);
      if (cdiPct === null) return { erro: "Informe o CDI de referência." };
      e.percentualCDI = taxaPct; e.cdiAnual = cdiPct / 100;
    } else {
      e.taxaAnual = taxaPct / 100;
    }
    var infl = numeroBR(campo("inflacao").value);
    if (infl !== null) e.inflacaoPeriodo = infl / 100;
    return e;
  }

  /* Tabela do resultado no padrão da família ComparisonTable do Refy
     Design: produtos lado a lado nas colunas, um critério por linha. O
     destaque da família seria a opção recomendada; o site não recomenda
     produto, então ele marca só o maior valor líquido, com o critério
     escrito no selo, e empates destacam juntos. Produto com erro vira
     uma célula única na coluna dele, com a mensagem. A estrutura é a
     mesma da tabela assada em scripts/build_calculadoras.py. */
  var CRITERIOS = [
    { rotulo: "Rendimento bruto", celula: function (r) { return N.moeda(r.rendimentoBrutoCentavos); } },
    { rotulo: "IOF", celula: function (r) { return N.moeda(r.iofCentavos); } },
    { rotulo: "IR", celula: function (r) { return N.moeda(r.irCentavos); } },
    { rotulo: "Custódia B3", dica: "Cobrada só no Tesouro Direto",
      celula: function (r) { return N.moeda(r.custodiaCentavos); } },
    { rotulo: "Valor líquido",
      celula: function (r) { return "<strong>" + N.moeda(r.valorLiquidoCentavos) + "</strong>"; } },
    { rotulo: "Rendimento líquido", celula: function (r) {
        var pct = r.valorCentavos ? (r.rendimentoLiquidoCentavos / r.valorCentavos) * 100 : 0;
        return N.br(pct, 2) + "%";
      } }
  ];

  function tabelaComparacao(resultados) {
    var maior = null;
    resultados.forEach(function (r) {
      if (!r.erro && (maior === null || r.valorLiquidoCentavos > maior)) maior = r.valorLiquidoCentavos;
    });
    var cab = "<th scope=\"col\">Critério</th>" + resultados.map(function (r) {
      var destaque = !r.erro && r.valorLiquidoCentavos === maior;
      return "<th scope=\"col\"" + (destaque ? " class=\"comp-destaque\"" : "") + ">" + r.nome +
        (destaque ? "<span class=\"comp-selo\">Maior valor líquido nesta simulação</span>" : "") + "</th>";
    }).join("");
    var corpo = CRITERIOS.map(function (c, i) {
      var celulas = resultados.map(function (r) {
        if (r.erro) {
          return i === 0 ? "<td class=\"comp-erro\" rowspan=\"" + CRITERIOS.length + "\">" + r.erro + "</td>" : "";
        }
        var destaque = r.valorLiquidoCentavos === maior;
        return "<td class=\"num" + (destaque ? " comp-destaque" : "") + "\">" + c.celula(r) + "</td>";
      }).join("");
      return "<tr><th scope=\"row\">" + c.rotulo +
        (c.dica ? "<span class=\"comp-dica\">" + c.dica + "</span>" : "") + "</th>" + celulas + "</tr>";
    }).join("");
    return "<div class=\"rolagem comp-rolagem\" tabindex=\"0\" role=\"region\" aria-label=\"Resultado da comparação\">" +
      "<table class=\"comp\"><caption>Mesma taxa e mesmo prazo nos quatro produtos: " +
      "a diferença é o imposto e a custódia.</caption><thead><tr>" + cab + "</tr></thead>" +
      "<tbody>" + corpo + "</tbody></table></div>";
  }

  function calcular() {
    if (!regras) return;
    var base = entradaBase();
    if (base.erro) { res.innerHTML = "<p class=\"erro\">" + base.erro + "</p>"; mem.innerHTML = ""; eq.innerHTML = ""; return; }
    var resultados = RF.PRODUTOS.map(function (p) {
      var e = {}; for (var k in base) e[k] = base[k]; e.produto = p;
      var r = RF.comparar(regras, e); r.nome = RF.NOMES[p];
      return r;
    });
    var comErro = resultados.filter(function (r) { return r.erro; });
    if (comErro.length === resultados.length) {
      res.innerHTML = "<p class=\"erro\">" + comErro[0].erro + "</p>"; mem.innerHTML = ""; eq.innerHTML = ""; return;
    }
    res.innerHTML = tabelaComparacao(resultados);

    var cdb = resultados[0], letra = resultados[2];
    if (!cdb.erro && !letra.erro) {
      var aliqLetra = letra.aliquotaIR || 0;
      var taxaBase = base.taxaAnual !== undefined ? base.taxaAnual : null;
      var texto = "";
      var aliqCDB = RF.aliquotaIR(regras, base.dataAplicacao, base.dias);
      if (taxaBase !== null && aliqCDB !== null) {
        var eqTaxa = taxaBase * (1 - aliqLetra) / (1 - aliqCDB);
        texto = "Para empatar com a letra a " + N.br(taxaBase * 100, 2) + "% ao ano neste prazo, um CDB precisaria pagar " +
          N.br(eqTaxa * 100, 2) + "% ao ano, porque o IR do CDB neste prazo é de " + N.br(aliqCDB * 100, 1) + "%" +
          (aliqLetra > 0 ? " e o da letra, de " + N.br(aliqLetra * 100, 0) + "%." : " e a letra é isenta neste regime.");
      } else if (base.percentualCDI !== undefined && aliqCDB !== null) {
        var eqPct = base.percentualCDI * (1 - aliqLetra) / (1 - aliqCDB);
        texto = "Para empatar com a letra a " + N.br(base.percentualCDI, 2) + "% do CDI neste prazo, um CDB precisaria pagar " +
          N.br(eqPct, 2) + "% do CDI, porque o IR do CDB neste prazo é de " + N.br(aliqCDB * 100, 1) + "%" +
          (aliqLetra > 0 ? " e o da letra, de " + N.br(aliqLetra * 100, 0) + "%." : " e a letra é isenta neste regime.");
      }
      eq.innerHTML = texto ? "<p class=\"resultado\">" + texto + "</p>" : "";
    } else { eq.innerHTML = ""; }

    mem.innerHTML = resultados.filter(function (r) { return !r.erro; }).map(function (r) {
      return "<details><summary>Memória de cálculo: " + r.nome + "</summary><ol>" +
        r.memoria.map(function (m) { return "<li>" + m + "</li>"; }).join("") + "</ol>" +
        "<p class=\"aviso\">Legislação aplicada: " + r.legislacao.join("; ") + ".</p></details>";
    }).join("");
    atualizarLink(base);
  }

  function atualizarLink(base) {
    var q = new URLSearchParams();
    q.set("valor", String(base.valorCentavos / 100));
    q.set("dias", String(base.dias));
    if (base.taxaAnual !== undefined) { q.set("modo", "prefixada"); q.set("taxa", String(base.taxaAnual * 100)); }
    if (base.percentualCDI !== undefined) { q.set("modo", "cdi"); q.set("taxa", String(base.percentualCDI)); q.set("cdi", String(base.cdiAnual * 100)); }
    history.replaceState(null, "", "?" + q.toString());
    var a = document.getElementById("link-rf");
    if (a) a.href = "?" + q.toString();
  }

  function aplicarParams() {
    var qs = new URLSearchParams(location.search);
    var v;
    if ((v = qs.get("valor")) && /^\d{1,13}([.,]\d{1,2})?$/.test(v)) campo("valor").value = v.replace(".", ",");
    if ((v = qs.get("dias")) && /^\d{1,5}$/.test(v)) campo("dias").value = v;
    if ((v = qs.get("taxa")) && /^\d{1,6}([.,]\d{1,4})?$/.test(v)) campo("taxa").value = v.replace(".", ",");
    if (qs.get("modo") === "cdi") {
      var r = form.querySelector("input[name=modo][value=cdi]"); if (r) r.checked = true;
      if ((v = qs.get("cdi")) && /^\d{1,6}([.,]\d{1,4})?$/.test(v)) campo("cdi").value = v.replace(".", ",");
    }
  }

  Array.prototype.forEach.call(form.querySelectorAll("[data-dias]"), function (b) {
    b.addEventListener("click", function () { campo("dias").value = b.getAttribute("data-dias"); calcular(); });
  });
  form.addEventListener("submit", function (ev) { ev.preventDefault(); calcular(); });
  form.addEventListener("change", function () {
    campo("linha-cdi").hidden = modo() !== "cdi";
    campo("rotulo-taxa").textContent = modo() === "cdi" ? "Percentual do CDI (%)" : "Taxa (% ao ano)";
  });
  var copiar = document.getElementById("copiar-rf");
  if (copiar) copiar.addEventListener("click", function () {
    if (!window.ObservatorioToast) return;
    window.ObservatorioToast.copiar(location.href, "Link copiado.").then(function (deu) {
      if (!deu) return;
      copiar.textContent = "Link copiado";
      setTimeout(function () { copiar.textContent = "Copiar link desta comparação"; }, 2000);
    });
  });
  aplicarParams();
  campo("linha-cdi").hidden = modo() !== "cdi";
  if (padrao.cdiAnual) campo("cdi").value = String(padrao.cdiAnual).replace(".", ",");
})();
