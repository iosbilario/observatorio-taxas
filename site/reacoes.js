// Reações com emoji na notícia. Sem login e sem dado pessoal: a
// escolha do leitor fica só neste navegador e o servidor guarda só a
// contagem por notícia e emoji. Se o serviço estiver fora, a leitura
// segue normal e a escolha continua guardada aqui.
(function () {
  "use strict";
  var API = "https://reacoes.observatoriodetaxas.tec.br/";
  document.querySelectorAll("[data-reacoes]").forEach(function (caixa) {
    var slug = caixa.getAttribute("data-reacoes");
    var chave = "reacao:" + slug;
    var botoes = Array.prototype.slice.call(
      caixa.querySelectorAll("[data-emoji]"));
    var aviso = caixa.querySelector(".reacoes-aviso");
    var escolhida = null;
    try { escolhida = localStorage.getItem(chave); } catch (e) { escolhida = null; }

    // O nome acessível acompanha o texto visível do botão (WCAG 2.5.3):
    // o que se vê é o emoji mais a contagem, então, com contagem na
    // tela, ela entra no nome ("Reagir com surpresa, 1 reação"). Sem
    // contagem, o nome é o da reação. Foi o único caso que restou nas
    // notícias na remedição do AccessMonitor de 19/12/2026: o botão
    // que já tinha reação mostrava "😮1" com o nome "Reagir com
    // surpresa", sem o número.
    function rotulo(botao, n) {
      var nome = botao.getAttribute("data-nome");
      if (!nome) return null;
      var base = "Reagir com " + nome;
      if (!n) return base;
      return base + ", " + n + (n === 1 ? " reação" : " reações");
    }
    function pintar(contagens) {
      botoes.forEach(function (botao) {
        var emoji = botao.getAttribute("data-emoji");
        botao.setAttribute("aria-pressed",
          emoji === escolhida ? "true" : "false");
        botao.classList.toggle("ativa", emoji === escolhida);
        if (contagens && typeof contagens[emoji] === "number") {
          var n = contagens[emoji];
          botao.querySelector(".contagem").textContent =
            n > 0 ? String(n) : "";
          var nome = rotulo(botao, n);
          if (nome) botao.setAttribute("aria-label", nome);
        }
      });
    }
    function enviar(emoji, delta) {
      return fetch(API, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Reacao": "1" },
        body: JSON.stringify({ slug: slug, emoji: emoji, delta: delta }),
      }).then(function (r) { return r.ok ? r.json() : null; })
        .then(function (dados) { if (dados) { pintar(dados.contagens); } })
        .catch(function () { /* sem serviço, sem quebrar a leitura */ });
    }

    pintar(null);
    fetch(API + "?slug=" + encodeURIComponent(slug))
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (dados) { if (dados) { pintar(dados.contagens); } })
      .catch(function () { /* contagem aparece quando o serviço voltar */ });

    botoes.forEach(function (botao) {
      botao.addEventListener("click", function () {
        var emoji = botao.getAttribute("data-emoji");
        if (emoji === escolhida) {
          escolhida = null;
          try { localStorage.removeItem(chave); } catch (e) {}
          pintar(null);
          enviar(emoji, -1);
          if (aviso) { aviso.textContent = "Reação retirada."; }
          return;
        }
        var anterior = escolhida;
        escolhida = emoji;
        try { localStorage.setItem(chave, emoji); } catch (e) {}
        pintar(null);
        if (anterior) { enviar(anterior, -1); }
        enviar(emoji, 1);
        if (aviso) { aviso.textContent = "Reação registrada. Obrigado."; }
      });
    });
  });
})();
