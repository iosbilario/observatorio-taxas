/* busca.js — Busca global do site (paleta de comando).

   Padrão do Refy Design, aprovado pelo dono em 29/12/2026 a partir de
   protótipo validado: um gatilho na navegação compartilhada (a lupa à
   direita do header, replicada de partials/nav.html por
   scripts/sync_nav.py) abre uma paleta sobre a página, sem navegar,
   e a busca roda sobre um índice estático.

   - O índice é docs/data/busca.json, gerado por
     scripts/build_busca.py das mesmas fontes das páginas (catálogo
     de séries, hub de calculadoras, notícias). Ele só é buscado na
     primeira abertura da paleta: página nenhuma paga o custo de
     carregar a busca que talvez nunca seja aberta.
   - O endereço do índice vem do atributo data-busca-url do header,
     absoluto a partir da raiz e igual em toda página, para o
     cabeçalho não mudar com a profundidade da página. O prefixo
     relativo dos destinos vem do data-meta-url, o mecanismo que a
     navegação já usa para os recursos por página.
   - Sem JavaScript, o botão continua escondido (como o botão de tema
     e o de menu) e o site segue como está.
   - Teclado: Ctrl+K (Cmd+K no Mac) abre e fecha de qualquer lugar;
     setas navegam, Enter abre, Esc fecha e devolve o foco ao botão.
     O campo usa role="combobox" com aria-activedescendant sobre a
     lista de role="listbox", o padrão de acessibilidade das paletas
     de comando.
   - A correspondência ignora acentos e caixa (normalização Unicode)
     e exige todas as palavras da consulta no nome, nas palavras-chave
     ou no grupo do item. Sem consulta, a paleta mostra as sugestões
     marcadas no índice (Selic, IPCA, Dólar, salário mínimo e o
     comparador de renda fixa).
   - Em inglês (páginas /en/, pelo lang do documento), valem os nomes,
     valores e endereços em inglês do índice; item sem versão em
     inglês não aparece.
*/
(function () {
  "use strict";

  var site = document.querySelector(".nav-site");
  var botao = site && site.querySelector("[data-busca-botao]");
  var fundo = document.querySelector("[data-busca-fundo]");
  if (!site || !botao || !fundo || !window.fetch) return;

  var entrada = fundo.querySelector("[data-busca-entrada]");
  var resultados = fundo.querySelector("[data-busca-resultados]");
  var vazio = fundo.querySelector("[data-busca-vazio]");
  var status = fundo.querySelector("[data-busca-status]");
  var fecharBtn = fundo.querySelector("[data-busca-fechar]");
  var url = site.getAttribute("data-busca-url");
  if (!entrada || !resultados || !vazio || !url) return;
  var limpar = fundo.querySelector("[data-busca-limpar]");
  if (limpar) limpar.addEventListener("click", function () {
    entrada.value = "";
    render();
    entrada.focus();
  });

  var meta = site.getAttribute("data-meta-url") || "";
  var prefixo = meta.slice(0, meta.length - "data/meta.json".length);
  var en = (document.documentElement.lang || "").toLowerCase().indexOf("en") === 0;

  var TXT = en ? {
    grupos: { serie: "Indicators", calculadora: "Calculators", pagina: "Pages", noticia: "News" },
    sugestoes: "suggestions",
    carregando: "Loading the index…",
    erro: "Search could not be loaded right now."
  } : {
    grupos: { serie: "Indicadores", calculadora: "Calculadoras", pagina: "Páginas", noticia: "Notícias" },
    sugestoes: "sugestões",
    carregando: "Carregando o índice…",
    erro: "Não foi possível carregar a busca agora."
  };
  var ORDEM = ["serie", "calculadora", "pagina", "noticia"];

  var indice = null;      // itens visíveis neste idioma, já preparados
  var carregando = false;
  var achados = [];       // itens na tela, na ordem renderizada
  var elementos = [];     // o elemento de cada item de achados
  var ativo = -1;
  var overflowAnterior = "";

  botao.hidden = false;

  function normaliza(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function destino(item) {
    if (en && item.u2) return prefixo + item.u2;
    if (en && item.t === "serie") return prefixo + "en/" + item.u;
    return prefixo + item.u;
  }

  function prepara(item) {
    var nome = en && item.e ? item.e : item.n;
    return {
      t: item.t,
      d: item.d || 0,
      nome: nome,
      nomeNorm: normaliza(nome),
      valor: en && item.y ? item.y : (item.x || ""),
      ref: item.t === "serie" ? (en && item.s ? item.s : (item.r || "")) : "",
      busca: normaliza(nome + " " + (item.n || "") + " " + (item.e || "") + " "
        + (item.k || "") + " " + (item.g || "")),
      ir: destino(item)
    };
  }

  function mostraStatus(texto) {
    status.textContent = texto;
    status.hidden = false;
  }

  function escondeStatus() {
    status.hidden = true;
  }

  function carrega() {
    if (indice || carregando) return;
    carregando = true;
    mostraStatus(TXT.carregando);
    fetch(url).then(function (resp) {
      return resp && resp.ok ? resp.json() : null;
    }).then(function (dados) {
      carregando = false;
      if (!dados || !dados.itens) {
        mostraStatus(TXT.erro);
        return;
      }
      indice = [];
      for (var i = 0; i < dados.itens.length; i++) {
        var item = dados.itens[i];
        if (!en || item.e) indice.push(prepara(item));
      }
      escondeStatus();
      render();
    }).catch(function () {
      carregando = false;
      mostraStatus(TXT.erro);
    });
  }

  function corresponde(item, tokens) {
    for (var i = 0; i < tokens.length; i++) {
      if (item.busca.indexOf(tokens[i]) === -1) return false;
    }
    return true;
  }

  function pontua(item, consulta) {
    if (item.nomeNorm.indexOf(consulta) === 0) return 0;
    if (item.nomeNorm.indexOf(consulta) !== -1) return 1;
    return 2;
  }

  function defineAtivo(novo, rolar) {
    ativo = novo;
    for (var i = 0; i < elementos.length; i++) {
      var ligado = i === ativo;
      elementos[i].classList.toggle("busca-ativo", ligado);
      elementos[i].setAttribute("aria-selected", ligado ? "true" : "false");
      if (ligado && rolar && elementos[i].scrollIntoView) {
        elementos[i].scrollIntoView({ block: "nearest" });
      }
    }
    if (ativo >= 0 && achados[ativo]) {
      entrada.setAttribute("aria-activedescendant", "busca-op-" + ativo);
    } else {
      entrada.removeAttribute("aria-activedescendant");
    }
  }

  function montaItem(item, idx) {
    var op = document.createElement("div");
    op.className = "busca-item";
    op.id = "busca-op-" + idx;
    op.setAttribute("role", "option");
    op.setAttribute("aria-selected", "false");
    op.setAttribute("data-busca-item", "");

    var textos = document.createElement("span");
    textos.className = "busca-item-textos";
    var nome = document.createElement("span");
    nome.className = "busca-item-nome";
    nome.textContent = item.nome;
    textos.appendChild(nome);
    if (item.ref) {
      var ref = document.createElement("span");
      ref.className = "busca-item-ref";
      ref.textContent = item.ref;
      textos.appendChild(ref);
    }
    op.appendChild(textos);

    if (item.valor) {
      var valor = document.createElement("span");
      valor.className = "busca-item-valor";
      valor.textContent = item.valor;
      op.appendChild(valor);
    }

    op.addEventListener("click", function () { ir(item); });
    op.addEventListener("mousemove", function () {
      if (ativo !== idx) defineAtivo(idx, false);
    });
    return op;
  }

  function render() {
    var consulta = normaliza(entrada.value).replace(/\s+/g, " ").trim();
    var tokens = consulta ? consulta.split(" ") : [];
    achados = [];
    elementos = [];
    while (resultados.firstChild) resultados.removeChild(resultados.firstChild);

    if (indice) {
      var porGrupo = { serie: [], calculadora: [], pagina: [], noticia: [] };
      var i, item;
      if (!tokens.length) {
        for (i = 0; i < indice.length; i++) {
          item = indice[i];
          if (item.d) porGrupo[item.t].push(item);
        }
        for (i = 0; i < ORDEM.length; i++) {
          porGrupo[ORDEM[i]].sort(function (a, b) { return a.d - b.d; });
        }
      } else {
        for (i = 0; i < indice.length; i++) {
          item = indice[i];
          if (corresponde(item, tokens)) porGrupo[item.t].push(item);
        }
        for (i = 0; i < ORDEM.length; i++) {
          porGrupo[ORDEM[i]].sort(function (a, b) {
            return pontua(a, consulta) - pontua(b, consulta);
          });
        }
      }
      for (i = 0; i < ORDEM.length; i++) {
        var grupo = porGrupo[ORDEM[i]];
        if (!grupo.length) continue;
        var bloco = document.createElement("div");
        bloco.setAttribute("role", "group");
        bloco.setAttribute("aria-label", TXT.grupos[ORDEM[i]]);
        var cab = document.createElement("div");
        cab.className = "busca-grupo";
        cab.setAttribute("aria-hidden", "true");
        cab.textContent = TXT.grupos[ORDEM[i]] + (!tokens.length ? " · " + TXT.sugestoes : "");
        bloco.appendChild(cab);
        for (var j = 0; j < grupo.length; j++) {
          var el = montaItem(grupo[j], achados.length);
          achados.push(grupo[j]);
          elementos.push(el);
          bloco.appendChild(el);
        }
        resultados.appendChild(bloco);
      }
    }

    vazio.hidden = !(indice && tokens.length && !achados.length);
    defineAtivo(achados.length ? 0 : -1, false);
  }

  function ir(item) {
    window.location.href = item.ir;
  }

  function abrir() {
    if (!fundo.hidden) return;
    fundo.hidden = false;
    overflowAnterior = document.body.style.overflow || "";
    document.body.style.overflow = "hidden";
    entrada.value = "";
    entrada.setAttribute("aria-expanded", "true");
    carrega();
    render();
    entrada.focus();
  }

  function fechar(devolverFoco) {
    if (fundo.hidden) return;
    fundo.hidden = true;
    document.body.style.overflow = overflowAnterior;
    entrada.setAttribute("aria-expanded", "false");
    if (devolverFoco) botao.focus();
  }

  botao.addEventListener("click", abrir);
  fecharBtn.addEventListener("click", function () { fechar(true); });
  fundo.addEventListener("click", function (ev) {
    if (ev.target === fundo) fechar(false);
  });
  entrada.addEventListener("input", render);
  entrada.addEventListener("keydown", function (ev) {
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      if (achados.length) defineAtivo((ativo + 1) % achados.length, true);
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      if (achados.length) defineAtivo((ativo - 1 + achados.length) % achados.length, true);
    } else if (ev.key === "Enter") {
      ev.preventDefault();
      if (ativo >= 0 && achados[ativo]) ir(achados[ativo]);
    } else if (ev.key === "Escape") {
      ev.preventDefault();
      fechar(true);
    }
  });
  fundo.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      ev.preventDefault();
      fechar(true);
    } else if (ev.key === "Tab") {
      // O foco circula entre o campo, o botão de fechar e, sem resultado,
      // o de limpar a busca: os itens são alcançados pelas setas
      // (aria-activedescendant), não pelo Tab.
      ev.preventDefault();
      var ciclo = [entrada, fecharBtn];
      if (limpar && !vazio.hidden) ciclo.push(limpar);
      var i = Math.max(0, ciclo.indexOf(document.activeElement));
      ciclo[(i + (ev.shiftKey ? ciclo.length - 1 : 1)) % ciclo.length].focus();
    }
  });
  document.addEventListener("keydown", function (ev) {
    if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && !ev.repeat
        && (ev.key || "").toLowerCase() === "k") {
      ev.preventDefault();
      if (fundo.hidden) abrir();
      else fechar(true);
    }
  });
})();
fetch("/data/nao-existe.json");
throw new Error("prova do smoke");
