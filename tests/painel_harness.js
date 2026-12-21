// Bancada executável do painel de acessibilidade (docs/acessibilidade.js).
//
// Uso: node tests/painel_harness.js <caminho-do-acessibilidade.js>
//
// Monta um DOM mínimo com a mesma estrutura de ganchos dos partials
// (partials/nav.html e nav-en.html), carrega o script de verdade e
// exercita o comportamento: ajustes salvos aplicados já na carga (antes
// do DOMContentLoaded, ou seja, antes da primeira pintura), botão e
// painel movidos para fora do <body>, abrir e fechar com foco preso,
// Esc devolvendo o foco ao botão, passos que aplicam e persistem,
// perfil que desfaz ao mexer num ajuste e restaurar que limpa tudo.
"use strict";
const fs = require("fs");
const vm = require("vm");

// ---------- DOM mínimo ----------
function analisaParte(sel) {
  const m = /^([a-zA-Z][\w-]*)?(\.[\w-]+)?(\[([\w-]+)(="([^"]*)")?\])?$/.exec(sel.trim());
  if (!m) throw new Error("seletor não suportado na bancada: " + sel);
  return {
    tag: m[1] ? m[1].toUpperCase() : null,
    classe: m[2] ? m[2].slice(1) : null,
    attr: m[4] || null,
    valor: m[6],
  };
}
function combina(el, parte) {
  if (parte.tag && el.tagName !== parte.tag) return false;
  if (parte.classe) {
    const cls = (el.getAttribute("class") || "").split(/\s+/);
    if (!cls.includes(parte.classe)) return false;
  }
  if (parte.attr) {
    if (!el.hasAttribute(parte.attr)) return false;
    if (parte.valor !== undefined && el.getAttribute(parte.attr) !== parte.valor) return false;
  }
  return true;
}
class El {
  constructor(doc, tag, attrs, filhos) {
    this.ownerDocument = doc;
    this.tagName = tag.toUpperCase();
    this.attrs = {};
    this.children = [];
    this.parentNode = null;
    this.listeners = {};
    this.hidden = false;
    this.disabled = false;
    this.style = {
      fontSize: "",
      removeProperty(k) { if (k === "font-size") this.fontSize = ""; },
    };
    this._texto = "";
    for (const k in attrs || {}) this.setAttribute(k, attrs[k]);
    if (this.hasAttribute("hidden")) this.hidden = true;
    for (const f of filhos || []) this.appendChild(f);
  }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  removeAttribute(n) { delete this.attrs[n]; }
  hasAttribute(n) { return n in this.attrs; }
  appendChild(f) {
    if (f.parentNode) f.parentNode.removeChild(f);
    f.parentNode = this;
    this.children.push(f);
    return f;
  }
  insertBefore(f, ref) {
    if (f.parentNode) f.parentNode.removeChild(f);
    const i = this.children.indexOf(ref);
    f.parentNode = this;
    if (i < 0) this.children.push(f); else this.children.splice(i, 0, f);
    return f;
  }
  removeChild(f) {
    const i = this.children.indexOf(f);
    if (i >= 0) this.children.splice(i, 1);
    f.parentNode = null;
    return f;
  }
  addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
  removeEventListener(t, fn) {
    const l = this.listeners[t] || [];
    const i = l.indexOf(fn);
    if (i >= 0) l.splice(i, 1);
  }
  dispara(t, ev) {
    ev = ev || {};
    if (!ev.preventDefault) ev.preventDefault = function () { this.evPrevenido = true; };
    for (const fn of (this.listeners[t] || []).slice()) fn.call(this, ev);
    return ev;
  }
  click() { this.dispara("click", {}); }
  focus() { this.ownerDocument.activeElement = this; }
  set textContent(v) { this._texto = String(v); this.children = []; }
  get textContent() {
    if (this.children.length) return this.children.map((c) => c.textContent).join("");
    return this._texto;
  }
  querySelectorAll(sel) {
    const partes = sel.split(",").map(analisaParte);
    const achados = [];
    const anda = (el) => {
      for (const f of el.children) {
        if (partes.some((p) => combina(f, p))) achados.push(f);
        anda(f);
      }
    };
    anda(this);
    return achados;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

function novoDocumento() {
  const doc = {
    activeElement: null,
    listeners: {},
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); },
    removeEventListener(t, fn) {
      const l = this.listeners[t] || [];
      const i = l.indexOf(fn);
      if (i >= 0) l.splice(i, 1);
    },
    dispara(t, ev) {
      ev = ev || {};
      if (!ev.preventDefault) ev.preventDefault = function () { this.evPrevenido = true; };
      for (const fn of (this.listeners[t] || []).slice()) fn.call(this, ev);
      return ev;
    },
    querySelector(sel) { return this.documentElement.querySelector(sel); },
    querySelectorAll(sel) { return this.documentElement.querySelectorAll(sel); },
  };
  const html = new El(doc, "html", { lang: "pt-BR", "data-theme": "light" });
  html.appendChild(new El(doc, "head"));
  const body = new El(doc, "body");
  html.appendChild(body);
  doc.documentElement = html;
  doc.body = body;
  return doc;
}

function novoStorage(inicial) {
  const mapa = new Map(Object.entries(inicial || {}));
  return {
    getItem: (k) => (mapa.has(k) ? mapa.get(k) : null),
    setItem: (k, v) => mapa.set(k, String(v)),
    removeItem: (k) => mapa.delete(k),
  };
}

// Mesma estrutura de ganchos do partial: botão e painel como filhos do
// body (o script os move para fora), controles com os data-a11y-*.
function montaPagina(doc) {
  const h = (tag, attrs, filhos) => new El(doc, tag, attrs, filhos);
  const botao = h("button", { "data-a11y-botao": "", hidden: "", "aria-expanded": "false" });
  const fechar = h("button", { "data-a11y-fechar": "" });
  const topo = h("div", {}, [h("h2", {}), fechar]);
  const perfis = {};
  for (const n of ["baixa-visao", "daltonismo", "tdah", "leitura"]) {
    perfis[n] = h("button", { "data-a11y-perfil": n, "aria-pressed": "false" });
  }
  const grupoPerfis = h("div", {}, Object.values(perfis));
  const passos = {};
  const valores = {};
  const grupos = [];
  for (const campo of ["fonte", "letras", "palavras", "linhas"]) {
    passos[campo + ":-1"] = h("button", { "data-a11y-passo": campo + ":-1" });
    passos[campo + ":1"] = h("button", { "data-a11y-passo": campo + ":1" });
    valores[campo] = h("output", { "data-a11y-valor": campo });
    grupos.push(h("div", {}, [passos[campo + ":-1"], valores[campo], passos[campo + ":1"]]));
  }
  const opcoes = {};
  for (const n of ["dislexia", "contraste", "cinza", "saturacao", "inverter"]) {
    opcoes[n] = h("button", { "data-a11y-opcao": n, "aria-pressed": "false" });
  }
  const restaurar = h("button", { "data-a11y-restaurar": "" });
  const painel = h("section", { "data-a11y-painel": "", hidden: "", id: "painel-acessibilidade" },
    [topo, grupoPerfis, ...grupos, ...Object.values(opcoes), restaurar]);
  doc.body.appendChild(botao);
  doc.body.appendChild(painel);
  return { botao, painel, fechar, perfis, passos, valores, opcoes, restaurar };
}

const codigo = fs.readFileSync(process.argv[2], "utf8");
function carregaPagina(storage) {
  const doc = novoDocumento();
  const refs = montaPagina(doc);
  const sandbox = { document: doc, localStorage: storage, console };
  vm.createContext(sandbox);
  vm.runInContext(codigo, sandbox, { filename: "acessibilidade.js" });
  return { doc, refs };
}

let falhas = 0;
function ok(cond, nome) {
  if (cond) console.log("ok - " + nome);
  else { falhas++; console.error("FALHOU - " + nome); }
}

// ---------- Cenário 1: página limpa, abrir/fechar e foco ----------
{
  const storage = novoStorage();
  const { doc, refs } = carregaPagina(storage);
  const raiz = doc.documentElement;
  ok(refs.botao.hidden === true, "sem DOMContentLoaded o botão segue oculto");
  ok(raiz.style.fontSize === "" && !raiz.hasAttribute("data-a11y-cinza"),
    "sem ajuste salvo, nada é aplicado na carga");
  doc.dispara("DOMContentLoaded");
  ok(refs.botao.parentNode === raiz && refs.painel.parentNode === raiz,
    "botão e painel moram fora do body");
  ok(refs.botao.hidden === false && refs.painel.hidden === true,
    "botão aparece e painel segue fechado");
  ok(refs.valores.fonte.textContent === "100%", "saída da fonte nasce em 100%");

  refs.botao.click();
  ok(refs.painel.hidden === false, "clique no botão abre o painel");
  ok(refs.botao.getAttribute("aria-expanded") === "true", "aria-expanded=true ao abrir");
  ok(doc.activeElement === refs.fechar, "foco vai para o primeiro controle (fechar)");

  refs.restaurar.focus();
  doc.dispara("keydown", { key: "Tab", shiftKey: false });
  ok(doc.activeElement === refs.fechar, "Tab no último controle volta ao primeiro");
  doc.dispara("keydown", { key: "Tab", shiftKey: true });
  ok(doc.activeElement === refs.restaurar, "Shift+Tab no primeiro vai ao último");

  doc.dispara("keydown", { key: "Escape" });
  ok(refs.painel.hidden === true, "Esc fecha o painel");
  ok(doc.activeElement === refs.botao, "Esc devolve o foco ao botão");
  ok(refs.botao.getAttribute("aria-expanded") === "false", "aria-expanded=false ao fechar");
}

// ---------- Cenário 2: ajustes aplicam, persistem e restauram ----------
{
  const storage = novoStorage();
  const { doc, refs } = carregaPagina(storage);
  const raiz = doc.documentElement;
  doc.dispara("DOMContentLoaded");

  refs.passos["fonte:1"].click();
  refs.passos["fonte:1"].click();
  ok(raiz.style.fontSize === "120%", "dois passos de fonte aplicam 120%");
  ok(refs.valores.fonte.textContent === "120%", "saída mostra 120%");
  const salvo = JSON.parse(storage.getItem("acessibilidade"));
  ok(salvo && salvo.fonte === 2, "ajuste persistido no localStorage");

  refs.passos["letras:-1"].click();
  ok(!raiz.hasAttribute("data-a11y-letras"), "passo abaixo do mínimo não aplica nada");
  refs.passos["letras:1"].click();
  ok(raiz.getAttribute("data-a11y-letras") === "1", "espaço entre letras aplica o atributo");

  refs.opcoes.contraste.click();
  ok(raiz.getAttribute("data-a11y-contraste") === "alto", "contraste alto liga pelo botão de opção");
  ok(refs.opcoes.contraste.getAttribute("aria-pressed") === "true", "opção ligada marca aria-pressed");
  refs.opcoes.contraste.click();
  ok(!raiz.hasAttribute("data-a11y-contraste"), "segundo clique desliga o contraste");

  refs.perfis["baixa-visao"].click();
  ok(raiz.style.fontSize === "130%", "perfil baixa visão aplica fonte de 130%");
  ok(raiz.getAttribute("data-a11y-contraste") === "alto", "perfil baixa visão liga o contraste");
  ok(refs.perfis["baixa-visao"].getAttribute("aria-pressed") === "true", "perfil ativo fica pressionado");
  ok(refs.perfis.tdah.getAttribute("aria-pressed") === "false", "demais perfis seguem soltos");

  refs.passos["fonte:-1"].click();
  ok(refs.perfis["baixa-visao"].getAttribute("aria-pressed") === "false",
    "mexer num ajuste desfaz o perfil");

  refs.restaurar.click();
  ok(raiz.style.fontSize === "" && !raiz.hasAttribute("data-a11y-contraste")
    && !raiz.hasAttribute("data-a11y-letras"), "restaurar limpa todos os ajustes");
  ok(storage.getItem("acessibilidade") === null, "restaurar apaga o salvo");
  ok(refs.valores.fonte.textContent === "100%", "saída volta a 100% ao restaurar");
}

// ---------- Cenário 3: salvo de visita anterior aplica na carga ----------
{
  const storage = novoStorage({
    acessibilidade: JSON.stringify({ fonte: 2, cinza: true, linhas: 3 }),
  });
  const { doc, refs } = carregaPagina(storage);
  const raiz = doc.documentElement;
  ok(raiz.style.fontSize === "120%", "fonte salva aplica já na carga, antes do DOMContentLoaded");
  ok(raiz.getAttribute("data-a11y-cinza") === "true", "escala de cinza salva aplica na carga");
  ok(raiz.getAttribute("data-a11y-linhas") === "3", "altura de linha salva aplica na carga");
  doc.dispara("DOMContentLoaded");
  ok(refs.valores.fonte.textContent === "120%", "painel abre mostrando o valor salvo");
  ok(refs.opcoes.cinza.getAttribute("aria-pressed") === "true", "opção salva já nasce pressionada");
}

// ---------- Cenário 4: dado salvo inválido não quebra a página ----------
{
  const storage = novoStorage({ acessibilidade: "{quebrado" });
  const { doc } = carregaPagina(storage);
  ok(doc.documentElement.style.fontSize === "", "JSON inválido cai no padrão sem erro");
  doc.dispara("DOMContentLoaded");
  ok(true, "DOMContentLoaded completa mesmo com dado inválido");
}

if (falhas) {
  console.error(falhas + " cenário(s) falharam");
  process.exit(1);
}
console.log("bancada do painel: todos os cenários passaram");
