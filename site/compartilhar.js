// Compartilhar notícia: Instagram pelo compartilhamento nativo do
// aparelho (não existe endereço web de compartilhamento do Instagram)
// e copiar link. Sem script de terceiros, mesma origem, dentro da CSP.
(function () {
  "use strict";
  function confirmar(botao, texto) {
    var caixa = botao.closest(".compartilhar");
    var alvo = caixa ? caixa.querySelector(".confirmacao") : null;
    if (alvo) { alvo.textContent = texto; }
  }
  function avisar(texto, copiou) {
    if (!window.ObservatorioToast) return;
    window.ObservatorioToast.mostrar({
      title: texto,
      tone: copiou ? "success" : "danger",
      duration: copiou ? 5000 : 7000
    });
  }
  function copiar(botao, url, texto) {
    function manual() {
      var campo = document.createElement("textarea");
      campo.value = url;
      campo.setAttribute("readonly", "");
      campo.style.position = "absolute";
      campo.style.left = "-9999px";
      document.body.appendChild(campo);
      campo.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      document.body.removeChild(campo);
      confirmar(botao, ok ? texto : "Copie o link da barra de endereço.");
      avisar(ok ? texto : "Não foi possível copiar o link.", ok);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(function () {
        confirmar(botao, texto);
        avisar(texto, true);
      }, manual);
    } else {
      manual();
    }
  }
  document.querySelectorAll("[data-compartilhar-nativo]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      var dados = { title: botao.getAttribute("data-titulo"),
                    url: botao.getAttribute("data-url") };
      if (navigator.share) {
        navigator.share(dados).catch(function (erro) {
          if (!erro || erro.name !== "AbortError") {
            copiar(botao, dados.url,
                   "Link copiado. Cole no Instagram para compartilhar.");
          }
        });
      } else {
        copiar(botao, dados.url,
               "Link copiado. Cole no Instagram para compartilhar.");
      }
    });
  });
  document.querySelectorAll("[data-copiar-link]").forEach(function (botao) {
    botao.addEventListener("click", function () {
      copiar(botao, botao.getAttribute("data-url"), "Link copiado.");
    });
  });
})();
