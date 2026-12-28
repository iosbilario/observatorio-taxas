/* api.js — Swagger UI da página /api/.

   Carrega a especificação OpenAPI do próprio site (../openapi.json) na
   interface do Swagger UI 5.36.0, auto-hospedada nesta pasta
   (swagger-ui-bundle.js e swagger-ui.css, pacote swagger-ui-dist,
   Apache-2.0). Os endereços da API são GET públicos, sem autenticação,
   então o "Try it out" funciona no navegador de quem visita.

   validatorUrl desligado: sem ele, o Swagger UI mostraria um selo de
   validação servido por validator.swagger.io, um serviço de fora que a
   política de segurança da página não libera e de que ela não precisa. */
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
