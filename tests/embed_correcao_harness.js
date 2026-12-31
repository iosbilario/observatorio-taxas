// Bancada executável do embed da calculadora (docs/embed-correcao.html).
//
// Uso: node tests/embed_correcao_harness.js <caminho-do-embed-correcao.html>
//
// Carrega os scripts REAIS da página (demonstrativo.js + os dois blocos
// inline: parâmetros e CALC_JS) num DOM mínimo, em dois cenários:
//
//   A) ?indice=ipca&tema=claro — o parâmetro precisa vencer o padrão:
//      tema claro aplicado, IPCA selecionado ANTES do fillMeses da
//      calculadora (a ordem dos ouvintes de DOMContentLoaded decide), a
//      linha de fonte vira IBGE e a conta usa a série do IPCA, conferida
//      contra data/433_history.json.
//   B) sem parâmetros — o padrão do produto: IGP-M pré-selecionado (o caso
//      da 99Contratos), tema escuro, fonte FGV IBRE, e a troca do índice
//      pelo seletor atualiza a linha de fonte.
//
// Também confere o caminho de erro do valor inválido, que usa o mesmo
// leitor estrito (ObsDemo.parseValor) das páginas de reajuste.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const htmlPath = process.argv[2];
const html = fs.readFileSync(htmlPath, "utf8");
const docsDir = path.dirname(htmlPath);
const dataDir = path.join(docsDir, "..", "data");

// Scripts na ordem do documento: externo (src) ou inline.
// Varredura manual da tag, sem regex de tag: acha o '<script', lê os
// atributos até o '>' respeitando aspas e captura o corpo até o
// primeiro '</script>', que é o recorte que o navegador faz.
function listaScripts(fonte) {
  const achados = [];
  let i = 0;
  while (i < fonte.length) {
    const ini = fonte.indexOf("<script", i);
    if (ini < 0) break;
    const depois = fonte[ini + 7];
    if (depois && !/[\s>/]/.test(depois)) { i = ini + 7; continue; }
    let j = ini + 7, aspas = null;
    while (j < fonte.length) {
      const c = fonte[j];
      if (aspas) { if (c === aspas) aspas = null; }
      else if (c === '"' || c === "'") aspas = c;
      else if (c === ">") break;
      j++;
    }
    const fecha = fonte.indexOf("</script>", j + 1);
    achados.push({
      attrs: fonte.slice(ini + 7, j),
      corpo: fecha < 0 ? "" : fonte.slice(j + 1, fecha),
    });
    i = fecha < 0 ? fonte.length : fecha + "</script>".length;
  }
  return achados;
}
const scripts = [];
for (const { attrs, corpo } of listaScripts(html)) {
  const srcM = attrs.match(/src="([^"]+)"/);
  if (srcM) scripts.push({ src: srcM[1] });
  else if (corpo.trim()) scripts.push({ inline: corpo });
}

// Opções iniciais do <select id="indice">, como o navegador as leria.
const selBlock = html.match(/<select id="indice">([\s\S]*?)<\/select>/)[1];
const indiceOptions = [];
const reOpt = /<option value="([^"]+)"([^>]*)>/g;
let om;
while ((om = reOpt.exec(selBlock)) !== null) {
  indiceOptions.push({ value: om[1], selected: /\bselected\b/.test(om[2]) });
}

function makeSelect(initial) {
  const el = {
    _options: [], _sel: -1, _innerHTML: "", _listeners: {},
    textContent: "",
    addEventListener(ev, fn) { (this._listeners[ev] = this._listeners[ev] || []).push(fn); },
    appendChild(o) { this._options.push(o); return o; },
    fire(ev) { (this._listeners[ev] || []).forEach((fn) => fn({ preventDefault() {} })); },
  };
  Object.defineProperty(el, "innerHTML", {
    get() { return this._innerHTML; },
    set(v) { this._innerHTML = v; if (v === "") { this._options = []; this._sel = -1; } },
  });
  Object.defineProperty(el, "value", {
    get() { return this._sel >= 0 && this._options[this._sel] ? String(this._options[this._sel].value) : ""; },
    set(v) { this._sel = this._options.findIndex((o) => String(o.value) === String(v)); },
  });
  if (initial) {
    el._options = initial.map((o) => ({ value: o.value, textContent: "" }));
    el._sel = initial.findIndex((o) => o.selected);
    if (el._sel < 0 && el._options.length) el._sel = 0;
  }
  return el;
}

function makeEl(id) {
  return {
    id, value: "", textContent: "", innerHTML: "", _listeners: {},
    addEventListener(ev, fn) { (this._listeners[ev] = this._listeners[ev] || []).push(fn); },
    fire(ev) { (this._listeners[ev] || []).forEach((fn) => fn({ preventDefault() {} })); },
  };
}

function cenario(search) {
  const els = {
    indice: makeSelect(indiceOptions),
    de: makeSelect(null),
    ate: makeSelect(null),
    valor: makeEl("valor"),
    res: makeEl("res"),
    fonte: makeEl("fonte"),
    "calc-form": makeEl("calc-form"),
  };
  const docListeners = {};
  const classes = new Set();
  const document = {
    readyState: "loading",
    body: { classList: { add(c) { classes.add(c); }, contains(c) { return classes.has(c); } } },
    getElementById(id) { return els[id] || null; },
    createElement() { return { value: "", textContent: "" }; },
    querySelector() { return null; },
    addEventListener(ev, fn) { (docListeners[ev] = docListeners[ev] || []).push(fn); },
  };
  const sandbox = { console, URLSearchParams, location: { search }, document };
  sandbox.self = sandbox;
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  for (const s of scripts) {
    const code = s.src ? fs.readFileSync(path.join(docsDir, s.src), "utf8") : s.inline;
    vm.runInContext(code, sandbox, { filename: s.src || "inline" });
  }
  (docListeners["DOMContentLoaded"] || []).forEach((fn) => fn());
  return { els, classes };
}

function pontos(codigo) {
  return JSON.parse(fs.readFileSync(path.join(dataDir, codigo + "_history.json"), "utf8")).length;
}

function fatorEsperado(codigo, i0, i1) {
  const pts = JSON.parse(fs.readFileSync(path.join(dataDir, codigo + "_history.json"), "utf8"))
    .map((p) => {
      const [d, mo, a] = p.data.split("/").map(Number);
      return { n: a * 10000 + mo * 100 + d, v: parseFloat(String(p.valor).replace(",", ".")) };
    })
    .sort((x, y) => x.n - y.n);
  let f = 1.0;
  for (let k = i0 + 1; k <= i1; k++) f *= 1 + pts[k].v / 100;
  return f;
}

function valorDoResultado(resHtml) {
  const mm = resHtml.match(/R\$ ([\d.]+,\d{2})/);
  return mm ? parseFloat(mm[1].replace(/\./g, "").replace(",", ".")) : null;
}

// Tamanho das séries nos dados do dia: cresce um mês a cada divulgação.
const N_IPCA = pontos(433), N_INPC = pontos(188);
const checks = [];
function confere(nome, ok) { checks.push([nome, !!ok]); }

// --- Cenário A: ?indice=ipca&tema=claro -----------------------------------
{
  const { els, classes } = cenario("?indice=ipca&tema=claro");
  confere("A: tema claro aplicado pelo parâmetro", classes.has("claro"));
  confere("A: índice do parâmetro selecionado", els.indice.value === "ipca");
  confere("A: fonte vira IBGE", els.fonte.textContent === "Fonte: IBGE, via SGS/Banco Central do Brasil");
  confere(`A: meses preenchidos (${N_IPCA} em cada seletor)`,
    els.de._options.length === N_IPCA && els.ate._options.length === N_IPCA);
  confere("A: padrão de 12 meses até o fim", els.de.value === String(N_IPCA - 13) && els.ate.value === String(N_IPCA - 1));
  els.valor.value = "1.000,00";
  els["calc-form"].fire("submit");
  const esperado = 1000 * fatorEsperado(433, N_IPCA - 13, N_IPCA - 1);
  const obtido = valorDoResultado(els.res.innerHTML);
  confere("A: resultado anuncia a correção pelo IPCA",
    els.res.innerHTML.startsWith("Valor corrigido: <strong>R$ ") && els.res.innerHTML.includes("IPCA acumulado no período: "));
  confere("A: valor confere com a série do IPCA (tolerância de 2 centavos)",
    obtido !== null && Math.abs(obtido - esperado) < 0.02);
  els.valor.value = "abc";
  els["calc-form"].fire("submit");
  confere("A: valor inválido mostra a orientação", els.res.textContent.includes("Informe um valor entre R$ 0,01 e "));
}

// --- Cenário B: sem parâmetros ---------------------------------------------
{
  const { els, classes } = cenario("");
  confere("B: tema escuro é o padrão", !classes.has("claro"));
  confere("B: IGP-M pré-selecionado é o padrão", els.indice.value === "igpm");
  confere("B: fonte do IGP-M é a FGV IBRE", els.fonte.textContent === "Fonte: FGV IBRE, via SGS/Banco Central do Brasil");
  els.indice.value = "inpc";
  els.indice.fire("change");
  confere("B: trocar o índice atualiza a fonte", els.fonte.textContent === "Fonte: IBGE, via SGS/Banco Central do Brasil");
  confere("B: trocar o índice repreenche os meses", els.de._options.length === N_INPC && els.ate._options.length === N_INPC);
}

let ok = true;
for (const [nome, pass] of checks) { console.log((pass ? "OK  " : "FALHA ") + nome); ok = ok && pass; }
process.exit(ok ? 0 : 1);
