/* api.js — Swagger UI da página /api/.

   Carrega a especificação OpenAPI do próprio site (../openapi.json) na
   interface do Swagger UI 5.36.0, auto-hospedada nesta pasta
   (swagger-ui-bundle.js e swagger-ui.css, pacote swagger-ui-dist,
   Apache-2.0). Os endereços da API são GET públicos, sem autenticação,
   então o "Try it out" funciona no navegador de quem visita.

   validatorUrl desligado: sem ele, o Swagger UI mostraria um selo de
   validação servido por validator.swagger.io, um serviço de fora que a
   política de segurança da página não libera e de que ela não precisa. */
/* Toast do Refy (Mapa 2, item 7) nos campos de cópia do Swagger UI:
   os botões de copiar dos trechos de código são do próprio Swagger
   (a caixa .copy-to-clipboard), então a confirmação da casa entra por
   delegação de clique, sem tocar no pacote de terceiros. O Swagger não
   informa se a cópia deu certo; quem informa é o evento "copy" do
   navegador, que só dispara quando ela acontece. O clique é ouvido na
   captura, antes da cópia, e o aviso sai no tick seguinte, depois dela. */
(function () {
  "use strict";
  var copiou = false;
  document.addEventListener("copy", function () { copiou = true; }, true);
  document.addEventListener("click", function (evento) {
    var alvo = evento.target && evento.target.closest
      ? evento.target.closest(".copy-to-clipboard") : null;
    if (!alvo) return;
    copiou = false;
    setTimeout(function () {
      if (!window.ObservatorioToast) return;
      if (copiou) {
        window.ObservatorioToast.sucesso(
          "Copiado.", "O conteúdo do campo foi para a área de transferência.");
      } else {
        window.ObservatorioToast.erro("Não foi possível copiar.");
      }
    }, 0);
  }, true);
})();

window.addEventListener("load", function () {
  "use strict";
  if (typeof SwaggerUIBundle === "undefined") return;
  window.ui = SwaggerUIBundle({
    url: "../openapi.json",
    dom_id: "#swagger-ui",
    deepLinking: true,
    tryItOutEnabled: true,
    validatorUrl: null,
    presets: [SwaggerUIBundle.presets.apis],
    layout: "BaseLayout"
  });
});
