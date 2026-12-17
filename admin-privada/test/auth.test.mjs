import test from "node:test";
import assert from "node:assert";
import worker, { criarSessao, sessaoValida } from "../src/index.js";
import { readFileSync } from "node:fs";
const env = { SESSION_SECRET: "segredo-de-teste", ALLOWED_GITHUB_LOGIN: "iosbilario",
  ASSETS: { fetch: async () => new Response("pagina") },
  ADMIN_KV: { get: async () => '{"ok":true}' } };
test("sessão válida só para iosbilario", async () => {
  assert.equal(await sessaoValida(env, await criarSessao(env, "iosbilario")), "iosbilario");
  assert.equal(await sessaoValida(env, await criarSessao(env, "outro")), null);
  assert.equal(await sessaoValida(env, "adulterado.x"), null);
});
test("sem sessão, página redireciona e API nega", async () => {
  const pagina = await worker.fetch(new Request("https://admin.exemplo/"), env);
  assert.equal(pagina.status, 302);
  const api = await worker.fetch(new Request("https://admin.exemplo/api/stats"), env);
  assert.equal(api.status, 401);
});
test("com sessão, API responde do KV", async () => {
  const sessao = await criarSessao(env, "iosbilario");
  const api = await worker.fetch(new Request("https://admin.exemplo/api/stats",
    { headers: { Cookie: `obs_admin_sessao=${sessao}` } }), env);
  assert.equal(api.status, 200);
});
test("login gera state em cookie seguro", async () => {
  const r = await worker.fetch(new Request("https://admin.exemplo/login"),
    { ...env, GITHUB_CLIENT_ID: "id-publico" });
  assert.match(r.headers.get("location"), /github\.com\/login\/oauth\/authorize/);
  assert.match(r.headers.get("set-cookie"), /HttpOnly; Secure; SameSite=Lax/);
});

test("assets não respondem antes da autenticação", async () => {
  let chamou = false;
  const envEspiao = { ...env, ASSETS: { fetch: async () => { chamou = true; return new Response("pagina"); } } };
  const r = await worker.fetch(new Request("https://admin.exemplo/"), envEspiao);
  assert.equal(r.status, 302);
  assert.match(r.headers.get("location"), /\/login$/);
  assert.equal(chamou, false);
  const toml = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  assert.match(toml, /run_worker_first\s*=\s*true/);
});
