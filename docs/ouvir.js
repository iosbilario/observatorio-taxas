// Contador de reproduções da narração "Ouvir esta notícia".
// Conta o primeiro play de cada carregamento de página, sem login e sem
// dado pessoal: o servidor guarda só o total por notícia, no mesmo
// Worker público das reações. É fogo e esquece: se o serviço estiver
// fora, a reprodução segue normal e nada na página depende dele.
(function () {
  "use strict";
  var API = "https://reacoes.observatoriodetaxas.tec.br/audio";
  document.querySelectorAll("audio[data-ouvir]").forEach(function (audio) {
    var slug = audio.getAttribute("data-ouvir");
    var contado = false;
    audio.addEventListener("play", function () {
      if (contado) return;
      contado = true;
      try {
        fetch(API, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Ouvir": "1" },
          body: JSON.stringify({ slug: slug }),
          keepalive: true,
        }).catch(function () { /* contador fora não atrapalha ouvir */ });
      } catch (e) { /* idem */ }
    });
  });
})();
