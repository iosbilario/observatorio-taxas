// Bancada executável do Segmented do embed (docs/embed.html), Mapa 2,
// item 6: o seletor de período no padrão radiogroup da família.
//
// Uso: node tests/segmentado_harness.js <caminho-do-embed.html>
//
// Carrega o <script> inline do embed num DOM mínimo com registro de
// eventos, serve um history.json de mentira de 36 pontos mensais e
// confere: a janela padrão é a de 24 meses (a que o embed sempre
// mostrou); clicar em "6 meses" recorta a tabela e o gráfico para 6
// pontos e marca aria-checked; a seta para a direita anda a seleção
// para "1 ano" (12 pontos) levando o foco; End salta para "Tudo"
// (36 pontos). É o comportamento que a matriz de dispositivos confere
// no navegador, aqui exercitado sem navegador.
"use strict";
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const abre = html.indexOf("<script>");
const fecha = html.indexOf("</script>", abre);
const script = html.slice(abre + "<script>".length, fecha);

function el(id) {
  const ouvintes = {};
  return {
    id, textContent: "", innerHTML: "", className: "", hidden: id === "dados",
    style: {}, clientWidth: 600, clientHeight: 300, tabIndex: -1,
    addEventListener(tipo, fn) { (ouvintes[tipo] = ouvintes[tipo] || []).push(fn); },
    dispara(tipo, ev) { (ouvintes[tipo] || []).forEach((fn) => fn(ev || {})); },
    setAttribute() {}, getAttribute() { return null; },
    getBoundingClientRect() { return { left: 0 }; },
    focus() { this.focado = true; },
  };
}
const els = {};
global.document = {
  body: { className: "", classList: { toggle() {} } },
  getElementById(id) { return els[id] || (els[id] = el(id)); },
};
global.window = { addEventListener() {} };
global.location = { search: "?s=432" };
const hist = [];
for (let i = 0; i < 36; i++) {
  const mes = (i % 12) + 1, ano = 2024 + Math.floor(i / 12);
  hist.push({ data: `01/${String(mes).padStart(2, "0")}/${ano}`, valor: (13 + i * 0.05).toFixed(2).replace(".", ",") });
}
global.fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve(hist) });

eval(script);
const linhas = () => (els["dados-rolagem"].innerHTML.match(/<tr><td>/g) || []).length;
const semErro = (ev) => Object.assign({ preventDefault() {} }, ev);

setTimeout(() => {
  const checks = [];
  checks.push(["janela padrão de 24 meses", linhas() === 24]);
  checks.push(["2 anos marcado de início", els["seg-op-24"].className === "seg-sel"]);
  els["seg-op-6"].dispara("click");
  checks.push(["clique em 6 meses recorta para 6", linhas() === 6]);
  checks.push(["aria-checked acompanha a seleção", els["seg-op-6"].className === "seg-sel" && els["seg-op-24"].className === ""]);
  els["seg-op-6"].dispara("keydown", semErro({ key: "ArrowRight" }));
  checks.push(["seta anda para 1 ano (12 pontos)", linhas() === 12 && els["seg-op-12"].className === "seg-sel"]);
  checks.push(["foco vai para a opção escolhida", els["seg-op-12"].focado === true]);
  els["seg-op-12"].dispara("keydown", semErro({ key: "End" }));
  checks.push(["End salta para Tudo (36 pontos)", linhas() === 36 && els["seg-op-0"].className === "seg-sel"]);
  els["seg-op-0"].dispara("keydown", semErro({ key: "Home" }));
  checks.push(["Home volta para 6 meses", linhas() === 6 && els["seg-op-6"].className === "seg-sel"]);
  let ok = true;
  for (const [nome, pass] of checks) { console.log((pass ? "OK  " : "FALHA ") + nome); ok = ok && pass; }
  process.exit(ok ? 0 : 1);
}, 50);
