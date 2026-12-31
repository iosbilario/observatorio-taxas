/* preco-medio.js — Interface da apuração simplificada de ações.

   O cálculo é de calc-bolsa.js (núcleo puro), com as regras de
   /data/regras.json (assadas de regras/bolsa.json). Nada digitado sai
   do navegador. Tudo o que o usuário digitou (código do ativo, valores)
   entra na página como texto (textContent), nunca como HTML: as tabelas
   do resultado são montadas com a API do DOM. */
(function () {
  "use strict";
  var raiz = document.getElementById("preco-medio");
  var B = window.ObsCalcBolsa, N = window.ObsCalcNucleo;
  if (!B || !N || !raiz || !window.fetch) return;

  var form = document.getElementById("form-bolsa");
  var res = document.getElementById("resultado-bolsa");
  var mem = document.getElementById("memoria-bolsa");
  var corpo = document.getElementById("ops-corpo");
  var RE_ATIVO = /^[A-Z]{4}[0-9]{1,2}$/;

  function campo(id) { return document.getElementById(id); }
  function numeroBR(s) {
    var limpo = String(s || "").trim();
    if (!/^[\d.,]{1,16}$/.test(limpo)) return null;
    if (limpo.indexOf(",") >= 0) limpo = limpo.replace(/\./g, "").replace(",", ".");
    var v = parseFloat(limpo);
    return isFinite(v) ? v : null;
  }
  function centavosDeCampo(el, obrigatorio) {
    var txt = String(el.value || "").trim();
    if (!txt) return obrigatorio ? null : 0;
    var v = numeroBR(txt);
    return v !== null && v >= 0 ? Math.round(v * 100) : null;
  }
  function fmtBR(centavos) { return N.br(centavos / 100, 2); }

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
  function celula(texto, classe) {
    var td = document.createElement("td");
    if (classe) td.className = classe;
    td.textContent = texto;
    return td;
  }
  function tabela(caption, cabecalho, linhas) {
    var rol = document.createElement("div");
    rol.className = "rolagem";
    var t = document.createElement("table");
    var cap = document.createElement("caption");
    cap.textContent = caption;
    t.appendChild(cap);
    var thead = document.createElement("thead");
    var tr = document.createElement("tr");
    cabecalho.forEach(function (h) {
      var th = document.createElement("th");
      th.scope = "col";
      th.textContent = h;
      tr.appendChild(th);
    });
    thead.appendChild(tr);
    t.appendChild(thead);
    var tbody = document.createElement("tbody");
    linhas.forEach(function (linha) {
      var trl = document.createElement("tr");
      linha.forEach(function (c, i) { trl.appendChild(celula(c, i > 0 ? "num" : "")); });
      tbody.appendChild(trl);
    });
    t.appendChild(tbody);
    rol.appendChild(t);
    return rol;
  }

  /* Linhas de operação do formulário. A mesma estrutura sai do gerador
     (linhas do exemplo assado) e daqui (botão de adicionar e importação
     da lista colada): cada célula carrega o rótulo em data-rotulo para
     o layout empilhado do celular, e Preço e Custos levam o prefixo
     R$ dentro do campo. */
  function criarLinha(op) {
    op = op || { tipo: "compra", ativo: "", quantidade: "", preco: "", custosCentavos: 0, dayTrade: false };
    var tr = document.createElement("tr");
    var tdTipo = document.createElement("td");
    tdTipo.setAttribute("data-rotulo", "Tipo");
    var sel = document.createElement("select");
    sel.className = "op-tipo";
    sel.setAttribute("aria-label", "Tipo da operação");
    [["compra", "Compra"], ["venda", "Venda"]].forEach(function (par) {
      var o = document.createElement("option");
      o.value = par[0];
      o.textContent = par[1];
      if (op.tipo === par[0]) o.selected = true;
      sel.appendChild(o);
    });
    tdTipo.appendChild(sel);
    tr.appendChild(tdTipo);
    function tdInput(classe, rotulo, aria, valor, attrs, prefixo) {
      var td = document.createElement("td");
      td.setAttribute("data-rotulo", rotulo);
      var inp = document.createElement("input");
      inp.className = classe;
      inp.type = "text";
      inp.setAttribute("aria-label", aria);
      inp.setAttribute("autocomplete", "off");
      if (attrs) Object.keys(attrs).forEach(function (k) { inp.setAttribute(k, attrs[k]); });
      inp.value = valor;
      if (prefixo) {
        var moldura = document.createElement("span");
        moldura.className = "campo-rs";
        var pref = document.createElement("span");
        pref.className = "prefixo";
        pref.setAttribute("aria-hidden", "true");
        pref.textContent = "R$";
        moldura.appendChild(pref);
        moldura.appendChild(inp);
        td.appendChild(moldura);
      } else {
        td.appendChild(inp);
      }
      return td;
    }
    tr.appendChild(tdInput("op-ativo", "Ativo", "Ativo", op.ativo || "", { maxlength: "6" }));
    tr.appendChild(tdInput("op-qtd", "Quantidade", "Quantidade",
                           op.quantidade === "" ? "" : String(op.quantidade), { inputmode: "numeric" }));
    tr.appendChild(tdInput("op-preco", "Preço", "Preço unitário",
                           op.preco === "" ? "" : String(op.preco).replace(".", ","), { inputmode: "decimal" }, true));
    tr.appendChild(tdInput("op-custos", "Custos", "Custos da operação",
                           op.custosCentavos ? fmtBR(op.custosCentavos) : "0,00", { inputmode: "decimal" }, true));
    var tdDt = document.createElement("td");
    tdDt.setAttribute("data-rotulo", "Day trade");
    tdDt.className = "op-dt-cel";
    var dt = document.createElement("input");
    dt.className = "op-dt";
    dt.type = "checkbox";
    dt.setAttribute("aria-label", "Day trade");
    dt.checked = !!op.dayTrade;
    tdDt.appendChild(dt);
    tr.appendChild(tdDt);
    var tdRem = document.createElement("td");
    tdRem.className = "op-rem-cel";
    var rem = document.createElement("button");
    rem.type = "button";
    rem.className = "op-remover";
    rem.textContent = "×";
    rem.setAttribute("aria-label", "Remover operação");
    rem.addEventListener("click", function () {
      /* O foco nunca se perde quando uma linha sai (régua do editor
         de linhas): ele vai para o remover da linha que tomou o lugar
         desta, ou para o botão de adicionar se não sobrar linha. */
      var indice = Array.prototype.indexOf.call(corpo.children, tr);
      tr.remove();
      if (!corpo.children.length) corpo.appendChild(criarLinha());
      var alvo = corpo.children[Math.min(Math.max(indice, 0), corpo.children.length - 1)];
      var botao = alvo ? alvo.querySelector(".op-remover") : null;
      (botao || campo("add-op")).focus();
    });
    tdRem.appendChild(rem);
    tr.appendChild(tdRem);
    return tr;
  }

  function lerOperacoes() {
    var ops = [];
    var linhas = corpo.querySelectorAll("tr");
    for (var i = 0; i < linhas.length; i++) {
      var tr = linhas[i];
      var ativo = tr.querySelector(".op-ativo").value.trim().toUpperCase();
      var qtdTxt = tr.querySelector(".op-qtd").value.trim();
      var precoTxt = tr.querySelector(".op-preco").value.trim();
      if (!ativo && !qtdTxt && !precoTxt) continue; // linha vazia é ignorada
      if (!RE_ATIVO.test(ativo)) {
        return { erro: "Linha " + (i + 1) + ": código do ativo inválido (padrão da B3, como PETR4)." };
      }
      var qtd = numeroBR(qtdTxt);
      if (qtd === null || Math.floor(qtd) !== qtd || qtd <= 0) {
        return { erro: "Linha " + (i + 1) + ": quantidade deve ser um número inteiro positivo." };
      }
      var preco = numeroBR(precoTxt);
      if (preco === null || preco <= 0) {
        return { erro: "Linha " + (i + 1) + ": preço unitário inválido." };
      }
      var custos = centavosDeCampo(tr.querySelector(".op-custos"), false);
      if (custos === null) {
        return { erro: "Linha " + (i + 1) + ": custos inválidos." };
      }
      ops.push({ tipo: tr.querySelector(".op-tipo").value, ativo: ativo, quantidade: qtd,
                 preco: preco, custosCentavos: custos,
                 dayTrade: tr.querySelector(".op-dt").checked });
    }
    if (!ops.length) return { erro: "Informe ao menos uma operação do mês." };
    return { operacoes: ops };
  }

  function entrada() {
    var comp = campo("competencia").value;
    if (!/^\d{4}-\d{2}$/.test(comp || "")) return { erro: "Informe a competência (mês e ano)." };
    var lidas = lerOperacoes();
    if (lidas.erro) return lidas;
    var pc = centavosDeCampo(campo("prejuizo-comum"), false);
    var pd = centavosDeCampo(campo("prejuizo-dt"), false);
    var ic = centavosDeCampo(campo("irrf-comum"), false);
    var idt = centavosDeCampo(campo("irrf-dt"), false);
    if (pc === null || pd === null || ic === null || idt === null) {
      return { erro: "Prejuízo acumulado e IRRF do mês devem ser valores positivos." };
    }
    return { competencia: comp, operacoes: lidas.operacoes,
             prejuizoAcumuladoCentavos: { comum: pc, dayTrade: pd },
             irrfCentavos: { comum: ic, dayTrade: idt } };
  }

  var regras = null;
  fetch("/data/regras.json").then(function (r) {
    if (!r.ok) throw new Error("regras");
    return r.json();
  }).then(function (dados) {
    regras = dados.familias && dados.familias["bolsa"];
    if (!regras) throw new Error("regras");
    calcular();
  }).catch(function () {
    mostrarErro("Não foi possível carregar as regras. Recarregue a página.");
  });

  function linhaCaixa(nome, ap) {
    return [nome, N.moeda(ap.resultadoCentavos), N.moeda(ap.prejuizoUsadoCentavos),
            N.moeda(ap.baseCentavos), N.moeda(ap.impostoCentavos), N.moeda(ap.irrfCentavos),
            N.moeda(ap.devidoCentavos), N.moeda(ap.prejuizoRestanteCentavos)];
  }

  function calcular() {
    if (!regras) return;
    var e = entrada();
    if (e.erro) { mostrarErro(e.erro); return; }
    var r = B.apurar(regras, e);
    if (r.erro) { mostrarErro(r.erro); return; }
    res.textContent = "";
    var p = document.createElement("p");
    p.className = "resultado";
    if (r.darf.valorCentavos > 0) {
      p.appendChild(document.createTextNode("DARF " + r.darf.codigo + " de "));
      var forte = document.createElement("strong");
      forte.textContent = N.moeda(r.darf.valorCentavos);
      p.appendChild(forte);
      p.appendChild(document.createTextNode(", com vencimento em " + r.darf.vencimentoRotulo +
        " (último dia útil do mês seguinte, pela contagem de dias de semana)."));
    } else if (r.apuracao.comum.isento) {
      p.textContent = "Sem DARF no mês: as vendas de ações ficaram até o limite de " +
        N.moeda(r.isencao.limiteCentavos) + " e o ganho da caixa comum é isento.";
    } else {
      p.textContent = "Sem DARF no mês: não há imposto a recolher com estas operações.";
    }
    res.appendChild(p);
    res.appendChild(tabela(
      "Apuração de " + r.competencia + " por caixa. Prejuízo só compensa dentro da própria caixa.",
      ["Caixa", "Resultado do mês", "Prejuízo usado", "Base", "Imposto", "IRRF", "A recolher", "Prejuízo que fica"],
      [linhaCaixa("Comum (15%)", r.apuracao.comum), linhaCaixa("Day trade (20%)", r.apuracao.dayTrade)]));
    var ativos = Object.keys(r.posicoes);
    if (ativos.length) {
      res.appendChild(tabela(
        "Posição ao fim do mês, pelo preço médio com custos. É a base das próximas vendas.",
        ["Ativo", "Quantidade", "Custo total", "Preço médio"],
        ativos.map(function (a) {
          var pos = r.posicoes[a];
          return [a, String(pos.quantidade), N.moeda(pos.custoCentavos),
                  B.precoMedioTxt(pos.custoCentavos, pos.quantidade)];
        })));
    }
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
    det.appendChild(paragrafoAviso("Dedo-duro estimado para conferir o IRRF informado: " +
      N.moeda(r.irrfEstimadoCentavos.comum) + " na caixa comum e " +
      N.moeda(r.irrfEstimadoCentavos.dayTrade) + " no day trade."));
    r.avisos.forEach(function (a) { det.appendChild(paragrafoAviso(a)); });
    mem.appendChild(det);
    atualizarLink(e);
  }

  function atualizarLink(e) {
    var q = new URLSearchParams();
    q.set("comp", e.competencia);
    q.set("pc", String(e.prejuizoAcumuladoCentavos.comum / 100));
    q.set("pd", String(e.prejuizoAcumuladoCentavos.dayTrade / 100));
    q.set("ic", String(e.irrfCentavos.comum / 100));
    q.set("idt", String(e.irrfCentavos.dayTrade / 100));
    q.set("ops", e.operacoes.map(function (o) {
      return [o.tipo === "compra" ? "c" : "v", o.ativo, o.quantidade, String(o.preco),
              (o.custosCentavos / 100).toFixed(2), o.dayTrade ? "1" : "0"].join(":");
    }).join(";"));
    history.replaceState(null, "", "?" + q.toString());
    var a = document.getElementById("link-bolsa");
    if (a) a.href = "?" + q.toString();
  }

  function aplicarParams() {
    var qs = new URLSearchParams(location.search);
    var v;
    function valorValido(x) { return /^\d{1,13}(\.\d{1,2})?$/.test(x || ""); }
    if ((v = qs.get("comp")) && /^\d{4}-\d{2}$/.test(v)) campo("competencia").value = v;
    if ((v = qs.get("pc")) && valorValido(v)) campo("prejuizo-comum").value = v.replace(".", ",");
    if ((v = qs.get("pd")) && valorValido(v)) campo("prejuizo-dt").value = v.replace(".", ",");
    if ((v = qs.get("ic")) && valorValido(v)) campo("irrf-comum").value = v.replace(".", ",");
    if ((v = qs.get("idt")) && valorValido(v)) campo("irrf-dt").value = v.replace(".", ",");
    if ((v = qs.get("ops")) && v.length <= 8000) {
      var partes = v.split(";");
      var ops = [];
      var ok = partes.length <= 200;
      for (var i = 0; i < partes.length && ok; i++) {
        var f = partes[i].split(":");
        if (f.length !== 6 || (f[0] !== "c" && f[0] !== "v") || !RE_ATIVO.test(f[1]) ||
            !/^\d{1,9}$/.test(f[2]) || !/^\d{1,9}(\.\d{1,4})?$/.test(f[3]) ||
            !/^\d{1,13}(\.\d{1,2})?$/.test(f[4]) || (f[5] !== "0" && f[5] !== "1")) {
          ok = false;
          break;
        }
        ops.push({ tipo: f[0] === "c" ? "compra" : "venda", ativo: f[1], quantidade: +f[2],
                   preco: parseFloat(f[3]), custosCentavos: Math.round(parseFloat(f[4]) * 100),
                   dayTrade: f[5] === "1" });
      }
      if (ok && ops.length) {
        corpo.textContent = "";
        ops.forEach(function (op) { corpo.appendChild(criarLinha(op)); });
      }
    }
  }

  form.addEventListener("submit", function (ev) { ev.preventDefault(); calcular(); });
  campo("add-op").addEventListener("click", function () {
    var linha = criarLinha();
    corpo.appendChild(linha);
    var sel = linha.querySelector(".op-tipo");
    if (sel) sel.focus();
  });
  var colarToggle = campo("colar-toggle");
  var colarBox = campo("colar-box");
  if (colarToggle && colarBox) colarToggle.addEventListener("click", function () {
    var abrir = colarBox.hidden;
    colarBox.hidden = !abrir;
    colarToggle.setAttribute("aria-expanded", String(abrir));
    if (abrir) campo("lista").focus();
  });
  campo("importar-lista").addEventListener("click", function () {
    var lida = B.interpretarLista(campo("lista").value);
    if (lida.erro) { mostrarErro(lida.erro); return; }
    corpo.textContent = "";
    lida.operacoes.forEach(function (op) { corpo.appendChild(criarLinha(op)); });
    calcular();
  });
  campo("estimar-irrf").addEventListener("click", function () {
    if (!regras) return;
    var e = entrada();
    if (e.erro) { mostrarErro(e.erro); return; }
    e.irrfCentavos = { comum: 0, dayTrade: 0 };
    var r = B.apurar(regras, e);
    if (r.erro) { mostrarErro(r.erro); return; }
    campo("irrf-comum").value = fmtBR(r.irrfEstimadoCentavos.comum);
    campo("irrf-dt").value = fmtBR(r.irrfEstimadoCentavos.dayTrade);
    calcular();
  });
  var copiar = document.getElementById("copiar-bolsa");
  if (copiar) copiar.addEventListener("click", function () {
    if (!window.ObservatorioToast) return;
    window.ObservatorioToast.copiar(location.href, "Link copiado.").then(function (deu) {
      if (!deu) return;
      copiar.textContent = "Link copiado";
      setTimeout(function () { copiar.textContent = "Copiar link desta apuração"; }, 2000);
    });
  });
  aplicarParams();
})();
