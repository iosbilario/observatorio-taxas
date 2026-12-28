// Bancada executável da página /emprestimos-e-financiamentos/.
//
// Uso: node tests/emprestimos_harness.js <index.html da página>
//
// Carrega os scripts REAIS da página (calc-nucleo.js, calc-credito.js e
// emprestimos-e-financiamentos.js) num DOM mínimo, com os valores
// padrão assados no HTML (o caso T13 do plano: R$ 10.000,00 a 2% ao mês
// em 12 meses, Price, IOF financiado, liberação em 04/01/2027), e
// confere a cola de ponta a ponta: formulário, motor, resultado,
// memória, seletor de modalidade, amortização antecipada, comparação
// de ofertas e caminho de erro. O fetch de /data/regras.json é servido
// do arquivo real de docs/data/.
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const htmlPath = process.argv[2];
const html = fs.readFileSync(htmlPath, "utf8");
const docsDir = path.dirname(path.dirname(htmlPath));
const regras = JSON.parse(fs.readFileSync(path.join(docsDir, "data", "regras.json"), "utf8"));

const m = html.match(/data-modalidades="([^"]*)"/);
if (!m) { console.error("data-modalidades não encontrado"); process.exit(2); }
const modalidadesJson = m[1].replace(/&quot;/g, '"').replace(/&amp;/g, "&");

// ---------------------------------------------------------- DOM mínimo
function novoElemento(tag) {
  const el = {
    tagName: (tag || "div").toUpperCase(),
    children: [], value: "", className: "", dataset: {},
    _texto: "", _html: "", _ouvintes: {},
    appendChild(filho) { this.children.push(filho); return filho; },
    addEventListener(tipo, fn) { (this._ouvintes[tipo] = this._ouvintes[tipo] || []).push(fn); },
    setAttribute() {},
    disparar(tipo) {
      (this._ouvintes[tipo] || []).forEach((fn) => fn({ preventDefault() {} }));
    },
  };
  Object.defineProperty(el, "textContent", {
    get() {
      let s = this._texto;
      for (const f of this.children) s += f.textContent || "";
      return s;
    },
    set(v) { this._texto = String(v); this.children = []; this._html = ""; },
  });
  Object.defineProperty(el, "innerHTML", {
    get() { return this._html; },
    set(v) { this._html = String(v); this.children = []; this._texto = ""; },
  });
  return el;
}

const registro = {};
function porId(id) {
  if (!registro[id]) { const el = novoElemento("div"); el.id = id; registro[id] = el; }
  return registro[id];
}
const documentStub = {
  getElementById: porId,
  createElement: (tag) => novoElemento(tag),
  createTextNode: (t) => ({ textContent: String(t) }),
};

// Valores padrão assados na página (conferidos também pelo teste Python
// contra o HTML gerado).
const padroes = {
  "valor": "10.000,00", "modalidade": "", "taxa": "2", "periodo-taxa": "mes",
  "parcelas": "12", "sistema": "price", "liberacao": "2027-01-04",
  "carencia": "0", "carencia-modo": "juros", "iof": "financiado",
  "tarifa": "", "seguro": "", "apos": "6", "aporte": "",
  "valor-b": "10.000,00", "taxa-b": "", "periodo-taxa-b": "mes",
  "parcelas-b": "12", "sistema-b": "price",
};
for (const [id, v] of Object.entries(padroes)) porId(id).value = v;
porId("nota-modalidade").textContent = "nota padrão";
const artigo = porId("emprestimos-e-financiamentos");
artigo.dataset.modalidades = modalidadesJson;

const sandbox = {
  console, setTimeout, URLSearchParams,
  document: documentStub,
  location: { search: "", href: "https://observatoriodetaxas.tec.br/emprestimos-e-financiamentos/" },
  history: { replaceState() {} },
  navigator: {},
  fetch: (url) => {
    if (url === "/data/regras.json") {
      return Promise.resolve({ ok: true, json: () => Promise.resolve(regras) });
    }
    return Promise.reject(new Error("fetch inesperado: " + url));
  },
};
sandbox.window = sandbox;
sandbox.self = sandbox;
vm.createContext(sandbox);

for (const nome of ["calc-nucleo.js", "calc-credito.js", "emprestimos-e-financiamentos.js"]) {
  vm.runInContext(fs.readFileSync(path.join(docsDir, nome), "utf8"), sandbox, { filename: nome });
}

const falhas = [];
function confere(nome, cond) { if (!cond) falhas.push(nome); }
function texto(id) { return porId(id).textContent; }
function htmlDe(id) {
  let s = porId(id)._html || "";
  for (const f of porId(id).children) s += f._html || "";
  return s;
}

(async () => {
  for (let i = 0; i < 5; i++) await new Promise((r) => setImmediate(r));

  // 1) Cálculo automático na abertura, com o exemplo assado (T13).
  confere("resultado T13 no total", texto("resultado-credito").includes("R$ 11.580,18"));
  confere("resultado T13 parcela", texto("resultado-credito").includes("R$ 965,02"));
  confere("resultado T13 última", texto("resultado-credito").includes("R$ 964,96"));
  confere("resultado T13 CET", texto("resultado-credito").includes("32,03% ao ano"));
  confere("cronograma assado pela cola", htmlDe("resultado-credito").includes("04/01/2028") ||
                                         htmlDe("resultado-credito").includes("04/12/2027"));
  confere("memória com a lei", texto("memoria-credito").includes("Decreto nº 6.306/2007"));
  confere("memória com o CET", texto("memoria-credito").includes("4.881/2020"));

  // 2) Seletor de modalidade preenche a taxa com a mediana assada.
  const dados = JSON.parse(modalidadesJson);
  const pessoal = dados.modalidades.filter((x) => x.slug === "credito-pessoal-nao-consignado")[0];
  confere("mediana assada existe", !!pessoal);
  porId("modalidade").value = "credito-pessoal-nao-consignado";
  porId("modalidade").disparar("change");
  const esperado = pessoal.mediana.toFixed(2).replace(".", ",");
  confere("taxa preenchida pela mediana", porId("taxa").value.endsWith(esperado.slice(-4)) ||
          porId("taxa").value === esperado);
  confere("nota da modalidade atualizada", texto("nota-modalidade").includes("Mediana de"));

  // 3) Volta ao exemplo e recalcula pelo formulário.
  porId("modalidade").value = "";
  porId("modalidade").disparar("change");
  porId("taxa").value = "2";
  porId("form-credito").disparar("submit");
  confere("recálculo pelo formulário", texto("resultado-credito").includes("R$ 11.580,18"));

  // 4) Amortização antecipada sobre a simulação calculada.
  porId("apos").value = "6";
  porId("aporte").value = "3.000,00";
  porId("form-antecipa").disparar("submit");
  confere("antecipação mostra os dois modos",
          texto("resultado-antecipa").includes("Reduzir o prazo") &&
          texto("resultado-antecipa").includes("Reduzir a parcela"));
  confere("antecipação mostra a diferença",
          texto("resultado-antecipa").includes("a menos de juros") ||
          texto("resultado-antecipa").includes("mesmo total de juros"));

  // 5) Comparação de ofertas.
  porId("taxa-b").value = "1,5";
  porId("form-compara").disparar("submit");
  confere("comparação renderiza a tabela", htmlDe("resultado-compara").includes("Oferta B"));
  confere("comparação aponta o menor CET", texto("resultado-compara").includes("custa menos"));

  // 6) Caminho de erro: valor vazio.
  porId("valor").value = "";
  porId("form-credito").disparar("submit");
  confere("erro de valor vazio", texto("resultado-credito").includes("Informe o valor"));

  console.log(JSON.stringify({ ok: falhas.length === 0, falhas }));
  process.exit(falhas.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
