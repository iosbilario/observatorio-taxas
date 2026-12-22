"""Seletor "vá direto ao mês" do hub /reajuste/ (script inline da página).

O envio navega pro valor do mapa canônico DESTINOS, emitido pelo gerador a
partir do catálogo, e não pro texto do seletor. O harness roda o script da
página gerada em node com um DOM mínimo: toda opção real de todo índice tem
que navegar pro destino de sempre (valor + "/") e valor fora do catálogo ou
com cara de caminho não navega.

    python -m unittest tests.test_hub_reajuste -v
"""

from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB = ROOT / "docs" / "reajuste" / "index.html"
NODE = shutil.which("node")

HARNESS = r"""
const fs = require("fs");
const html = fs.readFileSync(CAMINHO, "utf8");
const blocos = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(x => x[1]);
const corpo = blocos.find(b => b.includes("ir-form"));
if (!corpo) { console.error("script do seletor não encontrado"); process.exit(2); }
const falhas = [];
const opcoes = [];
const selI = { value: "ipca" };
const selM = {
  value: "",
  set innerHTML(v) { if (v === "") opcoes.length = 0; },
  get innerHTML() { return ""; },
  appendChild(o) { opcoes.push(o); },
};
let submit = null;
const form = { addEventListener(tipo, fn) { if (tipo === "submit") submit = fn; } };
const listenersI = {};
selI.addEventListener = (tipo, fn) => { listenersI[tipo] = fn; };
const navegou = [];
const janela = { location: {} };
Object.defineProperty(janela.location, "href", {
  set(v) { navegou.push(v); }, get() { return navegou[navegou.length - 1] || ""; },
});
const documento = {
  getElementById(id) {
    if (id === "ir-indice") return selI;
    if (id === "ir-mes") return selM;
    if (id === "ir-form") return form;
    throw new Error("id inesperado: " + id);
  },
  createElement() { return { value: "", textContent: "" }; },
};
new Function("document", "window", corpo)(documento, janela);
if (!submit) { console.error("handler de submit não registrado"); process.exit(2); }
function tenta(valor) {
  const antes = navegou.length;
  selM.value = valor;
  submit({ preventDefault() {} });
  return navegou.length > antes ? navegou[navegou.length - 1] : null;
}
let total = 0;
for (const ind of ["ipca", "igpm", "inpc", "igpdi"]) {
  selI.value = ind;
  listenersI.change();
  for (const o of opcoes.slice()) {
    total++;
    const dest = tenta(o.value);
    if (dest !== o.value + "/") falhas.push("destino diferente: " + o.value + " -> " + dest);
  }
}
for (const b of ["ipca-dezembro-1999", "../evolucao", "../../etc/passwd",
                 "https://exemplo.invalid/", "javascript:alert(1)", "", "ipca",
                 "igpm-janeiro-2026/extra", "IPCA-JANEIRO-2026"]) {
  const dest = tenta(b);
  if (dest !== null) falhas.push("navegou com valor inválido: " + JSON.stringify(b) + " -> " + dest);
}
process.stdout.write(JSON.stringify({ total, falhas }));
"""


@unittest.skipUnless(NODE, "node não encontrado")
class TestHubReajuste(unittest.TestCase):

    def test_seletor_navega_pelo_mapa_canonico(self):
        prog = f"const CAMINHO={json.dumps(str(HUB))};\n" + HARNESS
        r = subprocess.run([NODE, "-"], input=prog, capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise AssertionError(r.stderr)
        res = json.loads(r.stdout)
        self.assertGreater(res["total"], 500)
        self.assertEqual(res["falhas"], [])


if __name__ == "__main__":
    unittest.main()
