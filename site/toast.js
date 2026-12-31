/* toast.js — Toast do Refy Design (Mapa 2, item 7).

   Uma região única por página (a que os partials de navegação trazem,
   [data-toast-regiao]) e uma pilha curta de avisos de resultado:
   título, descrição opcional, tom (default, success ou danger), ação
   opcional e duração. O padrão é o da família Toast do Refy
   (@refy-design/web 1.51.0): 5 segundos até sumir sozinho, pausa
   enquanto o ponteiro ou o foco está sobre o aviso, botão de fechar e
   ação que roda e fecha.

   Uso pelas outras rotinas do site:
     ObservatorioToast.mostrar({ title: "Link copiado.", tone: "success" });
     ObservatorioToast.sucesso("Código copiado.");
     ObservatorioToast.erro("Não foi possível copiar.");
     ObservatorioToast.copiar(texto, "Link copiado.").then(function (deu) {});
   ou pelo evento "observatorio:toast", com o mesmo objeto em detail.
   Sem a região no HTML, o script cria uma no fim do <body>: página que
   carrega o toast.js nunca perde a confirmação. */
(function () {
  "use strict";
  if (window.ObservatorioToast) return;

  var DURACAO_PADRAO = 5000;
  var sequencia = 0;
  var temporizadores = new WeakMap();

  function emIngles() {
    return (document.documentElement.getAttribute("lang") || "").indexOf("en") === 0;
  }

  function regiao() {
    var existente = document.querySelector("[data-toast-regiao]");
    if (existente) return existente;
    var nova = document.createElement("div");
    nova.className = "toast-regiao";
    nova.setAttribute("data-toast-regiao", "");
    nova.setAttribute("aria-label", emIngles() ? "Temporary notices" : "Avisos temporários");
    document.body.appendChild(nova);
    return nova;
  }

  function agenda(item, duracao) {
    cancela(item);
    if (duracao === null) return;
    var ms = typeof duracao === "number" && duracao > 0 ? duracao : DURACAO_PADRAO;
    temporizadores.set(item, setTimeout(function () { fechar(item); }, ms));
  }

  function cancela(item) {
    var id = temporizadores.get(item);
    if (id) clearTimeout(id);
    temporizadores.delete(item);
  }

  function fechar(item) {
    if (!item) return;
    cancela(item);
    if (item.parentNode) item.parentNode.removeChild(item);
  }

  function mostrar(opcoes) {
    if (typeof opcoes === "string") opcoes = { title: opcoes };
    if (!opcoes || !opcoes.title) return null;
    var tone = opcoes.tone === "success" || opcoes.tone === "danger" ? opcoes.tone : "default";
    var duracao = Object.prototype.hasOwnProperty.call(opcoes, "duration") ? opcoes.duration : DURACAO_PADRAO;

    var item = document.createElement("section");
    sequencia += 1;
    item.id = "toast-" + sequencia;
    item.className = "toast toast-" + tone;
    item.setAttribute("role", tone === "danger" ? "alert" : "status");
    item.setAttribute("data-toast", "");
    item.setAttribute("data-tone", tone);

    var titulo = document.createElement("p");
    titulo.className = "toast-titulo";
    titulo.textContent = String(opcoes.title);
    item.appendChild(titulo);

    if (opcoes.description) {
      var descricao = document.createElement("p");
      descricao.className = "toast-desc";
      descricao.textContent = String(opcoes.description);
      item.appendChild(descricao);
    }

    var fecharBtn = document.createElement("button");
    fecharBtn.type = "button";
    fecharBtn.className = "toast-fechar";
    fecharBtn.textContent = "×";
    fecharBtn.setAttribute("aria-label", emIngles() ? "Close notice" : "Fechar aviso");
    fecharBtn.addEventListener("click", function () { fechar(item); });
    item.appendChild(fecharBtn);

    if (opcoes.action && opcoes.action.label && typeof opcoes.action.onClick === "function") {
      var acao = document.createElement("button");
      acao.type = "button";
      acao.className = "toast-acao";
      acao.textContent = String(opcoes.action.label);
      acao.addEventListener("click", function () {
        try { opcoes.action.onClick(); } finally { fechar(item); }
      });
      item.appendChild(acao);
    }

    // O tempo só volta a correr sem ponteiro e sem foco no aviso.
    var ponteiro = false, foco = false;
    function retoma() { if (!ponteiro && !foco) agenda(item, duracao); }
    item.addEventListener("mouseenter", function () { ponteiro = true; cancela(item); });
    item.addEventListener("mouseleave", function () { ponteiro = false; retoma(); });
    item.addEventListener("focusin", function () { foco = true; cancela(item); });
    item.addEventListener("focusout", function () { foco = false; retoma(); });

    regiao().appendChild(item);
    agenda(item, duracao);
    return item.id;
  }

  /* Copia o texto e avisa o que aconteceu de verdade: sucesso só depois
     que a cópia terminou, erro quando ela falhou. Devolve uma promessa
     com true ou false, para o botão só trocar o rótulo se copiou. */
  function copiar(texto, sucesso) {
    function manual() {
      var campo = document.createElement("textarea");
      campo.value = texto;
      campo.setAttribute("readonly", "");
      campo.style.position = "absolute";
      campo.style.left = "-9999px";
      document.body.appendChild(campo);
      campo.select();
      var deu = false;
      try { deu = document.execCommand("copy"); } catch (erro) { deu = false; }
      document.body.removeChild(campo);
      return deu;
    }
    var tentativa = navigator.clipboard && navigator.clipboard.writeText
      ? navigator.clipboard.writeText(texto).then(function () { return true; }, manual)
      : Promise.resolve(manual());
    return tentativa.then(function (deu) {
      if (deu) mostrar({ title: sucesso, tone: "success" });
      else mostrar({
        title: emIngles() ? "Could not copy." : "Não foi possível copiar.",
        tone: "danger", duration: 7000
      });
      return deu;
    });
  }

  window.ObservatorioToast = {
    mostrar: mostrar,
    copiar: copiar,
    sucesso: function (title, description) {
      return mostrar({ title: title, description: description, tone: "success" });
    },
    erro: function (title, description) {
      return mostrar({ title: title, description: description, tone: "danger" });
    },
    fechar: function (id) {
      fechar(id ? document.getElementById(id) : document.querySelector("[data-toast]"));
    }
  };

  /* Cópia genérica para os campos que só precisam do Toast: um botão
     com data-copiar-valor (o texto vai no atributo) ou data-copiar-alvo
     (o id de quem tem o texto) copia e confirma aqui, sem cada página
     reinventar a rotina. data-copiar-sucesso troca a frase da
     confirmação. Com data-copiar-fiel, o texto do alvo vai inteiro,
     com as quebras de linha e os recuos: é a cópia dos blocos de
     código do padrão CodeBlock (o endereço do servidor em /mcp/ e os
     trechos de incorporação), onde achatar o espaço mudaria o que a
     pessoa cola. Sem o atributo, vale a limpeza de sempre (o texto
     corrido de um campo ou de um rótulo). */
  document.addEventListener("click", function (evento) {
    var botao = evento.target && evento.target.closest
      ? evento.target.closest("[data-copiar-valor],[data-copiar-alvo]") : null;
    if (!botao) return;
    var texto = botao.getAttribute("data-copiar-valor");
    if (!texto) {
      var alvo = document.getElementById(botao.getAttribute("data-copiar-alvo"));
      if (!alvo) texto = "";
      else if (botao.getAttribute("data-copiar-fiel") !== null) {
        texto = alvo.textContent.replace(/^\n+|\n+$/g, "");
      } else {
        texto = alvo.textContent.replace(/\s+/g, " ").trim();
      }
    }
    if (!texto) return;
    var sucesso = botao.getAttribute("data-copiar-sucesso")
      || (emIngles() ? "Copied." : "Copiado.");
    copiar(texto, sucesso);
  });

  document.addEventListener("observatorio:toast", function (evento) {
    mostrar(evento.detail || {});
  });
})();
