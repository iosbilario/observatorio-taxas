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

    function pintar(contagens) {
      botoes.forEach(function (botao) {
        var emoji = botao.getAttribute("data-emoji");
        botao.setAttribute("aria-pressed",
          emoji === escolhida ? "true" : "false");
        botao.classList.toggle("ativa", emoji === escolhida);
        if (contagens && typeof contagens[emoji] === "number") {
          botao.querySelector(".contagem").textContent =
            contagens[emoji] > 0 ? String(contagens[emoji]) : "";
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
