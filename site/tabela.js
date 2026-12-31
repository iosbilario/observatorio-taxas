/* =========================================================================
   Tabela de instituições (padrão da família Table do Refy Design,
   especificação lida pelo MCP do Refy, @refy-design/web 1.43.0: busca
   para listas longas, cabeçalhos ordenáveis com ciclo crescente,
   decrescente e ordem original, Enter ou Espaço no cabeçalho ordena,
   números com align="num").

   A tabela nasce completa e legível no HTML gerado (scripts/build_juros.py);
   este script é melhoria progressiva: sem JavaScript, nenhuma linha some
   e nenhum controle morto aparece (os controles nascem escondidos e os
   botões de ordenação só existem depois que o script os cria).

   Comportamento exercitado pela bancada de Node, tests/tabela_harness.js.
   ========================================================================= */
"use strict";

function tabelaNormalizar(texto) {
  return (texto || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

function tabelaNumero(texto) {
  var limpo = (texto || "").replace(/%/g, "").replace(/\s/g, "")
    .replace(/\./g, "").replace(",", ".");
  var n = parseFloat(limpo);
  return isNaN(n) ? Number.NEGATIVE_INFINITY : n;
}

function iniciarTabela(tabela) {
  var secao = tabela.closest("section");
  if (!secao) return;
  var controles = secao.querySelector("[data-tabela-controles]");
  var tbody = tabela.querySelector("tbody");
  var vazia = tabela.querySelector("[data-tabela-vazia]");
  var linhas = Array.prototype.slice.call(tbody.querySelectorAll("tr"));
  var cabecalhos = Array.prototype.slice.call(
    tabela.querySelectorAll("thead th"));
  var colunaPadrao = 0;
  cabecalhos.forEach(function (th, i) {
    if (th.getAttribute("aria-sort")) colunaPadrao = i;
  });
  var estado = { coluna: colunaPadrao, direcao: "asc" };

  function valor(linha, coluna) {
    var celula = linha.children[coluna];
    var texto = celula ? celula.textContent : "";
    return cabecalhos[coluna].getAttribute("data-ordem") === "numero"
      ? tabelaNumero(texto)
      : tabelaNormalizar(texto);
  }

  function aplicarOrdenacao() {
    var ordenadas = linhas.map(function (linha, i) {
      return { linha: linha, original: i };
    });
    if (estado) {
      var coluna = estado.coluna;
      var sinal = estado.direcao === "asc" ? 1 : -1;
      ordenadas.sort(function (a, b) {
        var va = valor(a.linha, coluna);
        var vb = valor(b.linha, coluna);
        if (va < vb) return -1 * sinal;
        if (va > vb) return 1 * sinal;
        return a.original - b.original;
      });
    }
    ordenadas.forEach(function (item) { tbody.appendChild(item.linha); });
    cabecalhos.forEach(function (th) { th.removeAttribute("aria-sort"); });
    var ativo = estado ? cabecalhos[estado.coluna] : cabecalhos[colunaPadrao];
    ativo.setAttribute("aria-sort",
      estado && estado.direcao === "desc" ? "descending" : "ascending");
  }

  cabecalhos.forEach(function (th, coluna) {
    if (!th.getAttribute("data-ordem")) return;
    var botao = document.createElement("button");
    botao.setAttribute("type", "button");
    botao.setAttribute("class", "tabela-ordena");
    while (th.firstChild) botao.appendChild(th.firstChild);
    th.appendChild(botao);
    botao.addEventListener("click", function () {
      if (!estado || estado.coluna !== coluna) {
        estado = { coluna: coluna, direcao: "asc" };
      } else if (estado.direcao === "asc") {
        estado = { coluna: coluna, direcao: "desc" };
      } else {
        estado = null;
      }
      aplicarOrdenacao();
    });
  });

  if (controles) {
    controles.removeAttribute("hidden");
    var entrada = controles.querySelector("[data-tabela-busca]");
    var status = controles.querySelector("[data-tabela-status]");
    if (entrada) {
      entrada.addEventListener("input", function () {
        var busca = tabelaNormalizar(entrada.value);
        var visiveis = 0;
        linhas.forEach(function (linha) {
          var nome = tabelaNormalizar(
            linha.children[1] ? linha.children[1].textContent : "");
          var mostra = !busca || nome.indexOf(busca) !== -1;
          linha.hidden = !mostra;
          if (mostra) visiveis += 1;
        });
        if (vazia) {
          vazia.hidden = visiveis !== 0;
          if (visiveis === 0 && busca) {
            var celula = vazia.querySelector("td");
            if (celula) {
              celula.textContent = "Nenhuma instituição encontrada para “" +
                entrada.value + "”. Apague o texto da busca para ver a " +
                "tabela completa.";
            }
          }
        }
        if (status) {
          status.textContent = busca
            ? visiveis + " de " + linhas.length +
              (linhas.length === 1 ? " instituição" : " instituições")
            : "";
        }
      });
    }
  }
}

function iniciarTabelas() {
  Array.prototype.forEach.call(
    document.querySelectorAll("table[data-tabela]"), iniciarTabela);
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", iniciarTabelas);
} else {
  iniciarTabelas();
}
