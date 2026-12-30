// Bancada executável da citação de fonte (docs/citacao.js).
//
// Uso: node tests/citacao_harness.js <caminho-do-citacao.js>
//
// Monta um DOM mínimo com a estrutura que scripts/build_ferramentas.py
// gera (span.cit > button.cit-marca + span.cit-cartao > a.cit-link), com
// duas citações e um elemento de fora, carrega o script de verdade e
// exercita o comportamento do padrão Citation do Refy: tocar no marcador
// fixa o cartão, tocar de novo fecha, tocar fora fecha, abrir um fecha o
// outro, Esc fecha e devolve o foco ao marcador, e o aria-expanded
// acompanha o estado.
"use strict";
const fs = require("fs");
const vm = require("vm");

class El {
  constructor(tag, classes) {
    this.tagName = tag.toUpperCase();
    this.classes = new Set(classes || []);
    this.attrs = {};
    this.children = [];
    this.parent = null;
    const self = this;
    this.classList = {
      add: function (c) { self.classes.add(c); },
      remove: function (c) { self.classes.delete(c); },
      contains: function (c) { return self.classes.has(c); },
    };
  }
  append(filho) { filho.parent = this; this.children.push(filho); return filho; }
  setAttribute(nome, valor) { this.attrs[nome] = String(valor); }
  getAttribute(nome) { return nome in this.attrs ? this.attrs[nome] : null; }
  matches(sel) { return sel.startsWith(".") && this.classes.has(sel.slice(1)); }
  closest(sel) {
    let el = this;
    while (el) { if (el.matches && el.matches(sel)) return el; el = el.parent; }
    return null;
  }
  querySelector(sel) {
    for (const filho of this.children) {
      if (filho.matches(sel)) return filho;
      const achou = filho.querySelector(sel);
      if (achou) return achou;
    }
    return null;
  }
  focus() { documento.activeElement = this; }
}

const documento = {
  activeElement: null,
  ouvintes: {},
  addEventListener: function (tipo, fn) {
    (this.ouvintes[tipo] = this.ouvintes[tipo] || []).push(fn);
  },
  disparar: function (tipo, ev) {
    (this.ouvintes[tipo] || []).forEach(function (fn) { fn(ev); });
  },
};

function citacao(numero) {
  const cit = new El("span", ["cit"]);
  const marca = cit.append(new El("button", ["cit-marca"]));
  marca.setAttribute("aria-expanded", "false");
  marca.setAttribute("aria-label", "Fonte " + numero);
  const cartao = cit.append(new El("span", ["cit-cartao"]));
  cartao.append(new El("a", ["cit-link"]));
  return cit;
}

const cit1 = citacao(1);
const cit2 = citacao(2);
const fora = new El("p", []);
const marca1 = cit1.querySelector(".cit-marca");
const marca2 = cit2.querySelector(".cit-marca");
const link1 = cit1.querySelector(".cit-link");

const caixa = { document: documento, console: console };
vm.createContext(caixa);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), caixa);

let falhas = 0;
function ok(cond, nome) {
  if (cond) { console.log("ok - " + nome); }
  else { falhas += 1; console.log("FALHOU - " + nome); }
}
function clique(alvo) {
  documento.disparar("click", { target: alvo, preventDefault: function () {} });
}
function tecla(key) {
  documento.disparar("keydown", { key: key, preventDefault: function () {} });
}

clique(marca1);
ok(cit1.classList.contains("aberta"), "tocar no marcador fixa o cartão");
ok(marca1.getAttribute("aria-expanded") === "true", "aria-expanded=true ao fixar");

clique(link1);
ok(cit1.classList.contains("aberta"), "tocar no link do cartão não fecha");

clique(marca2);
ok(cit2.classList.contains("aberta") && !cit1.classList.contains("aberta"),
   "abrir a segunda fecha a primeira");
ok(marca1.getAttribute("aria-expanded") === "false", "aria-expanded da primeira volta a false");

clique(marca2);
ok(!cit2.classList.contains("aberta"), "tocar de novo no marcador fecha");

clique(marca1);
tecla("Escape");
ok(!cit1.classList.contains("aberta"), "Esc fecha o cartão fixado");
ok(documento.activeElement === marca1, "Esc devolve o foco ao marcador");

clique(marca1);
clique(fora);
ok(!cit1.classList.contains("aberta"), "tocar fora fecha o cartão");

process.exit(falhas ? 1 : 0);
