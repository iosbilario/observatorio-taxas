import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.js";

function ambiente() {
  const dados = new Map();
  return { REACOES_KV: {
    async get(k) { return dados.has(k) ? dados.get(k) : null; },
    async put(k, v) { dados.set(k, v); },
  }};
}
const origem = { Origin: "https://observatoriodetaxas.tec.br" };

test("conta reação e devolve contagens", async () => {
  const env = ambiente();
  const r = await worker.fetch(new Request("https://reacoes.exemplo/", {
    method: "POST",
    headers: { ...origem, "Content-Type": "application/json", "X-Reacao": "1" },
    body: JSON.stringify({ slug: "noticia-teste", emoji: "📈", delta: 1 }),
  }), env);
  assert.equal(r.status, 200);
  assert.equal((await r.json()).contagens["📈"], 1);
});

test("recusa origem de fora e emoji fora da lista", async () => {
  const env = ambiente();
  const fora = await worker.fetch(new Request("https://reacoes.exemplo/?slug=noticia-teste",
    { headers: { Origin: "https://outro.exemplo" } }), env);
  assert.equal(fora.status, 403);
  const emoji = await worker.fetch(new Request("https://reacoes.exemplo/", {
    method: "POST",
    headers: { ...origem, "Content-Type": "application/json", "X-Reacao": "1" },
    body: JSON.stringify({ slug: "noticia-teste", emoji: "🔥", delta: 1 }),
  }), env);
  assert.equal(emoji.status, 400);
});

test("contagem nunca fica negativa", async () => {
  const env = ambiente();
  const r = await worker.fetch(new Request("https://reacoes.exemplo/", {
    method: "POST",
    headers: { ...origem, "Content-Type": "application/json", "X-Reacao": "1" },
    body: JSON.stringify({ slug: "noticia-teste", emoji: "👏", delta: -1 }),
  }), env);
  assert.equal((await r.json()).contagens["👏"], 0);
});

test("contagem pública tem cache curto e reagir não usa cache", async () => {
  const env = ambiente();
  const r = await worker.fetch(new Request(
    "https://reacoes.exemplo/?slug=noticia-teste", { headers: origem }), env);
  assert.equal(r.status, 200);
  assert.match(r.headers.get("cache-control"), /max-age=30/);
  assert.match(r.headers.get("cache-control"), /s-maxage=30/);
  const post = await worker.fetch(new Request("https://reacoes.exemplo/", {
    method: "POST",
    headers: { ...origem, "Content-Type": "application/json", "X-Reacao": "1" },
    body: JSON.stringify({ slug: "noticia-teste", emoji: "👏", delta: 1 }),
  }), env);
  assert.equal(post.headers.get("cache-control"), "no-store");
  assert.equal((await post.json()).contagens["👏"], 1);
});
