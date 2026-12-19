// Cartão "Ouvir esta notícia": contador de reproduções e velocidade.
// O contador conta o primeiro play de cada carregamento de página, sem
// login e sem dado pessoal: o servidor guarda só o total por notícia, no
// mesmo Worker público das reações. É fogo e esquece: se o serviço
// estiver fora, a reprodução segue normal e nada na página depende dele.
// A velocidade é um grupo de pílulas (0,75x a 2x, padrão 1x): tocar numa
// pílula grava a taxa escolhida e aplica no áudio. A taxa é reaplicada
// a cada começo de reprodução (play, playing e loadedmetadata) e vira
// também o defaultPlaybackRate do elemento. Isso é necessário porque o
// Safari do iPhone cria o motor de mídia na hora do play e começa em
// 1x, descartando o playbackRate gravado com o áudio ainda não
// carregado (preload="none"). Foi o que o Leandro viu em produção com o
// controle antigo, um <select> que só aplicava a taxa no change: ele
// trocava a velocidade e a narração seguia em 1x.
(function () {
  "use strict";
  var API = "https://reacoes.observatoriodetaxas.tec.br/audio";
  document.querySelectorAll("audio[data-ouvir]").forEach(function (audio) {
    var slug = audio.getAttribute("data-ouvir");
    var contado = false;
    var taxa = 1;
    function aplicarTaxa() {
      audio.defaultPlaybackRate = taxa;
      if (audio.playbackRate !== taxa) {
        audio.playbackRate = taxa;
      }
    }
    audio.addEventListener("play", function () {
      aplicarTaxa();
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
    audio.addEventListener("playing", aplicarTaxa);
    audio.addEventListener("loadedmetadata", aplicarTaxa);
    var cartao = audio.closest(".ouvir");
    if (!cartao) return;
    var botoes = cartao.querySelectorAll("button[data-ouvir-taxa]");
    botoes.forEach(function (botao) {
      botao.addEventListener("click", function () {
        var nova = parseFloat(botao.getAttribute("data-ouvir-taxa"));
        if (!isFinite(nova) || nova <= 0) return;
        taxa = nova;
        botoes.forEach(function (outro) {
          var ativa = outro === botao;
          outro.classList.toggle("ativa", ativa);
          outro.setAttribute("aria-pressed", ativa ? "true" : "false");
        });
        aplicarTaxa();
      });
    });
  });
})();
