// Bancada executável das reações das notícias (docs/reacoes.js).
//
// Uso: node tests/reacoes_harness.js <caminho-do-reacoes.js>
//
// Monta a seção de reações com o markup que scripts/build_noticias.py
// gera, carrega o docs/reacoes.js de verdade com um serviço de
// contagens de mentira e confere o nome acessível dos botões depois
// que as contagens são pintadas.
//
// O defeito que esta bancada trava é o caso que restou nas notícias
// na remedição do AccessMonitor de 19/12/2026 (depois do PR #196): o
// botão que já tinha reação mostrava o emoji mais a contagem ("😮1")
// com o aria-label parado em "Reagir com surpresa", sem o número. A
// regra 2.5.3 pede o texto visível dentro do nome acessível; sem a
// contagem na tela, o botão passava, e com ela, reprovava. O nome
// precisa acompanhar a contagem: "Reagir com surpresa, 1 reação".
//
// A comparação segue a mesma normalização dos contratos em Python
// (tests/test_acessibilidade.py, _norm_nome): sem acento, minúsculas,
// só letras e dígitos, palavra por palavra.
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
    this.textContent = "";
    this._classes = new Set();
    const self = this;
    this.classList = {
      toggle: (c, forcar) => {
        const alvo = forcar === undefined ? !self._classes.has(c) : !!forcar;
        if (alvo) self._classes.add(c); else self._classes.delete(c);
        return alvo;
      },
      contains: (c) => self._classes.has(c),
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
  querySelectorAll(sel) {
    const achados = [];
    const andar = (el) => el.children.forEach((f) => { if (f.matches(sel)) achados.push(f); andar(f); });
    andar(this);
    return achados;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

// Espelha a seção que scripts/build_noticias.py gera (função
// reacoes()): cinco botões com emoji, data-nome e o span da contagem
// vazio; quem preenche a contagem é o script, a partir do serviço.
const REACOES = [
  ["📈", "subindo"],
  ["📉", "caindo"],
  ["😮", "surpresa"],
  ["🤔", "pensando"],
  ["👏", "aplausos"],
];

function montarSecao() {
  const botoes = REACOES.map(([emoji, nome]) => {
    const contagem = new El("span", { class: "contagem" });
    const b = new El("button", {
      type: "button",
      "data-emoji": emoji,
      "data-nome": nome,
      "aria-pressed": "false",
      "aria-label": "Reagir com " + nome,
    }, [contagem]);
    b.textoVisivel = () => emoji + contagem.textContent;
    b.contagem = contagem;
    return b;
  });
  const pilulas = new El("div", { class: "pilulas" }, botoes);
  const aviso = new El("span", { class: "reacoes-aviso", role: "status" });
  const secao = new El("section",
    { class: "reacoes", "data-reacoes": "noticia-teste", "aria-label": "Reações a esta notícia" },
    [pilulas, aviso]);
  return { secao, botoes };
}

// Mesma normalização do _norm_nome dos testes em Python.
function norm(s) {
  return s.normalize("NFKD").replace(/[̀-ͯ]/g, "")
    .toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

function nomeContemOTextoVisivel(botao) {
  const vis = norm(botao.textoVisivel()).split(" ").filter(Boolean);
  const nome = new Set(norm(botao.getAttribute("aria-label")).split(" ").filter(Boolean));
  return vis.every((p) => nome.has(p));
}

let falhas = 0;
function cenario(nome, condicao) {
  console.log((condicao ? "OK     " : "FALHOU ") + nome);
  if (!condicao) falhas += 1;
}

const caminho = process.argv[2];
if (!caminho) {
  console.error("uso: node tests/reacoes_harness.js <caminho-do-reacoes.js>");
  process.exit(2);
}

const { secao, botoes } = montarSecao();
const raiz = new El("body", {}, [secao]);
const porEmoji = {};
botoes.forEach((b) => { porEmoji[b.getAttribute("data-emoji")] = b; });

// Serviço de contagens de mentira: começa com três reações já
// registradas (é o estado que a remedição mediu) e aplica os deltas
// dos cliques como o Worker de verdade faria.
const servidor = { "📈": 0, "📉": 2, "😮": 1, "🤔": 0, "👏": 5 };
const memoria = {};
const caixa = {
  document: { querySelectorAll: (sel) => raiz.querySelectorAll(sel) },
  localStorage: {
    getItem: (k) => (k in memoria ? memoria[k] : null),
    setItem: (k, v) => { memoria[k] = String(v); },
    removeItem: (k) => { delete memoria[k]; },
  },
  fetch: (url, opcoes) => {
    if (opcoes && opcoes.method === "POST") {
      const corpo = JSON.parse(opcoes.body);
      servidor[corpo.emoji] = Math.max(0, (servidor[corpo.emoji] || 0) + corpo.delta);
    }
    return Promise.resolve({
      ok: true,
      json: () => Promise.resolve({ contagens: Object.assign({}, servidor) }),
    });
  },
  console,
};
vm.createContext(caixa);
vm.runInContext(fs.readFileSync(caminho, "utf-8"), caixa, { filename: caminho });

const espera = () => new Promise((r) => setTimeout(r, 50));

(async () => {
  await espera();
  cenario("contagem pintada nos botões que já tinham reação",
    porEmoji["😮"].contagem.textContent === "1" &&
    porEmoji["👏"].contagem.textContent === "5" &&
    porEmoji["📉"].contagem.textContent === "2" &&
    porEmoji["📈"].contagem.textContent === "");
  cenario("nome do botão com 1 reação traz a contagem no singular",
    porEmoji["😮"].getAttribute("aria-label") === "Reagir com surpresa, 1 reação");
  cenario("nome dos botões com mais de 1 reação traz a contagem no plural",
    porEmoji["👏"].getAttribute("aria-label") === "Reagir com aplausos, 5 reações" &&
    porEmoji["📉"].getAttribute("aria-label") === "Reagir com caindo, 2 reações");
  cenario("nome do botão sem reação continua o da reação",
    porEmoji["📈"].getAttribute("aria-label") === "Reagir com subindo" &&
    porEmoji["🤔"].getAttribute("aria-label") === "Reagir com pensando");
  cenario("nome acessível contém o texto visível, palavra por palavra, nos cinco",
    botoes.every(nomeContemOTextoVisivel));

  porEmoji["📈"].dispatchEvent("click");
  await espera();
  cenario("reagir num botão zerado pinta 1 e o nome acompanha",
    porEmoji["📈"].contagem.textContent === "1" &&
    porEmoji["📈"].getAttribute("aria-label") === "Reagir com subindo, 1 reação" &&
    porEmoji["📈"].getAttribute("aria-pressed") === "true" &&
    nomeContemOTextoVisivel(porEmoji["📈"]));

  porEmoji["📈"].dispatchEvent("click");
  await espera();
  cenario("retirar a reação limpa a contagem e o nome volta ao da reação",
    porEmoji["📈"].contagem.textContent === "" &&
    porEmoji["📈"].getAttribute("aria-label") === "Reagir com subindo" &&
    porEmoji["📈"].getAttribute("aria-pressed") === "false" &&
    nomeContemOTextoVisivel(porEmoji["📈"]));

  process.exit(falhas ? 1 : 0);
})().catch((e) => {
  console.error("ERRO", e);
  process.exit(1);
});
