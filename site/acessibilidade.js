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
// A fase 4 soma o teclado virtual e a navegação por face (experimental):
// os dois são de sessão, nunca nascem ligados, e os arquivos de
// detecção (MediaPipe auto-hospedado em docs/face/) só são buscados
// quando a pessoa confirma a ativação da face.
(function () {
  "use strict";
  // Endereço deste script: é a base para achar docs/face/ sem depender
  // da profundidade da página. No DOMContentLoaded ele já se perdeu,
  // então fica guardado aqui, na carga.
  var URL_SCRIPT = "";
  if (typeof document !== "undefined" && document.currentScript
    && document.currentScript.src) {
    URL_SCRIPT = document.currentScript.src;
  }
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
      // Aviso visível do ditado. Até 30/12/2026 o erro do
      // reconhecimento (permissão negada, sem microfone, sem rede,
      // nada ouvido) era engolido em silêncio pelo onerror e o botão
      // parecia morto, a queixa do Leandro nas calculadoras. Cada
      // erro agora diz o que houve, num balão sob o campo, com
      // role="status" para o leitor de tela anunciar também. Some na
      // tentativa seguinte, num preenchimento que deu certo ou
      // quando o foco sai dos campos de texto.
      var ditadoMsg = document.createElement("p");
      ditadoMsg.setAttribute("class", "a11y-ditado-msg");
      ditadoMsg.setAttribute("data-a11y-ditado-msg", "");
      ditadoMsg.setAttribute("role", "status");
      ditadoMsg.hidden = true;
      raiz.insertBefore(ditadoMsg, document.body);
      function mostraDitadoMsg(texto) {
        ditadoMsg.textContent = texto;
        posicionaMicrofone();
        ditadoMsg.hidden = false;
      }
      function escondeDitadoMsg() {
        ditadoMsg.hidden = true;
      }
      function mensagemErroDitado(erro) {
        if (erro === "not-allowed" || erro === "service-not-allowed") {
          return "O microfone está bloqueado para este site. Libere "
            + "o microfone no ícone ao lado da barra de endereço do "
            + "navegador e toque no microfone de novo.";
        }
        if (erro === "audio-capture") {
          return "Nenhum microfone foi encontrado neste aparelho.";
        }
        if (erro === "network") {
          return "O reconhecimento de voz deste navegador precisa de "
            + "internet e ela não respondeu. Confira a conexão e "
            + "tente de novo.";
        }
        if (erro === "no-speech") {
          return "Não ouvi nada. Toque no microfone e fale de novo, "
            + "perto do aparelho.";
        }
        return "O ditado não funcionou desta vez. Toque no "
          + "microfone e tente de novo.";
      }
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
        ditadoMsg.style.left = Math.max(4, r.left) + "px";
        ditadoMsg.style.top = (r.bottom + 8) + "px";
        ditadoMsg.style.bottom = "auto";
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
      function disparaEventosCampo() {
        // Os eventos do preenchimento manual, para a calculadora
        // recalcular na hora, como já fazia o ditado em texto comum.
        if (!campoDitado || !campoDitado.dispatchEvent) return;
        var evInput = null, evMuda = null;
        try { evInput = new Event("input", { bubbles: true }); }
        catch (e) { evInput = null; }
        if (evInput) campoDitado.dispatchEvent(evInput);
        try { evMuda = new Event("change", { bubbles: true }); }
        catch (e) { evMuda = null; }
        if (evMuda) campoDitado.dispatchEvent(evMuda);
      }
      // ----- Ditado em campo numérico: o extenso vira número -----
      // Nas calculadoras o ditado cru não servia, o outro motivo da
      // queixa: o reconhecimento devolve o valor por extenso ("dez
      // mil e duzentos") e os campos só aceitam dígitos no formato do
      // site (10.200,00), então a calculadora respondia como se nada
      // tivesse sido preenchido; em campo type=number, texto por
      // extenso nem entra no value. Campo numérico (type=number ou
      // inputmode numérico/decimal) agora converte o extenso para o
      // formato que o próprio campo usa e substitui o valor; campo de
      // texto comum segue recebendo o texto ditado, como sempre foi.
      var PALAVRAS_NUMERO = {
        zero: 0, um: 1, uma: 1, dois: 2, duas: 2, tres: 3, quatro: 4,
        cinco: 5, seis: 6, sete: 7, oito: 8, nove: 9, dez: 10,
        onze: 11, doze: 12, treze: 13, catorze: 14, quatorze: 14,
        quinze: 15, dezesseis: 16, dezessete: 17, dezoito: 18,
        dezenove: 19, vinte: 20, trinta: 30, quarenta: 40,
        cinquenta: 50, sessenta: 60, setenta: 70, oitenta: 80,
        noventa: 90, cem: 100, cento: 100, duzentos: 200,
        duzentas: 200, trezentos: 300, trezentas: 300,
        quatrocentos: 400, quatrocentas: 400, quinhentos: 500,
        quinhentas: 500, seiscentos: 600, seiscentas: 600,
        setecentos: 700, setecentas: 700, oitocentos: 800,
        oitocentas: 800, novecentos: 900, novecentas: 900
      };
      function modoNumerico(el) {
        if (!el || el.tagName !== "INPUT") return null;
        var tipo = (el.getAttribute("type") || "text").toLowerCase();
        if (tipo === "number") return "numero";
        var im = (el.getAttribute("inputmode") || "").toLowerCase();
        if (im === "decimal") return "decimal";
        if (im === "numeric") return "numero";
        return null;
      }
      function textoSemAcento(t) {
        if (t.normalize) {
          try { return t.normalize("NFD").replace(/[\u0300-\u036f]/g, ""); }
          catch (e) { /* segue com o acento */ }
        }
        return t;
      }
      function valorDeTokens(tokens) {
        // Soma o extenso em pt-BR: unidades a novecentos; mil,
        // milhão e bilhão multiplicam o que veio antes; "e" é só
        // ligação; "meio" vale metade da última grandeza ("mil e
        // meio" é 1500, "dois e meio" é 2,5); "vírgula" ou "ponto"
        // abre a parte decimal. Devolve null se algum token não for
        // número: ditado que não é valor não entra no campo.
        var total = 0, parcial = 0, viu = false;
        var meio = null, grandeza = 1;
        for (var i = 0; i < tokens.length; i++) {
          var tok = tokens[i];
          if (tok === "e") continue;
          if (tok === "virgula" || tok === "ponto") {
            var resto = valorDeTokens(tokens.slice(i + 1));
            if (resto === null || resto >= 1000) return null;
            if (!viu && meio === null) return null;
            var casas = resto >= 100 ? 1000 : (resto >= 10 ? 100 : 10);
            return total + parcial + (meio || 0) + resto / casas;
          }
          if (tok === "meio" || tok === "meia") {
            meio = 0.5 * grandeza;
            continue;
          }
          if (tok === "mil" || tok === "milhao" || tok === "milhoes"
            || tok === "bilhao" || tok === "bilhoes") {
            grandeza = tok === "mil" ? 1000
              : (tok === "bilhao" || tok === "bilhoes")
                ? 1000000000 : 1000000;
            parcial = (parcial || 1) * grandeza;
            total += parcial;
            parcial = 0;
            viu = true;
            continue;
          }
          if (/^\d+$/.test(tok)) {
            parcial += parseInt(tok, 10);
            viu = true;
            continue;
          }
          if (Object.prototype.hasOwnProperty.call(
            PALAVRAS_NUMERO, tok)) {
            parcial += PALAVRAS_NUMERO[tok];
            viu = true;
            continue;
          }
          return null;
        }
        if (!viu && meio === null) return null;
        return total + parcial + (meio || 0);
      }
      function numeroDoDitado(bruto) {
        var t = textoSemAcento(String(bruto || "").toLowerCase());
        t = t.replace(/\s+/g, " ").replace(/^\s+|\s+$/g, "");
        if (!t) return null;
        // O navegador às vezes devolve o valor já em dígitos.
        if (/^[\d\s.,]+$/.test(t)) {
          var so = t.replace(/\s/g, "");
          if (so.indexOf(",") >= 0) {
            so = so.replace(/\./g, "").replace(",", ".");
          } else if ((so.match(/\./g) || []).length > 1) {
            so = so.replace(/\./g, "");
          }
          var direto = parseFloat(so);
          return isFinite(direto) ? direto : null;
        }
        var tokens = t.split(/[^a-z0-9]+/).filter(function (x) {
          return x !== "";
        });
        // Algarismos ditados um a um ("um nove sete dois", o código
        // do DARF) são a sequência, não a soma.
        var soUnidades = tokens.length >= 2 && tokens.every(
          function (x) {
            return Object.prototype.hasOwnProperty.call(
              PALAVRAS_NUMERO, x) && PALAVRAS_NUMERO[x] < 10;
          });
        if (soUnidades) {
          return parseInt(tokens.map(function (x) {
            return String(PALAVRAS_NUMERO[x]);
          }).join(""), 10);
        }
        // "... reais e ... centavos": os centavos são a fração.
        var iCent = Math.max(tokens.indexOf("centavos"),
          tokens.indexOf("centavo"));
        if (iCent >= 0) {
          var antes = tokens.slice(0, iCent);
          var iReais = Math.max(antes.lastIndexOf("reais"),
            antes.lastIndexOf("real"));
          var vInt = 0, vCent = null;
          if (iReais >= 0) {
            vInt = valorDeTokens(antes.slice(0, iReais));
            vCent = valorDeTokens(antes.slice(iReais + 1));
          } else {
            vCent = valorDeTokens(antes);
          }
          if (vInt === null || vCent === null || vCent >= 100) {
            return null;
          }
          return vInt + vCent / 100;
        }
        tokens = tokens.filter(function (x) {
          return x !== "reais" && x !== "real";
        });
        return valorDeTokens(tokens);
      }
      function formataDecimalBR(valor) {
        // O formato que os campos de valor do site exibem e que o
        // leitor das calculadoras (numeroBR) entende sem ambiguidade:
        // milhar com ponto e sempre duas casas depois da vírgula.
        // Sem a vírgula, "10.250" seria lido pelo próprio leitor como
        // dez reais e vinte e cinco centavos.
        var sinal = valor < 0 ? "-" : "";
        valor = Math.abs(valor);
        var inteiro = Math.floor(valor);
        var milesimos = Math.round((valor - inteiro) * 1000);
        if (milesimos === 1000) { inteiro += 1; milesimos = 0; }
        var s = String(inteiro).replace(/\B(?=(\d{3})+(?!\d))/g, ".");
        if (milesimos % 10 === 0) {
          var cent = milesimos / 10;
          s += "," + (cent < 10 ? "0" : "") + cent;
        } else {
          s += "," + ("00" + milesimos).slice(-3);
        }
        return sinal + s;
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
          escondeDitadoMsg();
        }
      });
      document.addEventListener("focusout", function (ev) {
        if (ditando || ev.relatedTarget === microfone) return;
        microfone.hidden = true;
        campoDitado = null;
        escondeDitadoMsg();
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
          var modo = modoNumerico(campoDitado);
          if (modo) {
            var valor = numeroDoDitado(texto);
            if (valor === null) {
              mostraDitadoMsg("Ouvi \"" + texto + "\", mas não virou "
                + "número para este campo. Dite só o valor, como "
                + "\"mil e duzentos\".");
              return;
            }
            // Campo numérico recebe o valor convertido, no lugar do
            // que havia: é o formato que a calculadora lê.
            campoDitado.value = modo === "numero"
              ? String(parseFloat(valor.toFixed(3)))
              : formataDecimalBR(valor);
          } else {
            var atual = campoDitado.value || "";
            campoDitado.value = atual
              ? atual.replace(/\s+$/, "") + " " + texto : texto;
          }
          escondeDitadoMsg();
          disparaEventosCampo();
        };
        rec.onend = function () { ditando = false; marcaDitado(); };
        rec.onerror = function (ev) {
          ditando = false;
          marcaDitado();
          var erro = ev && ev.error;
          // "aborted" é a parada pedida pela própria pessoa, no
          // segundo toque: não é erro e não ganha aviso.
          if (erro === "aborted") return;
          mostraDitadoMsg(mensagemErroDitado(erro));
        };
        ditando = true;
        marcaDitado();
        escondeDitadoMsg();
        try { rec.start(); } catch (e) { ditando = false; marcaDitado(); }
      });
      if (typeof window !== "undefined" && window.addEventListener) {
        window.addEventListener("resize", posicionaMicrofone);
        window.addEventListener("scroll", posicionaMicrofone, true);
      }
    }

    // ----- Fase 4: teclado virtual e navegação por face -----

    // Os dois recursos são de sessão: não entram no estado salvo, não
    // são ligados por perfil nenhum e o restaurar também os desliga.
    // A navegação por face nunca persiste ligada: ninguém reabre o
    // site com a câmera acendendo sozinha.
    var EN4 = (raiz.getAttribute("lang") || "").indexOf("en") === 0;
    var TXT4 = EN4 ? {
      tecladoDica: "Tap a field on the page to type.",
      tecladoFechar: "Close the virtual keyboard",
      shift: "Uppercase letters",
      apagar: "Delete the previous character",
      espaco: "Space",
      enter: "Enter",
      faceStatus: "Face navigation is on",
      faceParar: "Turn off",
      msgSemCamera: "This browser does not offer camera access, so face navigation cannot be turned on.",
      msgNegada: "Without camera access, face navigation stayed off. To try again, allow the camera in your browser settings.",
      msgFalha: "Face navigation could not start on this device and stayed off."
    } : {
      tecladoDica: "Toque em um campo da página para digitar.",
      tecladoFechar: "Fechar o teclado virtual",
      shift: "Letras maiúsculas",
      apagar: "Apagar o caractere anterior",
      espaco: "Espaço",
      enter: "Enter",
      faceStatus: "Navegação por face ligada",
      faceParar: "Desligar",
      msgSemCamera: "Este navegador não oferece acesso à câmera, então a navegação por face não pode ser ligada.",
      msgNegada: "Sem acesso à câmera, a navegação por face ficou desligada. Para tentar de novo, permita a câmera nas configurações do navegador.",
      msgFalha: "A navegação por face não pôde ser iniciada neste aparelho e ficou desligada."
    };

    function campoDeTexto4(el) {
      if (!el || el.disabled || el.readOnly) return false;
      if (el.tagName === "TEXTAREA") return true;
      if (el.tagName !== "INPUT") return false;
      var tipo = (el.getAttribute("type") || "text").toLowerCase();
      return ["text", "search", "email", "tel", "url", "number"]
        .indexOf(tipo) >= 0;
    }
    function disparaEdicao(campo) {
      var tipos = ["input", "change"];
      for (var i = 0; i < tipos.length; i++) {
        var ev = null;
        try { ev = new Event(tipos[i], { bubbles: true }); }
        catch (e) { ev = null; }
        if (ev && campo.dispatchEvent) campo.dispatchEvent(ev);
      }
    }

    // Teclado virtual: criado aqui, fora do <body> como os demais
    // controles, com teclas grandes de verdade. Digita no campo que a
    // pessoa focou por último (ou no primeiro campo da página, ao
    // abrir sem campo focado), na posição do cursor, disparando os
    // eventos de input e change para as calculadoras reagirem. O
    // mousedown não tira o foco do campo, como o microfone da fase 3.
    var tecladoBotao = painel.querySelector("[data-a11y-teclado]");
    var tecladoEl = document.createElement("div");
    tecladoEl.setAttribute("class", "a11y-teclado");
    tecladoEl.setAttribute("data-a11y-teclado-el", "");
    tecladoEl.hidden = true;
    var tecladoDica = document.createElement("p");
    tecladoDica.setAttribute("class", "a11y-teclado-dica");
    tecladoDica.textContent = TXT4.tecladoDica;
    tecladoDica.hidden = true;
    tecladoEl.appendChild(tecladoDica);
    var campoTeclado = null;
    var tecladoAberto = false;
    var maiusculas = false;
    function insereTexto(texto) {
      if (!campoTeclado || campoTeclado.disabled || campoTeclado.readOnly) return;
      var campo = campoTeclado;
      var atual = campo.value || "";
      var inicio = (typeof campo.selectionStart === "number")
        ? campo.selectionStart : atual.length;
      var fim = (typeof campo.selectionEnd === "number")
        ? campo.selectionEnd : inicio;
      campo.value = atual.slice(0, inicio) + texto + atual.slice(fim);
      var pos = inicio + texto.length;
      if (campo.setSelectionRange) {
        try { campo.setSelectionRange(pos, pos); } catch (e) { /* sem cursor */ }
      }
      if (campo.focus) campo.focus();
      disparaEdicao(campo);
    }
    function apagaTexto() {
      if (!campoTeclado || campoTeclado.disabled || campoTeclado.readOnly) return;
      var campo = campoTeclado;
      var atual = campo.value || "";
      var inicio = (typeof campo.selectionStart === "number")
        ? campo.selectionStart : atual.length;
      var fim = (typeof campo.selectionEnd === "number")
        ? campo.selectionEnd : inicio;
      if (inicio === fim && inicio > 0) inicio--;
      if (inicio === fim) return;
      campo.value = atual.slice(0, inicio) + atual.slice(fim);
      if (campo.setSelectionRange) {
        try { campo.setSelectionRange(inicio, inicio); } catch (e) { /* sem cursor */ }
      }
      if (campo.focus) campo.focus();
      disparaEdicao(campo);
    }
    function teclaEnter() {
      if (!campoTeclado) return;
      if (campoTeclado.tagName === "TEXTAREA") { insereTexto("\n"); return; }
      var ev = null;
      try {
        ev = new KeyboardEvent("keydown",
          { key: "Enter", bubbles: true, cancelable: true });
      } catch (e) { ev = null; }
      if (!ev) {
        try { ev = new Event("keydown", { bubbles: true }); }
        catch (e) { ev = null; }
        if (ev) { try { ev.key = "Enter"; } catch (e) { /* só o tipo */ } }
      }
      if (ev && campoTeclado.dispatchEvent) campoTeclado.dispatchEvent(ev);
    }
    function novaTecla(rotulo, especial, rotuloAcessivel) {
      var tecla = document.createElement("button");
      tecla.setAttribute("type", "button");
      tecla.setAttribute("class", "a11y-tecla");
      if (especial) tecla.setAttribute("data-especial", especial);
      if (rotuloAcessivel) tecla.setAttribute("aria-label", rotuloAcessivel);
      tecla.textContent = rotulo;
      tecla.addEventListener("click", function () {
        if (especial === "fechar") { fechaTeclado(); return; }
        if (especial === "shift") {
          maiusculas = !maiusculas;
          tecla.setAttribute("aria-pressed", String(maiusculas));
          return;
        }
        if (!campoTeclado) return;
        if (especial === "espaco") insereTexto(" ");
        else if (especial === "apagar") apagaTexto();
        else if (especial === "enter") teclaEnter();
        else insereTexto(maiusculas ? rotulo.toUpperCase() : rotulo);
      });
      return tecla;
    }
    var LINHAS_TECLADO = ["1234567890", "qwertyuiop", "asdfghjklç",
      "zxcvbnm", "áàâãéêíóôõú"];
    for (var lt = 0; lt < LINHAS_TECLADO.length; lt++) {
      var linhaEl = document.createElement("div");
      linhaEl.setAttribute("class", "a11y-teclado-linha");
      var letrasLinha = LINHAS_TECLADO[lt].split("");
      for (var lq = 0; lq < letrasLinha.length; lq++) {
        linhaEl.appendChild(novaTecla(letrasLinha[lq], "", ""));
      }
      tecladoEl.appendChild(linhaEl);
    }
    var linhaAcoes = document.createElement("div");
    linhaAcoes.setAttribute("class", "a11y-teclado-linha");
    linhaAcoes.appendChild(novaTecla("⇧", "shift", TXT4.shift));
    var teclaEspaco = novaTecla(TXT4.espaco, "espaco", "");
    teclaEspaco.setAttribute("class", "a11y-tecla a11y-tecla-espaco");
    linhaAcoes.appendChild(teclaEspaco);
    linhaAcoes.appendChild(novaTecla("⌫", "apagar", TXT4.apagar));
    linhaAcoes.appendChild(novaTecla("⏎", "enter", TXT4.enter));
    linhaAcoes.appendChild(novaTecla("✕", "fechar", TXT4.tecladoFechar));
    tecladoEl.appendChild(linhaAcoes);
    tecladoEl.addEventListener("mousedown", function (ev) {
      ev.preventDefault();
    });
    raiz.insertBefore(tecladoEl, document.body);
    document.addEventListener("focusin", function (ev) {
      if (campoDeTexto4(ev.target)) campoTeclado = ev.target;
    });
    function marcaTeclado() {
      if (tecladoBotao) {
        tecladoBotao.setAttribute("aria-pressed", String(tecladoAberto));
      }
    }
    function abreTeclado() {
      tecladoAberto = true;
      tecladoEl.hidden = false;
      marcaTeclado();
      if (!campoTeclado || !campoDeTexto4(campoTeclado)) {
        campoTeclado = null;
        var campos = document.querySelectorAll("input, textarea");
        for (var i = 0; i < campos.length; i++) {
          if (campoDeTexto4(campos[i])) { campoTeclado = campos[i]; break; }
        }
      }
      tecladoDica.hidden = !!campoTeclado;
      if (campoTeclado && campoTeclado.focus) campoTeclado.focus();
    }
    function fechaTeclado() {
      tecladoAberto = false;
      tecladoEl.hidden = true;
      marcaTeclado();
    }
    if (tecladoBotao) {
      tecladoBotao.addEventListener("click", function () {
        if (tecladoAberto) { fechaTeclado(); return; }
        fecha();
        abreTeclado();
      });
    }

    // Navegação por face (experimental): a câmera lê a cabeça e o
    // indicador segue o nariz; ficar parado sobre um alvo por 1,2s
    // (dwell) ou uma piscada longa clica nele. A explicação do painel
    // vem antes do pedido de permissão, e a permissão vem antes de
    // baixar os arquivos de detecção: quem nega a câmera não baixa
    // nada. Os arquivos são do próprio site (docs/face/, MediaPipe
    // auto-hospedado, licença em docs/face/LICENSE.txt) e o
    // processamento é todo no aparelho: nenhum quadro sai do
    // navegador. A barra com a prévia e o botão de desligar fica
    // visível o tempo todo em que o recurso está ligado, e ele
    // desliga ao fechar o painel, ao restaurar e ao sair da página.
    // window.A11yFaceDetector, quando existe, substitui o MediaPipe:
    // é a costura da bancada de testes (tests/painel_harness.js).
    var faceBotao = painel.querySelector("[data-a11y-face]");
    var faceExplica = painel.querySelector("[data-a11y-face-explica]");
    var faceConfirmar = painel.querySelector("[data-a11y-face-confirmar]");
    var faceCancelar = painel.querySelector("[data-a11y-face-cancelar]");
    var faceMsg = painel.querySelector("[data-a11y-face-msg]");
    function mostraMsgFace(texto) {
      if (!faceMsg) return;
      faceMsg.textContent = texto || "";
      faceMsg.hidden = !texto;
    }
    var faceBarra = document.createElement("div");
    faceBarra.setAttribute("class", "a11y-face-barra");
    faceBarra.setAttribute("data-a11y-face-barra", "");
    faceBarra.hidden = true;
    var faceVideo = document.createElement("video");
    faceVideo.setAttribute("class", "a11y-face-video");
    faceVideo.setAttribute("autoplay", "");
    faceVideo.setAttribute("muted", "");
    faceVideo.setAttribute("playsinline", "");
    faceVideo.setAttribute("aria-hidden", "true");
    faceVideo.muted = true;
    var faceStatus = document.createElement("span");
    faceStatus.setAttribute("class", "a11y-face-status");
    faceStatus.textContent = TXT4.faceStatus;
    var faceParar = document.createElement("button");
    faceParar.setAttribute("type", "button");
    faceParar.setAttribute("class", "a11y-face-parar");
    faceParar.setAttribute("data-a11y-face-parar", "");
    faceParar.textContent = TXT4.faceParar;
    faceBarra.appendChild(faceVideo);
    faceBarra.appendChild(faceStatus);
    faceBarra.appendChild(faceParar);
    raiz.insertBefore(faceBarra, document.body);
    var faceIndicador = document.createElement("div");
    faceIndicador.setAttribute("class", "a11y-face-indicador");
    faceIndicador.setAttribute("aria-hidden", "true");
    faceIndicador.hidden = true;
    raiz.insertBefore(faceIndicador, document.body);

    var faceAtiva = false;
    var faceStream = null;
    var faceDetector = null;
    var faceRaf = 0;
    var faceX = 0, faceY = 0, faceTemPos = false;
    var dwellAlvo = null, dwellDesde = 0, dwellBloqueioAte = 0;
    var piscandoDesde = 0;

    function larguraTela() {
      return (typeof window !== "undefined" && window.innerWidth) || 1024;
    }
    function alturaTela() {
      return (typeof window !== "undefined" && window.innerHeight) || 768;
    }
    function alvoClicavel(el) {
      var candidato = null;
      for (var n = el; n && n.tagName; n = n.parentNode) {
        var cls = (n.getAttribute && n.getAttribute("class")) || "";
        if (/(^|\s)(a11y-painel|a11y-botao|a11y-libras-botao|a11y-teclado|a11y-face-barra|a11y-microfone)(\s|$)/.test(cls)) {
          return null;
        }
        if (!candidato) {
          var tag = n.tagName;
          if (tag === "A" || tag === "BUTTON" || tag === "INPUT"
            || tag === "TEXTAREA" || tag === "SELECT" || tag === "LABEL"
            || (n.getAttribute && n.getAttribute("role") === "button")) {
            candidato = n;
          }
        }
      }
      return candidato;
    }
    function clicaNo(alvo) {
      if (!alvo) return;
      if (alvo.tagName === "INPUT" || alvo.tagName === "TEXTAREA"
        || alvo.tagName === "SELECT") {
        if (alvo.focus) alvo.focus();
        return;
      }
      if (alvo.click) alvo.click();
      else if (alvo.focus) alvo.focus();
    }
    function dwellProgresso(v) {
      if (faceIndicador.style.setProperty) {
        faceIndicador.style.setProperty("--a11y-dwell", String(v));
      }
    }
    function processaCliqueFace(r, agora) {
      var alvo = null;
      if (typeof document.elementFromPoint === "function") {
        alvo = alvoClicavel(document.elementFromPoint(faceX, faceY));
      }
      if (r.piscada) {
        if (!piscandoDesde) piscandoDesde = agora;
        if (agora - piscandoDesde >= 600 && agora >= dwellBloqueioAte) {
          clicaNo(alvo);
          dwellBloqueioAte = agora + 1500;
          piscandoDesde = 0;
          dwellAlvo = null;
          dwellDesde = 0;
          dwellProgresso(0);
        }
      } else {
        piscandoDesde = 0;
      }
      if (alvo && alvo === dwellAlvo) {
        dwellProgresso(Math.min(1, (agora - dwellDesde) / 1200));
        if (agora - dwellDesde >= 1200 && agora >= dwellBloqueioAte) {
          clicaNo(alvo);
          dwellBloqueioAte = agora + 1500;
          dwellAlvo = null;
          dwellDesde = 0;
          dwellProgresso(0);
        }
      } else {
        dwellAlvo = alvo;
        dwellDesde = agora;
        dwellProgresso(0);
      }
    }
    function lacoFace() {
      if (!faceAtiva) return;
      var agora = (typeof performance !== "undefined" && performance.now)
        ? performance.now() : Date.now();
      var r = null;
      try {
        r = faceDetector ? faceDetector.detectar(faceVideo, agora) : null;
      } catch (e) {
        paraFace();
        mostraMsgFace(TXT4.msgFalha);
        return;
      }
      if (r) {
        var tx = Math.min(1, Math.max(0, 0.5 + (r.x - 0.5) * 1.7))
          * larguraTela();
        var ty = Math.min(1, Math.max(0, 0.5 + (r.y - 0.5) * 1.7))
          * alturaTela();
        if (!faceTemPos) { faceX = tx; faceY = ty; faceTemPos = true; }
        faceX += (tx - faceX) * 0.35;
        faceY += (ty - faceY) * 0.35;
        faceIndicador.style.left = faceX + "px";
        faceIndicador.style.top = faceY + "px";
        faceIndicador.hidden = false;
        processaCliqueFace(r, agora);
      }
      if (typeof requestAnimationFrame !== "undefined") {
        faceRaf = requestAnimationFrame(lacoFace);
      }
    }
    function paraFace() {
      faceAtiva = false;
      if (faceRaf && typeof cancelAnimationFrame !== "undefined") {
        try { cancelAnimationFrame(faceRaf); } catch (e) { /* sem laço */ }
      }
      faceRaf = 0;
      if (faceStream) {
        try {
          var trilhas = faceStream.getTracks
            ? faceStream.getTracks() : [];
          for (var i = 0; i < trilhas.length; i++) {
            if (trilhas[i].stop) trilhas[i].stop();
          }
        } catch (e) { /* câmera já liberada */ }
        faceStream = null;
      }
      try { faceVideo.srcObject = null; } catch (e) { /* sem vídeo */ }
      if (faceDetector && faceDetector.fechar) {
        try { faceDetector.fechar(); } catch (e) { /* detector já fechado */ }
      }
      faceDetector = null;
      faceBarra.hidden = true;
      faceIndicador.hidden = true;
      faceTemPos = false;
      dwellAlvo = null;
      dwellDesde = 0;
      piscandoDesde = 0;
      if (faceBotao) faceBotao.setAttribute("aria-pressed", "false");
    }
    function carregaDetectorFace() {
      if (typeof window !== "undefined" && window.A11yFaceDetector
        && typeof window.A11yFaceDetector.detectar === "function") {
        return Promise.resolve(window.A11yFaceDetector);
      }
      var urlBundle, urlWasm, urlModelo;
      try {
        urlBundle = new URL("face/vision_bundle.mjs", URL_SCRIPT).href;
        urlWasm = new URL("face/wasm", URL_SCRIPT).href;
        urlModelo = new URL("face/face_landmarker.task", URL_SCRIPT).href;
      } catch (e) {
        return Promise.reject(new Error("sem base para os arquivos"));
      }
      var mod = null;
      return import(urlBundle).then(function (m) {
        mod = m;
        return m.FilesetResolver.forVisionTasks(urlWasm);
      }).then(function (fileset) {
        return mod.FaceLandmarker.createFromOptions(fileset, {
          baseOptions: { modelAssetPath: urlModelo, delegate: "CPU" },
          runningMode: "VIDEO",
          numFaces: 1,
          outputFaceBlendshapes: true
        });
      }).then(function (lm) {
        return {
          detectar: function (video, ts) {
            if (!video || video.readyState < 2) return null;
            var res = lm.detectForVideo(video, ts);
            if (!res || !res.faceLandmarks || !res.faceLandmarks.length) {
              return null;
            }
            var nariz = res.faceLandmarks[0][1];
            if (!nariz) return null;
            var piscada = false;
            var formas = res.faceBlendshapes && res.faceBlendshapes[0]
              && res.faceBlendshapes[0].categories;
            if (formas) {
              var esq = 0, dir = 0;
              for (var i = 0; i < formas.length; i++) {
                if (formas[i].categoryName === "eyeBlinkLeft") {
                  esq = formas[i].score;
                }
                if (formas[i].categoryName === "eyeBlinkRight") {
                  dir = formas[i].score;
                }
              }
              piscada = esq > 0.65 && dir > 0.65;
            }
            // A câmera é um espelho: mexer a cabeça para a direita
            // leva o indicador para a direita com o x invertido.
            return { x: 1 - nariz.x, y: nariz.y, piscada: piscada };
          },
          fechar: function () { if (lm.close) lm.close(); }
        };
      });
    }
    function iniciaFace() {
      mostraMsgFace("");
      var md = (typeof navigator !== "undefined")
        ? navigator.mediaDevices : null;
      if (!md || typeof md.getUserMedia !== "function") {
        mostraMsgFace(TXT4.msgSemCamera);
        return;
      }
      var pedido;
      try {
        pedido = md.getUserMedia({ video: true, audio: false });
      } catch (e) {
        mostraMsgFace(TXT4.msgSemCamera);
        return;
      }
      pedido.then(function (stream) {
        faceStream = stream;
        try { faceVideo.srcObject = stream; } catch (e) { /* prévia só */ }
        if (faceVideo.play) {
          var p = faceVideo.play();
          if (p && p.catch) p.catch(function () { /* prévia parada */ });
        }
        carregaDetectorFace().then(function (detector) {
          if (!faceStream) return; // desligou enquanto carregava
          faceDetector = detector;
          faceAtiva = true;
          if (faceExplica) faceExplica.hidden = true;
          faceBarra.hidden = false;
          if (faceBotao) faceBotao.setAttribute("aria-pressed", "true");
          lacoFace();
        }, function () {
          paraFace();
          mostraMsgFace(TXT4.msgFalha);
        });
      }, function () {
        mostraMsgFace(TXT4.msgNegada);
      });
    }
    if (faceBotao) {
      faceBotao.addEventListener("click", function () {
        if (faceAtiva) { paraFace(); return; }
        if (faceExplica) {
          faceExplica.hidden = !faceExplica.hidden;
          if (!faceExplica.hidden && faceConfirmar) faceConfirmar.focus();
        }
      });
    }
    if (faceCancelar) {
      faceCancelar.addEventListener("click", function () {
        if (faceExplica) faceExplica.hidden = true;
        if (faceBotao) faceBotao.focus();
      });
    }
    if (faceConfirmar) {
      faceConfirmar.addEventListener("click", iniciaFace);
    }
    faceParar.addEventListener("click", function () { paraFace(); });
    if (typeof window !== "undefined" && window.addEventListener) {
      window.addEventListener("pagehide", paraFace);
    }
    if (restaurar) {
      restaurar.addEventListener("click", function () {
        fechaTeclado();
        paraFace();
      });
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
      // Fase 4: fechar o painel desliga a navegação por face, como
      // prometido na explicação do recurso. O teclado virtual fica:
      // ele é a ferramenta de digitação de quem está usando a página.
      paraFace();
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
