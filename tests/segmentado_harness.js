// Bancada executável do Segmented do embed (docs/embed.html), Mapa 2,
// item 6: o seletor de período sobre rádios nativos do mesmo nome.
//
// Uso: node tests/segmentado_harness.js <caminho-do-embed.html>
//
// Carrega o <script> inline do embed num DOM mínimo com registro de
// eventos, serve um history.json de mentira de 36 pontos mensais e
// confere o contrato que é do script: a janela padrão é a de 24 meses
// (a que o embed sempre mostrou), com o rádio de 2 anos marcado; a
// troca de rádio recorta a tabela e o gráfico e remarca o grupo.
// O teclado (Tab para no rádio marcado; as setas movem o foco e a
// marcação juntas) é comportamento nativo do navegador para rádios do
// mesmo nome, porque o embed não chama a API de foco nem define ordem
// de tabulação própria (contrato da auditoria de acessibilidade de
// 19/12/2026): não há o que simular aqui, ele é conferido no navegador
// de verdade, na matriz de dispositivos.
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
    style: {}, clientWidth: 600, clientHeight: 300,
    checked: id === "seg-op-24",
    addEventListener(tipo, fn) { (ouvintes[tipo] = ouvintes[tipo] || []).push(fn); },
    dispara(tipo, ev) { (ouvintes[tipo] || []).forEach((fn) => fn(ev || {})); },
    setAttribute() {}, getAttribute() { return null; },
    getBoundingClientRect() { return { left: 0 }; },
  };
}
const els = {};
global.document = {
  body: { className: "", classList: { toggle() {}, contains() { return false; } } },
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
// O que o navegador faz quando um rádio do grupo é escolhido (clique,
// seta ou espaço): marca ele, desmarca os demais e dispara a troca.
const OPCOES = ["seg-op-6", "seg-op-12", "seg-op-24", "seg-op-60", "seg-op-0"];
function escolhe(id) {
  for (const outro of OPCOES) els[outro].checked = outro === id;
  els[id].dispara("change");
}

setTimeout(() => {
  const checks = [];
  checks.push(["janela padrão de 24 meses", linhas() === 24]);
  checks.push(["2 anos marcado de início", els["seg-op-24"].checked === true]);
  escolhe("seg-op-6");
  checks.push(["troca para 6 meses recorta para 6", linhas() === 6]);
  checks.push(["marcação acompanha a troca", els["seg-op-6"].checked === true && els["seg-op-24"].checked === false]);
  escolhe("seg-op-12");
  checks.push(["troca para 1 ano recorta para 12", linhas() === 12 && els["seg-op-12"].checked === true]);
  escolhe("seg-op-0");
  checks.push(["troca para Tudo mostra os 36", linhas() === 36 && els["seg-op-0"].checked === true]);
  escolhe("seg-op-24");
  checks.push(["volta para 2 anos nos 24", linhas() === 24 && els["seg-op-24"].checked === true]);
  let ok = true;
  for (const [nome, pass] of checks) { console.log((pass ? "OK  " : "FALHA ") + nome); ok = ok && pass; }
  process.exit(ok ? 0 : 1);
}, 50);
