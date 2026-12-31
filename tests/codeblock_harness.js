// Bancada executável do CodeBlock (docs/codeblock.css + a cópia fiel
// do docs/toast.js), Mapa 2, item opcional.
//
// Uso: node tests/codeblock_harness.js <caminho-do-toast.js>
//
// Monta no DOM mínimo o bloco do padrão (rótulo, botão de copiar e o
// <pre><code> com o trecho) e confere o comportamento da família:
// o clique no botão copia o conteúdo ORIGINAL do bloco, com as
// quebras de linha e os recuos (data-copiar-fiel), e a confirmação é
// o Toast, só depois que a cópia termina; o botão é um <button>
// comum (Tab chega nele e Enter/Espaço disparam o clique, que é o
// que esta bancada dispara); sem data-copiar-fiel, a cópia genérica
// mantém a limpeza de espaços de sempre; e a cópia negada avisa
// erro, nunca sucesso. Roda o fluxo em pt-BR e em inglês, porque o
// erro genérico sai no idioma da página.
"use strict";
const fs = require("fs");
const script = fs.readFileSync(process.argv[2], "utf8");

class El {
  constructor(tag) {
    this.tagName = String(tag || "div").toUpperCase();
    this.children = [];
    this.parentNode = null;
    this.className = "";
    this.id = "";
    this.type = "";
    this.value = "";
    this.style = {};
    this._attrs = {};
    this._ouvintes = {};
    this._texto = "";
  }
  set textContent(v) { this._texto = String(v); this.children = []; }
  get textContent() {
    return this._texto + this.children.map((c) => c.textContent).join("");
  }
  setAttribute(k, v) { this._attrs[k] = String(v); }
  getAttribute(k) { return k in this._attrs ? this._attrs[k] : null; }
  appendChild(filho) { filho.parentNode = this; this.children.push(filho); return filho; }
  removeChild(filho) {
    const i = this.children.indexOf(filho);
    if (i >= 0) this.children.splice(i, 1);
    filho.parentNode = null;
    return filho;
  }
  addEventListener(tipo, fn) { (this._ouvintes[tipo] = this._ouvintes[tipo] || []).push(fn); }
  dispara(tipo, ev) { (this._ouvintes[tipo] || []).forEach((fn) => fn(ev || {})); }
  select() {}
  focus() {}
  contains(alvo) {
    let n = alvo;
    while (n) { if (n === this) return true; n = n.parentNode; }
    return false;
  }
  closest(seletor) {
    const nomes = seletor.split(",").map((s) => s.trim().replace(/^\[|\]$/g, ""));
    let n = this;
    while (n) {
      if (nomes.some((nome) => nome in n._attrs)) return n;
      n = n.parentNode;
    }
    return null;
  }
  busca(pred) {
    if (pred(this)) return this;
    for (const f of this.children) { const r = f.busca(pred); if (r) return r; }
    return null;
  }
}

const regiao = new El("div");
regiao.setAttribute("data-toast-regiao", "");
const corpo = new El("body");
corpo.appendChild(regiao);
const ouvintesDoc = {};
const copiados = [];
let idioma = "pt-BR";

global.window = global;
global.document = {
  documentElement: { getAttribute: () => idioma },
  body: corpo,
  activeElement: null,
  createElement: (tag) => new El(tag),
  querySelector(sel) {
    if (sel === "[data-toast-regiao]") return regiao;
    if (sel === "[data-toast]") return corpo.busca((e) => "data-toast" in e._attrs);
    return null;
  },
  getElementById(id) { return corpo.busca((e) => e.id === id); },
  addEventListener(tipo, fn) { (ouvintesDoc[tipo] = ouvintesDoc[tipo] || []).push(fn); },
  execCommand() { return true; },
};
Object.defineProperty(global, "navigator", {
  value: { clipboard: { writeText(txt) { copiados.push(txt); return Promise.resolve(); } } },
  configurable: true,
});

eval(script);
const toasts = () => regiao.children.slice();
const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const clica = (alvo) => (ouvintesDoc.click || []).forEach((fn) => fn({ target: alvo }));

function montaBloco(idCodigo, texto, sucesso) {
  const bloco = new El("div");
  bloco.className = "codeblock";
  const topo = new El("div");
  topo.className = "codeblock-topo";
  const rotulo = new El("span");
  rotulo.className = "codeblock-rotulo";
  rotulo.textContent = "HTML";
  const botao = new El("button");
  botao.type = "button";
  botao.className = "codeblock-copiar";
  botao.setAttribute("data-copiar-alvo", idCodigo);
  botao.setAttribute("data-copiar-fiel", "");
  botao.setAttribute("data-copiar-sucesso", sucesso);
  topo.appendChild(rotulo);
  topo.appendChild(botao);
  const pre = new El("pre");
  pre.className = "codeblock-pre";
  const codigo = new El("code");
  codigo.id = idCodigo;
  codigo.textContent = texto;
  pre.appendChild(codigo);
  bloco.appendChild(topo);
  bloco.appendChild(pre);
  corpo.appendChild(bloco);
  return botao;
}

(async () => {
  const checks = [];
  const trecho = '<iframe src="https://observatoriodetaxas.tec.br/embed.html?s=1"\n'
    + '  width="100%" height="300" style="border:0"\n'
    + '  loading="lazy" title="Dólar"></iframe>';

  const botao = montaBloco("cb-teste", trecho, "Código copiado.");
  checks.push(["botão do bloco é um <button type=button>",
    botao.tagName === "BUTTON" && botao.type === "button"]);
  clica(botao);
  await espera(10);
  checks.push(["cópia fiel leva o trecho inteiro, sem achatar",
    copiados.length === 1 && copiados[0] === trecho]);
  checks.push(["confirmação é o Toast de sucesso, depois da cópia",
    toasts().some((t) => t.className.includes("toast-success")
      && t.children[0].textContent === "Código copiado.")]);

  const botao2 = montaBloco("cb-bordas", "\nlinha 1\n  linha 2\n", "Código copiado.");
  clica(botao2);
  await espera(10);
  checks.push(["só as quebras das bordas saem; o miolo fica intacto",
    copiados[1] === "linha 1\n  linha 2"]);

  const solto = new El("span");
  solto.id = "alvo-solto";
  solto.textContent = "  texto   com\n  espaços  ";
  corpo.appendChild(solto);
  const botao3 = new El("button");
  botao3.type = "button";
  botao3.setAttribute("data-copiar-alvo", "alvo-solto");
  botao3.setAttribute("data-copiar-sucesso", "Copiado.");
  corpo.appendChild(botao3);
  clica(botao3);
  await espera(10);
  checks.push(["sem data-copiar-fiel, a limpeza de espaços continua",
    copiados[2] === "texto com espaços"]);

  idioma = "en";
  const botaoEn = montaBloco("cb-en", "https://observatorio-taxas-mcp.onrender.com/mcp", "Address copied.");
  clica(botaoEn);
  await espera(10);
  checks.push(["em inglês, copia e confirma com a frase do botão",
    copiados[3] === "https://observatorio-taxas-mcp.onrender.com/mcp"
    && toasts().some((t) => t.children[0].textContent === "Address copied.")]);

  navigator.clipboard.writeText = () => Promise.reject(new Error("negado"));
  document.execCommand = () => false;
  const antes = copiados.length;
  clica(botaoEn);
  await espera(10);
  checks.push(["cópia negada não copia e avisa erro no idioma da página",
    copiados.length === antes
    && toasts().some((t) => t.className.includes("toast-danger")
      && t.children[0].textContent === "Could not copy.")]);

  let ok = true;
  for (const [nome, pass] of checks) { console.log((pass ? "OK  " : "FALHA ") + nome); ok = ok && pass; }
  process.exit(ok ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(1); });
