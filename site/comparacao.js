"use strict";
/* Tabela comparativa, padrão da família ComparisonTable do Refy Design:
   opções lado a lado, um critério por linha. Este script cuida do teclado
   da região rolável, no contrato da família: Tab foca a região e as setas
   ← e → rolam as colunas quando a tabela é mais larga que a tela. A
   coluna do critério fica fixa pelo CSS (docs/comparacao.css). A
   delegação no documento alcança a tabela assada e a que o
   docs/comparador-renda-fixa.js reconstrói a cada comparação, sem
   religar nada. */
(function () {
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft") return;
    var caixa = ev.target && ev.target.closest ? ev.target.closest(".comp-rolagem") : null;
    if (!caixa) return;
    var passo = Math.max(120, Math.round((caixa.clientWidth || 0) * 0.6));
    caixa.scrollLeft += ev.key === "ArrowRight" ? passo : -passo;
    ev.preventDefault();
  });
})();
