/* nav.js — Menu compacto do header (botão "Menu").

   O header é HTML estático (partials/nav.html, replicado por
   scripts/sync_nav.py). Abaixo da largura em que marca, links, GitHub e tema
   cabem em uma linha (nav.css, @media max-width 1239px), os links descem
   para uma segunda linha. Este script só recolhe essa linha atrás do botão
   "Menu": sem JavaScript, o botão continua escondido e os links ficam
   visíveis na segunda linha.

   - aria-expanded no botão indica o estado; aria-controls aponta o <nav>;
   - Enter e Espaço abrem e fecham (é um <button>);
   - Escape fecha e devolve o foco ao botão;
   - clicar fora fecha; passar para a largura larga fecha. */
(function () {
  "use strict";
  var site = document.querySelector(".nav-site");
  var botao = site && site.querySelector("[data-nav-menu]");
  var nav = site && site.querySelector("#nav-principal");
  if (!botao || !nav) return;
  var estreito = window.matchMedia("(max-width: 1239px)");

  function define(aberto, devolverFoco) {
    botao.setAttribute("aria-expanded", aberto ? "true" : "false");
    botao.setAttribute("aria-label", aberto ? "Fechar menu" : "Abrir menu");
    site.classList.toggle("nav-aberto", aberto);
    if (!aberto && devolverFoco) botao.focus();
  }

  site.classList.add("nav-js");
  botao.hidden = false;
  define(false, false);

  botao.addEventListener("click", function () {
    define(botao.getAttribute("aria-expanded") !== "true", false);
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape" && botao.getAttribute("aria-expanded") === "true") {
      ev.preventDefault();
      define(false, true);
    }
  });
  document.addEventListener("click", function (ev) {
    if (botao.getAttribute("aria-expanded") === "true" && !site.contains(ev.target)) define(false, false);
  });
  function aoMudar() { if (!estreito.matches) define(false, false); }
  if (estreito.addEventListener) estreito.addEventListener("change", aoMudar);
  else if (estreito.addListener) estreito.addListener(aoMudar);
})();
