// Cartão "Ouvir esta notícia": contador de reproduções e velocidade.
// O contador conta o primeiro play de cada carregamento de página, sem
// login e sem dado pessoal: o servidor guarda só o total por notícia, no
// mesmo Worker público das reações. É fogo e esquece: se o serviço
// estiver fora, a reprodução segue normal e nada na página depende dele.
// A velocidade é uma pílula única no canto direito da linha do player,
// mostrando a taxa atual (padrão 1×): tocar nela abre um menu suspenso
// compacto com as taxas (0,5× a 2×); escolher uma opção fecha o menu,
// troca o rótulo da pílula e aplica a taxa no áudio. O menu também fecha
// ao tocar fora do cartão ou com Escape. A taxa é reaplicada a cada
// começo de reprodução (play, playing e loadedmetadata) e vira também
// o defaultPlaybackRate do elemento. Isso é necessário porque o Safari
// do iPhone cria o motor de mídia na hora do play e começa em 1x,
// descartando o playbackRate gravado com o áudio ainda não carregado
// (preload="none"). Foi o que o Leandro viu em produção com o controle
// antigo, um <select> que só aplicava a taxa no change: ele trocava a
// velocidade e a narração seguia em 1x.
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
    var botao = cartao.querySelector(".velocidade-botao");
    var menu = cartao.querySelector(".velocidade-menu");
    if (!botao || !menu) return;
    var opcoes = menu.querySelectorAll("button[data-ouvir-taxa]");
    function abrirMenu() {
      menu.hidden = false;
      botao.setAttribute("aria-expanded", "true");
    }
    function fecharMenu() {
      menu.hidden = true;
      botao.setAttribute("aria-expanded", "false");
    }
    botao.addEventListener("click", function () {
      if (menu.hidden) abrirMenu();
      else fecharMenu();
    });
    document.addEventListener("click", function (evento) {
      if (!menu.hidden && !cartao.contains(evento.target)) fecharMenu();
    });
    document.addEventListener("keydown", function (evento) {
      if (evento.key === "Escape" && !menu.hidden) {
        fecharMenu();
        botao.focus();
      }
    });
    opcoes.forEach(function (opcao) {
      opcao.addEventListener("click", function () {
        var nova = parseFloat(opcao.getAttribute("data-ouvir-taxa"));
        if (!isFinite(nova) || nova <= 0) return;
        taxa = nova;
        opcoes.forEach(function (outra) {
          outra.setAttribute("aria-selected",
            outra === opcao ? "true" : "false");
        });
        botao.textContent = opcao.textContent;
        botao.setAttribute("aria-label",
          "Velocidade da narração: " + opcao.textContent);
        botao.classList.toggle("diferente", nova !== 1);
        aplicarTaxa();
        fecharMenu();
        botao.focus();
      });
    });
  });
})();
