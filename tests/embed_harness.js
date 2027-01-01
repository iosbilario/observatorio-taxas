// Bancada executável do embed do gráfico (docs/embed.html).
//
// Uso: node tests/embed_harness.js <caminho-do-embed.html>
//
// Carrega o <script> inline do embed de verdade num DOM mínimo, com um
// history.json de mentira de 24 pontos, e confere o achado G1 da
// auditoria de acessibilidade de 19/12/2026: além do resumo do
// aria-label do SVG, o embed monta a tabela completa dos pontos dentro
// do <details> "Ver os dados em tabela", com caption que nomeia a série
// e o período, cabeçalhos com scope e os valores formatados como no
// gráfico. Sem a tabela, quem usa leitor de tela num site terceiro
// recebia um número só, não a série.
"use strict";
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
// O embed tem um único <script> inline, sem atributos: o corpo é o trecho
// entre a abertura e o primeiro fechamento, localizado por busca direta.
const abre = html.indexOf("<script>");
const fecha = html.indexOf("</script>", abre);
const script = html.slice(abre + "<script>".length, fecha);

function el(id) {
  return {
    id, textContent: "", innerHTML: "", className: "", hidden: id === "dados",
    style: {}, clientWidth: 600, clientHeight: 300,
    addEventListener() {}, setAttribute() {},
    getBoundingClientRect() { return { left: 0 }; },
  };
}
const els = {};
global.document = {
  body: { className: "", classList: { toggle() {} } },
  getElementById(id) { return els[id] || (els[id] = el(id)); },
};
const janela = {};
global.window = { addEventListener(tipo, fn) { janela[tipo] = fn; } };
global.location = { search: "?s=432" };
const hist = [];
for (let i = 0; i < 24; i++) {
  const mes = (i % 12) + 1, ano = 2025 + Math.floor(i / 12);
  hist.push({ data: `01/${String(mes).padStart(2, "0")}/${ano}`, valor: (13 + i * 0.05).toFixed(2).replace(".", ",") });
}
global.fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve(hist) });

eval(script);
setTimeout(() => {
  const tabela = els["dados-rolagem"].innerHTML;
  const checks = [
    ["details visível após render", els["dados"].hidden === false],
    ["caption com nome e período", tabela.includes("<caption>Dados de Meta Selic: 01/01/2025 a 01/12/2026</caption>")],
    ["cabeçalhos com scope", tabela.includes('<th scope="col">Data</th>') && tabela.includes('<th scope="col" class="num">Valor</th>')],
    ["24 linhas de dados", (tabela.match(/<tr><td>/g) || []).length === 24],
    ["primeiro valor formatado", tabela.includes("<td>01/01/2025</td>") && tabela.includes("13,00% a.a.")],
    ["último valor formatado", tabela.includes("14,15% a.a.")],
    ["gráfico desenhado com o aria-label de resumo", els["wrap"].innerHTML.includes('aria-label="Gráfico de Meta Selic')],
    // Achados da QA de 31/12/2026: a descrição não troca a unidade pelo
    // texto do resumo da tabela e não fecha "% a.a." com ponto duplo.
    ["descrição sem ponto duplo depois de % a.a.", els["graf-desc"].textContent.includes("último valor 14,15% a.a. A tabela") && !els["graf-desc"].textContent.includes("a.a..")],
    ["descrição aponta a tabela sem virar unidade", els["graf-desc"].textContent.endsWith("A tabela com todos os valores está em “Ver os dados em tabela”.") && !els["graf-desc"].textContent.includes("estão em Ver os dados")],
  ];
  // Teclado: atalhos e rolagem são do navegador até uma seta começar a leitura.
  document.body.classList.contains = () => false;
  const tecla = (key, mod) => {
    let preso = false;
    janela.keydown(Object.assign({ key, target: { tagName: "BODY" }, preventDefault() { preso = true; } }, mod));
    return preso;
  };
  checks.push(["Alt, Ctrl e Meta passam para o navegador",
    !tecla("ArrowLeft", { altKey: true }) && !tecla("ArrowLeft", { metaKey: true }) && !tecla("Home", { ctrlKey: true })]);
  checks.push(["Espaço, Home e End livres antes das setas", !tecla(" ") && !tecla("Home") && !tecla("End")]);
  checks.push(["seta começa a leitura e Home passa a valer", tecla("ArrowRight") && tecla("Home")]);
  tecla("Escape");
  checks.push(["Escape devolve o Espaço à página", !tecla(" ")]);
  global.location.search = "?s=20539";
  eval(script);
  checks.push(["unidade do eixo com prefixo e sufixo", els["eixo-y"].textContent.startsWith("valores em R$ mi ")]);
  // Série que sobe: a linha começa no mínimo à esquerda, então o rótulo do
  // mínimo vai para a direita (QA de 31/12/2026, saldo de crédito) e o do
  // máximo fica à esquerda, longe do fim da linha.
  setTimeout(() => {
    const rotulos = els["wrap"].innerHTML.match(/<text class="ax"[^>]*>[^<]*<\/text>/g) || [];
    const rotulo = (txt) => rotulos.find((t) => t.endsWith(">" + txt + "</text>")) || "";
    checks.push(["mínimo à direita numa série que sobe", rotulo("R$ 13 mi").includes('text-anchor="end"')]);
    checks.push(["máximo à esquerda numa série que sobe", rotulo("R$ 14 mi") !== "" && !rotulo("R$ 14 mi").includes('text-anchor="end"')]);
    checks.push(["unidade sem ponto fecha a frase com um ponto", els["graf-desc"].textContent.includes("último valor R$ 14 mi. A tabela")]);
    checks.push(["sufixo com espaço próprio sem espaço duplo", !els["graf-desc"].textContent.includes("  mi")]);
    let ok = true;
    for (const [nome, pass] of checks) { console.log((pass ? "OK  " : "FALHA ") + nome); ok = ok && pass; }
    process.exit(ok ? 0 : 1);
  }, 50);
}, 50);
