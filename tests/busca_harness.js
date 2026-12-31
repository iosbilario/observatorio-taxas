// Bancada executável da busca global (docs/busca.js).
//
// Uso: node tests/busca_harness.js <caminho-do-busca.js> <caminho-do-indice.json>
//
// Monta um DOM mínimo com a mesma estrutura de ganchos dos partials
// (partials/nav.html): o header com data-busca-url e o botão da lupa, e
// a paleta com campo, status, resultados e estado vazio. Carrega o
// script de verdade e o índice de verdade (docs/data/busca.json,
// gerado por scripts/build_busca.py) e exercita o comportamento:
// botão escondido até o script rodar, índice buscado só na primeira
// abertura, sugestões na paleta vazia, correspondência sem acento,
// intenções conhecidas (aluguel, gasolina, cambio), estado vazio,
// setas + Enter navegando, Esc devolvendo o foco e Ctrl+K abrindo e
// fechando sem buscar o índice de novo.
"use strict";
const fs = require("fs");
const vm = require("vm");

// ---------- DOM mínimo ----------
function analisarSeletor(sel) {
  const m = /^([a-zA-Z]+)?(\.[\w-]+)?(\[([\w-]+)(="([^"]*)")?\])?$/.exec(sel.trim());
  if (!m) throw new Error("seletor não suportado na bancada: " + sel);
  return {
    tag: m[1] ? m[1].toUpperCase() : null,
    classe: m[2] ? m[2].slice(1) : null,
    attr: m[4] || null,
    attrValor: m[6],
  };
}

const DOC = { activeElement: null };

class El {
  constructor(tag, attrs, filhos) {
    this.tagName = tag.toUpperCase();
    this.attrs = {};
    this.children = [];
    this.parent = null;
    this.listeners = {};
    this._classes = new Set();
    this._texto = "";
    this.value = "";
    this.style = {};
    const self = this;
    this.classList = {
      add: (c) => self._classes.add(c),
      remove: (c) => self._classes.delete(c),
      contains: (c) => self._classes.has(c),
      toggle: (c, forcar) => {
        const alvo = forcar === undefined ? !self._classes.has(c) : !!forcar;
        if (alvo) self._classes.add(c); else self._classes.delete(c);
        return alvo;
      },
    };
    if (attrs) for (const k of Object.keys(attrs)) this.setAttribute(k, attrs[k]);
    if (filhos) filhos.forEach((f) => this.appendChild(f));
  }
  appendChild(f) { f.parent = this; this.children.push(f); return f; }
  removeChild(f) {
    const i = this.children.indexOf(f);
    if (i >= 0) this.children.splice(i, 1);
    f.parent = null;
    return f;
  }
  get firstChild() { return this.children[0] || null; }
  setAttribute(nome, valor) {
    if (nome === "class") {
      this._classes = new Set(String(valor).split(/\s+/).filter(Boolean));
    } else {
      this.attrs[nome] = String(valor);
    }
  }
  getAttribute(nome) {
    if (nome === "class") return this._classes.size ? [...this._classes].join(" ") : null;
    return nome in this.attrs ? this.attrs[nome] : null;
  }
  removeAttribute(nome) { delete this.attrs[nome]; }
  hasAttribute(nome) { return nome in this.attrs; }
  get className() { return [...this._classes].join(" "); }
  set className(v) { this._classes = new Set(String(v).split(/\s+/).filter(Boolean)); }
  get hidden() { return "hidden" in this.attrs; }
  set hidden(v) { if (v) this.attrs.hidden = ""; else delete this.attrs.hidden; }
  get lang() { return this.getAttribute("lang") || ""; }
  set textContent(v) { this.children = []; this._texto = String(v); }
  get textContent() {
    return this._texto + this.children.map((f) => f.textContent).join("");
  }
  focus() { DOC.activeElement = this; }
  scrollIntoView() {}
  addEventListener(tipo, fn) {
    (this.listeners[tipo] = this.listeners[tipo] || []).push(fn);
  }
  dispatchEvent(tipo, evento) {
    const ev = Object.assign(
      { type: tipo, target: this, preventDefault() { this.defaultPrevented = true; } },
      evento || {});
    if (!ev.target) ev.target = this;
    (this.listeners[tipo] || []).slice().forEach((fn) => fn(ev));
    return ev;
  }
  matches(sel) {
    const p = analisarSeletor(sel);
    if (p.tag && this.tagName !== p.tag) return false;
    if (p.classe && !this._classes.has(p.classe)) return false;
    if (p.attr) {
      const v = this.getAttribute(p.attr);
      if (v === null) return false;
      if (p.attrValor !== undefined && v !== p.attrValor) return false;
    }
    return true;
  }
  querySelectorAll(sel) {
    const achados = [];
    const andar = (el) => el.children.forEach((f) => {
      if (f.matches(sel)) achados.push(f);
      andar(f);
    });
    andar(this);
    return achados;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

// Espelha o header e a paleta dos partials (nav.html), com os mesmos
// ganchos data-busca-* que o script procura.
function montarPagina() {
  const botao = new El("button", {
    type: "button", class: "nav-busca", "data-busca-botao": "", hidden: "",
    "aria-haspopup": "dialog", "aria-label": "Buscar no site (Ctrl+K)",
  });
  const header = new El("header", {
    class: "nav-site", "data-meta-url": "data/meta.json",
    "data-busca-url": "/data/busca.json",
  }, [new El("div", { class: "nav-caixa" }, [botao])]);

  const entrada = new El("input", {
    class: "busca-entrada", type: "text", "data-busca-entrada": "",
    role: "combobox", "aria-expanded": "false", "aria-controls": "busca-resultados",
  });
  const fechar = new El("button", {
    type: "button", class: "busca-fechar", "data-busca-fechar": "",
    "aria-label": "Fechar a busca",
  });
  const status = new El("p", { class: "busca-status", "data-busca-status": "", hidden: "" });
  const resultados = new El("div", {
    class: "busca-resultados", id: "busca-resultados", role: "listbox",
    "data-busca-resultados": "",
  });
  const limpar = new El("button", { type: "button", "data-busca-limpar": "" });
  const vazio = new El("div", { class: "busca-vazio", "data-busca-vazio": "", hidden: "" }, [limpar]);
  const paleta = new El("div", { class: "busca-paleta", role: "dialog" }, [
    new El("div", { class: "busca-campo" }, [entrada, fechar]),
    status, resultados, vazio,
  ]);
  const fundo = new El("div", { class: "busca-fundo", "data-busca-fundo": "", hidden: "" }, [paleta]);

  const body = new El("body", {}, [header, fundo]);
  const html = new El("html", { lang: "pt-BR" }, [body]);
  return { html, body, botao, fundo, entrada, fechar, status, resultados, vazio, limpar };
}

function carregar(caminhoJs, pagina, fetchImpl, localizacao) {
  const ouvintes = {};
  const documento = {
    documentElement: pagina.html,
    body: pagina.body,
    querySelector: (sel) => pagina.html.querySelector(sel),
    querySelectorAll: (sel) => pagina.html.querySelectorAll(sel),
    createElement: (tag) => new El(tag),
    addEventListener: (tipo, fn) => {
      (ouvintes[tipo] = ouvintes[tipo] || []).push(fn);
    },
    dispatchEvent: (tipo, evento) => {
      const ev = Object.assign(
        { type: tipo, preventDefault() { this.defaultPrevented = true; } }, evento || {});
      (ouvintes[tipo] || []).slice().forEach((fn) => fn(ev));
      return ev;
    },
  };
  Object.defineProperty(documento, "activeElement", {
    get: () => DOC.activeElement,
  });
  const janela = { fetch: fetchImpl, location: localizacao };
  const caixa = { document: documento, window: janela, fetch: fetchImpl, console };
  vm.createContext(caixa);
  vm.runInContext(fs.readFileSync(caminhoJs, "utf-8"), caixa, { filename: caminhoJs });
  return documento;
}

let falhas = 0;
function cenario(nome, condicao) {
  console.log((condicao ? "OK     " : "FALHOU ") + nome);
  if (!condicao) falhas += 1;
}

const caminhoJs = process.argv[2];
const caminhoIndice = process.argv[3];
if (!caminhoJs || !caminhoIndice) {
  console.error("uso: node tests/busca_harness.js <busca.js> <busca.json>");
  process.exit(2);
}

const indice = JSON.parse(fs.readFileSync(caminhoIndice, "utf-8"));
let buscas = 0;
const fetchDuble = () => {
  buscas += 1;
  return Promise.resolve({ ok: true, json: () => Promise.resolve(indice) });
};
const localizacao = { href: "" };
const pagina = montarPagina();
const documento = carregar(caminhoJs, pagina, fetchDuble, localizacao);
const { botao, fundo, entrada, resultados, vazio } = pagina;

const itens = () => resultados.querySelectorAll("[data-busca-item]");
const nomes = () => itens().map((el) => el.querySelector(".busca-item-nome").textContent);
const tecla = (el, ev) => el.dispatchEvent("keydown", ev);
const despejar = async () => { for (let i = 0; i < 5; i++) await new Promise((r) => setImmediate(r)); };

(async () => {
  cenario("botão aparece só depois do script (nasce hidden no HTML)",
    botao.hidden === false);
  cenario("paleta começa fechada e o índice ainda não foi buscado",
    fundo.hidden === true && buscas === 0);

  botao.dispatchEvent("click");
  cenario("clicar no botão abre a paleta e foca o campo",
    fundo.hidden === false && DOC.activeElement === entrada);
  cenario("a primeira abertura busca o índice", buscas === 1);
  await despejar();
  cenario("paleta vazia mostra as 5 sugestões aprovadas",
    itens().length === 5 && nomes()[0] === "Meta Selic" &&
    nomes().includes("Comparador de renda fixa"));
  cenario("o primeiro item nasce ativo (aria-activedescendant)",
    entrada.getAttribute("aria-activedescendant") === "busca-op-0" &&
    entrada.getAttribute("aria-expanded") === "true");

  entrada.value = "aluguel";
  entrada.dispatchEvent("input");
  cenario("“aluguel” acha o IGP-M e o reajuste de contratos",
    nomes().some((n) => n.indexOf("IGP-M") === 0) &&
    nomes().includes("Reajuste de contratos"));

  entrada.value = "gasolina";
  entrada.dispatchEvent("input");
  cenario("“gasolina” acha a página de Combustíveis",
    nomes().includes("Combustíveis"));

  entrada.value = "cambio";
  entrada.dispatchEvent("input");
  cenario("“cambio” sem acento acha a série do dólar",
    nomes().some((n) => n.indexOf("USD/BRL") !== -1));

  entrada.value = "xyzqqq123";
  entrada.dispatchEvent("input");
  cenario("termo sem correspondência mostra o estado vazio",
    itens().length === 0 && vazio.hidden === false);

  const tab = (shiftKey) => { tecla(fundo, { key: "Tab", shiftKey }); return DOC.activeElement; };
  entrada.focus();
  cenario("sem resultado, o Tab passa por fechar, limpar e volta ao campo",
    tab() === pagina.fechar && tab() === pagina.limpar && tab() === entrada);
  cenario("sem resultado, o Shift+Tab chega ao botão de limpar",
    tab(true) === pagina.limpar && tab(true) === pagina.fechar && tab(true) === entrada);
  pagina.limpar.dispatchEvent("click");
  cenario("com sugestões na tela, o Tab não para no botão escondido",
    vazio.hidden === true && tab() === pagina.fechar && tab() === entrada);

  entrada.value = "selic";
  entrada.dispatchEvent("input");
  const totalSelic = itens().length;
  tecla(entrada, { key: "ArrowDown" });
  cenario("seta para baixo move o item ativo",
    totalSelic > 1 && entrada.getAttribute("aria-activedescendant") === "busca-op-1");
  tecla(entrada, { key: "Enter" });
  cenario("Enter navega para a página do item ativo",
    /indicadores\/[a-z0-9-]+\/$/.test(localizacao.href));

  tecla(entrada, { key: "Escape" });
  cenario("Esc fecha a paleta e devolve o foco ao botão",
    fundo.hidden === true && DOC.activeElement === botao &&
    entrada.getAttribute("aria-expanded") === "false");

  documento.dispatchEvent("keydown", { key: "k", ctrlKey: true });
  cenario("Ctrl+K abre a paleta de qualquer lugar", fundo.hidden === false);
  await despejar();
  cenario("reabrir não busca o índice de novo", buscas === 1);
  documento.dispatchEvent("keydown", { key: "k", ctrlKey: true });
  cenario("Ctrl+K de novo fecha a paleta", fundo.hidden === true);

  botao.dispatchEvent("click");
  fundo.dispatchEvent("click", { target: fundo });
  cenario("clicar no fundo escuro fecha a paleta", fundo.hidden === true);

  process.exit(falhas ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
