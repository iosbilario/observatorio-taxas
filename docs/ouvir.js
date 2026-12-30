// Cartão "Ouvir esta notícia": player, contador de reproduções e
// velocidade. O player é o porte estático da família AudioPlayer do
// Refy Design: tocar e pausar num botão só (o ícone e o aria-pressed
// acompanham o estado pelos eventos play, playing, pause e ended do
// elemento, e o timeupdate ressincroniza os dois com o estado real,
// para o botão refletir também o play e o pause que vêm dos controles
// do sistema, sem clique no botão),
// linha do tempo em input range com tempo decorrido e total, saltos de
// 15 segundos e a duração total visível antes de carregar, vinda do
// atributo max da linha (o audio_segundos da matéria); quando os
// metadados chegam, a duração real refina o total e o máximo da linha.
// Arrastar a linha move o currentTime na hora (evento input) e o
// aria-valuetext anuncia a posição no formato "2:34 de 11:37". O
// elemento <audio> não tem controles nativos: fica visualmente oculto
// e quem o dirige é este script.
// O contador conta o primeiro play de cada carregamento de página, sem
// login e sem dado pessoal: o servidor guarda só o total por notícia, no
// mesmo Worker público das reações. É fogo e esquece: se o serviço
// estiver fora, a reprodução segue normal e nada na página depende dele.
// A velocidade é uma pílula única no canto direito da linha do topo,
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
  function formatar(segundos) {
    var total = Math.max(0, Math.floor(segundos || 0));
    var minutos = Math.floor(total / 60);
    var resto = total % 60;
    return minutos + ":" + (resto < 10 ? "0" : "") + resto;
  }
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
    // Player (padrão AudioPlayer): controles próprios sobre o <audio>.
    var botaoPlay = cartao.querySelector("[data-player-play]");
    var botaoVoltar = cartao.querySelector("[data-player-voltar]");
    var botaoAvancar = cartao.querySelector("[data-player-avancar]");
    var linha = cartao.querySelector("[data-player-linha]");
    var decorrido = cartao.querySelector("[data-player-decorrido]");
    var total = cartao.querySelector("[data-player-total]");
    var iconePlay = cartao.querySelector("[data-player-icone-play]");
    var iconePausa = cartao.querySelector("[data-player-icone-pausa]");
    var duracaoDeclarada = linha
      ? parseFloat(linha.getAttribute("max")) || 0 : 0;
    var buscando = false;
    function duracaoTotal() {
      return isFinite(audio.duration) && audio.duration > 0
        ? audio.duration : duracaoDeclarada;
    }
    function pintarProgresso() {
      var atual = audio.currentTime || 0;
      var base = duracaoTotal();
      if (decorrido) decorrido.textContent = formatar(atual);
      if (!linha) return;
      if (!buscando) linha.value = Math.floor(atual);
      var pct = base > 0 ? Math.min(100, (atual / base) * 100) : 0;
      if (linha.style && linha.style.setProperty) {
        linha.style.setProperty("--progresso", pct + "%");
      }
      linha.setAttribute("aria-valuetext",
        formatar(atual) + " de " + formatar(base));
    }
    function pintarPlay() {
      var tocando = !audio.paused && !audio.ended;
      // Os ícones são <svg>, e no WebKit do iPhone a propriedade
      // hidden de um <svg> não reflete no atributo: atribuir
      // svg.hidden só cria uma propriedade solta, o atributo nunca
      // muda e a regra do CSS, que lê o atributo (.ouvir-botao
      // svg[hidden]), nunca casa. Foi o defeito que o Leandro viu no
      // iPhone em 30/12/2026: a narração tocando e o botão preso no
      // triângulo de tocar. A troca é pelo atributo, que vale para
      // <svg> em todo navegador.
      if (iconePlay) {
        if (tocando) iconePlay.setAttribute("hidden", "");
        else iconePlay.removeAttribute("hidden");
      }
      if (iconePausa) {
        if (tocando) iconePausa.removeAttribute("hidden");
        else iconePausa.setAttribute("hidden", "");
      }
      if (botaoPlay) {
        botaoPlay.setAttribute("aria-pressed", tocando ? "true" : "false");
        botaoPlay.setAttribute("aria-label",
          tocando ? "Pausar a narração" : "Ouvir a narração");
      }
    }
    if (botaoPlay) {
      botaoPlay.addEventListener("click", function () {
        if (audio.paused || audio.ended) {
          var promessa = audio.play();
          if (promessa && promessa.catch) {
            promessa.catch(function () { /* navegador recusou; o estado
              continua pintado pelos eventos do elemento */ });
          }
        } else {
          audio.pause();
        }
      });
    }
    audio.addEventListener("play", pintarPlay);
    audio.addEventListener("playing", pintarPlay);
    audio.addEventListener("pause", pintarPlay);
    audio.addEventListener("ended", pintarPlay);
    audio.addEventListener("timeupdate", function () {
      pintarProgresso();
      // Se um play ou pause dos controles do sistema (tela bloqueada,
      // fone, central do aparelho) não entregou o evento ao script, o
      // timeupdate seguinte devolve o botão ao estado real do áudio.
      pintarPlay();
    });
    audio.addEventListener("loadedmetadata", function () {
      var base = duracaoTotal();
      if (linha) linha.setAttribute("max", String(Math.floor(base)));
      if (total) total.textContent = formatar(base);
      pintarProgresso();
    });
    if (linha) {
      linha.addEventListener("input", function () {
        buscando = true;
        audio.currentTime = parseFloat(linha.value) || 0;
        pintarProgresso();
      });
      linha.addEventListener("change", function () {
        buscando = false;
        pintarProgresso();
      });
    }
    function saltar(delta) {
      var base = duracaoTotal();
      var alvo = (audio.currentTime || 0) + delta;
      if (alvo < 0) alvo = 0;
      if (base > 0 && alvo > base) alvo = base;
      audio.currentTime = alvo;
      pintarProgresso();
    }
    if (botaoVoltar) {
      botaoVoltar.addEventListener("click", function () { saltar(-15); });
    }
    if (botaoAvancar) {
      botaoAvancar.addEventListener("click", function () { saltar(15); });
    }
    pintarPlay();
    pintarProgresso();
    // Velocidade: pílula e menu suspenso.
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
