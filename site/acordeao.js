/* Comportamento do acordeão de perguntas frequentes (padrão da família
   Accordion do Refy Design, @refy-design/web 1.43.0, portado para o site
   estático; o estilo mora em docs/acordeao.css).
 *
 * Progressivo: sem JavaScript, todos os painéis nascem visíveis e os
 * botões nascem com aria-expanded="true", que é o estado estático
 * verdadeiro. Com JavaScript, o estado inicial da família é aplicado na
 * carga: primeiro item aberto (o `defaultValue` da família, o item mais
 * lido) e os demais fechados, no tipo `multiple` (abrir um não fecha os
 * outros). Enter e Espaço são o clique nativo do <button>; as setas
 * ↑/↓ andam entre os títulos do mesmo acordeão e Home/End vão ao
 * primeiro/último, pelo padrão de teclado de acordeão (WAI-APG), que a
 * família resume a Tab + Enter/Espaço. */
(function () {
  "use strict";

  function botoes(raiz) {
    return Array.prototype.slice.call(raiz.querySelectorAll(".acordeao-botao"));
  }

  function definir(botao, aberto) {
    botao.setAttribute("aria-expanded", aberto ? "true" : "false");
    var painel = document.getElementById(botao.getAttribute("aria-controls"));
    if (painel) painel.hidden = !aberto;
  }

  function alternar(botao) {
    definir(botao, botao.getAttribute("aria-expanded") !== "true");
  }

  function botaoDoAlvo(raiz, alvo) {
    var no = alvo;
    while (no && no !== raiz) {
      if (no.classList && no.classList.contains("acordeao-botao")) return no;
      no = no.parentNode;
    }
    return null;
  }

  function aoTeclar(raiz, evento) {
    var botao = botaoDoAlvo(raiz, evento.target);
    if (!botao) return;
    var lista = botoes(raiz);
    var i = lista.indexOf(botao);
    if (i < 0) return;
    var destino = null;
    if (evento.key === "ArrowDown") destino = lista[(i + 1) % lista.length];
    else if (evento.key === "ArrowUp") destino = lista[(i - 1 + lista.length) % lista.length];
    else if (evento.key === "Home") destino = lista[0];
    else if (evento.key === "End") destino = lista[lista.length - 1];
    if (destino) {
      evento.preventDefault();
      destino.focus();
    }
  }

  function iniciar(raiz) {
    if (raiz.getAttribute("data-acordeao-pronto")) return;
    raiz.setAttribute("data-acordeao-pronto", "1");
    var lista = botoes(raiz);
    lista.forEach(function (botao, i) { definir(botao, i === 0); });
    raiz.addEventListener("click", function (evento) {
      var botao = botaoDoAlvo(raiz, evento.target);
      if (botao) alternar(botao);
    });
    raiz.addEventListener("keydown", function (evento) { aoTeclar(raiz, evento); });
  }

  function iniciarTodos() {
    var raizes = document.querySelectorAll("[data-acordeao]");
    Array.prototype.forEach.call(raizes, iniciar);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", iniciarTodos);
  } else {
    iniciarTodos();
  }
})();
