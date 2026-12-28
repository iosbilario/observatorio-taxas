/* calc-nucleo.js — Fundação das calculadoras tributárias e financeiras.

   Funções puras, sem acesso ao DOM, compartilhadas pelos núcleos de cada
   família (calc-renda-fixa.js e os que virão). Duas responsabilidades:

   1. Dinheiro: valores em centavos inteiros. O arredondamento para centavos
      é metade para cima, como o restante do site (calculos.js).
   2. Vigência: as regras fiscais moram em regras/*.json no repositório e
      são servidas assadas em /data/regras.json. Cada família tem uma lista
      de versões com vigência, fonte oficial e parâmetros. O motor escolhe
      a versão cuja vigência cobre a data do fato, e nunca inventa regra
      para data sem versão: nesse caso devolve erro. */
(function (raiz, fabrica) {
  if (typeof module === "object" && module.exports) module.exports = fabrica();
  else raiz.ObsCalcNucleo = fabrica();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var RE_DIA = /^(\d{4})-(\d{2})-(\d{2})$/;

  function diaValido(s) {
    var m = RE_DIA.exec(s || "");
    if (!m) return false;
    var dt = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
    return dt.getUTCFullYear() === +m[1] && dt.getUTCMonth() === +m[2] - 1 && dt.getUTCDate() === +m[3];
  }

  /* Arredonda um valor em reais para centavos inteiros, metade para cima. */
  function centavosDe(x) {
    var sinal = x < 0 ? -1 : 1;
    return sinal * Math.round(Math.abs(x) * 100 + 1e-9);
  }

  /* Converte centavos inteiros para reais (número com 2 casas). */
  function reais(centavos) { return centavos / 100; }

  /* Versão da família cuja vigência cobre a data (aaaa-mm-dd). Quando mais
     de uma versão cobre a data (parâmetros de fontes diferentes na mesma
     família), devolve a lista inteira das que cobrem, na ordem do arquivo;
     quem chama escolhe pelos parâmetros que procura. */
  function versoesVigentes(familia, data) {
    if (!familia || !Array.isArray(familia.versoes)) return [];
    if (!diaValido(data)) return [];
    return familia.versoes.filter(function (v) {
      var vig = v.vigencia || {};
      return (!vig.de || vig.de <= data) && (!vig.ate || data <= vig.ate);
    });
  }

  /* Primeiro parâmetro com o nome dado entre as versões vigentes. Devolve
     {valor, versao} ou null quando nenhuma versão vigente o define. */
  function parametro(familia, data, nome) {
    var vs = versoesVigentes(familia, data);
    for (var i = 0; i < vs.length; i++) {
      var p = vs[i].parametros || {};
      if (Object.prototype.hasOwnProperty.call(p, nome)) return { valor: p[nome], versao: vs[i] };
    }
    return null;
  }

  function br(x, casas) {
    var s = Math.abs(x).toFixed(casas).split(".");
    s[0] = s[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return (x < 0 && +Math.abs(x).toFixed(casas) !== 0 ? "-" : "") + s.join(",");
  }

  function moeda(centavos) { return "R$ " + br(reais(centavos), 2); }

  return {
    diaValido: diaValido,
    centavosDe: centavosDe,
    reais: reais,
    versoesVigentes: versoesVigentes,
    parametro: parametro,
    br: br,
    moeda: moeda,
  };
});
