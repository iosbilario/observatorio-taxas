// Bancada executável da tabela comparativa (padrão ComparisonTable).
//
// Uso: node tests/comparacao_harness.js <diretório-docs>
//
// Parte 1: carrega o docs/comparacao.js de verdade e exercita o contrato
// de teclado da família: Tab foca a região rolável (tabindex no HTML) e
// as setas ← e → rolam as colunas; fora da região, as setas não mexem em
// nada, e outra tecla dentro da região também não.
//
// Parte 2: carrega os núcleos reais (calc-nucleo.js e calc-renda-fixa.js)
// e a interface real (comparador-renda-fixa.js) sobre um DOM mínimo, com
// as regras reais de data/regras.json, e confere a tabela que a interface
// monta: produtos nas colunas, um critério por linha, os valores do
// núcleo, o selo de maior valor líquido nas colunas empatadas (LCI e LCA
// no padrão) e a coluna de erro com rowspan quando a letra fica sem data
// de emissão.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const DOCS = process.argv[2];
let falhas = 0;
function ok(cond, nome) {
  if (cond) { console.log("ok - " + nome); }
  else { falhas += 1; console.log("FALHOU - " + nome); }
}

/* ---------- Parte 1: teclado da região rolável ---------- */
class El {
  constructor(classes) {
    this.classes = new Set(classes || []);
    this.parent = null;
    this.scrollLeft = 0;
    this.clientWidth = 300;
  }
  matches(sel) { return sel.startsWith(".") && this.classes.has(sel.slice(1)); }
  closest(sel) {
    let el = this;
    while (el) { if (el.matches && el.matches(sel)) return el; el = el.parent; }
    return null;
  }
}

function parteTeclado() {
  const ouvintes = {};
  const documento = {
    addEventListener: function (tipo, fn) {
      (ouvintes[tipo] = ouvintes[tipo] || []).push(fn);
    },
  };
  const caixa = { document: documento, console: console };
  vm.createContext(caixa);
  vm.runInContext(fs.readFileSync(path.join(DOCS, "comparacao.js"), "utf8"), caixa);

  const regiao = new El(["rolagem", "comp-rolagem"]);
  const celula = new El([]);
  celula.parent = regiao;
  const fora = new El([]);

  function tecla(key, alvo) {
    let preveniu = false;
    const ev = { key: key, target: alvo, preventDefault: function () { preveniu = true; } };
    (ouvintes.keydown || []).forEach(function (fn) { fn(ev); });
    return preveniu;
  }

  ok(tecla("ArrowRight", celula) === true, "seta → dentro da região previne o padrão");
  ok(regiao.scrollLeft === 180, "seta → rola as colunas (60% da largura visível)");
  ok(tecla("ArrowRight", regiao) === true && regiao.scrollLeft === 360,
     "seta → com foco na própria região também rola");
  ok(tecla("ArrowLeft", celula) === true && regiao.scrollLeft === 180, "seta ← rola de volta");
  ok(tecla("ArrowRight", fora) === false && regiao.scrollLeft === 180,
     "seta fora da região não mexe na tabela");
  ok(tecla("a", celula) === false && regiao.scrollLeft === 180,
     "outra tecla dentro da região não rola");
}

/* ---------- Parte 2: a tabela que a interface monta ---------- */
function cenario(emissao) {
  const porId = {};
  function registrar(id, el) { porId[id] = el; return el; }
  registrar("comparador-renda-fixa", { getAttribute: function () { return "{}"; } });
  const form = {
    ouvintes: {},
    querySelector: function (sel) {
      if (sel === "input[name=modo]:checked") return { value: "prefixada" };
      return null;
    },
    querySelectorAll: function () { return []; },
    addEventListener: function (tipo, fn) { this.ouvintes[tipo] = fn; },
  };
  registrar("form-rf", form);
  const res = registrar("resultado-rf", { innerHTML: "" });
  registrar("memoria-rf", { innerHTML: "" });
  registrar("equivalencia-rf", { innerHTML: "" });
  registrar("valor", { value: "10.000,00" });
  registrar("dias", { value: "365" });
  registrar("taxa", { value: "12" });
  registrar("cdi", { value: "13,65" });
  registrar("aplicacao", { value: "2026-12-28" });
  registrar("emissao", { value: emissao });
  registrar("inflacao", { value: "4,82" });
  registrar("linha-cdi", { hidden: false });
  registrar("rotulo-taxa", { textContent: "" });
  registrar("link-rf", { href: "" });
  registrar("copiar-rf", { addEventListener: function () {} });

  const regras = JSON.parse(fs.readFileSync(path.join(DOCS, "data", "regras.json"), "utf8"));
  const caixa = {
    console: console,
    URLSearchParams: URLSearchParams,
    location: { search: "" },
    history: { replaceState: function () {} },
    document: { getElementById: function (id) { return porId[id] || null; } },
    fetch: function () {
      return Promise.resolve({ ok: true, json: function () { return Promise.resolve(regras); } });
    },
  };
  caixa.window = caixa;
  vm.createContext(caixa);
  for (const arq of ["calc-nucleo.js", "calc-renda-fixa.js", "comparador-renda-fixa.js"]) {
    vm.runInContext(fs.readFileSync(path.join(DOCS, arq), "utf8"), caixa, { filename: arq });
  }
  return new Promise(function (resolve) {
    setTimeout(function () { resolve(res.innerHTML); }, 80);
  });
}

async function parteTabela() {
  const html = await cenario("2026-12-28");
  ok(html.includes('<div class="rolagem comp-rolagem" tabindex="0" role="region"'),
     "região rolável focável envolve a tabela");
  ok(html.includes('<table class="comp">'), "tabela nasce com a classe do padrão");
  const cab = html.split("<thead>")[1].split("</thead>")[0];
  const ordem = ["Critério", "CDB", "Tesouro Direto prefixado", "LCI", "LCA"]
    .map(function (t) { return cab.indexOf(">" + t); });
  ok(ordem.every(function (i) { return i >= 0; }) &&
     ordem.every(function (v, i) { return i === 0 || v > ordem[i - 1]; }),
     "cabeçalho: Critério e os quatro produtos lado a lado, na ordem");
  ok((html.match(/comp-selo/g) || []).length === 2,
     "selo de maior valor líquido nas duas colunas empatadas (LCI e LCA)");
  ok(html.includes("Maior valor líquido nesta simulação"), "o selo escreve o critério");
  ok(!html.includes("Recomendado"), "nenhum selo de recomendação");
  const linhas = ["Rendimento bruto", "IOF", "IR", "Custódia B3", "Valor líquido", "Rendimento líquido"]
    .map(function (t) { return html.indexOf('<th scope="row">' + t); });
  ok(linhas.every(function (i) { return i >= 0; }) &&
     linhas.every(function (v, i) { return i === 0 || v > linhas[i - 1]; }),
     "um critério por linha, na ordem da tabela anterior");
  ok(html.includes("Cobrada só no Tesouro Direto"), "dica da custódia sob o critério");
  const linhaLiquido = html.split('<th scope="row">Valor líquido</th>')[1].split("</tr>")[0];
  ok(linhaLiquido.includes("<strong>R$ 10.990,00</strong>") &&
     linhaLiquido.includes("<strong>R$ 11.200,00</strong>"),
     "linha do valor líquido traz os valores do núcleo, com destaque tipográfico");
  ok((linhaLiquido.match(/comp-destaque/g) || []).length === 2,
     "colunas de maior líquido tingidas também nas células");
  const linhaRend = html.split('<th scope="row">Rendimento líquido</th>')[1].split("</tr>")[0];
  ok(linhaRend.includes("9,90%") && linhaRend.includes("12,00%"),
     "linha do rendimento líquido traz os percentuais do núcleo");

  const htmlErro = await cenario("");
  ok((htmlErro.match(/rowspan="6"/g) || []).length === 2,
     "sem data de emissão, LCI e LCA viram célula de erro com rowspan");
  ok(htmlErro.includes("Informe a data de emissão e integralização"),
     "a mensagem de erro do núcleo aparece na coluna da letra");
  ok((htmlErro.match(/comp-selo/g) || []).length === 1 &&
     htmlErro.includes('<th scope="col" class="comp-destaque">CDB'),
     "com a letra fora, o destaque vai para o maior líquido restante (CDB)");
}

(async function () {
  parteTeclado();
  await parteTabela();
  process.exit(falhas ? 1 : 0);
})();
