// Bancada do acordeão (PR 6 do mapa Refy): roda docs/acordeao.js num DOM
// mínimo em Node e confere o comportamento da família Accordion: estado
// inicial com o primeiro item aberto, alternância no clique (inclusive
// quando o clique cai no ícone dentro do botão), tipo multiple (um item
// não fecha o outro) e a navegação por teclado do padrão WAI-APG (setas
// com volta nas pontas, Home e End; Enter e Espaço são o clique nativo do
// button e o script não os intercepta).
// Uso: node tests/acordeao_harness.js docs/acordeao.js
"use strict";
const fs = require("fs");
const vm = require("vm");
const codigo = fs.readFileSync(process.argv[2], "utf8");

let falhas = 0;
function ok(cond, nome) {
  if (cond) { console.log("ok - " + nome); }
  else { falhas++; console.log("FALHOU - " + nome); }
}

let focado = null;

class El {
  constructor(tag, classes) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.parentNode = null;
    this.attrs = {};
    this.hidden = false;
    this._classes = new Set((classes || "").split(" ").filter(Boolean));
    this._ouvintes = {};
    const self = this;
    this.classList = { contains: (c) => self._classes.has(c) };
  }
  getAttribute(nome) { return nome in this.attrs ? this.attrs[nome] : null; }
  setAttribute(nome, valor) { this.attrs[nome] = String(valor); }
  appendChild(filho) { filho.parentNode = this; this.children.push(filho); return filho; }
  querySelectorAll(seletor) {
    const cls = seletor.replace(/^\./, "");
    const achados = [];
    (function andar(el) {
      for (const filho of el.children) {
        if (filho._classes.has(cls)) achados.push(filho);
        andar(filho);
      }
    })(this);
    return achados;
  }
  addEventListener(tipo, fn) { this._ouvintes[tipo] = fn; }
  focus() { focado = this; }
}

// Monta um acordeão de três itens no mesmo formato que os geradores emitem:
// todos nascem com aria-expanded="true" (sem JavaScript, tudo legível) e o
// script aplica o estado inicial ao carregar.
function montarAcordeao() {
  const porId = {};
  const raiz = new El("div", "acordeao");
  raiz.setAttribute("data-acordeao", "");
  const botoes = [], paineis = [], icones = [];
  for (let i = 1; i <= 3; i++) {
    const item = new El("div", "acordeao-item");
    const titulo = new El("h3", "acordeao-titulo");
    const botao = new El("button", "acordeao-botao");
    botao.setAttribute("id", "faq-b" + i);
    botao.setAttribute("aria-expanded", "true");
    botao.setAttribute("aria-controls", "faq-p" + i);
    const icone = new El("span", "acordeao-icone");
    botao.appendChild(icone);
    titulo.appendChild(botao);
    const painel = new El("div", "acordeao-painel");
    painel.setAttribute("id", "faq-p" + i);
    item.appendChild(titulo);
    item.appendChild(painel);
    raiz.appendChild(item);
    porId["faq-b" + i] = botao;
    porId["faq-p" + i] = painel;
    botoes.push(botao); paineis.push(painel); icones.push(icone);
  }
  return { raiz, porId, botoes, paineis, icones };
}

const montado = montarAcordeao();
const documento = {
  readyState: "complete",
  querySelectorAll(seletor) {
    return seletor === "[data-acordeao]" ? [montado.raiz] : [];
  },
  getElementById(id) { return montado.porId[id] || null; },
  addEventListener() {},
};
vm.runInNewContext(codigo, { document: documento, console });

const [b1, b2, b3] = montado.botoes;
const [p1, p2, p3] = montado.paineis;

function clicar(alvo) {
  montado.raiz._ouvintes.click({ target: alvo, preventDefault() {} });
}
function tecla(alvo, key) {
  let impediu = false;
  montado.raiz._ouvintes.keydown({
    target: alvo, key, preventDefault() { impediu = true; },
  });
  return impediu;
}

// Estado inicial: só o primeiro aberto, os demais fechados e escondidos.
ok(b1.getAttribute("aria-expanded") === "true" && p1.hidden === false,
   "estado inicial abre só o primeiro item");
ok(b2.getAttribute("aria-expanded") === "false" && p2.hidden === true
   && b3.getAttribute("aria-expanded") === "false" && p3.hidden === true,
   "estado inicial fecha os demais itens");

// Clique alterna o item, sem fechar os outros (tipo multiple).
clicar(b2);
ok(b2.getAttribute("aria-expanded") === "true" && p2.hidden === false
   && b1.getAttribute("aria-expanded") === "true" && p1.hidden === false,
   "clique abre o item sem fechar o que já estava aberto");
clicar(b2);
ok(b2.getAttribute("aria-expanded") === "false" && p2.hidden === true,
   "segundo clique no mesmo botão fecha o item");

// O clique pode cair no span do ícone: a delegação sobe até o botão.
clicar(montado.icones[2]);
ok(b3.getAttribute("aria-expanded") === "true" && p3.hidden === false,
   "clique no ícone dentro do botão alterna o item");

// Teclado do padrão WAI-APG: setas movem o foco entre os cabeçalhos,
// com volta nas pontas; Home e End vão às pontas.
tecla(b1, "ArrowDown");
ok(focado === b2, "seta para baixo move o foco ao próximo cabeçalho");
tecla(b3, "ArrowDown");
ok(focado === b1, "seta para baixo no último volta ao primeiro");
tecla(b1, "ArrowUp");
ok(focado === b3, "seta para cima no primeiro volta ao último");
tecla(b2, "Home");
ok(focado === b1, "Home move o foco ao primeiro cabeçalho");
tecla(b2, "End");
ok(focado === b3, "End move o foco ao último cabeçalho");
ok(tecla(b1, "ArrowDown") === true, "setas têm o comportamento padrão impedido");

// Enter e Espaço não são interceptados: quem alterna é o clique nativo
// do button, então o estado não muda no keydown.
const antes = b2.getAttribute("aria-expanded");
ok(tecla(b2, "Enter") === false && b2.getAttribute("aria-expanded") === antes
   && tecla(b2, " ") === false,
   "Enter e Espaço ficam com o clique nativo do botão");

// Página sem acordeão: o script não pode quebrar.
let semErro = true;
try {
  vm.runInNewContext(codigo, {
    document: {
      readyState: "complete",
      querySelectorAll() { return []; },
      getElementById() { return null; },
      addEventListener() {},
    },
    console,
  });
} catch (erro) { semErro = false; }
ok(semErro, "página sem acordeão não quebra o script");

if (falhas) { console.log(falhas + " FALHAS"); process.exit(1); }
console.log("0 FALHAS");
