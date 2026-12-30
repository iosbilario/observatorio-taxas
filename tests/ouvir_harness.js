// Bancada executável do cartão "Ouvir esta notícia".
//
// Uso: node tests/ouvir_harness.js <caminho-do-ouvir.js>
//
// Monta o cartão com o player no padrão AudioPlayer do Refy (botão de
// tocar e pausar, linha do tempo, saltos de 15 segundos) e com a pílula
// única de velocidade e o menu suspenso, num DOM mínimo, carrega o
// docs/ouvir.js de verdade e exercita o comportamento: tocar e pausar
// trocam o ícone e o aria-pressed, o timeupdate move a linha e o tempo
// decorrido, arrastar a linha busca o ponto, os saltos andam 15
// segundos e travam nas pontas, o fim da narração devolve o botão ao
// estado de tocar e os metadados refinam o total. Da velocidade: tocar
// na pílula abre o menu, escolher 1,5× ou 2× no menu tem que mudar o
// playbackRate do elemento de áudio, trocar o rótulo da pílula e fechar
// o menu; tocar fora do cartão ou apertar Escape também fecha. E a taxa
// tem que SOBREVIVER ao começo da reprodução.
//
// O passo darPlayComoNoSafari() reproduz o comportamento do WebKit do
// iPhone com preload="none": o motor de mídia é criado na hora do play
// e começa em 1x, descartando o playbackRate gravado antes da carga.
// Foi esse o defeito visto em produção depois do PR #187: o controle
// era um <select> e o script só aplicava a taxa no evento change, sem
// reaplicar quando a reprodução começava, então a narração seguia em
// 1x. A bancada com o markup e o script antigos falhava no cenário do
// play; esta versão trava o comportamento corrigido.
"use strict";
const fs = require("fs");
const vm = require("vm");

function analisarSeletor(sel) {
  const m = /^([a-zA-Z]+)?(\.[\w-]+)?(\[([\w-]+)(="([^"]*)")?\])?$/.exec(sel);
  if (!m) throw new Error("seletor não suportado na bancada: " + sel);
  return {
    tag: m[1] ? m[1].toUpperCase() : null,
    classe: m[2] ? m[2].slice(1) : null,
    attr: m[4] || null,
    attrValor: m[6],
  };
}

class El {
  constructor(tag, attrs, filhos) {
    this.tagName = tag.toUpperCase();
    this.attrs = {};
    this.children = [];
    this.parent = null;
    this.listeners = {};
    this._classes = new Set();
    this.playbackRate = 1;
    this.defaultPlaybackRate = 1;
    this.value = undefined;
    const self = this;
    this.classList = {
      add: (c) => self._classes.add(c),
      remove: (c) => self._classes.delete(c),
      contains: (c) => self._classes.has(c),
      toggle: (c, forcar) => {
        const alvo = forcar === undefined ? !self._classes.has(c) : !!forcar;
        if (alvo) self._classes.add(c); else self._classes.delete(c);
        return alvo;
      },
    };
    if (attrs) for (const k of Object.keys(attrs)) this.setAttribute(k, attrs[k]);
    if (filhos) filhos.forEach((f) => this.appendChild(f));
  }
  appendChild(f) { f.parent = this; this.children.push(f); return f; }
  setAttribute(nome, valor) {
    if (nome === "class") {
      this._classes = new Set(String(valor).split(/\s+/).filter(Boolean));
    } else {
      this.attrs[nome] = String(valor);
    }
    if (nome === "value") this.value = String(valor);
  }
  getAttribute(nome) {
    if (nome === "class") return this._classes.size ? [...this._classes].join(" ") : null;
    return nome in this.attrs ? this.attrs[nome] : null;
  }
  removeAttribute(nome) {
    if (nome === "class") this._classes = new Set();
    delete this.attrs[nome];
  }
  addEventListener(tipo, fn) {
    (this.listeners[tipo] = this.listeners[tipo] || []).push(fn);
  }
  dispatchEvent(tipo) {
    (this.listeners[tipo] || []).slice().forEach((fn) => fn({ type: tipo, target: this }));
  }
  matches(sel) {
    const p = analisarSeletor(sel);
    if (p.tag && this.tagName !== p.tag) return false;
    if (p.classe && !this._classes.has(p.classe)) return false;
    if (p.attr) {
      const v = this.getAttribute(p.attr);
      if (v === null) return false;
      if (p.attrValor !== undefined && v !== p.attrValor) return false;
    }
    return true;
  }
  closest(sel) {
    let el = this;
    while (el) { if (el.matches(sel)) return el; el = el.parent; }
    return null;
  }
  contains(alvo) {
    let el = alvo;
    while (el) { if (el === this) return true; el = el.parent; }
    return false;
  }
  get hidden() { return "hidden" in this.attrs; }
  set hidden(v) { if (v) this.attrs.hidden = ""; else delete this.attrs.hidden; }
  focus() {}
  querySelectorAll(sel) {
    const achados = [];
    const andar = (el) => el.children.forEach((f) => { if (f.matches(sel)) achados.push(f); andar(f); });
    andar(this);
    return achados;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

// Espelha o cartão que scripts/build_noticias.py gera para uma notícia
// com áudio: os testes estáticos de tests/test_noticias.py conferem o
// HTML gerado; aqui o que se confere é o comportamento do script.
function montarCartao() {
  const taxas = [["0.5", "0,5×"], ["0.75", "0,75×"], ["1", "1×"],
    ["1.25", "1,25×"], ["1.5", "1,5×"], ["1.75", "1,75×"], ["2", "2×"]];
  const opcoes = taxas.map(([t, rotulo]) => {
    const b = new El("button", {
      type: "button",
      role: "option",
      "data-ouvir-taxa": t,
      "aria-selected": t === "1" ? "true" : "false",
    });
    b.textContent = rotulo;
    return b;
  });
  const botao = new El("button", {
    type: "button",
    class: "velocidade-botao",
    "data-ouvir-botao": "",
    "aria-haspopup": "listbox",
    "aria-expanded": "false",
    "aria-label": "Velocidade da narração: 1×",
  });
  botao.textContent = "1×";
  const menu = new El("div", {
    class: "velocidade-menu",
    role: "listbox",
    "aria-label": "Velocidade da narração",
    hidden: "",
  }, opcoes);
  const audio = new El("audio", {
    preload: "none", src: "audio.mp3", "data-ouvir": "slug-teste",
  });
  // Motor de mídia falso: a duração declarada da matéria de teste é
  // 697 segundos ("11:37"), como o max da linha do tempo gerada.
  audio.currentTime = 0;
  audio.duration = 697;
  audio.paused = true;
  audio.ended = false;
  audio.play = function () {
    this.paused = false;
    this.ended = false;
    this.dispatchEvent("play");
    this.dispatchEvent("playing");
  };
  audio.pause = function () {
    this.paused = true;
    this.dispatchEvent("pause");
  };
  const iconePlay = new El("svg", { "data-player-icone-play": "" });
  const iconePausa = new El("svg", { "data-player-icone-pausa": "", hidden: "" });
  const play = new El("button", {
    type: "button", class: "ouvir-botao ouvir-play", "data-player-play": "",
    "aria-label": "Ouvir a narração", "aria-pressed": "false",
  }, [iconePlay, iconePausa]);
  const voltar = new El("button", {
    type: "button", class: "ouvir-botao", "data-player-voltar": "",
    "aria-label": "Voltar 15 segundos",
  });
  const avancar = new El("button", {
    type: "button", class: "ouvir-botao", "data-player-avancar": "",
    "aria-label": "Avançar 15 segundos",
  });
  const decorrido = new El("span", {
    class: "ouvir-tempo", "data-player-decorrido": "", "aria-hidden": "true",
  });
  decorrido.textContent = "0:00";
  const linha = new El("input", {
    type: "range", class: "ouvir-linha", "data-player-linha": "",
    min: "0", max: "697", step: "1", value: "0",
    "aria-label": "Linha do tempo da narração",
    "aria-valuetext": "0:00 de 11:37",
  });
  linha.style = {
    valores: {},
    setProperty: function (nome, valor) { this.valores[nome] = valor; },
  };
  const total = new El("span", {
    class: "ouvir-tempo", "data-player-total": "", "aria-hidden": "true",
  });
  total.textContent = "11:37";
  const topo = new El("div", { class: "ouvir-topo" }, [
    new El("img", { class: "ouvir-capa" }),
    new El("div", { class: "ouvir-textos" }, [
      new El("span", { class: "ouvir-rotulo" }),
      new El("span", { class: "ouvir-descricao" }),
    ]),
    new El("div", { class: "ouvir-velocidade" }, [botao, menu]),
  ]);
  const controles = new El("div", { class: "ouvir-controles" }, [
    voltar, play, avancar, decorrido, linha, total,
  ]);
  const cartao = new El("section", { class: "ouvir" }, [topo, controles, audio]);
  return {
    cartao, audio, botao, menu, opcoes,
    play, voltar, avancar, linha, decorrido, total, iconePlay, iconePausa,
  };
}

function carregarOuvirJs(caminho, raiz) {
  const ouvintes = {};
  const documento = {
    querySelectorAll: (sel) => raiz.querySelectorAll(sel),
    addEventListener: (tipo, fn) => {
      (ouvintes[tipo] = ouvintes[tipo] || []).push(fn);
    },
    dispatchEvent: (tipo, evento) => {
      (ouvintes[tipo] || []).slice().forEach((fn) => fn(evento));
    },
  };
  const caixa = { document: documento, fetch: () => Promise.resolve({}), console };
  vm.createContext(caixa);
  vm.runInContext(fs.readFileSync(caminho, "utf-8"), caixa, { filename: caminho });
  return documento;
}

// O WebKit do iPhone cria o motor de mídia na hora do play e começa em
// 1x: a taxa gravada com o áudio ainda não carregado se perde aqui, a
// menos que o script a reaplique quando a reprodução começa.
function darPlayComoNoSafari(audio) {
  audio.playbackRate = 1;
  audio.dispatchEvent("play");
  audio.dispatchEvent("playing");
}

let falhas = 0;
function cenario(nome, condicao) {
  console.log((condicao ? "OK     " : "FALHOU ") + nome);
  if (!condicao) falhas += 1;
}

const caminho = process.argv[2];
if (!caminho) {
  console.error("uso: node tests/ouvir_harness.js <caminho-do-ouvir.js>");
  process.exit(2);
}

const {
  cartao, audio, botao, menu, opcoes,
  play, voltar, avancar, linha, decorrido, total, iconePlay, iconePausa,
} = montarCartao();
const fora = new El("p");
const raiz = new El("body", {}, [cartao, fora]);
const documento = carregarOuvirJs(caminho, raiz);
const opcao = (t) => opcoes.find((b) => b.getAttribute("data-ouvir-taxa") === t);

cenario("menu começa fechado e a pílula mostra 1×",
  menu.hidden === true && botao.textContent === "1×" &&
  botao.getAttribute("aria-expanded") === "false");

botao.dispatchEvent("click");
cenario("tocar na pílula abre o menu",
  menu.hidden === false && botao.getAttribute("aria-expanded") === "true");

botao.dispatchEvent("click");
cenario("tocar de novo na pílula fecha o menu",
  menu.hidden === true && botao.getAttribute("aria-expanded") === "false");

botao.dispatchEvent("click");
opcao("1.5").dispatchEvent("click");
cenario("opção 1,5× aplica playbackRate 1.5 na hora", audio.playbackRate === 1.5);
cenario("pílula passa a mostrar 1,5× e marca velocidade diferente",
  botao.textContent === "1,5×" && botao.classList.contains("diferente"));
cenario("escolher uma opção fecha o menu",
  menu.hidden === true && botao.getAttribute("aria-expanded") === "false");
cenario("opção 1,5× fica selecionada e a de 1× perde a seleção",
  opcao("1.5").getAttribute("aria-selected") === "true" &&
  opcao("1").getAttribute("aria-selected") === "false");

darPlayComoNoSafari(audio);
cenario("velocidade 1.5 sobrevive ao começo da reprodução", audio.playbackRate === 1.5);

botao.dispatchEvent("click");
documento.dispatchEvent("click", { type: "click", target: fora });
cenario("tocar fora do cartão fecha o menu", menu.hidden === true);

botao.dispatchEvent("click");
documento.dispatchEvent("keydown", { type: "keydown", key: "Escape" });
cenario("Escape fecha o menu", menu.hidden === true);

botao.dispatchEvent("click");
opcao("2").dispatchEvent("click");
cenario("opção 2× aplica playbackRate 2", audio.playbackRate === 2);
darPlayComoNoSafari(audio);
cenario("velocidade 2 sobrevive ao começo da reprodução", audio.playbackRate === 2);

botao.dispatchEvent("click");
opcao("1").dispatchEvent("click");
cenario("opção 1× volta a velocidade ao normal e limpa o destaque da pílula",
  audio.playbackRate === 1 && botao.textContent === "1×" &&
  !botao.classList.contains("diferente"));

// Player no padrão AudioPlayer: tocar, pausar, linha do tempo, saltos.
cenario("player começa pausado, com ícone de tocar e o total declarado",
  iconePlay.hidden === false && iconePausa.hidden === true &&
  play.getAttribute("aria-pressed") === "false" &&
  play.getAttribute("aria-label") === "Ouvir a narração" &&
  total.textContent === "11:37" && decorrido.textContent === "0:00");

play.dispatchEvent("click");
cenario("tocar chama o play e troca o botão para pausar",
  audio.paused === false && iconePlay.hidden === true &&
  iconePausa.hidden === false &&
  play.getAttribute("aria-pressed") === "true" &&
  play.getAttribute("aria-label") === "Pausar a narração");

play.dispatchEvent("click");
cenario("tocar de novo pausa e devolve o botão para tocar",
  audio.paused === true && iconePlay.hidden === false &&
  iconePausa.hidden === true &&
  play.getAttribute("aria-pressed") === "false" &&
  play.getAttribute("aria-label") === "Ouvir a narração");

audio.currentTime = 200;
audio.dispatchEvent("timeupdate");
cenario("timeupdate move a linha, o decorrido e o aria-valuetext",
  String(linha.value) === "200" && decorrido.textContent === "3:20" &&
  linha.getAttribute("aria-valuetext") === "3:20 de 11:37" &&
  linha.style.valores["--progresso"].indexOf("28.69") === 0);

linha.value = "120";
linha.dispatchEvent("input");
cenario("arrastar a linha busca o ponto no áudio",
  audio.currentTime === 120 && decorrido.textContent === "2:00");
linha.dispatchEvent("change");
audio.currentTime = 130;
audio.dispatchEvent("timeupdate");
cenario("depois da busca, o timeupdate volta a mover a linha",
  String(linha.value) === "130" && decorrido.textContent === "2:10");

avancar.dispatchEvent("click");
cenario("avançar salta 15 segundos", audio.currentTime === 145);
voltar.dispatchEvent("click");
cenario("voltar salta 15 segundos", audio.currentTime === 130);
audio.currentTime = 690;
avancar.dispatchEvent("click");
cenario("avançar perto do fim trava na duração total",
  audio.currentTime === 697);
audio.currentTime = 5;
voltar.dispatchEvent("click");
cenario("voltar perto do começo trava no zero", audio.currentTime === 0);

play.dispatchEvent("click");
audio.currentTime = 697;
audio.ended = true;
audio.paused = true;
audio.dispatchEvent("ended");
cenario("ao terminar a narração, o botão volta a mostrar tocar",
  iconePlay.hidden === false && iconePausa.hidden === true &&
  play.getAttribute("aria-pressed") === "false");

audio.duration = 700;
audio.dispatchEvent("loadedmetadata");
cenario("metadados refinam o total e o máximo da linha",
  total.textContent === "11:40" && linha.getAttribute("max") === "700");

// ---------- Ícones no WebKit do iPhone: a propriedade hidden de um
// <svg> não reflete no atributo ----------
//
// No Safari (WebKit), os elementos <svg> não têm a propriedade hidden
// refletida: atribuir svg.hidden = true cria uma propriedade solta e o
// atributo hidden, que é o que a regra de CSS lê (.ouvir-botao
// svg[hidden]), nunca muda. Foi o defeito que o Leandro viu no iPhone
// em 30/12/2026: a narração tocava e o botão seguia mostrando o
// triângulo de tocar, porque os dois ícones são <svg> e o script
// trocava o estado pela propriedade. Aqui os ícones do segundo cartão
// têm a propriedade dessincronizada do atributo, como no WebKit, e o
// estado visível é julgado SÓ pelo atributo: com o script antigo estes
// cenários falham; com a troca por setAttribute/removeAttribute e a
// ressincronização por playing e timeupdate, passam.
function iconeComoNoWebKit(el) {
  let valor = "hidden" in el.attrs;
  Object.defineProperty(el, "hidden", {
    configurable: true,
    get() { return valor; },
    set(v) { valor = !!v; },
  });
}
const c2 = montarCartao();
iconeComoNoWebKit(c2.iconePlay);
iconeComoNoWebKit(c2.iconePausa);
const raiz2 = new El("body", {}, [c2.cartao]);
carregarOuvirJs(caminho, raiz2);
const temHidden = (el) => "hidden" in el.attrs;

cenario("webkit: o player começa com tocar visível e pausa oculto, pelo atributo",
  !temHidden(c2.iconePlay) && temHidden(c2.iconePausa) &&
  c2.play.getAttribute("aria-pressed") === "false");

c2.play.dispatchEvent("click");
cenario("webkit: tocar troca os ícones pelo atributo, que é o que o CSS lê",
  temHidden(c2.iconePlay) && !temHidden(c2.iconePausa) &&
  c2.play.getAttribute("aria-pressed") === "true" &&
  c2.play.getAttribute("aria-label") === "Pausar a narração");

// Pausa pelos controles do sistema (tela bloqueada, fone): nenhum
// clique no botão, só o evento pause no elemento.
c2.audio.paused = true;
c2.audio.dispatchEvent("pause");
cenario("webkit: a pausa vinda do sistema, só pelo evento, devolve o ícone de tocar",
  !temHidden(c2.iconePlay) && temHidden(c2.iconePausa) &&
  c2.play.getAttribute("aria-pressed") === "false");

// Play pelos controles do sistema em que só o playing chega ao script.
c2.audio.paused = false;
c2.audio.ended = false;
c2.audio.dispatchEvent("playing");
cenario("webkit: o play vindo do sistema, só pelo playing, troca o ícone para pausa",
  temHidden(c2.iconePlay) && !temHidden(c2.iconePausa));

// O estado muda sem evento de play nem de pause (o evento se perdeu) e
// o timeupdate seguinte ressincroniza o botão com o estado real.
c2.audio.paused = true;
c2.audio.dispatchEvent("timeupdate");
cenario("webkit: o timeupdate ressincroniza o ícone com o estado real do áudio",
  !temHidden(c2.iconePlay) && temHidden(c2.iconePausa) &&
  c2.play.getAttribute("aria-pressed") === "false");

process.exit(falhas ? 1 : 0);
