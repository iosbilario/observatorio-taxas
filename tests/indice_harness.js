// Bancada executável da tabela do ranking do ICE-UF (docs/tabela.js na
// página /combustiveis/indice/).
//
// Uso: node tests/indice_harness.js <caminho-do-tabela.js>
//
// Monta um DOM mínimo com a estrutura que scripts/build_combustiveis.py
// gera na página do índice (controles só com a dica, sem busca: são 27
// linhas; tabela com aria-sort inicial na Posição e as notas em pt-BR),
// carrega o script de verdade e exercita a ordenação do padrão Table do
// Refy: revelar controles, criar os botões, o ciclo crescente,
// decrescente e ordem original, a leitura numérica das notas com
// vírgula e o aria-sort. O shim de DOM é o mesmo da bancada da tabela
// de instituições (tests/tabela_harness.js).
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
  const dica = celula("p", "Ordene por qualquer coluna nos cabeçalhos.");
  controles.appendChild(dica);

  const tabela = new El("table");
  tabela.setAttribute("data-tabela", "");
  const thead = new El("thead");
  const trh = new El("tr");
  trh.append(
    celula("th", "Posição", { "data-ordem": "numero", "aria-sort": "ascending" }),
    celula("th", "Estado", { "data-ordem": "texto" }),
    celula("th", "ICE-UF", { "data-ordem": "numero" }),
    celula("th", "Nível da gasolina (A)", { "data-ordem": "numero" }),
    celula("th", "Nível do botijão (B)", { "data-ordem": "numero" }),
    celula("th", "Variação em 12 meses (D)", { "data-ordem": "numero" }));
  thead.appendChild(trh);
  const tbody = new El("tbody");
  const dados = [
    ["1", "Roraima", "116,4", "117,0", "124,3", "100,9"],
    ["2", "Acre", "108,9", "114,4", "108,9", "96,5"],
    ["3", "São Paulo", "99,7", "98,3", "101,2", "100,3"],
    ["4", "Rio Grande do Sul", "95,0", "96,0", "94,0", "95,5"],
  ];
  for (const d of dados) {
    const tr = new El("tr");
    d.forEach((v, i) => tr.appendChild(celula("td", v, i === 1 ? null : { class: "num" })));
    tbody.appendChild(tr);
  }
  tabela.append(thead, tbody);
  const rolagem = new El("div");
  rolagem.appendChild(tabela);
  section.append(controles, rolagem);
  return { section, controles, tabela, tbody };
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
const ths = pagina.tabela.querySelectorAll("thead th");

cenario("controles nascem escondidos e o script os revela",
  antes === true && pagina.controles.hidden === false);
cenario("cabeçalhos ganham botões de ordenação",
  botoes().every((b) => b && b.getAttribute("class") === "tabela-ordena"));

clicar(2);
const ascNota = ordem();
const ariaAsc = ths[2].getAttribute("aria-sort");
clicar(2);
const descNota = ordem();
const ariaDesc = ths[2].getAttribute("aria-sort");
clicar(2);
cenario("ordenar pela nota: crescente, decrescente e ordem original",
  ascNota === "4,3,2,1" && descNota === "1,2,3,4" && ordem() === "1,2,3,4");
cenario("aria-sort acompanha a nota e volta para a posição na ordem original",
  ariaAsc === "ascending" && ariaDesc === "descending" &&
  ths[0].getAttribute("aria-sort") === "ascending" &&
  ths[2].getAttribute("aria-sort") === null);

clicar(3);
cenario("ordenar pelo componente A usa o valor numérico, não o texto",
  ordem() === "4,3,2,1");
clicar(3);
clicar(3);

clicar(1);
cenario("ordenar por estado ignora acento e usa o nome",
  ordem() === "2,4,1,3");

process.exit(falhas ? 1 : 0);
