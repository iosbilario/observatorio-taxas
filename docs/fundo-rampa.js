/* Fundo decorativo das homes (PT e EN): a "rampa de barrinhas".
 *
 * Uma grade de células de 20px atrás do conteúdo; cada célula é uma
 * barrinha vertical cuja ALTURA segue um campo calculado sobre a caixa
 * do hero (os 70% da direita dele):
 *
 *   valor = smoothstep(0,05; 1,1; X*0,85 + 0,22*sin(Y*5 + t*0,6)
 *                                 + 0,1*sin(Y*11 - t))
 *
 * com X e Y normalizados na caixa. A cor anda em faixas discretas do
 * valor, nos azuis do site (variáveis --rampa-1..4 do CSS da home, que
 * acompanham o tema claro/escuro). Célula com valor <= 0,14 NÃO é
 * desenhada: sem pixels ociosos fora da rampa. Cada célula desliza por
 * interpolação até o valor alvo (0,12 por frame), então a fronteira da
 * rampa ondula devagar, sem saltos.
 *
 * Aprovado pelo dono em 29/12/2026 a partir de um protótipo, com a
 * INTENSIDADE em 12 (escala de 0 a 100): alfa multiplicado por
 * INTENSIDADE/70 e alturas por 0,45 + 0,55*INTENSIDADE/70 (≈0,54).
 * Para mudar o efeito, muda-se só a constante abaixo.
 *
 * Acessibilidade e desempenho: o canvas é decorativo (aria-hidden no
 * HTML, pointer-events:none no CSS, z-index:-1 como as lavagens de cor
 * do ::before da home). Com prefers-reduced-motion, desenha um quadro
 * parado e mais discreto, sem animação. A animação pausa com a aba
 * oculta e o devicePixelRatio é limitado a 1,5. Sem biblioteca. */
(function () {
  "use strict";

  var INTENSIDADE = 12;   // 0 a 100; ver o cabeçalho
  var CELULA = 20;        // grade, em px CSS
  var LARGURA_REL = 0.54; // largura da barrinha em relação à célula
  var CORTE = 0.14;       // valor <= CORTE não desenha
  var PASSO = 0.12;       // interpolação por frame até o alvo
  var DPR_MAX = 1.5;
  var ALFAS = [0.85, 0.9, 0.95, 1]; // alfa cheio de cada faixa (antes da intensidade)

  var canvas = document.getElementById("fundo-rampa");
  if (!canvas || !canvas.getContext) return;
  var hero = document.querySelector(".topo, .bento-hero");
  if (!hero) return;
  var ctx = canvas.getContext("2d");
  var mqReduz = window.matchMedia("(prefers-reduced-motion: reduce)");

  var W = 0, H = 0, nx = 0, ny = 0, valores = null;
  var paleta = []; // tripletos "r,g,b" das faixas 1..4, lidos das variáveis CSS

  function smoothstep(a, b, x) {
    var t = Math.max(0, Math.min(1, (x - a) / (b - a)));
    return t * t * (3 - 2 * t);
  }

  function lePaleta() {
    var cs = window.getComputedStyle(document.documentElement);
    paleta = [1, 2, 3, 4].map(function (i) {
      return (cs.getPropertyValue("--rampa-" + i) || "").trim();
    });
  }

  function faixa(v) { // 0..3: primeira, média, clara, forte
    return v > 0.86 ? 3 : v > 0.68 ? 2 : v > 0.5 ? 1 : 0;
  }

  function caixaHero() {
    var r = hero.getBoundingClientRect();
    var largura = r.width * 0.7;
    return {
      x0: r.right - largura, x1: r.right,
      y0: r.top, y1: r.bottom,
      largura: largura, altura: r.height
    };
  }

  function campo(x, y, caixa, t) {
    if (x < caixa.x0 || x > caixa.x1 || y < caixa.y0 || y > caixa.y1) return 0;
    var X = (x - caixa.x0) / caixa.largura;
    var Y = (y - caixa.y0) / caixa.altura;
    return smoothstep(0.05, 1.1,
      X * 0.85 + 0.22 * Math.sin(Y * 5 + t * 0.6) + 0.1 * Math.sin(Y * 11 - t));
  }

  function desenhaCelula(x, y, v, fatorAlfa) {
    if (v <= CORTE) return;
    var f = faixa(v);
    if (!paleta[f]) return;
    var inten = INTENSIDADE / 70;
    var h = Math.max(1.6, v * CELULA * 0.98 * Math.min(1.4, 0.45 + 0.55 * inten));
    var w = CELULA * LARGURA_REL;
    // Quem cruza o corte entra suave: alfa proporcional à distância dele.
    var a = ALFAS[f] * Math.min(1, inten) * Math.min(1, (v - CORTE) * 6) * fatorAlfa;
    if (a <= 0) return;
    ctx.fillStyle = "rgba(" + paleta[f] + "," + a.toFixed(3) + ")";
    ctx.fillRect(x - w / 2, y - h / 2, w, h);
  }

  function quadro(t, estatico) {
    ctx.clearRect(0, 0, W, H);
    var caixa = caixaHero();
    if (caixa.altura <= 0 || caixa.largura <= 0) return;
    if (caixa.y1 < 0 || caixa.y0 > H || caixa.x1 < 0 || caixa.x0 > W) return;
    var i0 = Math.max(0, Math.floor(caixa.x0 / CELULA));
    var i1 = Math.min(nx - 1, Math.floor(caixa.x1 / CELULA));
    var j0 = Math.max(0, Math.floor(caixa.y0 / CELULA));
    var j1 = Math.min(ny - 1, Math.floor(caixa.y1 / CELULA));
    for (var j = j0; j <= j1; j++) {
      for (var i = i0; i <= i1; i++) {
        var x = (i + 0.5) * CELULA, y = (j + 0.5) * CELULA;
        var alvo = campo(x, y, caixa, t);
        var v;
        if (estatico) {
          v = alvo;
        } else {
          var idx = j * nx + i;
          v = valores[idx] + (alvo - valores[idx]) * PASSO;
          valores[idx] = v;
        }
        // Parado (movimento reduzido), o mesmo campo com alfa menor.
        desenhaCelula(x, y, v, estatico ? 0.7 : 1);
      }
    }
  }

  var rodando = false, raf = 0;
  function loop(ms) {
    if (!rodando) return;
    quadro(ms / 1000, false);
    raf = window.requestAnimationFrame(loop);
  }
  function iniciar() {
    if (mqReduz.matches) { quadro(2.4, true); return; }
    if (rodando) return;
    rodando = true;
    raf = window.requestAnimationFrame(loop);
  }
  function parar() {
    rodando = false;
    if (raf) window.cancelAnimationFrame(raf);
  }

  function dimensiona() {
    var d = Math.min(window.devicePixelRatio || 1, DPR_MAX);
    W = window.innerWidth; H = window.innerHeight;
    canvas.width = Math.round(W * d);
    canvas.height = Math.round(H * d);
    ctx.setTransform(d, 0, 0, d, 0, 0);
    nx = Math.ceil(W / CELULA); ny = Math.ceil(H / CELULA);
    if (!valores || valores.length !== nx * ny) valores = new Float32Array(nx * ny);
    if (mqReduz.matches) quadro(2.4, true);
  }

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) parar(); else iniciar();
  });
  window.addEventListener("resize", dimensiona);
  // O tema.js avisa a troca de tema neste evento: relê a paleta.
  document.addEventListener("tema", function () {
    lePaleta();
    if (mqReduz.matches) quadro(2.4, true);
  });
  if (mqReduz.addEventListener) {
    mqReduz.addEventListener("change", function () {
      parar();
      dimensiona();
      iniciar();
    });
  }
  // Fontes tardias podem mover o hero: redesenha o quadro parado no load.
  window.addEventListener("load", function () {
    if (mqReduz.matches) quadro(2.4, true);
  });

  lePaleta();
  dimensiona();
  iniciar();
})();
