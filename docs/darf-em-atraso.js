/* darf-em-atraso.js — Interface da calculadora de DARF em atraso.

   O cálculo é de calc-darf.js (núcleo puro), com as regras de
   /data/regras.json (assadas de regras/darf-atraso.json) e a Selic mensal
   de /data/4390_history.json, a série 4390 do SGS que o site já coleta.
   Nada digitado sai do navegador. */
(function () {
  "use strict";
  var raiz = document.getElementById("darf-em-atraso");
  var D = window.ObsCalcDarf, N = window.ObsCalcNucleo;
  if (!D || !N || !raiz || !window.fetch) return;

  var form = document.getElementById("form-darf");
  var res = document.getElementById("resultado-darf");
  var mem = document.getElementById("memoria-darf");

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
  function brData(iso) {
    var p = String(iso || "").split("-");
    return p.length === 3 ? p[2] + "/" + p[1] + "/" + p[0] : iso;
  }

  /* Textos que nascem do que o usuário digitou (código, datas) ou da
     memória do motor entram na página como texto (textContent), nunca
     como HTML: o innerHTML fica só para as tabelas, cujos valores são
     números formatados pelo núcleo. */
  function mostrarErro(texto) {
    var p = document.createElement("p");
    p.className = "erro";
    p.textContent = texto;
    res.textContent = "";
    res.appendChild(p);
    mem.textContent = "";
  }

  function paragrafoAviso(texto) {
    var p = document.createElement("p");
    p.className = "aviso";
    p.textContent = texto;
    return p;
  }

  var regras = null, selic = null;
  Promise.all([
    fetch("/data/regras.json").then(function (r) { if (!r.ok) throw new Error("regras"); return r.json(); }),
    fetch("/data/4390_history.json").then(function (r) { if (!r.ok) throw new Error("selic"); return r.json(); }),
  ]).then(function (par) {
    regras = par[0].familias && par[0].familias["darf-atraso"];
    selic = par[1];
    if (!regras) throw new Error("regras");
    calcular();
  }).catch(function () {
    mostrarErro("Não foi possível carregar as regras e a série da Selic. Recarregue a página.");
  });

  function entrada() {
    var valorCent = valorMonetario(campo("valor").value);
    if (valorCent === null) return { erro: "Informe o valor do tributo." };
    var vencimento = campo("vencimento").value;
    var pagamento = campo("pagamento").value;
    if (!vencimento) return { erro: "Informe a data de vencimento do DARF." };
    if (!pagamento) return { erro: "Informe a data do pagamento." };
    var codigo = String(campo("codigo").value || "").trim();
    if (codigo && !/^\d{4}$/.test(codigo)) return { erro: "O código da receita tem 4 dígitos; deixe em branco se não souber." };
    return { valorCentavos: valorCent, vencimento: vencimento, pagamento: pagamento, codigo: codigo };
  }

  function calcular() {
    if (!regras || !selic) return;
    var e = entrada();
    if (e.erro) { mostrarErro(e.erro); return; }
    e.selic = selic;
    var r = D.calcular(regras, e);
    if (r.erro) { mostrarErro(r.erro); return; }
    var titulo = "DARF" + (e.codigo ? " código " + e.codigo : "") + " de " + N.moeda(r.valorCentavos) +
      ", vencido em " + brData(r.vencimento) + " e pago em " + brData(r.pagamento) + ":";
    res.textContent = "";
    var p = document.createElement("p");
    p.className = "resultado";
    p.appendChild(document.createTextNode(titulo + " "));
    var forte = document.createElement("strong");
    forte.textContent = N.moeda(r.totalCentavos);
    p.appendChild(forte);
    p.appendChild(document.createTextNode(" no total."));
    res.appendChild(p);
    var rol = document.createElement("div");
    rol.className = "rolagem";
    rol.innerHTML =
      "<table><caption>Acréscimos da Lei nº 9.430/1996, art. 61, sobre o valor do tributo.</caption>" +
      "<thead><tr><th scope=\"col\">Parcela</th><th scope=\"col\">Percentual</th><th scope=\"col\">Valor</th></tr></thead><tbody>" +
      "<tr><td>Valor do tributo</td><td class=\"num\"></td><td class=\"num\">" + N.moeda(r.valorCentavos) + "</td></tr>" +
      "<tr><td>Multa de mora (" + r.diasAtraso + " dias de atraso)</td><td class=\"num\">" +
      N.br(r.multaPercentual * 100, 2) + "%</td><td class=\"num\">" + N.moeda(r.multaCentavos) + "</td></tr>" +
      "<tr><td>Juros (Selic acumulada" + (r.jurosMesPagamentoPercentual ? " + 1% do mês do pagamento" : "") + ")</td>" +
      "<td class=\"num\">" + N.br(r.jurosPercentual, 2) + "%</td><td class=\"num\">" + N.moeda(r.jurosCentavos) + "</td></tr>" +
      "<tr><td><strong>Total a pagar</strong></td><td class=\"num\"></td>" +
      "<td class=\"num\"><strong>" + N.moeda(r.totalCentavos) + "</strong></td></tr>" +
      "</tbody></table>";
    res.appendChild(rol);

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
    det.appendChild(paragrafoAviso("Legislação aplicada: " + r.legislacao.join("; ") + "."));
    r.avisos.forEach(function (a) { det.appendChild(paragrafoAviso(a)); });
    mem.appendChild(det);
    if (r.jurosMeses.length) {
      var detMeses = document.createElement("details");
      var sumMeses = document.createElement("summary");
      sumMeses.textContent = "Selic mês a mês nesta conta";
      detMeses.appendChild(sumMeses);
      var rolMeses = document.createElement("div");
      rolMeses.className = "rolagem";
      rolMeses.innerHTML = "<table>" +
        "<caption>Taxa acumulada no mês, série 4390 do SGS (Banco Central).</caption>" +
        "<thead><tr><th scope=\"col\">Mês</th><th scope=\"col\">Selic</th></tr></thead><tbody>" +
        r.jurosMeses.map(function (j) {
          return "<tr><td>" + j.rotulo + "</td><td class=\"num\">" + N.br(j.taxa, 2) + "%</td></tr>";
        }).join("") + "</tbody></table>";
      detMeses.appendChild(rolMeses);
      mem.appendChild(detMeses);
    }
    atualizarLink(e);
  }

  function atualizarLink(e) {
    var q = new URLSearchParams();
    q.set("valor", String(e.valorCentavos / 100));
    q.set("vencimento", e.vencimento);
    q.set("pagamento", e.pagamento);
    if (e.codigo) q.set("codigo", e.codigo);
    history.replaceState(null, "", "?" + q.toString());
    var a = document.getElementById("link-darf");
    if (a) a.href = "?" + q.toString();
  }

  function aplicarParams() {
    var qs = new URLSearchParams(location.search);
    var v;
    if ((v = qs.get("valor")) && /^\d{1,13}([.,]\d{1,2})?$/.test(v)) campo("valor").value = v.replace(".", ",");
    if ((v = qs.get("vencimento")) && /^\d{4}-\d{2}-\d{2}$/.test(v)) campo("vencimento").value = v;
    if ((v = qs.get("pagamento")) && /^\d{4}-\d{2}-\d{2}$/.test(v)) campo("pagamento").value = v;
    if ((v = qs.get("codigo")) && /^\d{4}$/.test(v)) campo("codigo").value = v;
  }

  form.addEventListener("submit", function (ev) { ev.preventDefault(); calcular(); });
  var copiar = document.getElementById("copiar-darf");
  if (copiar) copiar.addEventListener("click", function () {
    if (!window.ObservatorioToast) return;
    window.ObservatorioToast.copiar(location.href, "Link copiado.").then(function (deu) {
      if (!deu) return;
      copiar.textContent = "Link copiado";
      setTimeout(function () { copiar.textContent = "Copiar link deste cálculo"; }, 2000);
    });
  });
  aplicarParams();
})();

