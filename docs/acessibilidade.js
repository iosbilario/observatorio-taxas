// acessibilidade.js — Painel de acessibilidade do site (ver acessibilidade.css).
//
// Carregado no <head>, sem defer, para aplicar os ajustes salvos antes da
// primeira pintura, como o tema.js: tamanho da fonte, espaçamentos, fonte
// para dislexia, contraste, filtros de cor, zoom do conteúdo, modo de
// leitura, cursor grande, guia de leitura e foco reforçado viram atributos
// no <html> e o acessibilidade.css faz o resto. A fiação do painel (botão
// flutuante e diálogo), do leitor da página (speechSynthesis), da guia,
// do botão de Libras (VLibras, carregado só sob demanda, fase 3) e do
// falar e preencher (reconhecimento de voz do navegador, fase 3)
// roda no DOMContentLoaded. Sem JavaScript, botão e painel nem aparecem
// (nascem `hidden` nos partials/nav.html e nav-en.html) e o site segue
// acessível como sempre foi: o painel é uma ajuda a mais, não a base.
(function () {
  "use strict";
  var CHAVE = "acessibilidade";
  var FAIXAS = { fonte: [-2, 5], letras: [0, 3], palavras: [0, 3], linhas: [0, 3], zoom: [0, 5] };
  var PADRAO = {
    fonte: 0, letras: 0, palavras: 0, linhas: 0, zoom: 0,
    dislexia: false, contraste: false, cinza: false,
    saturacao: false, inverter: false,
    modoleitura: false, cursor: false, guia: false, foco: false
  };
  // Perfis prontos: combinações dos mesmos ajustes, nada além deles.
  // Aplicar um perfil e depois mexer num ajuste desfaz o perfil. Os
  // ajustes da fase 2 (leitura e navegação) nascem no padrão em todos
  // os perfis: perfil nenhum liga modo de leitura, cursor ou guia.
  var PERFIS = {
    "baixa-visao": { fonte: 3, letras: 1, palavras: 0, linhas: 1, zoom: 0, dislexia: false, contraste: true, cinza: false, saturacao: false, inverter: false, modoleitura: false, cursor: false, guia: false, foco: false },
    "daltonismo": { fonte: 1, letras: 0, palavras: 0, linhas: 0, zoom: 0, dislexia: false, contraste: true, cinza: false, saturacao: false, inverter: false, modoleitura: false, cursor: false, guia: false, foco: false },
    "tdah": { fonte: 0, letras: 1, palavras: 1, linhas: 2, zoom: 0, dislexia: false, contraste: false, cinza: false, saturacao: true, inverter: false, modoleitura: false, cursor: false, guia: false, foco: false },
    "leitura": { fonte: 1, letras: 1, palavras: 1, linhas: 1, zoom: 0, dislexia: false, contraste: false, cinza: false, saturacao: false, inverter: false, modoleitura: false, cursor: false, guia: false, foco: false }
  };

  function copia(base) {
    var novo = {};
    for (var k in PADRAO) novo[k] = base[k];
    return novo;
  }

  function carrega() {
    var estado = copia(PADRAO);
    try {
      var bruto = localStorage.getItem(CHAVE);
      if (!bruto) return estado;
      var salvo = JSON.parse(bruto);
      for (var k in PADRAO) {
        if (k in FAIXAS) {
          var n = parseInt(salvo[k], 10);
          if (!isNaN(n)) estado[k] = Math.min(FAIXAS[k][1], Math.max(FAIXAS[k][0], n));
        } else if (typeof salvo[k] === "boolean") {
          estado[k] = salvo[k];
        }
      }
    } catch (e) { /* modo privado ou dado inválido: vale o padrão */ }
    return estado;
  }

  function atributo(nome, valor) {
    var raiz = document.documentElement;
    if (valor) raiz.setAttribute(nome, valor);
    else raiz.removeAttribute(nome);
  }

  function aplica(estado) {
    var raiz = document.documentElement;
    if (estado.fonte) raiz.style.fontSize = (100 + estado.fonte * 10) + "%";
    else raiz.style.removeProperty("font-size");
    atributo("data-a11y-letras", estado.letras ? String(estado.letras) : "");
    atributo("data-a11y-palavras", estado.palavras ? String(estado.palavras) : "");
    atributo("data-a11y-linhas", estado.linhas ? String(estado.linhas) : "");
    atributo("data-a11y-dislexia", estado.dislexia ? "true" : "");
    atributo("data-a11y-contraste", estado.contraste ? "alto" : "");
    atributo("data-a11y-cinza", estado.cinza ? "true" : "");
    atributo("data-a11y-saturacao", estado.saturacao ? "reduzida" : "");
    atributo("data-a11y-inverter", estado.inverter ? "true" : "");
    atributo("data-a11y-zoom", estado.zoom ? String(estado.zoom) : "");
    atributo("data-a11y-leitura", estado.modoleitura ? "true" : "");
    atributo("data-a11y-cursor", estado.cursor ? "grande" : "");
    atributo("data-a11y-guia", estado.guia ? "true" : "");
    atributo("data-a11y-foco", estado.foco ? "forte" : "");
  }

  var estado = carrega();
  aplica(estado);

  document.addEventListener("DOMContentLoaded", function () {
    var botao = document.querySelector("[data-a11y-botao]");
    var painel = document.querySelector("[data-a11y-painel]");
    if (!botao || !painel) return;

    // Botão e painel moram fora do <body>. Os filtros de cor são aplicados
    // ao body, e um filter no ancestral vira o bloco contêiner dos
    // descendentes de posição fixa: dentro do body, o botão deixaria de
    // acompanhar a tela. Fora dele, os controles ficam fixos no canto e
    // com as cores próprias do tema.
    var raiz = document.documentElement;
    raiz.insertBefore(botao, document.body);
    raiz.insertBefore(painel, document.body);
    botao.hidden = false;

    function perfilAtivo() {
      for (var nome in PERFIS) {
        var igual = true;
        for (var k in PADRAO) {
          if (estado[k] !== PERFIS[nome][k]) { igual = false; break; }
        }
        if (igual) return nome;
      }
      return "";
    }

    function sincroniza() {
      var i, el, partes, faixa;
      var saidas = painel.querySelectorAll("[data-a11y-valor]");
      for (i = 0; i < saidas.length; i++) {
        el = saidas[i];
        var campo = el.getAttribute("data-a11y-valor");
        el.textContent = (campo === "fonte" || campo === "zoom")
          ? (100 + estado[campo] * 10) + "%"
          : String(estado[campo]);
      }
      var passos = painel.querySelectorAll("[data-a11y-passo]");
      for (i = 0; i < passos.length; i++) {
        el = passos[i];
        partes = el.getAttribute("data-a11y-passo").split(":");
        faixa = FAIXAS[partes[0]];
        el.disabled = estado[partes[0]] + parseInt(partes[1], 10) < faixa[0]
          || estado[partes[0]] + parseInt(partes[1], 10) > faixa[1];
      }
      var opcoes = painel.querySelectorAll("[data-a11y-opcao]");
      for (i = 0; i < opcoes.length; i++) {
        el = opcoes[i];
        el.setAttribute("aria-pressed",
          String(!!estado[el.getAttribute("data-a11y-opcao")]));
      }
      var ativo = perfilAtivo();
      var perfis = painel.querySelectorAll("[data-a11y-perfil]");
      for (i = 0; i < perfis.length; i++) {
        el = perfis[i];
        el.setAttribute("aria-pressed",
          String(el.getAttribute("data-a11y-perfil") === ativo));
      }
      // Guia desligada some na hora, sem esperar o mouse se mexer.
      if (typeof guiaEl !== "undefined" && guiaEl && !estado.guia) {
        guiaEl.hidden = true;
      }
    }

    function muda(novo) {
      estado = novo;
      aplica(estado);
      try {
        var padrao = true;
        for (var k in PADRAO) {
          if (estado[k] !== PADRAO[k]) { padrao = false; break; }
        }
        if (padrao) localStorage.removeItem(CHAVE);
        else localStorage.setItem(CHAVE, JSON.stringify(estado));
      } catch (e) { /* modo privado: o ajuste vale só nesta página */ }
      sincroniza();
    }

    var i;
    var passos = painel.querySelectorAll("[data-a11y-passo]");
    for (i = 0; i < passos.length; i++) {
      passos[i].addEventListener("click", function () {
        var partes = this.getAttribute("data-a11y-passo").split(":");
        var faixa = FAIXAS[partes[0]];
        var novo = copia(estado);
        novo[partes[0]] = Math.min(faixa[1],
          Math.max(faixa[0], estado[partes[0]] + parseInt(partes[1], 10)));
        muda(novo);
      });
    }
    var opcoes = painel.querySelectorAll("[data-a11y-opcao]");
    for (i = 0; i < opcoes.length; i++) {
      opcoes[i].addEventListener("click", function () {
        var novo = copia(estado);
        var campo = this.getAttribute("data-a11y-opcao");
        novo[campo] = !estado[campo];
        muda(novo);
      });
    }
    var perfis = painel.querySelectorAll("[data-a11y-perfil]");
    for (i = 0; i < perfis.length; i++) {
      perfis[i].addEventListener("click", function () {
        var nome = this.getAttribute("data-a11y-perfil");
        muda(copia(perfilAtivo() === nome ? PADRAO : PERFIS[nome]));
      });
    }
    var restaurar = painel.querySelector("[data-a11y-restaurar]");
    if (restaurar) {
      restaurar.addEventListener("click", function () { muda(copia(PADRAO)); });
    }

    // ----- Fase 2: leitura e navegação -----

    // O conteúdo principal da página e, quando existe, o artigo dele.
    // O modo de leitura só faz sentido onde há um artigo de verdade
    // (notícias, indicadores, guias): nas ferramentas (calculadoras,
    // Rebobinador, VAR, Retransmissora) e na home não há artigo filho
    // direto do <main> com texto que baste, e a linha do modo some.
    var principal = document.querySelector("main");
    var artigo = null;
    if (principal) {
      for (var c = 0; c < principal.children.length; c++) {
        if (principal.children[c].tagName === "ARTICLE") {
          artigo = principal.children[c];
          break;
        }
      }
    }
    var leituraOk = !!artigo
      && artigo.textContent.replace(/\s+/g, " ").replace(/^\s+|\s+$/g, "").length >= 600;
    var leituraLinha = painel.querySelector("[data-a11y-leitura-linha]");
    if (leituraLinha && !leituraOk) leituraLinha.hidden = true;

    // Guia de leitura: faixa horizontal que acompanha o mouse. Mora
    // fora do <body>, como o botão e o painel, para os filtros de cor
    // não a tingirem. Só aparece com o ajuste ligado e depois que o
    // mouse se mexe; em tela de toque, simplesmente nunca aparece.
    var guiaEl = document.createElement("div");
    guiaEl.setAttribute("class", "a11y-guia");
    guiaEl.setAttribute("aria-hidden", "true");
    guiaEl.hidden = true;
    raiz.insertBefore(guiaEl, document.body);
    document.addEventListener("mousemove", function (ev) {
      if (!estado.guia) { guiaEl.hidden = true; return; }
      guiaEl.style.top = Math.max(0, ev.clientY - 19) + "px";
      guiaEl.hidden = false;
    });

    // Leitor da página: lê o conteúdo principal com a voz do navegador
    // (speechSynthesis), em trechos curtos enfileirados, porque os
    // navegadores cortam falas longas demais. É leitura automática,
    // outra coisa que a narração gravada do player das notícias.
    // Sem speechSynthesis no navegador, a linha nem aparece.
    var lerLinha = painel.querySelector("[data-a11y-ler-linha]");
    var lerBotao = painel.querySelector("[data-a11y-ler]");
    var lerRotulo = lerBotao
      ? lerBotao.querySelector("[data-a11y-ler-rotulo]") : null;
    var temVoz = typeof speechSynthesis !== "undefined"
      && typeof SpeechSynthesisUtterance !== "undefined";
    var falando = false;
    function marcaLeitura() {
      if (!lerBotao || !lerRotulo) return;
      lerBotao.setAttribute("aria-pressed", String(falando));
      lerRotulo.textContent = falando
        ? lerBotao.getAttribute("data-a11y-ler-parar")
        : lerBotao.getAttribute("data-a11y-ler-ini");
    }
    function paraLeitura() {
      if (!temVoz) return;
      falando = false;
      try { speechSynthesis.cancel(); } catch (e) { /* sem voz ativa */ }
      marcaLeitura();
    }
    if (!temVoz || !principal) {
      if (lerLinha) lerLinha.hidden = true;
    } else if (lerBotao && lerRotulo) {
      lerBotao.setAttribute("data-a11y-ler-ini", lerRotulo.textContent);
      lerBotao.addEventListener("click", function () {
        if (falando) { paraLeitura(); return; }
        var texto = principal.textContent
          .replace(/\s+/g, " ").replace(/^\s+|\s+$/g, "");
        if (!texto) return;
        var frases = texto.match(/[^.!?…]+[.!?…]+["”)]*|\S[^.!?…]*$/g) || [texto];
        var trechos = [];
        var atual = "";
        for (var f = 0; f < frases.length; f++) {
          var frase = frases[f].replace(/^\s+|\s+$/g, "");
          if (!frase) continue;
          if (atual && (atual.length + frase.length + 1) > 200) {
            trechos.push(atual);
            atual = frase;
          } else {
            atual = atual ? atual + " " + frase : frase;
          }
          while (atual.length > 200) {
            trechos.push(atual.slice(0, 200));
            atual = atual.slice(200);
          }
        }
        if (atual) trechos.push(atual);
        if (!trechos.length) return;
        var voz = null;
        try {
          var vozes = speechSynthesis.getVoices() || [];
          for (var v = 0; v < vozes.length; v++) {
            var lang = (vozes[v].lang || "").replace("_", "-");
            if (lang === "pt-BR") { voz = vozes[v]; break; }
            if (!voz && lang.indexOf("pt") === 0) voz = vozes[v];
          }
        } catch (e) { /* sem lista de vozes: vale a padrão do navegador */ }
        falando = true;
        marcaLeitura();
        for (var t = 0; t < trechos.length; t++) {
          var fala = new SpeechSynthesisUtterance(trechos[t]);
          fala.lang = "pt-BR";
          if (voz) fala.voice = voz;
          if (t === trechos.length - 1) {
            fala.onend = function () { falando = false; marcaLeitura(); };
            fala.onerror = function () { falando = false; marcaLeitura(); };
          }
          speechSynthesis.speak(fala);
        }
      });
      if (typeof window !== "undefined" && window.addEventListener) {
        window.addEventListener("pagehide", paraLeitura);
      }
    }

    // ----- Fase 3: Libras (VLibras) e falar e preencher -----

    // Botão de Libras: só existe nas páginas em português (partial
    // nav.html); na versão em inglês ele nem entra no HTML. Nada do
    // VLibras carrega com a página: o script oficial só é buscado no
    // primeiro toque no botão, e a CSP das páginas em português libera
    // só as origens do serviço (garante_csp_vlibras do sync_nav). O
    // botão flutuante do próprio VLibras fica oculto pelo CSS: quem
    // chama o tradutor aqui é este botão, e a janela dele abre e
    // fecha pelo atributo data-active da raiz do aplicativo.
    var librasBotao = document.querySelector("[data-a11y-libras]");
    var librasScript = null;
    var librasAberto = false;
    function marcaLibras() {
      if (!librasBotao) return;
      librasBotao.setAttribute("aria-pressed", String(librasAberto));
      if (librasAberto) librasBotao.removeAttribute("data-a11y-carregando");
    }
    function raizVlibras() {
      return document.querySelector('[id="vlibras-app-root"]');
    }
    function abreVlibras(tentativa) {
      var widget = (typeof window !== "undefined") ? window.VLibrasWidget : null;
      if (widget && typeof widget.open === "function") {
        widget.open();
        librasAberto = true;
        marcaLibras();
        return;
      }
      var raizApp = raizVlibras();
      if (raizApp) {
        raizApp.setAttribute("data-active", "true");
        librasAberto = true;
        marcaLibras();
        return;
      }
      if (tentativa < 20 && typeof setTimeout !== "undefined") {
        setTimeout(function () { abreVlibras(tentativa + 1); }, 150);
      } else {
        librasAberto = false;
        marcaLibras();
      }
    }
    if (librasBotao) {
      raiz.insertBefore(librasBotao, document.body);
      librasBotao.hidden = false;
      // Se a pessoa fechar o tradutor na janela dele, o botão do site
      // acompanha o estado de verdade (data-active da raiz muda lá).
      if (typeof MutationObserver !== "undefined") {
        new MutationObserver(function () {
          var raizApp = raizVlibras();
          if (!raizApp) return;
          var ativo = raizApp.getAttribute("data-active") === "true";
          if (ativo !== librasAberto) {
            librasAberto = ativo;
            marcaLibras();
          }
        }).observe(document.body, {
          attributes: true, attributeFilter: ["data-active"], subtree: true
        });
      }
      librasBotao.addEventListener("click", function () {
        if (typeof window === "undefined") return;
        if (librasScript) {
          var raizApp = raizVlibras();
          if (raizApp && raizApp.getAttribute("data-active") === "true") {
            raizApp.setAttribute("data-active", "false");
            librasAberto = false;
            marcaLibras();
          } else {
            abreVlibras(0);
          }
          return;
        }
        librasBotao.setAttribute("data-a11y-carregando", "true");
        librasScript = document.createElement("script");
        librasScript.src = "https://vlibras.gov.br/app/vlibras-plugin.js";
        librasScript.async = true;
        librasScript.addEventListener("load", function () {
          try {
            if (window.VLibras && typeof window.VLibras.Widget === "function") {
              new window.VLibras.Widget("https://vlibras.gov.br/app");
            }
          } catch (e) { /* o abreVlibras abaixo tenta pelo outro caminho */ }
          abreVlibras(0);
        });
        librasScript.addEventListener("error", function () {
          librasScript = null;
          librasAberto = false;
          marcaLibras();
        });
        document.body.appendChild(librasScript);
      });
    }

    // Falar e preencher: com reconhecimento de voz no navegador, um
    // botão de microfone aparece junto ao campo de texto ou de busca
    // focado; tocar e falar preenche o campo, com eventos de input e
    // change para as calculadoras reagirem. O site não grava nem
    // recebe áudio: quem reconhece a fala é o serviço do próprio
    // navegador (no Chrome, um serviço do Google). Sem o recurso no
    // navegador, o botão nem é criado.
    var Reconhecimento = null;
    if (typeof window !== "undefined") {
      Reconhecimento = window.SpeechRecognition
        || window.webkitSpeechRecognition || null;
    }
    if (Reconhecimento) {
      var microfone = document.createElement("button");
      microfone.setAttribute("type", "button");
      microfone.setAttribute("class", "a11y-microfone");
      microfone.setAttribute("data-a11y-microfone", "");
      microfone.setAttribute("aria-label",
        "Falar e preencher: ditar texto para o campo");
      microfone.setAttribute("aria-pressed", "false");
      microfone.hidden = true;
      microfone.innerHTML = '<svg viewBox="0 0 24 24" width="22" height="22"'
        + ' fill="none" stroke="currentColor" stroke-width="1.8"'
        + ' stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"'
        + ' focusable="false"><path d="M12 3a3 3 0 0 1 3 3v5a3 3 0 0 1-6 0V6a3 3 0 0 1 3-3Z"/>'
        + '<path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';
      raiz.insertBefore(microfone, document.body);
      var campoDitado = null;
      var reconhecimento = null;
      var ditando = false;
      function campoDeTexto(el) {
        if (!el || el.disabled || el.readOnly) return false;
        if (el.tagName === "TEXTAREA") return true;
        if (el.tagName !== "INPUT") return false;
        var tipo = (el.getAttribute("type") || "text").toLowerCase();
        return ["text", "search", "email", "tel", "url", "number"]
          .indexOf(tipo) >= 0;
      }
      function posicionaMicrofone() {
        if (!campoDitado
          || typeof campoDitado.getBoundingClientRect !== "function") return;
        var r = campoDitado.getBoundingClientRect();
        microfone.style.left = Math.max(4, r.right - 52) + "px";
        microfone.style.top = Math.max(4, r.top + (r.height - 44) / 2) + "px";
      }
      function marcaDitado() {
        microfone.setAttribute("aria-pressed", String(ditando));
        if (ditando) microfone.setAttribute("data-ouvindo", "true");
        else microfone.removeAttribute("data-ouvindo");
      }
      function paraDitado() {
        if (reconhecimento) {
          try { reconhecimento.stop(); } catch (e) { /* já parado */ }
        }
        ditando = false;
        marcaDitado();
      }
      document.addEventListener("focusin", function (ev) {
        if (ev.target === microfone) return;
        if (campoDeTexto(ev.target)) {
          campoDitado = ev.target;
          microfone.hidden = false;
          posicionaMicrofone();
        } else if (!ditando) {
          microfone.hidden = true;
          campoDitado = null;
        }
      });
      document.addEventListener("focusout", function (ev) {
        if (ditando || ev.relatedTarget === microfone) return;
        microfone.hidden = true;
        campoDitado = null;
      });
      // O toque no microfone não tira o foco do campo: o ditado entra
      // no campo que a pessoa estava preenchendo.
      microfone.addEventListener("mousedown", function (ev) {
        ev.preventDefault();
      });
      microfone.addEventListener("click", function () {
        if (!campoDitado) return;
        if (ditando) { paraDitado(); return; }
        var rec;
        try { rec = new Reconhecimento(); } catch (e) { return; }
        reconhecimento = rec;
        rec.lang = "pt-BR";
        rec.interimResults = false;
        rec.continuous = false;
        rec.onresult = function (ev) {
          var texto = "";
          var inicio = ev.resultIndex || 0;
          for (var i2 = inicio; i2 < ev.results.length; i2++) {
            texto += ev.results[i2][0].transcript;
          }
          texto = texto.replace(/^\s+|\s+$/g, "");
          if (!texto || !campoDitado) return;
          var atual = campoDitado.value || "";
          campoDitado.value = atual
            ? atual.replace(/\s+$/, "") + " " + texto : texto;
          var evInput = null, evMuda = null;
          try { evInput = new Event("input", { bubbles: true }); }
          catch (e) { evInput = null; }
          if (evInput && campoDitado.dispatchEvent) {
            campoDitado.dispatchEvent(evInput);
          }
          try { evMuda = new Event("change", { bubbles: true }); }
          catch (e) { evMuda = null; }
          if (evMuda && campoDitado.dispatchEvent) {
            campoDitado.dispatchEvent(evMuda);
          }
        };
        rec.onend = function () { ditando = false; marcaDitado(); };
        rec.onerror = function () { ditando = false; marcaDitado(); };
        ditando = true;
        marcaDitado();
        try { rec.start(); } catch (e) { ditando = false; marcaDitado(); }
      });
      if (typeof window !== "undefined" && window.addEventListener) {
        window.addEventListener("resize", posicionaMicrofone);
        window.addEventListener("scroll", posicionaMicrofone, true);
      }
    }

    var aberto = false;
    function oculto(el) {
      for (var n = el; n && n !== painel; n = n.parentNode) {
        if (n.hidden) return true;
      }
      return false;
    }
    function focaveis() {
      var todos = painel.querySelectorAll("a[href], button, input, select, textarea");
      var lista = [];
      for (var j = 0; j < todos.length; j++) {
        if (todos[j].disabled) continue;
        if (todos[j].getAttribute("tabindex") === "-1") continue;
        if (oculto(todos[j])) continue;
        lista.push(todos[j]);
      }
      return lista;
    }
    function trataTecla(ev) {
      if (ev.key === "Escape") { ev.preventDefault(); fecha(); return; }
      if (ev.key !== "Tab") return;
      var lista = focaveis();
      if (!lista.length) { ev.preventDefault(); return; }
      var primeiro = lista[0];
      var ultimo = lista[lista.length - 1];
      if (ev.shiftKey && document.activeElement === primeiro) {
        ev.preventDefault();
        ultimo.focus();
      } else if (!ev.shiftKey && document.activeElement === ultimo) {
        ev.preventDefault();
        primeiro.focus();
      }
    }
    function abre() {
      aberto = true;
      painel.hidden = false;
      botao.setAttribute("aria-expanded", "true");
      document.addEventListener("keydown", trataTecla, true);
      var lista = focaveis();
      if (lista.length) lista[0].focus();
    }
    function fecha() {
      aberto = false;
      painel.hidden = true;
      botao.setAttribute("aria-expanded", "false");
      document.removeEventListener("keydown", trataTecla, true);
      botao.focus();
    }
    botao.addEventListener("click", function () {
      if (aberto) fecha(); else abre();
    });
    var fechar = painel.querySelector("[data-a11y-fechar]");
    if (fechar) fechar.addEventListener("click", fecha);

    sincroniza();
  });
})();
