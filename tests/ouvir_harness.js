// Bancada executável do cartão "Ouvir esta notícia".
//
// Uso: node tests/ouvir_harness.js <caminho-do-ouvir.js>
//
// Monta o cartão com a pílula única de velocidade e o menu suspenso
// num DOM mínimo, carrega o docs/ouvir.js de verdade e exercita o
// comportamento: tocar na pílula abre o menu, escolher 1,5× ou 2× no
// menu tem que mudar o playbackRate do elemento de áudio, trocar o
// rótulo da pílula e fechar o menu; tocar fora do cartão ou apertar
// Escape também fecha. E a taxa tem que SOBREVIVER ao começo da
// reprodução.
//
// O passo darPlayComoNoSafari() reproduz o comportamento do WebKit do
// iPhone com preload="none": o motor de mídia é criado na hora do play
// e começa em 1x, descartando o playbackRate gravado antes da carga.
// Foi esse o defeito visto em produção depois do PR #187: o controle
// era um <select> e o script só aplicava a taxa no evento change, sem
// reaplicar quando a reprodução começava, então a narração seguia em
// 1x. A bancada com o markup e o script antigos falhava no cenário do
// play; esta versão trava o comportamento corrigido.
"use strict";
const fs = require("fs");
const vm = require("vm");

function analisarSeletor(sel) {
  const m = /^([a-zA-Z]+)?(\.[\w-]+)?(\[([\w-]+)(="([^"]*)")?\])?$/.exec(sel);
  if (!m) throw new Error("seletor não suportado na bancada: " + sel);
  return {
    tag: m[1] ? m[1].toUpperCase() : null,
    classe: m[2] ? m[2].slice(1) : null,
    attr: m[4] || null,
    attrValor: m[6],
  };
}

class El {
  constructor(tag, attrs, filhos) {
    this.tagName = tag.toUpperCase();
    this.attrs = {};
    this.children = [];
    this.parent = null;
    this.listeners = {};
    this._classes = new Set();
    this.playbackRate = 1;
    this.defaultPlaybackRate = 1;
    this.value = undefined;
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
  setAttribute(nome, valor) {
    if (nome === "class") {
      this._classes = new Set(String(valor).split(/\s+/).filter(Boolean));
    } else {
      this.attrs[nome] = String(valor);
    }
    if (nome === "value") this.value = String(valor);
  }
  getAttribute(nome) {
    if (nome === "class") return this._classes.size ? [...this._classes].join(" ") : null;
    return nome in this.attrs ? this.attrs[nome] : null;
  }
  addEventListener(tipo, fn) {
    (this.listeners[tipo] = this.listeners[tipo] || []).push(fn);
  }
  dispatchEvent(tipo) {
    (this.listeners[tipo] || []).slice().forEach((fn) => fn({ type: tipo, target: this }));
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
  closest(sel) {
    let el = this;
    while (el) { if (el.matches(sel)) return el; el = el.parent; }
    return null;
  }
  contains(alvo) {
    let el = alvo;
    while (el) { if (el === this) return true; el = el.parent; }
    return false;
  }
  get hidden() { return "hidden" in this.attrs; }
  set hidden(v) { if (v) this.attrs.hidden = ""; else delete this.attrs.hidden; }
  focus() {}
  querySelectorAll(sel) {
    const achados = [];
    const andar = (el) => el.children.forEach((f) => { if (f.matches(sel)) achados.push(f); andar(f); });
    andar(this);
    return achados;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

// Espelha o cartão que scripts/build_noticias.py gera para uma notícia
// com áudio: os testes estáticos de tests/test_noticias.py conferem o
// HTML gerado; aqui o que se confere é o comportamento do script.
function montarCartao() {
  const taxas = [["0.5", "0,5×"], ["0.75", "0,75×"], ["1", "1×"],
    ["1.25", "1,25×"], ["1.5", "1,5×"], ["1.75", "1,75×"], ["2", "2×"]];
  const opcoes = taxas.map(([t, rotulo]) => {
    const b = new El("button", {
      type: "button",
      role: "option",
      "data-ouvir-taxa": t,
      "aria-selected": t === "1" ? "true" : "false",
    });
    b.textContent = rotulo;
    return b;
  });
  const botao = new El("button", {
    type: "button",
    class: "velocidade-botao",
    "data-ouvir-botao": "",
    "aria-haspopup": "listbox",
    "aria-expanded": "false",
    "aria-label": "Velocidade da narração: 1×",
  });
  botao.textContent = "1×";
  const menu = new El("div", {
    class: "velocidade-menu",
    role: "listbox",
    "aria-label": "Velocidade da narração",
    hidden: "",
  }, opcoes);
  const audio = new El("audio", {
    controls: "", preload: "none", src: "audio.mp3", "data-ouvir": "slug-teste",
  });
  const cartao = new El("section", { class: "ouvir" }, [
    new El("span", { class: "ouvir-rotulo" }),
    audio,
    new El("span", { class: "ouvir-duracao" }),
    new El("div", { class: "ouvir-velocidade" }, [botao, menu]),
  ]);
  return { cartao, audio, botao, menu, opcoes };
}

function carregarOuvirJs(caminho, raiz) {
  const ouvintes = {};
  const documento = {
    querySelectorAll: (sel) => raiz.querySelectorAll(sel),
    addEventListener: (tipo, fn) => {
      (ouvintes[tipo] = ouvintes[tipo] || []).push(fn);
    },
    dispatchEvent: (tipo, evento) => {
      (ouvintes[tipo] || []).slice().forEach((fn) => fn(evento));
    },
  };
  const caixa = { document: documento, fetch: () => Promise.resolve({}), console };
  vm.createContext(caixa);
  vm.runInContext(fs.readFileSync(caminho, "utf-8"), caixa, { filename: caminho });
  return documento;
}

// O WebKit do iPhone cria o motor de mídia na hora do play e começa em
// 1x: a taxa gravada com o áudio ainda não carregado se perde aqui, a
// menos que o script a reaplique quando a reprodução começa.
function darPlayComoNoSafari(audio) {
  audio.playbackRate = 1;
  audio.dispatchEvent("play");
  audio.dispatchEvent("playing");
}

let falhas = 0;
function cenario(nome, condicao) {
  console.log((condicao ? "OK     " : "FALHOU ") + nome);
  if (!condicao) falhas += 1;
}

const caminho = process.argv[2];
if (!caminho) {
  console.error("uso: node tests/ouvir_harness.js <caminho-do-ouvir.js>");
  process.exit(2);
}

const { cartao, audio, botao, menu, opcoes } = montarCartao();
const fora = new El("p");
const raiz = new El("body", {}, [cartao, fora]);
const documento = carregarOuvirJs(caminho, raiz);
const opcao = (t) => opcoes.find((b) => b.getAttribute("data-ouvir-taxa") === t);

cenario("menu começa fechado e a pílula mostra 1×",
  menu.hidden === true && botao.textContent === "1×" &&
  botao.getAttribute("aria-expanded") === "false");

botao.dispatchEvent("click");
cenario("tocar na pílula abre o menu",
  menu.hidden === false && botao.getAttribute("aria-expanded") === "true");

botao.dispatchEvent("click");
cenario("tocar de novo na pílula fecha o menu",
  menu.hidden === true && botao.getAttribute("aria-expanded") === "false");

botao.dispatchEvent("click");
opcao("1.5").dispatchEvent("click");
cenario("opção 1,5× aplica playbackRate 1.5 na hora", audio.playbackRate === 1.5);
cenario("pílula passa a mostrar 1,5× e marca velocidade diferente",
  botao.textContent === "1,5×" && botao.classList.contains("diferente"));
cenario("escolher uma opção fecha o menu",
  menu.hidden === true && botao.getAttribute("aria-expanded") === "false");
cenario("opção 1,5× fica selecionada e a de 1× perde a seleção",
  opcao("1.5").getAttribute("aria-selected") === "true" &&
  opcao("1").getAttribute("aria-selected") === "false");

darPlayComoNoSafari(audio);
cenario("velocidade 1.5 sobrevive ao começo da reprodução", audio.playbackRate === 1.5);

botao.dispatchEvent("click");
documento.dispatchEvent("click", { type: "click", target: fora });
cenario("tocar fora do cartão fecha o menu", menu.hidden === true);

botao.dispatchEvent("click");
documento.dispatchEvent("keydown", { type: "keydown", key: "Escape" });
cenario("Escape fecha o menu", menu.hidden === true);

botao.dispatchEvent("click");
opcao("2").dispatchEvent("click");
cenario("opção 2× aplica playbackRate 2", audio.playbackRate === 2);
darPlayComoNoSafari(audio);
cenario("velocidade 2 sobrevive ao começo da reprodução", audio.playbackRate === 2);

botao.dispatchEvent("click");
opcao("1").dispatchEvent("click");
cenario("opção 1× volta a velocidade ao normal e limpa o destaque da pílula",
  audio.playbackRate === 1 && botao.textContent === "1×" &&
  !botao.classList.contains("diferente"));

process.exit(falhas ? 1 : 0);
