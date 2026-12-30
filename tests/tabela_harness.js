// Bancada executável da tabela de instituições (docs/tabela.js).
//
// Uso: node tests/tabela_harness.js <caminho-do-tabela.js>
//
// Monta um DOM mínimo com a estrutura que scripts/build_juros.py gera nas
// páginas de modalidade (controles escondidos, tabela completa com
// aria-sort inicial na Taxa ao mês e o tbody do estado vazio), carrega o
// script de verdade e exercita o padrão Table do Refy: revelar controles,
// criar os botões de ordenação, o ciclo crescente, decrescente e ordem
// original, a leitura numérica das taxas, o aria-sort e a busca por nome
// sem acento com o estado vazio.
"use strict";
const fs = require("fs");
const vm = require("vm");

class El {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.parent = null;
    this.attrs = {};
    this.listeners = {};
    this.hidden = false;
    this.value = "";
    this._text = "";
  }
  get firstChild() { return this.children[0] || null; }
  get textContent() {
    let out = this._text;
    for (const f of this.children) out += f.textContent;
    return out;
  }
  set textContent(v) { this._text = String(v); this.children = []; }
  appendChild(filho) {
    if (filho.parent) {
      const i = filho.parent.children.indexOf(filho);
      if (i >= 0) filho.parent.children.splice(i, 1);
    }
    filho.parent = this;
    this.children.push(filho);
    return filho;
  }
  append(...filhos) { filhos.forEach((f) => this.appendChild(f)); }
  setAttribute(n, v) {
    this.attrs[n] = String(v);
    if (n === "hidden") this.hidden = true;
  }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  removeAttribute(n) {
    delete this.attrs[n];
    if (n === "hidden") this.hidden = false;
  }
  addEventListener(tipo, fn) {
    (this.listeners[tipo] = this.listeners[tipo] || []).push(fn);
  }
  dispatch(tipo) {
    (this.listeners[tipo] || []).forEach((fn) => fn({ target: this }));
  }
  matches(sel) {
    const m = sel.match(/^([a-z]+)?(?:\[([a-z-]+)(?:="([^"]*)")?\])?$/i);
    if (!m) return false;
    if (m[1] && this.tagName !== m[1].toUpperCase()) return false;
    if (m[2]) {
      if (!(m[2] in this.attrs)) return false;
      if (m[3] !== undefined && this.attrs[m[2]] !== m[3]) return false;
    }
    return true;
  }
  closest(sel) {
    let el = this;
    while (el) { if (el.matches(sel)) return el; el = el.parent; }
    return null;
  }
  _descendentes(out) {
    for (const f of this.children) { out.push(f); f._descendentes(out); }
    return out;
  }
  querySelectorAll(sel) {
    const partes = sel.trim().split(/\s+/);
    const todos = this._descendentes([]);
    if (partes.length === 1) return todos.filter((el) => el.matches(partes[0]));
    return todos.filter((el) => {
      if (!el.matches(partes[partes.length - 1])) return false;
      let anc = el.parent;
      while (anc && anc !== this) {
        if (anc.matches(partes[0])) return true;
        anc = anc.parent;
      }
      return false;
    });
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

function texto(t) { const el = new El("#text"); el._text = t; return el; }
function celula(tag, conteudo, attrs) {
  const el = new El(tag);
  if (attrs) for (const k in attrs) el.setAttribute(k, attrs[k]);
  if (conteudo) el.appendChild(texto(conteudo));
  return el;
}

function montarPagina() {
  const section = new El("section");
  const controles = new El("div");
  controles.setAttribute("data-tabela-controles", "");
  controles.setAttribute("hidden", "");
  const rotulo = celula("label", "Buscar instituição");
  const entrada = new El("input");
  entrada.setAttribute("data-tabela-busca", "");
  const status = new El("p");
  status.setAttribute("data-tabela-status", "");
  controles.append(rotulo, entrada, status);

  const tabela = new El("table");
  tabela.setAttribute("data-tabela", "");
  const thead = new El("thead");
  const trh = new El("tr");
  trh.append(
    celula("th", "Posição", { "data-ordem": "numero" }),
    celula("th", "Instituição", { "data-ordem": "texto" }),
    celula("th", "Taxa ao mês", { "data-ordem": "numero", "aria-sort": "ascending" }),
    celula("th", "Taxa ao ano", { "data-ordem": "numero" }));
  thead.appendChild(trh);
  const tbody = new El("tbody");
  const dados = [
    ["1", "Banco Itaú Unibanco", "1,50%", "19,56%"],
    ["2", "Banco do Brasil", "2,00%", "26,82%"],
    ["3", "Caixa Econômica Federal", "10,00%", "213,84%"],
    ["4", "Banco Ágil", "9,00%", "181,27%"],
  ];
  for (const d of dados) {
    const tr = new El("tr");
    d.forEach((v, i) => tr.appendChild(celula("td", v, i === 1 ? null : { class: "num" })));
    tbody.appendChild(tr);
  }
  const vazia = new El("tbody");
  vazia.setAttribute("data-tabela-vazia", "");
  vazia.setAttribute("hidden", "");
  const trv = new El("tr");
  trv.appendChild(celula("td", "Nenhuma instituição encontrada para a busca."));
  vazia.appendChild(trv);
  tabela.append(thead, tbody, vazia);
  const rolagem = new El("div");
  rolagem.appendChild(tabela);
  section.append(controles, rolagem);
  return { section, controles, entrada, status, tabela, tbody, vazia };
}

const pagina = montarPagina();
const documentFake = {
  readyState: "complete",
  addEventListener() {},
  createElement: (tag) => new El(tag),
  querySelectorAll: (sel) => pagina.section.querySelectorAll(sel),
};
const antes = pagina.controles.hidden;

const codigo = fs.readFileSync(process.argv[2], "utf8");
vm.runInNewContext(codigo, { document: documentFake, console });

let falhas = 0;
function cenario(nome, cond) {
  if (cond) { console.log("ok - " + nome); }
  else { falhas += 1; console.log("FALHOU - " + nome); }
}
function ordem() {
  return pagina.tbody.children.map((tr) => tr.children[0].textContent).join(",");
}
function botoes() {
  return pagina.tabela.querySelectorAll("thead th").map((th) => th.querySelector("button"));
}
function clicar(i) { botoes()[i].dispatch("click"); }
function buscar(v) { pagina.entrada.value = v; pagina.entrada.dispatch("input"); }

cenario("controles nascem escondidos e o script os revela",
  antes === true && pagina.controles.hidden === false);
cenario("cabeçalhos ganham botões de ordenação",
  botoes().every((b) => b && b.getAttribute("class") === "tabela-ordena"));

clicar(1);
const ascNome = ordem();
clicar(1);
const descNome = ordem();
clicar(1);
cenario("ordenar por instituição: crescente, decrescente e ordem original",
  ascNome === "4,2,1,3" && descNome === "3,1,2,4" && ordem() === "1,2,3,4");

clicar(3);
cenario("ordenar por taxa ao ano usa o valor numérico, não o texto",
  ordem() === "1,2,4,3");
const ths = pagina.tabela.querySelectorAll("thead th");
cenario("aria-sort acompanha a coluna e a direção ativas",
  ths[3].getAttribute("aria-sort") === "ascending" &&
  ths[2].getAttribute("aria-sort") === null);
clicar(3);
clicar(3);
cenario("aria-sort volta para a taxa ao mês na ordem original",
  ordem() === "1,2,3,4" && ths[2].getAttribute("aria-sort") === "ascending");

buscar("itau");
cenario("buscar filtra por nome sem acento e anuncia a contagem",
  pagina.tbody.children.filter((tr) => !tr.hidden).length === 1 &&
  pagina.tbody.children[0].hidden === false &&
  pagina.status.textContent === "1 de 4 instituições");

buscar("zzz");
cenario("busca sem resultado mostra o estado vazio",
  pagina.tbody.children.every((tr) => tr.hidden) &&
  pagina.vazia.hidden === false);

buscar("");
cenario("limpar a busca restaura todas as linhas",
  pagina.tbody.children.every((tr) => !tr.hidden) &&
  pagina.vazia.hidden === true && pagina.status.textContent === "");

process.exit(falhas ? 1 : 0);
