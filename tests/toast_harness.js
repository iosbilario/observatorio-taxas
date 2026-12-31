// Bancada executável do Toast (docs/toast.js), Mapa 2, item 7.
//
// Uso: node tests/toast_harness.js <caminho-do-toast.js>
//
// Carrega o script real num DOM mínimo e confere o comportamento da
// família: sucesso cria o aviso na região com role="status" e o tom
// certo; a ação roda e fecha; o botão de fechar fecha; duration curto
// some sozinho e duration null fica; o clique num botão
// data-copiar-valor copia e confirma com o Toast; e o evento
// "observatorio:toast" também abre o aviso.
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

global.window = global;
global.document = {
  documentElement: { getAttribute: () => "pt-BR" },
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
const T = global.ObservatorioToast;
const toasts = () => regiao.children.slice();
const espera = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const checks = [];
  T.sucesso("Link copiado.");
  checks.push(["sucesso cria o aviso na região", toasts().length === 1]);
  checks.push(["tom success e role status",
    toasts()[0].className.includes("toast-success") && toasts()[0].getAttribute("role") === "status"]);
  checks.push(["título é o texto pedido", toasts()[0].children[0].textContent === "Link copiado."]);

  let agiu = false;
  T.mostrar({ title: "Com ação", duration: null, action: { label: "Desfazer", onClick: () => { agiu = true; } } });
  const comAcao = toasts()[1];
  const botaoAcao = comAcao.children.find((c) => c.className === "toast-acao");
  checks.push(["aviso com ação tem o botão da ação", !!botaoAcao]);
  botaoAcao.dispara("click");
  checks.push(["ação roda e fecha o aviso", agiu && !toasts().includes(comAcao)]);

  const fecharBtn = toasts()[0].children.find((c) => c.className === "toast-fechar");
  fecharBtn.dispara("click");
  checks.push(["botão de fechar fecha o aviso", toasts().length === 0]);

  T.mostrar({ title: "Curto", duration: 30 });
  T.mostrar({ title: "Fixo", duration: null });
  await espera(70);
  checks.push(["duration curto some sozinho", !toasts().some((t) => t.children[0].textContent === "Curto")]);
  checks.push(["duration null fica", toasts().some((t) => t.children[0].textContent === "Fixo")]);

  const botao = new El("button");
  botao.setAttribute("data-copiar-valor", "https://exemplo.test/x");
  botao.setAttribute("data-copiar-sucesso", "Endereço copiado.");
  corpo.appendChild(botao);
  (ouvintesDoc.click || []).forEach((fn) => fn({ target: botao }));
  await espera(10);
  const copiada = copiados.length === 1 ? new URL(copiados[0]) : null;
  checks.push(["clique em data-copiar-valor copia o valor",
    !!copiada && copiada.protocol === "https:" && copiada.host === "exemplo.test" && copiada.pathname === "/x"]);
  checks.push(["cópia genérica confirma no Toast",
    toasts().some((t) => t.children[0].textContent === "Endereço copiado.")]);

  (ouvintesDoc["observatorio:toast"] || []).forEach((fn) => fn({ detail: { title: "Código copiado.", tone: "success" } }));
  checks.push(["evento observatorio:toast abre o aviso",
    toasts().some((t) => t.children[0].textContent === "Código copiado.")]);

  T.mostrar({ title: "Com foco", duration: 30 });
  const focado = toasts().find((t) => t.children[0].textContent === "Com foco");
  focado.dispara("focusin"); focado.dispara("mouseenter"); focado.dispara("mouseleave");
  await espera(70);
  checks.push(["ponteiro sai e o aviso com foco fica", toasts().includes(focado)]);
  focado.dispara("mouseenter"); focado.dispara("focusout");
  await espera(70);
  checks.push(["foco sai e o aviso com ponteiro fica", toasts().includes(focado)]);
  focado.dispara("mouseleave");
  await espera(70);
  checks.push(["sem ponteiro e sem foco, some", !toasts().includes(focado)]);

  const avisou = (titulo) => toasts().some((t) => t.children[0].textContent === titulo);
  navigator.clipboard.writeText = () => Promise.reject(new Error("negado"));
  document.execCommand = () => false;
  const deu = await T.copiar("x", "Nunca copiado.");
  checks.push(["cópia negada avisa erro, nunca sucesso",
    deu === false && avisou("Não foi possível copiar.") && !avisou("Nunca copiado.")]);

  let ok = true;
  for (const [nome, pass] of checks) { console.log((pass ? "OK  " : "FALHA ") + nome); ok = ok && pass; }
  process.exit(ok ? 0 : 1);
})().catch((e) => { console.error(e); process.exit(1); });
