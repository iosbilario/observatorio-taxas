// Cartão "Ouvir esta notícia": contador de reproduções e velocidade.
// O contador conta o primeiro play de cada carregamento de página, sem
// login e sem dado pessoal: o servidor guarda só o total por notícia, no
// mesmo Worker público das reações. É fogo e esquece: se o serviço
// estiver fora, a reprodução segue normal e nada na página depende dele.
// O seletor de velocidade do cartão só muda o playbackRate do áudio.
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
    var cartao = audio.closest(".ouvir");
    var seletor = cartao
      ? cartao.querySelector("select[data-ouvir-velocidade]")
      : null;
    if (seletor) {
      seletor.addEventListener("change", function () {
        var taxa = parseFloat(seletor.value);
        if (isFinite(taxa) && taxa > 0) {
          audio.playbackRate = taxa;
        }
      });
    }
  });
})();
