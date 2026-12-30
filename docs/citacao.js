"use strict";
/* Citação de fonte, padrão da família Citation do Refy Design: o marcador
   [n] abre o cartão da fonte ao passar o mouse ou ao receber foco (só CSS,
   em docs/nav.css). Este script cuida do toque e do teclado: tocar ou
   Enter/Espaço fixa ou fecha o cartão, Esc fecha e devolve o foco ao
   marcador, e tocar fora fecha o que estiver aberto. Um cartão por vez. */
(function () {
  var abertos = [];

  function fechar(cit, devolverFoco) {
    cit.classList.remove("aberta");
    var marca = cit.querySelector(".cit-marca");
    if (marca) {
      marca.setAttribute("aria-expanded", "false");
      if (devolverFoco) marca.focus();
    }
    abertos = abertos.filter(function (c) { return c !== cit; });
  }

  function abrir(cit) {
    abertos.slice().forEach(function (c) { fechar(c, false); });
    cit.classList.add("aberta");
    var marca = cit.querySelector(".cit-marca");
    if (marca) marca.setAttribute("aria-expanded", "true");
    abertos.push(cit);
  }

  document.addEventListener("click", function (ev) {
    var marca = ev.target.closest ? ev.target.closest(".cit-marca") : null;
    if (marca) {
      var cit = marca.closest(".cit");
      if (cit.classList.contains("aberta")) fechar(cit, false);
      else abrir(cit);
      return;
    }
    if (ev.target.closest && ev.target.closest(".cit-cartao")) return;
    abertos.slice().forEach(function (c) { fechar(c, false); });
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape" && ev.key !== "Esc") return;
    if (abertos.length) {
      var cit = abertos[abertos.length - 1];
      fechar(cit, true);
      ev.preventDefault();
      return;
    }
    var ativa = document.activeElement;
    var dono = ativa && ativa.closest ? ativa.closest(".cit") : null;
    if (dono && ativa !== dono.querySelector(".cit-marca")) {
      var marca = dono.querySelector(".cit-marca");
      if (marca) marca.focus();
    }
  });
})();
