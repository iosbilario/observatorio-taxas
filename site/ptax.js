/* ptax.js — Consulta da PTAX por data (/ptax-por-data/).
   O núcleo (montar o índice, buscar o boletim de um dia, formatar) é puro e
   testado em node (tests/test_ptax.py); a fiação com o DOM roda só no
   navegador. Os dados vêm de /data/ptax.json, gerado por
   scripts/build_ptax.py a partir das séries 1, 10813 e 21619 do SGS. */
(function () {
  "use strict";

  var MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
               "agosto", "setembro", "outubro", "novembro", "dezembro"];

  /* asset: {series: {"1": [[iso, "5.6779"], ...]}} -> {cod: {datas: [iso...], valores: {iso: numero}}} */
  function montar(asset) {
    var saida = {};
    var series = (asset && asset.series) || {};
    Object.keys(series).forEach(function (cod) {
      var datas = [], valores = {};
      series[cod].forEach(function (par) {
        datas.push(par[0]);
        valores[par[0]] = parseFloat(par[1]);
      });
      datas.sort();
      saida[cod] = { datas: datas, valores: valores };
    });
    return saida;
  }

  /* Último índice com datas[i] <= iso (busca binária); -1 se não houver. */
  function piso(datas, iso) {
    var lo = 0, hi = datas.length - 1, achado = -1;
    while (lo <= hi) {
      var meio = (lo + hi) >> 1;
      if (datas[meio] <= iso) { achado = meio; lo = meio + 1; } else { hi = meio - 1; }
    }
    return achado;
  }

  /* Busca o boletim de uma moeda num dia.
     Retorna {estado, data, valor, anterior:{data, valor}|null, variacao}:
       "exata"    o dia tem boletim;
       "anterior" o dia não tem boletim (fim de semana ou feriado): vale o
                  último dia útil antes dele;
       "ultima"   o dia é depois do último boletim: vale o último;
       "antes"    o dia é anterior ao primeiro boletim da moeda. */
  function buscar(indice, cod, iso) {
    var s = indice[cod];
    if (!s || !s.datas.length) return { estado: "antes", primeira: null };
    var primeira = s.datas[0], ultima = s.datas[s.datas.length - 1];
    if (iso < primeira) return { estado: "antes", primeira: primeira };
    var i = piso(s.datas, iso);
    var data = s.datas[i];
    var valor = s.valores[data];
    var anterior = null, variacao = null;
    if (i > 0) {
      var da = s.datas[i - 1], va = s.valores[da];
      anterior = { data: da, valor: va };
      if (va) variacao = (valor / va - 1) * 100;
    }
    var estado;
    if (data === iso) {
      estado = "exata";
    } else if (iso > ultima) {
      // Depois do último boletim: fim de semana nunca terá boletim (vale o
      // dia útil anterior); dia útil é futuro ou ainda não publicado.
      var semana = new Date(iso + "T00:00:00Z").getUTCDay();
      estado = (semana === 0 || semana === 6) ? "anterior" : "ultima";
    } else {
      estado = "anterior";
    }
    return { estado: estado, data: data, valor: valor, anterior: anterior, variacao: variacao };
  }

  function fmt(valor, casas) {
    var partes = valor.toFixed(casas).split(".");
    partes[0] = partes[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return partes.join(",");
  }

  function fmtData(iso) {
    var p = iso.split("-");
    return p[2] + "/" + p[1] + "/" + p[0];
  }

  function dataLonga(iso) {
    var p = iso.split("-");
    return (+p[2]) + " de " + MESES[+p[1] - 1] + " de " + p[0];
  }

  var api = { montar: montar, buscar: buscar, fmt: fmt, fmtData: fmtData, dataLonga: dataLonga };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof window !== "undefined") window.ObsPtax = api;
  if (typeof document === "undefined") return;

  // ------------------------------------------------------------ navegador
  var NOMES = { "1": "Dólar PTAX de venda", "10813": "Dólar PTAX de compra", "21619": "Euro PTAX de venda" };
  var CASAS = { "1": 4, "10813": 4, "21619": 4 };

  function pronto(fn) { if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn); else fn(); }
  pronto(function () {
    var raiz = document.getElementById("ptax-por-data");
    if (!raiz || !window.fetch) return;
    var padrao = JSON.parse(raiz.getAttribute("data-padrao"));
    var form = document.getElementById("form-ptax");
    var moeda = document.getElementById("moeda");
    var dia = document.getElementById("dia");
    var saida = document.getElementById("resultado");
    var indice = null;

    function el(tag, txt, cls) { var n = document.createElement(tag); if (txt != null) n.textContent = txt; if (cls) n.className = cls; return n; }

    function mostrar(r, cod, pedido) {
      saida.textContent = "";
      if (r.estado === "antes") {
        saida.appendChild(el("p", NOMES[cod] + " ainda não tinha boletim em " + dataLonga(pedido) +
          ": a série começa em " + dataLonga(r.primeira) + ". Escolha uma data a partir dela.", "erro"));
        return;
      }
      var frase = el("p", null, "resultado");
      var nome = NOMES[cod];
      var rotulo = r.estado === "exata" ? " em " + dataLonga(r.data)
        : r.estado === "ultima" ? ": último boletim, de " + dataLonga(r.data)
        : " no último dia útil antes de " + dataLonga(pedido) + ", " + dataLonga(r.data);
      frase.appendChild(document.createTextNode(nome + rotulo + ": "));
      var forte = el("strong", "R$ " + fmt(r.valor, CASAS[cod]));
      frase.appendChild(forte);
      saida.appendChild(frase);
      if (r.estado !== "exata") {
        saida.appendChild(el("p", r.estado === "ultima"
          ? "O Banco Central ainda não publicou boletim para " + dataLonga(pedido) + "."
          : "Não há boletim PTAX em " + dataLonga(pedido) + " (fim de semana ou feriado); vale o do dia útil anterior.", "aviso"));
      }
      if (r.anterior) {
        var sinal = r.variacao > 0 ? "+" : r.variacao < 0 ? "−" : "";
        var abs = Math.abs(r.variacao).toFixed(2).replace(".", ",");
        saida.appendChild(el("p", "No dia útil anterior (" + fmtData(r.anterior.data) + "), era R$ " +
          fmt(r.anterior.valor, CASAS[cod]) + ": variação de " + sinal + abs + "% no dia.", "aviso"));
      }
    }

    function consultar() {
      if (!indice) return;
      var cod = moeda.value, pedido = dia.value;
      if (!/^\d{4}-\d{2}-\d{2}$/.test(pedido)) return;
      mostrar(buscar(indice, cod, pedido), cod, pedido);
      if (window.history && window.history.replaceState) {
        window.history.replaceState(null, "", "?moeda=" + encodeURIComponent(cod) + "&data=" + encodeURIComponent(pedido));
      }
    }

    fetch("/data/ptax.json").then(function (resp) { return resp.json(); }).then(function (asset) {
      indice = montar(asset);
      var q = new URLSearchParams(window.location.search);
      var m = q.get("moeda"), d = q.get("data");
      if (m && NOMES[m]) moeda.value = m;
      if (d && /^\d{4}-\d{2}-\d{2}$/.test(d)) dia.value = d;
      consultar();
    }).catch(function () {
      saida.textContent = "";
      saida.appendChild(el("p", "Não foi possível carregar o histórico da PTAX agora. A tabela abaixo traz os boletins mais recentes.", "erro"));
    });

    form.addEventListener("submit", function (ev) { ev.preventDefault(); consultar(); });
    moeda.addEventListener("change", consultar);
    dia.addEventListener("change", consultar);
    if (padrao && padrao.ultima) { dia.max = padrao.ultima; }
  });
})();
