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

/* Aviso de coleta velha. O header carrega, em data-ultima-conferencia,
   o instante em que a coleta conferiu as fontes pela última vez
   (conferido_em do docs/data/meta.json, replicado pelo sync_nav.py).
   É sinal de vida, não última publicação: período quieto sem número
   novo não dispara o aviso. Se a conferência passar de 12 horas do
   relógio do visitante, aparece um aviso discreto abaixo do header.
   A comparação é no navegador de propósito: o aviso precisa aparecer
   justamente quando a coleta para. Sem JavaScript, nada muda. */
(function () {
  "use strict";
  var LIMITE_MS = 12 * 60 * 60 * 1000;
  var site = document.querySelector(".nav-site[data-ultima-conferencia]");
  if (!site || !site.getAttribute) return;
  var iso = site.getAttribute("data-ultima-conferencia");
  var publicado = Date.parse(iso || "");
  if (!publicado || Date.now() - publicado <= LIMITE_MS) return;
  var en = (document.documentElement.lang || "").toLowerCase().indexOf("en") === 0;
  var quando = new Date(publicado).toLocaleString(en ? "en-US" : "pt-BR",
    { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
  var aviso = document.createElement("div");
  aviso.className = "alerta-coleta";
  aviso.setAttribute("role", "status");
  var p = document.createElement("p");
  p.textContent = en
    ? "Heads up: the last recorded check of the sources here was on " + quando +
      ", more than 12 hours ago. Collection tries to check every hour and only publishes when something changes, so treat the numbers as possibly stale."
    : "Atenção: a última conferência registrada das fontes aqui foi em " + quando +
      ", há mais de 12 horas. A coleta tenta conferir de hora em hora e só publica quando algo muda, então trate os números como possivelmente desatualizados.";
  aviso.appendChild(p);
  site.parentNode.insertBefore(aviso, site.nextSibling);
})();
