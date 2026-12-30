// Bancada executável do painel de acessibilidade (docs/acessibilidade.js).
//
// Uso: node tests/painel_harness.js <caminho-do-acessibilidade.js>
//
// Monta um DOM mínimo com a mesma estrutura de ganchos dos partials
// (partials/nav.html e nav-en.html), carrega o script de verdade e
// exercita o comportamento: ajustes salvos aplicados já na carga (antes
// do DOMContentLoaded, ou seja, antes da primeira pintura), botão e
// painel movidos para fora do <body>, abrir e fechar com foco preso,
// Esc devolvendo o foco ao botão, passos que aplicam e persistem,
// perfil que desfaz ao mexer num ajuste e restaurar que limpa tudo.
// Fase 3: o script do VLibras só entra depois do clique no botão de
// Libras (com dublês de VLibras e VLibrasWidget) e o ditado preenche o
// campo com um dublê de reconhecimento de voz.
"use strict";
const fs = require("fs");
const vm = require("vm");

// ---------- DOM mínimo ----------
function analisaParte(sel) {
  const m = /^([a-zA-Z][\w-]*)?(\.[\w-]+)?(\[([\w-]+)(="([^"]*)")?\])?$/.exec(sel.trim());
  if (!m) throw new Error("seletor não suportado na bancada: " + sel);
  return {
    tag: m[1] ? m[1].toUpperCase() : null,
    classe: m[2] ? m[2].slice(1) : null,
    attr: m[4] || null,
    valor: m[6],
  };
}
function combina(el, parte) {
  if (parte.tag && el.tagName !== parte.tag) return false;
  if (parte.classe) {
    const cls = (el.getAttribute("class") || "").split(/\s+/);
    if (!cls.includes(parte.classe)) return false;
  }
  if (parte.attr) {
    if (!el.hasAttribute(parte.attr)) return false;
    if (parte.valor !== undefined && el.getAttribute(parte.attr) !== parte.valor) return false;
  }
  return true;
}
class El {
  constructor(doc, tag, attrs, filhos) {
    this.ownerDocument = doc;
    this.tagName = tag.toUpperCase();
    this.attrs = {};
    this.children = [];
    this.parentNode = null;
    this.listeners = {};
    this.hidden = false;
    this.disabled = false;
    this.style = {
      fontSize: "",
      removeProperty(k) { if (k === "font-size") this.fontSize = ""; },
    };
    this._texto = "";
    for (const k in attrs || {}) this.setAttribute(k, attrs[k]);
    if (this.hasAttribute("hidden")) this.hidden = true;
    for (const f of filhos || []) this.appendChild(f);
  }
  getAttribute(n) { return n in this.attrs ? this.attrs[n] : null; }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  removeAttribute(n) { delete this.attrs[n]; }
  hasAttribute(n) { return n in this.attrs; }
  appendChild(f) {
    if (f.parentNode) f.parentNode.removeChild(f);
    f.parentNode = this;
    this.children.push(f);
    return f;
  }
  insertBefore(f, ref) {
    if (f.parentNode) f.parentNode.removeChild(f);
    const i = this.children.indexOf(ref);
    f.parentNode = this;
    if (i < 0) this.children.push(f); else this.children.splice(i, 0, f);
    return f;
  }
  removeChild(f) {
    const i = this.children.indexOf(f);
    if (i >= 0) this.children.splice(i, 1);
    f.parentNode = null;
    return f;
  }
  addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); }
  removeEventListener(t, fn) {
    const l = this.listeners[t] || [];
    const i = l.indexOf(fn);
    if (i >= 0) l.splice(i, 1);
  }
  dispara(t, ev) {
    ev = ev || {};
    if (!ev.preventDefault) ev.preventDefault = function () { this.evPrevenido = true; };
    for (const fn of (this.listeners[t] || []).slice()) fn.call(this, ev);
    return ev;
  }
  dispatchEvent(ev) {
    if (ev && ev.type) this.dispara(ev.type, ev);
    return true;
  }
  click() { this.dispara("click", {}); }
  focus() { this.ownerDocument.activeElement = this; }
  set textContent(v) { this._texto = String(v); this.children = []; }
  get textContent() {
    if (this.children.length) return this.children.map((c) => c.textContent).join("");
    return this._texto;
  }
  querySelectorAll(sel) {
    const partes = sel.split(",").map(analisaParte);
    const achados = [];
    const anda = (el) => {
      for (const f of el.children) {
        if (partes.some((p) => combina(f, p))) achados.push(f);
        anda(f);
      }
    };
    anda(this);
    return achados;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

function novoDocumento() {
  const doc = {
    activeElement: null,
    listeners: {},
    addEventListener(t, fn) { (this.listeners[t] = this.listeners[t] || []).push(fn); },
    removeEventListener(t, fn) {
      const l = this.listeners[t] || [];
      const i = l.indexOf(fn);
      if (i >= 0) l.splice(i, 1);
    },
    dispara(t, ev) {
      ev = ev || {};
      if (!ev.preventDefault) ev.preventDefault = function () { this.evPrevenido = true; };
      for (const fn of (this.listeners[t] || []).slice()) fn.call(this, ev);
      return ev;
    },
    querySelector(sel) { return this.documentElement.querySelector(sel); },
    querySelectorAll(sel) { return this.documentElement.querySelectorAll(sel); },
    createElement(tag) { return new El(this, tag); },
    // Fase 4: a navegação por face pergunta quem está sob o indicador.
    // A bancada registra retângulos e responde como o navegador faria.
    _alvosPonto: [],
    registraAlvo(el, r) { this._alvosPonto.push({ el, r }); },
    elementFromPoint(x, y) {
      for (let i = this._alvosPonto.length - 1; i >= 0; i--) {
        const a = this._alvosPonto[i];
        if (x >= a.r.left && x <= a.r.right && y >= a.r.top && y <= a.r.bottom) {
          return a.el;
        }
      }
      return null;
    },
  };
  const html = new El(doc, "html", { lang: "pt-BR", "data-theme": "light" });
  html.appendChild(new El(doc, "head"));
  const body = new El(doc, "body");
  html.appendChild(body);
  doc.documentElement = html;
  doc.body = body;
  return doc;
}

function novoStorage(inicial) {
  const mapa = new Map(Object.entries(inicial || {}));
  return {
    getItem: (k) => (mapa.has(k) ? mapa.get(k) : null),
    setItem: (k, v) => mapa.set(k, String(v)),
    removeItem: (k) => mapa.delete(k),
  };
}

// Mesma estrutura de ganchos do partial: botão e painel como filhos do
// body (o script os move para fora), controles com os data-a11y-*.
// opcoes.artigo = "longo" monta um <main> com <article> filho direto de
// texto longo (página de conteúdo); sem ele, o <main> fica vazio, como
// nas páginas de ferramenta, e o modo de leitura não aparece.
const TEXTO_ARTIGO = "O IPCA subiu 0,36 por cento em novembro e acumula " +
  "4,82 por cento em doze meses. A meta de inflação para 2026 é de 3 " +
  "por cento, com teto de 4,50 por cento, e o Banco Central usa a taxa " +
  "Selic para trazer a inflação de volta ao centro da meta. Quem tem " +
  "contrato corrigido pelo IPCA sente a alta no reajuste anual do " +
  "aluguel, da mensalidade e do plano de saúde. A série histórica " +
  "completa, com a tabela de valores mês a mês desde 2015, fica na " +
  "página do indicador, com a fonte e a data de cada coleta. O gráfico " +
  "incorporado mostra a variação mensal e o acumulado em doze meses. " +
  "Este parágrafo existe para a bancada ter um artigo de verdade, com " +
  "mais de seiscentos caracteres de texto corrido, como as notícias e " +
  "as páginas de indicador do site têm.";
function montaPagina(doc, cfg) {
  cfg = cfg || {};
  const h = (tag, attrs, filhos) => new El(doc, tag, attrs, filhos);
  const botao = h("button", { "data-a11y-botao": "", hidden: "", "aria-expanded": "false" });
  const fechar = h("button", { "data-a11y-fechar": "" });
  const topo = h("div", {}, [h("h2", {}), fechar]);
  const perfis = {};
  for (const n of ["baixa-visao", "daltonismo", "tdah", "leitura"]) {
    perfis[n] = h("button", { "data-a11y-perfil": n, "aria-pressed": "false" });
  }
  const grupoPerfis = h("div", {}, Object.values(perfis));
  const passos = {};
  const valores = {};
  const grupos = [];
  for (const campo of ["fonte", "letras", "palavras", "linhas", "zoom"]) {
    passos[campo + ":-1"] = h("button", { "data-a11y-passo": campo + ":-1" });
    passos[campo + ":1"] = h("button", { "data-a11y-passo": campo + ":1" });
    valores[campo] = h("output", { "data-a11y-valor": campo });
    grupos.push(h("div", {}, [passos[campo + ":-1"], valores[campo], passos[campo + ":1"]]));
  }
  const opcoes1 = {};
  for (const n of ["dislexia", "contraste", "cinza", "saturacao", "inverter"]) {
    opcoes1[n] = h("button", { "data-a11y-opcao": n, "aria-pressed": "false" });
  }
  // Fase 2: grupo de leitura e navegação.
  const opcoes2 = {};
  for (const n of ["modoleitura", "cursor", "guia", "foco"]) {
    opcoes2[n] = h("button", { "data-a11y-opcao": n, "aria-pressed": "false" });
  }
  const leituraLinha = h("div", { "data-a11y-leitura-linha": "" }, [opcoes2.modoleitura]);
  const lerRotulo = h("span", { "data-a11y-ler-rotulo": "" });
  lerRotulo._texto = "Ouvir esta página";
  const ler = h("button", { "data-a11y-ler": "", "data-a11y-ler-parar": "Parar a leitura", "aria-pressed": "false" }, [lerRotulo]);
  const lerLinha = h("div", { "data-a11y-ler-linha": "" }, [ler, h("p", {})]);
  const grupo2 = h("div", {}, [leituraLinha, lerLinha, grupos[4],
    opcoes2.cursor, opcoes2.guia, opcoes2.foco]);
  const opcoes = Object.assign({}, opcoes1, opcoes2);
  // Fase 4: grupo de teclado e face, antes do restaurar (que segue o
  // último focável do painel). A explicação da face nasce oculta, com
  // os botões de confirmar e cancelar dentro dela.
  const teclado = h("button", { "data-a11y-teclado": "", "aria-pressed": "false" });
  const face = h("button", { "data-a11y-face": "", "aria-pressed": "false" });
  const faceConfirmar = h("button", { "data-a11y-face-confirmar": "" });
  const faceCancelar = h("button", { "data-a11y-face-cancelar": "" });
  const faceExplica = h("div", { "data-a11y-face-explica": "", hidden: "" },
    [h("p", {}), faceConfirmar, faceCancelar]);
  const faceMsg = h("p", { "data-a11y-face-msg": "", hidden: "" });
  const grupo4 = h("div", {}, [teclado, face, faceExplica, faceMsg]);
  const restaurar = h("button", { "data-a11y-restaurar": "" });
  const painel = h("section", { "data-a11y-painel": "", hidden: "", id: "painel-acessibilidade" },
    [topo, grupoPerfis, ...grupos.slice(0, 4), ...Object.values(opcoes1), grupo2, grupo4, restaurar]);
  const principal = h("main", { id: "conteudo" });
  if (cfg.artigo === "longo") {
    const p = h("p", {});
    p._texto = TEXTO_ARTIGO;
    principal.appendChild(h("article", {}, [p]));
  }
  // Fase 3: campo de texto no conteúdo (alvo do falar e preencher) e o
  // botão de Libras do partial em português.
  const campo = h("input", { type: "text", id: "campo-teste" });
  campo.value = "";
  if (!cfg.semCampo) principal.appendChild(campo);
  // Os campos das calculadoras de verdade: valor em texto com
  // inputmode decimal (formato 10.000,00) e quantidade em number.
  const campoMoeda = h("input",
    { type: "text", inputmode: "decimal", id: "campo-moeda" });
  campoMoeda.value = "";
  const campoNumero = h("input", { type: "number", id: "campo-numero" });
  campoNumero.value = "";
  if (!cfg.semCampo) {
    principal.appendChild(campoMoeda);
    principal.appendChild(campoNumero);
  }
  const libras = h("button", { "data-a11y-libras": "", hidden: "", "aria-pressed": "false" });
  doc.body.appendChild(principal);
  doc.body.appendChild(botao);
  doc.body.appendChild(libras);
  doc.body.appendChild(painel);
  return { botao, painel, fechar, perfis, passos, valores, opcoes, restaurar,
    leituraLinha, lerLinha, ler, lerRotulo, principal, libras, campo,
    campoMoeda, campoNumero,
    teclado, face, faceExplica, faceConfirmar, faceCancelar, faceMsg };
}

const codigo = fs.readFileSync(process.argv[2], "utf8");
function carregaPagina(storage, opcoes) {
  opcoes = opcoes || {};
  const doc = novoDocumento();
  const refs = montaPagina(doc, opcoes);
  const sandbox = { document: doc, localStorage: storage, console };
  sandbox.Event = function (tipo) { this.type = tipo; this.bubbles = false; };
  sandbox.setTimeout = (fn) => { fn(); };
  const voz = { falas: [], canceladas: 0 };
  const janela = {};
  let temJanela = false;
  // Fase 4: relógio e fila de quadros da navegação por face, bombeados
  // à mão pelos cenários (ambiente.agora anda em passos).
  const ambiente = { agora: 0, rafFila: [], rafCancelados: [] };
  if (opcoes.faceAmbiente) {
    janela.addEventListener = function () {};
    janela.innerWidth = 1000;
    janela.innerHeight = 800;
    if (opcoes.faceAmbiente.detector) {
      janela.A11yFaceDetector = opcoes.faceAmbiente.detector;
    }
    temJanela = true;
    sandbox.navigator = {
      mediaDevices: { getUserMedia: opcoes.faceAmbiente.getUserMedia },
    };
    sandbox.performance = { now: () => ambiente.agora };
    sandbox.requestAnimationFrame = (fn) => {
      ambiente.rafFila.push(fn);
      return ambiente.rafFila.length;
    };
    sandbox.cancelAnimationFrame = (id) => { ambiente.rafCancelados.push(id); };
  }
  if (opcoes.voz) {
    sandbox.SpeechSynthesisUtterance = function (texto) {
      this.text = texto; this.lang = ""; this.voice = null;
      this.onend = null; this.onerror = null;
    };
    sandbox.speechSynthesis = {
      speak(f) { voz.falas.push(f); },
      cancel() { voz.canceladas++; },
      getVoices() { return [{ lang: "pt-BR", name: "Voz de teste" }]; },
    };
    janela.addEventListener = function () {};
    temJanela = true;
  }
  // Fase 3, Libras: dublês do VLibras (o Widget registra a criação e o
  // VLibrasWidget.open registra cada abertura da janela do tradutor).
  const chamadas = { widget: 0, abrir: 0 };
  if (opcoes.libras) {
    janela.addEventListener = function () {};
    janela.VLibras = { Widget: function () { chamadas.widget++; } };
    janela.VLibrasWidget = { open() { chamadas.abrir++; } };
    temJanela = true;
  }
  // Fase 3, ditado: dublê do reconhecimento de voz do navegador.
  const reconhecimentos = [];
  if (opcoes.ditado) {
    janela.addEventListener = function () {};
    janela.SpeechRecognition = function () {
      this.lang = "";
      this.iniciou = false;
      this.parou = false;
      this.start = function () {
        this.iniciou = true;
        // Com ditadoErro, o dublê entrega o erro na largada, como o
        // navegador faz quando a permissão do microfone é negada: o
        // script já amarrou o onerror antes de chamar start().
        if (opcoes.ditadoErro && this.onerror) {
          this.onerror({ error: opcoes.ditadoErro });
        }
      };
      this.stop = function () { this.parou = true; };
      reconhecimentos.push(this);
    };
    temJanela = true;
  }
  if (opcoes.janelaVazia) {
    janela.addEventListener = function () {};
    temJanela = true;
  }
  if (temJanela) sandbox.window = janela;
  vm.createContext(sandbox);
  vm.runInContext(codigo, sandbox, { filename: "acessibilidade.js" });
  return { doc, refs, voz, chamadas, reconhecimentos, ambiente };
}

let falhas = 0;
function ok(cond, nome) {
  if (cond) console.log("ok - " + nome);
  else { falhas++; console.error("FALHOU - " + nome); }
}

// ---------- Cenário 1: página limpa, abrir/fechar e foco ----------
{
  const storage = novoStorage();
  const { doc, refs } = carregaPagina(storage);
  const raiz = doc.documentElement;
  ok(refs.botao.hidden === true, "sem DOMContentLoaded o botão segue oculto");
  ok(raiz.style.fontSize === "" && !raiz.hasAttribute("data-a11y-cinza"),
    "sem ajuste salvo, nada é aplicado na carga");
  doc.dispara("DOMContentLoaded");
  ok(refs.botao.parentNode === raiz && refs.painel.parentNode === raiz,
    "botão e painel moram fora do body");
  ok(refs.botao.hidden === false && refs.painel.hidden === true,
    "botão aparece e painel segue fechado");
  ok(refs.valores.fonte.textContent === "100%", "saída da fonte nasce em 100%");

  refs.botao.click();
  ok(refs.painel.hidden === false, "clique no botão abre o painel");
  ok(refs.botao.getAttribute("aria-expanded") === "true", "aria-expanded=true ao abrir");
  ok(doc.activeElement === refs.fechar, "foco vai para o primeiro controle (fechar)");

  refs.restaurar.focus();
  doc.dispara("keydown", { key: "Tab", shiftKey: false });
  ok(doc.activeElement === refs.fechar, "Tab no último controle volta ao primeiro");
  doc.dispara("keydown", { key: "Tab", shiftKey: true });
  ok(doc.activeElement === refs.restaurar, "Shift+Tab no primeiro vai ao último");

  doc.dispara("keydown", { key: "Escape" });
  ok(refs.painel.hidden === true, "Esc fecha o painel");
  ok(doc.activeElement === refs.botao, "Esc devolve o foco ao botão");
  ok(refs.botao.getAttribute("aria-expanded") === "false", "aria-expanded=false ao fechar");
}

// ---------- Cenário 2: ajustes aplicam, persistem e restauram ----------
{
  const storage = novoStorage();
  const { doc, refs } = carregaPagina(storage);
  const raiz = doc.documentElement;
  doc.dispara("DOMContentLoaded");

  refs.passos["fonte:1"].click();
  refs.passos["fonte:1"].click();
  ok(raiz.style.fontSize === "120%", "dois passos de fonte aplicam 120%");
  ok(refs.valores.fonte.textContent === "120%", "saída mostra 120%");
  const salvo = JSON.parse(storage.getItem("acessibilidade"));
  ok(salvo && salvo.fonte === 2, "ajuste persistido no localStorage");

  refs.passos["letras:-1"].click();
  ok(!raiz.hasAttribute("data-a11y-letras"), "passo abaixo do mínimo não aplica nada");
  refs.passos["letras:1"].click();
  ok(raiz.getAttribute("data-a11y-letras") === "1", "espaço entre letras aplica o atributo");

  refs.opcoes.contraste.click();
  ok(raiz.getAttribute("data-a11y-contraste") === "alto", "contraste alto liga pelo botão de opção");
  ok(refs.opcoes.contraste.getAttribute("aria-pressed") === "true", "opção ligada marca aria-pressed");
  refs.opcoes.contraste.click();
  ok(!raiz.hasAttribute("data-a11y-contraste"), "segundo clique desliga o contraste");

  refs.perfis["baixa-visao"].click();
  ok(raiz.style.fontSize === "130%", "perfil baixa visão aplica fonte de 130%");
  ok(raiz.getAttribute("data-a11y-contraste") === "alto", "perfil baixa visão liga o contraste");
  ok(refs.perfis["baixa-visao"].getAttribute("aria-pressed") === "true", "perfil ativo fica pressionado");
  ok(refs.perfis.tdah.getAttribute("aria-pressed") === "false", "demais perfis seguem soltos");

  refs.passos["fonte:-1"].click();
  ok(refs.perfis["baixa-visao"].getAttribute("aria-pressed") === "false",
    "mexer num ajuste desfaz o perfil");

  refs.restaurar.click();
  ok(raiz.style.fontSize === "" && !raiz.hasAttribute("data-a11y-contraste")
    && !raiz.hasAttribute("data-a11y-letras"), "restaurar limpa todos os ajustes");
  ok(storage.getItem("acessibilidade") === null, "restaurar apaga o salvo");
  ok(refs.valores.fonte.textContent === "100%", "saída volta a 100% ao restaurar");
}

// ---------- Cenário 3: salvo de visita anterior aplica na carga ----------
{
  const storage = novoStorage({
    acessibilidade: JSON.stringify({ fonte: 2, cinza: true, linhas: 3 }),
  });
  const { doc, refs } = carregaPagina(storage);
  const raiz = doc.documentElement;
  ok(raiz.style.fontSize === "120%", "fonte salva aplica já na carga, antes do DOMContentLoaded");
  ok(raiz.getAttribute("data-a11y-cinza") === "true", "escala de cinza salva aplica na carga");
  ok(raiz.getAttribute("data-a11y-linhas") === "3", "altura de linha salva aplica na carga");
  doc.dispara("DOMContentLoaded");
  ok(refs.valores.fonte.textContent === "120%", "painel abre mostrando o valor salvo");
  ok(refs.opcoes.cinza.getAttribute("aria-pressed") === "true", "opção salva já nasce pressionada");
}

// ---------- Cenário 4: dado salvo inválido não quebra a página ----------
{
  const storage = novoStorage({ acessibilidade: "{quebrado" });
  const { doc } = carregaPagina(storage);
  ok(doc.documentElement.style.fontSize === "", "JSON inválido cai no padrão sem erro");
  doc.dispara("DOMContentLoaded");
  ok(true, "DOMContentLoaded completa mesmo com dado inválido");
}

// ---------- Cenário 5 (fase 2): zoom, cursor, guia e foco ----------
{
  const storage = novoStorage();
  const { doc, refs } = carregaPagina(storage);
  const raiz = doc.documentElement;
  doc.dispara("DOMContentLoaded");

  refs.passos["zoom:1"].click();
  refs.passos["zoom:1"].click();
  ok(raiz.getAttribute("data-a11y-zoom") === "2", "dois passos de zoom aplicam o atributo");
  ok(refs.valores.zoom.textContent === "120%", "saída do zoom mostra 120%");
  ok(JSON.parse(storage.getItem("acessibilidade")).zoom === 2, "zoom persistido");
  refs.passos["zoom:-1"].click();
  ok(raiz.getAttribute("data-a11y-zoom") === "1", "passo para trás reduz o zoom");
  ok(refs.valores.zoom.textContent === "110%", "saída do zoom mostra 110%");

  refs.opcoes.cursor.click();
  ok(raiz.getAttribute("data-a11y-cursor") === "grande", "cursor grande liga pelo botão");
  ok(refs.opcoes.cursor.getAttribute("aria-pressed") === "true", "cursor marcado como ligado");
  refs.opcoes.foco.click();
  ok(raiz.getAttribute("data-a11y-foco") === "forte", "foco reforçado liga pelo botão");

  const guia = raiz.children.find((f) => f.getAttribute("class") === "a11y-guia");
  ok(!!guia, "guia de leitura é criada fora do body");
  ok(guia.hidden === true, "guia nasce oculta");
  refs.opcoes.guia.click();
  ok(raiz.getAttribute("data-a11y-guia") === "true", "guia liga pelo botão");
  doc.dispara("mousemove", { clientY: 120 });
  ok(guia.hidden === false, "guia aparece quando o mouse se mexe");
  ok(guia.style.top === "101px", "guia acompanha a altura do mouse");
  refs.opcoes.guia.click();
  ok(!raiz.hasAttribute("data-a11y-guia"), "segundo clique desliga a guia");
  ok(guia.hidden === true, "guia some ao desligar, sem esperar o mouse");

  refs.restaurar.click();
  ok(!raiz.hasAttribute("data-a11y-zoom") && !raiz.hasAttribute("data-a11y-cursor")
    && !raiz.hasAttribute("data-a11y-guia") && !raiz.hasAttribute("data-a11y-foco"),
    "restaurar limpa também os ajustes da fase 2");
  ok(storage.getItem("acessibilidade") === null, "restaurar apaga o salvo da fase 2");
  ok(refs.valores.zoom.textContent === "100%", "saída do zoom volta a 100%");
}

// ---------- Cenário 6 (fase 2): modo de leitura só onde há artigo ----------
{
  const storage = novoStorage();
  const sem = carregaPagina(storage);
  sem.doc.dispara("DOMContentLoaded");
  ok(sem.refs.leituraLinha.hidden === true,
    "sem artigo no <main>, a linha do modo de leitura some");

  const com = carregaPagina(novoStorage(), { artigo: "longo" });
  const raiz = com.doc.documentElement;
  com.doc.dispara("DOMContentLoaded");
  ok(com.refs.leituraLinha.hidden === false,
    "com artigo longo, a linha do modo de leitura aparece");
  com.refs.opcoes.modoleitura.click();
  ok(raiz.getAttribute("data-a11y-leitura") === "true", "modo de leitura liga pelo botão");
  ok(com.refs.opcoes.modoleitura.getAttribute("aria-pressed") === "true",
    "modo de leitura marcado como ligado");
  com.refs.opcoes.modoleitura.click();
  ok(!raiz.hasAttribute("data-a11y-leitura"), "segundo clique sai do modo de leitura");
  com.refs.opcoes.modoleitura.click();
  com.refs.restaurar.click();
  ok(!raiz.hasAttribute("data-a11y-leitura"), "restaurar também sai do modo de leitura");
}

// ---------- Cenário 7 (fase 2): leitor da página com a voz do navegador ----------
{
  const sem = carregaPagina(novoStorage(), { artigo: "longo" });
  sem.doc.dispara("DOMContentLoaded");
  ok(sem.refs.lerLinha.hidden === true,
    "sem speechSynthesis no navegador, a linha do leitor some");

  const { doc, refs, voz } = carregaPagina(novoStorage(),
    { artigo: "longo", voz: true });
  doc.dispara("DOMContentLoaded");
  ok(refs.lerLinha.hidden === false, "com speechSynthesis, a linha do leitor aparece");
  refs.ler.click();
  ok(voz.falas.length >= 1, "clique no leitor enfileira falas");
  ok(voz.falas[0].lang === "pt-BR", "fala sai em pt-BR");
  ok(voz.falas[0].voice && voz.falas[0].voice.lang === "pt-BR",
    "voz pt-BR da lista do navegador é a escolhida");
  ok(voz.falas.map((f) => f.text).join(" ").includes("IPCA subiu"),
    "o que se lê é o texto do conteúdo principal");
  ok(voz.falas.every((f) => f.text.length <= 200), "falas são trechos curtos");
  ok(refs.ler.getAttribute("aria-pressed") === "true", "lendo, o botão fica pressionado");
  ok(refs.lerRotulo.textContent === "Parar a leitura", "lendo, o rótulo vira parar");
  refs.ler.click();
  ok(voz.canceladas === 1, "segundo clique cancela a leitura");
  ok(refs.ler.getAttribute("aria-pressed") === "false", "ao parar, o botão solta");
  ok(refs.lerRotulo.textContent === "Ouvir esta página", "ao parar, o rótulo volta");

  refs.ler.click();
  const ultima = voz.falas[voz.falas.length - 1];
  ultima.onend();
  ok(refs.ler.getAttribute("aria-pressed") === "false",
    "fim natural da última fala solta o botão");
  ok(refs.lerRotulo.textContent === "Ouvir esta página",
    "fim natural da leitura restaura o rótulo");
}

// ---------- Cenário 8 (fase 3): Libras só carrega no clique ----------
{
  const { doc, refs, chamadas } = carregaPagina(novoStorage(), { libras: true });
  const raiz = doc.documentElement;
  doc.dispara("DOMContentLoaded");
  ok(refs.libras.parentNode === raiz && refs.libras.hidden === false,
    "botão de Libras mora fora do body e aparece");
  ok(refs.libras.getAttribute("aria-pressed") === "false",
    "botão de Libras nasce solto");
  const scriptsVlibras = () => doc.querySelectorAll("script")
    .filter((s) => (s.src || "").includes("vlibras.gov.br"));
  ok(scriptsVlibras().length === 0,
    "nenhum script do VLibras antes do clique");

  refs.libras.click();
  ok(scriptsVlibras().length === 1, "o clique busca o script do VLibras");
  ok(scriptsVlibras()[0].src === "https://vlibras.gov.br/app/vlibras-plugin.js",
    "o script é o oficial do VLibras");
  ok(refs.libras.getAttribute("data-a11y-carregando") === "true",
    "carregando, o botão marca o estado");
  ok(chamadas.abrir === 0, "tradutor ainda fechado antes do load");

  scriptsVlibras()[0].dispara("load");
  ok(chamadas.widget === 1, "o Widget do VLibras é criado no load");
  ok(chamadas.abrir === 1, "a janela do tradutor abre depois do load");
  ok(refs.libras.getAttribute("aria-pressed") === "true",
    "aberto, o botão fica pressionado");
  ok(!refs.libras.hasAttribute("data-a11y-carregando"),
    "aberto, some a marca de carregando");

  // A raiz do aplicativo aparece (o widget a cria); fechar e reabrir
  // pelo botão do site alterna o data-active dela.
  const raizApp = new El(doc, "div", { id: "vlibras-app-root", "data-active": "true" });
  doc.body.appendChild(raizApp);
  refs.libras.click();
  ok(raizApp.getAttribute("data-active") === "false",
    "segundo clique fecha o tradutor");
  ok(refs.libras.getAttribute("aria-pressed") === "false",
    "fechado, o botão solta");
  refs.libras.click();
  ok(chamadas.abrir === 2, "terceiro clique reabre pelo open do widget");
  ok(refs.libras.getAttribute("aria-pressed") === "true",
    "reaberto, o botão pressiona de novo");
  ok(scriptsVlibras().length === 1, "o script nunca é buscado duas vezes");
}

// ---------- Cenário 8b (fase 3): sem window, o clique não quebra ----------
{
  const { doc, refs } = carregaPagina(novoStorage());
  doc.dispara("DOMContentLoaded");
  refs.libras.click();
  ok(doc.querySelectorAll("script").length === 0,
    "sem window, nenhum script é criado no clique");
  ok(refs.libras.getAttribute("aria-pressed") === "false",
    "sem window, o botão segue solto e a página não quebra");
  ok(doc.querySelector("[data-a11y-microfone]") === null,
    "sem window, o microfone do ditado nem é criado");
}

// ---------- Cenário 9 (fase 3): falar e preencher com dublê de voz ----------
{
  const { doc, refs, reconhecimentos } = carregaPagina(novoStorage(),
    { ditado: true });
  doc.dispara("DOMContentLoaded");
  const mic = doc.querySelector("[data-a11y-microfone]");
  ok(!!mic, "com reconhecimento de voz, o microfone é criado");
  ok(mic.hidden === true, "microfone nasce oculto, sem campo focado");

  doc.dispara("focusin", { target: refs.campo });
  ok(mic.hidden === false, "campo focado, o microfone aparece junto dele");

  let entradas = 0;
  refs.campo.addEventListener("input", () => { entradas++; });
  mic.click();
  ok(reconhecimentos.length === 1, "o clique cria o reconhecimento");
  const rec = reconhecimentos[0];
  ok(rec.lang === "pt-BR", "reconhecimento configurado em pt-BR");
  ok(rec.iniciou === true, "reconhecimento começa a ouvir");
  ok(mic.getAttribute("aria-pressed") === "true"
    && mic.getAttribute("data-ouvindo") === "true",
    "ouvindo, o microfone marca o estado visual");

  rec.onresult({ resultIndex: 0, results: [[{ transcript: "mil e duzentos" }]] });
  ok(refs.campo.value === "mil e duzentos", "o ditado preenche o campo");
  ok(entradas >= 1, "o preenchimento dispara o evento de input");
  rec.onresult({ resultIndex: 0, results: [[{ transcript: "reais" }]] });
  ok(refs.campo.value === "mil e duzentos reais",
    "ditado seguinte entra depois do texto que já havia");

  mic.click();
  ok(rec.parou === true, "segundo clique para de ouvir");
  ok(mic.getAttribute("aria-pressed") === "false"
    && !mic.hasAttribute("data-ouvindo"),
    "ao parar, o microfone desmarca o estado");

  doc.dispara("focusin", { target: refs.botao });
  ok(mic.hidden === true, "foco fora de campo de texto esconde o microfone");
}

// ---------- Cenário 9b (fase 3): sem reconhecimento, nada aparece ----------
{
  const { doc, refs } = carregaPagina(novoStorage(), { janelaVazia: true });
  doc.dispara("DOMContentLoaded");
  doc.dispara("focusin", { target: refs.campo });
  ok(doc.querySelector("[data-a11y-microfone]") === null,
    "navegador sem reconhecimento de voz não ganha microfone");
}

// ---------- Cenário 9c (fase 3): ditado nas calculadoras vira número ------
// O defeito que o Leandro apontou em 30/12/2026: o reconhecimento
// devolve o valor por extenso e os campos das calculadoras só leem
// dígitos no formato do site, então o ditado não preenchia nada de
// utilizável. numeroBRabaixo é o leitor das próprias calculadoras
// (docs/comparador-renda-fixa.js), copiado para a prova de ida e
// volta: o que o ditado escreve, a calculadora lê.
function numeroBRdoSite(texto) {
  const limpo = String(texto || "").trim().replace(/[^\d.,]/g, "");
  if (!limpo || !/^[\d.,]{1,16}$/.test(limpo)) return NaN;
  let t = limpo;
  if (t.indexOf(",") >= 0) t = t.replace(/\./g, "").replace(",", ".");
  const v = parseFloat(t);
  return isNaN(v) ? NaN : v;
}
{
  const { doc, refs, reconhecimentos } = carregaPagina(novoStorage(),
    { ditado: true });
  doc.dispara("DOMContentLoaded");
  const mic = doc.querySelector("[data-a11y-microfone]");
  const msg = doc.querySelector("[data-a11y-ditado-msg]");
  ok(!!msg && msg.hidden === true, "o aviso do ditado nasce criado e oculto");

  function dita(campo, texto) {
    doc.dispara("focusin", { target: campo });
    mic.click();
    const rec = reconhecimentos[reconhecimentos.length - 1];
    rec.onresult({ resultIndex: 0, results: [[{ transcript: texto }]] });
    rec.onend();
  }

  dita(refs.campoMoeda, "dez mil duzentos e cinquenta");
  ok(refs.campoMoeda.value === "10.250,00",
    "extenso ditado vira o formato do campo de valor");
  ok(numeroBRdoSite(refs.campoMoeda.value) === 10250,
    "o leitor da calculadora lê de volta o valor ditado");

  dita(refs.campoNumero, "trezentos e sessenta e cinco");
  ok(refs.campoNumero.value === "365",
    "campo number recebe o inteiro ditado por extenso");

  dita(refs.campoMoeda, "dois vírgula cinco");
  ok(refs.campoMoeda.value === "2,50"
    && numeroBRdoSite(refs.campoMoeda.value) === 2.5,
    "vírgula ditada vira a parte decimal, substituindo o valor anterior");

  dita(refs.campoMoeda, "dez reais e cinquenta centavos");
  ok(refs.campoMoeda.value === "10,50",
    "reais e centavos ditados viram um valor só");

  dita(refs.campoMoeda, "casa grande");
  ok(refs.campoMoeda.value === "10,50",
    "ditado que não é número não mexe no campo");
  ok(msg.hidden === false
    && msg.textContent.indexOf("não virou número") >= 0,
    "e o aviso explica que não virou número");
}

// ---------- Cenário 9d (fase 3): erro do ditado ganha aviso visível --------
// Antes o onerror só desmarcava o botão: permissão negada parecia
// botão morto. Agora cada erro mostra o que houve.
{
  const { doc, refs } = carregaPagina(novoStorage(),
    { ditado: true, ditadoErro: "not-allowed" });
  doc.dispara("DOMContentLoaded");
  const mic = doc.querySelector("[data-a11y-microfone]");
  const msg = doc.querySelector("[data-a11y-ditado-msg]");
  doc.dispara("focusin", { target: refs.campo });
  mic.click();
  ok(msg.hidden === false
    && msg.textContent.indexOf("bloqueado") >= 0,
    "permissão negada mostra o aviso de microfone bloqueado");
  ok(mic.getAttribute("aria-pressed") === "false"
    && !mic.hasAttribute("data-ouvindo"),
    "com o erro, o botão volta ao estado parado");
}

// ---------- Cenário 10 (fase 4): teclado virtual digita no campo ----------
{
  const { doc, refs } = carregaPagina(novoStorage());
  doc.dispara("DOMContentLoaded");
  const teclado = doc.querySelector("[data-a11y-teclado-el]");
  ok(!!teclado, "teclado virtual é criado fora do body");
  ok(teclado.hidden === true, "teclado nasce fechado");
  refs.botao.click();
  refs.teclado.click();
  ok(teclado.hidden === false, "botão do painel abre o teclado");
  ok(refs.painel.hidden === true, "ao abrir o teclado, o painel fecha");
  ok(refs.teclado.getAttribute("aria-pressed") === "true",
    "teclado aberto marca o botão do painel");
  ok(doc.activeElement === refs.campo,
    "sem campo focado, o primeiro campo da página ganha o foco");
  const teclas = teclado.querySelectorAll("button");
  const tecla = (rotulo) => teclas.find((t) => t.textContent === rotulo);
  const especial = (nome) =>
    teclas.find((t) => t.getAttribute("data-especial") === nome);
  let entradas = 0;
  refs.campo.addEventListener("input", () => { entradas++; });
  tecla("1").click();
  tecla("a").click();
  ok(refs.campo.value === "1a", "teclas digitam no campo focado");
  ok(entradas >= 2, "cada tecla dispara o evento de input");
  const shift = especial("shift");
  shift.click();
  ok(shift.getAttribute("aria-pressed") === "true", "shift marca maiúsculas");
  tecla("b").click();
  ok(refs.campo.value === "1aB", "com shift, a letra entra maiúscula");
  shift.click();
  especial("apagar").click();
  ok(refs.campo.value === "1a", "apagar tira o último caractere");
  let enter = 0;
  refs.campo.addEventListener("keydown", () => { enter++; });
  especial("enter").click();
  ok(enter === 1, "enter do teclado dispara o keydown no campo");
  especial("fechar").click();
  ok(teclado.hidden === true, "a tecla de fechar fecha o teclado");
  ok(refs.teclado.getAttribute("aria-pressed") === "false",
    "teclado fechado solta o botão do painel");
}

// ---------- Cenário 10b (fase 4): teclado sem campo na página ----------
{
  const { doc, refs } = carregaPagina(novoStorage(), { semCampo: true });
  doc.dispara("DOMContentLoaded");
  refs.botao.click();
  refs.teclado.click();
  const teclado = doc.querySelector("[data-a11y-teclado-el]");
  ok(teclado.hidden === false, "sem campo, o teclado abre mesmo assim");
  const dica = doc.querySelector(".a11y-teclado-dica");
  ok(dica && dica.hidden === false,
    "sem campo na página, o teclado mostra a dica de tocar num campo");
}

// ---------- Cenário 11 (fase 4): face sem acesso à câmera ----------
{
  const { doc, refs } = carregaPagina(novoStorage(), { janelaVazia: true });
  doc.dispara("DOMContentLoaded");
  refs.botao.click();
  refs.face.click();
  ok(refs.faceExplica.hidden === false,
    "o clique na face mostra a explicação antes de qualquer câmera");
  refs.faceConfirmar.click();
  ok(refs.faceMsg.hidden === false && refs.faceMsg.textContent.length > 0,
    "sem getUserMedia, a mensagem explica e o recurso fica desligado");
  ok(refs.face.getAttribute("aria-pressed") === "false",
    "sem câmera, o botão da face segue solto");
  const barra = doc.querySelector("[data-a11y-face-barra]");
  ok(barra && barra.hidden === true, "sem câmera, a barra da face não aparece");
}

// ---------- Cenas assíncronas da fase 4 ----------
const flush = () => new Promise((r) => setTimeout(r, 0));
function bombeia(ambiente, vezes, passo) {
  for (let i = 0; i < vezes; i++) {
    ambiente.agora += passo;
    const fila = ambiente.rafFila.splice(0);
    for (const fn of fila) fn(ambiente.agora);
  }
}
function novaCamera() {
  const trilha = { paradas: 0, stop() { this.paradas++; } };
  const stream = { getTracks: () => [trilha] };
  return { trilha, stream };
}

async function cenarioFaceNegada() {
  const { doc, refs } = carregaPagina(novoStorage(), {
    faceAmbiente: { getUserMedia: () => Promise.reject(new Error("negado")) },
  });
  doc.dispara("DOMContentLoaded");
  refs.faceConfirmar.click();
  await flush();
  await flush();
  ok(refs.faceMsg.hidden === false
    && refs.faceMsg.textContent.includes("câmera"),
    "permissão negada mostra a mensagem de câmera");
  ok(refs.face.getAttribute("aria-pressed") === "false",
    "permissão negada, o botão da face segue solto");
  const barra = doc.querySelector("[data-a11y-face-barra]");
  ok(barra && barra.hidden === true, "permissão negada, a barra não aparece");
}

async function cenarioFaceComDubles() {
  const { trilha, stream } = novaCamera();
  const detector = { detectar: () => ({ x: 0.5, y: 0.5, piscada: false }) };
  const { doc, refs, ambiente } = carregaPagina(novoStorage(), {
    faceAmbiente: { detector, getUserMedia: () => Promise.resolve(stream) },
  });
  doc.dispara("DOMContentLoaded");
  const alvo = new El(doc, "button", {});
  let cliques = 0;
  alvo.addEventListener("click", () => { cliques++; });
  doc.body.appendChild(alvo);
  doc.registraAlvo(alvo, { left: 460, top: 360, right: 540, bottom: 440 });
  refs.faceConfirmar.click();
  await flush();
  await flush();
  const barra = doc.querySelector("[data-a11y-face-barra]");
  ok(barra && barra.hidden === false,
    "com câmera e detector, a barra da face aparece");
  ok(refs.face.getAttribute("aria-pressed") === "true",
    "face ligada marca o botão do painel");
  const indicador = doc.querySelector(".a11y-face-indicador");
  bombeia(ambiente, 5, 100);
  ok(indicador.hidden === false, "o indicador aparece com o rosto detectado");
  ok(indicador.style.left === "500px" && indicador.style.top === "400px",
    "o indicador vai para o centro da tela (1000x800 da bancada)");
  bombeia(ambiente, 8, 100);
  ok(cliques === 1, "dwell de 1,2s sobre o alvo clica nele uma vez");
  bombeia(ambiente, 5, 100);
  ok(cliques === 1, "depois do clique, o dwell não repete em seguida");
  doc.querySelector("[data-a11y-face-parar]").click();
  ok(trilha.paradas === 1, "desligar libera a câmera (stop na trilha)");
  ok(barra.hidden === true && indicador.hidden === true,
    "desligar esconde a barra e o indicador");
  ok(refs.face.getAttribute("aria-pressed") === "false",
    "desligada, o botão da face solta");
  bombeia(ambiente, 3, 100);
  ok(cliques === 1, "com a face desligada, o laço para de rodar");
}

async function cenarioFechaPainelDesligaFace() {
  const { trilha, stream } = novaCamera();
  const detector = { detectar: () => null };
  const { doc, refs } = carregaPagina(novoStorage(), {
    faceAmbiente: { detector, getUserMedia: () => Promise.resolve(stream) },
  });
  doc.dispara("DOMContentLoaded");
  refs.faceConfirmar.click();
  await flush();
  await flush();
  ok(refs.face.getAttribute("aria-pressed") === "true",
    "face ligada para o teste de fechar o painel");
  refs.botao.click();
  ok(refs.painel.hidden === false, "o painel abre com a face ligada");
  refs.fechar.click();
  ok(refs.painel.hidden === true, "o botão de fechar fecha o painel");
  ok(trilha.paradas === 1,
    "fechar o painel desliga a face e libera a câmera");
  ok(refs.face.getAttribute("aria-pressed") === "false",
    "fechar o painel solta o botão da face");
}

async function cenarioRestaurarDesligaFase4() {
  const { trilha, stream } = novaCamera();
  const detector = { detectar: () => null };
  const { doc, refs } = carregaPagina(novoStorage(), {
    faceAmbiente: { detector, getUserMedia: () => Promise.resolve(stream) },
  });
  doc.dispara("DOMContentLoaded");
  refs.botao.click();
  refs.teclado.click();
  const teclado = doc.querySelector("[data-a11y-teclado-el]");
  ok(teclado.hidden === false, "teclado aberto para o teste do restaurar");
  refs.faceConfirmar.click();
  await flush();
  await flush();
  ok(refs.face.getAttribute("aria-pressed") === "true",
    "face ligada para o teste do restaurar");
  refs.restaurar.click();
  ok(trilha.paradas === 1, "restaurar desliga a face e libera a câmera");
  ok(teclado.hidden === true, "restaurar fecha o teclado virtual");
  ok(refs.teclado.getAttribute("aria-pressed") === "false",
    "restaurar solta o botão do teclado");
}

Promise.resolve()
  .then(() => cenarioFaceNegada())
  .then(() => cenarioFaceComDubles())
  .then(() => cenarioFechaPainelDesligaFace())
  .then(() => cenarioRestaurarDesligaFase4())
  .catch((e) => {
    falhas++;
    console.error("FALHOU - exceção nas cenas da fase 4: "
      + (e && e.stack ? e.stack : e));
  })
  .then(() => {
    if (falhas) {
      console.error(falhas + " cenário(s) falharam");
      process.exit(1);
    }
    console.log("bancada do painel: todos os cenários passaram");
  });
