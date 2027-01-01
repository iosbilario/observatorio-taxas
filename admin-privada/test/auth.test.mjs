import test from "node:test";
import assert from "node:assert";
import worker, { criarSessao, sessaoValida, estatisticaBorda, limparCacheAdmin, siteBingDoObservatorio } from "../src/index.js";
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

test("coleta grava no KV só com credencial válida na fonte", async () => {
  const gravados = {};
  const envColeta = { ...env, ADMIN_KV: {
    get: async (k) => gravados[k] || null,
    put: async (k, v) => { gravados[k] = v; } } };
  const fetchOriginal = globalThis.fetch;
  globalThis.fetch = async (url) => new URL(String(url)).hostname === "ssl.bing.com"
      ? Response.json({ d: [{ Url: "https://observatoriodetaxas.tec.br/", IsVerified: true }] })
      : new Response("{}", { status: 200 });
  try {
    const ok = await worker.fetch(new Request("https://admin.exemplo/api/coleta/stats",
      { method: "POST", body: "{\"a\":1}",
        headers: { "X-Coleta-Fonte": "goatcounter", "X-Coleta-Token": "t" } }), envColeta);
    assert.equal(ok.status, 200);
    assert.equal(gravados.stats, "{\"a\":1}");
    const fonteErrada = await worker.fetch(new Request("https://admin.exemplo/api/coleta/backlinks",
      { method: "POST", body: "{}",
        headers: { "X-Coleta-Fonte": "goatcounter", "X-Coleta-Token": "t" } }), envColeta);
    assert.equal(fonteErrada.status, 401);
    const bing = await worker.fetch(new Request("https://admin.exemplo/api/coleta/backlinks",
      { method: "POST", body: "{\"links\":[]}",
        headers: { "X-Coleta-Fonte": "bing", "X-Coleta-Token": "t" } }), envColeta);
    assert.equal(bing.status, 200);
    const semToken = await worker.fetch(new Request("https://admin.exemplo/api/coleta/stats",
      { method: "POST", body: "{}" }), envColeta);
    assert.equal(semToken.status, 401);
  } finally { globalThis.fetch = fetchOriginal; }
});

test("ranking de notícias soma reações, ordena e exige sessão", async () => {
  const dados = {
    "reacao:noticia-a:👏": "2", "reacao:noticia-a:📈": "1",
    "reacao:noticia-b:🤔": "5", "limite:abc": "9",
    "audio:noticia-a": "7", "audio:noticia-c": "3",
  };
  const envRanking = { ...env, REACOES_KV: {
    list: async () => ({ keys: Object.keys(dados).map((name) => ({ name })),
      list_complete: true }),
    get: async (k) => dados[k] || null } };
  const fetchOriginal = globalThis.fetch;
  globalThis.fetch = async () => new Response(
    "<rss><channel>" +
    "<item><title>Notícia A &amp; tal</title>" +
    "<link>https://observatoriodetaxas.tec.br/noticias/noticia-a/</link></item>" +
    "<item><title>Notícia B</title>" +
    "<link>https://observatoriodetaxas.tec.br/noticias/noticia-b/</link></item>" +
    "<item><title>Notícia C sem reação</title>" +
    "<link>https://observatoriodetaxas.tec.br/noticias/noticia-c/</link></item>" +
    "</channel></rss>", { status: 200 });
  try {
    const semSessao = await worker.fetch(
      new Request("https://admin.exemplo/api/noticias-engajadas"), envRanking);
    assert.equal(semSessao.status, 401);
    const sessao = await criarSessao(env, "iosbilario");
    const r = await worker.fetch(
      new Request("https://admin.exemplo/api/noticias-engajadas",
        { headers: { Cookie: `obs_admin_sessao=${sessao}` } }), envRanking);
    assert.equal(r.status, 200);
    const corpo = await r.json();
    assert.equal(corpo.total_interacoes, 8);
    assert.deepEqual(corpo.noticias.map((n) => [n.slug, n.total]),
      [["noticia-b", 5], ["noticia-a", 3], ["noticia-c", 0]]);
    assert.equal(corpo.noticias[1].titulo, "Notícia A & tal");
    assert.equal(corpo.noticias[1].contagens["👏"], 2);
    assert.equal(corpo.total_reproducoes, 10);
    assert.equal(corpo.noticias[1].reproducoes, 7);
    assert.equal(corpo.noticias[0].reproducoes, 0);
    assert.equal(corpo.noticias[2].reproducoes, 3);
    assert.equal(corpo.noticias[2].url,
      "https://observatoriodetaxas.tec.br/noticias/noticia-c/");
  } finally { globalThis.fetch = fetchOriginal; }
  const toml = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  assert.match(toml, /binding = "REACOES_KV"/);
});

test("borda sem token responde indisponível e exige sessão", async () => {
  limparCacheAdmin();
  const semSessao = await worker.fetch(
    new Request("https://admin.exemplo/api/borda"), env);
  assert.equal(semSessao.status, 401);
  const sessao = await criarSessao(env, "iosbilario");
  const r = await worker.fetch(new Request("https://admin.exemplo/api/borda",
    { headers: { Cookie: `obs_admin_sessao=${sessao}` } }), env);
  assert.equal(r.status, 200);
  assert.equal((await r.json()).disponivel, false);
});

test("borda soma pedidos, cache, erros e hosts", async () => {
  let consultaEnviada = "";
  const buscar = async (url, opcoes) => {
    consultaEnviada = JSON.parse(opcoes.body).query;
    return Response.json({ data: { viewer: { zones: [{
    httpRequestsAdaptiveGroups: [
      { count: 10, sum: { visits: 4, edgeResponseBytes: 100 },
        dimensions: { clientRequestHTTPHost: "observatoriodetaxas.tec.br",
          cacheStatus: "hit", edgeResponseStatus: 200 } },
      { count: 5, sum: { visits: 1, edgeResponseBytes: 50 },
        dimensions: { clientRequestHTTPHost: "admin.observatoriodetaxas.tec.br",
          cacheStatus: "miss", edgeResponseStatus: 502 } },
    ] }] } } }); };
  const borda = await estatisticaBorda(
    { CLOUDFLARE_ANALYTICS_TOKEN: "t", CLOUDFLARE_ZONE_ID: "z" },
    buscar, new Date("2026-12-17T23:00:00Z"));
  assert.equal(borda.disponivel, true);
  assert.equal(borda.pedidos, 15);
  assert.equal(borda.visitas, 5);
  assert.equal(borda.pedidos_em_cache, 10);
  assert.equal(borda.percentual_cache, 66.7);
  assert.equal(borda.erros_5xx, 5);
  assert.equal(borda.hosts[0].host, "observatoriodetaxas.tec.br");
  assert.ok(!consultaEnviada.includes("\n"), "consulta GraphQL em uma linha");
  const toml = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
  assert.match(toml, /keep_vars = true/);
});

test("admin reaproveita stats por 60 segundos e coleta limpa o cache", async () => {
  limparCacheAdmin();
  let leituras = 0;
  const envCache = { ...env, ADMIN_KV: {
    get: async () => { leituras += 1; return '{"ok":true}'; },
    put: async () => {} } };
  const sessao = await criarSessao(env, "iosbilario");
  const cab = { Cookie: `obs_admin_sessao=${sessao}` };
  await worker.fetch(new Request("https://admin.exemplo/api/stats", { headers: cab }), envCache);
  await worker.fetch(new Request("https://admin.exemplo/api/stats", { headers: cab }), envCache);
  assert.equal(leituras, 1);
  limparCacheAdmin("stats");
  await worker.fetch(new Request("https://admin.exemplo/api/stats", { headers: cab }), envCache);
  assert.equal(leituras, 2);
});

test("página e APIs nunca reaproveitam cache do navegador", async () => {
  const sessao = await criarSessao(env, "iosbilario");
  const cab = { Cookie: `obs_admin_sessao=${sessao}` };
  for (const caminho of ["/", "/admin.js", "/api/stats", "/api/borda"]) {
    const r = await worker.fetch(
      new Request(`https://admin.exemplo${caminho}`, { headers: cab }), env);
    assert.match(r.headers.get("cache-control") || "",
      /no-store.*no-cache.*must-revalidate.*max-age=0/, caminho);
    assert.equal(r.headers.get("pragma"), "no-cache", caminho);
    assert.equal(r.headers.get("expires"), "0", caminho);
    assert.equal(r.headers.get("etag"), null, caminho);
    assert.equal(r.headers.get("last-modified"), null, caminho);
  }
  const js = readFileSync(new URL("../public/admin.js", import.meta.url), "utf8");
  assert.match(js, /cache: "no-store"/);
  assert.match(js, /Date\.now\(\)/);
  const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
  // As rotas moram no admin.js (a CSP não aceita script inline).
  assert.match(js, /borda: "\/api\/borda"/);
  assert.match(html, /admin\.js\?v=/);
});

test("sessão assinada com id errado não vale quando ALLOWED_GITHUB_ID existe", async () => {
  const envId = { ...env, ALLOWED_GITHUB_ID: "60041923" };
  assert.equal(await sessaoValida(envId, await criarSessao(envId, "iosbilario", undefined, 60041923)), "iosbilario");
  assert.equal(await sessaoValida(envId, await criarSessao(envId, "iosbilario", undefined, 1)), null);
  assert.equal(await sessaoValida(envId, await criarSessao(envId, "iosbilario")), null);
});

test("assinatura adulterada não vale", async () => {
  const s = await criarSessao(env, "iosbilario");
  const [corpo, ass] = s.split(".");
  const trocada = ass.slice(0, -1) + (ass.endsWith("A") ? "B" : "A");
  assert.equal(await sessaoValida(env, `${corpo}.${trocada}`), null);
});

test("chave do Bing só vale com o site verificado e host exato", () => {
  assert.equal(siteBingDoObservatorio({ Url: "https://observatoriodetaxas.tec.br/", IsVerified: true }), true);
  assert.equal(siteBingDoObservatorio({ Url: "https://www.observatoriodetaxas.tec.br", IsVerified: true }), true);
  assert.equal(siteBingDoObservatorio({ Url: "https://observatoriodetaxas.tec.br/", IsVerified: false }), false);
  assert.equal(siteBingDoObservatorio({ Url: "https://observatoriodetaxas.tec.br/" }), false);
  assert.equal(siteBingDoObservatorio({ Url: "https://observatoriodetaxas.tec.br.exemplo.com/", IsVerified: true }), false);
  assert.equal(siteBingDoObservatorio({ Url: "https://exemplo.com/observatoriodetaxas.tec.br", IsVerified: true }), false);
});

test("coleta do Bing com site não verificado é recusada", async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => Response.json({ d: [{ Url: "https://observatoriodetaxas.tec.br/", IsVerified: false }] });
  try {
    const r = await worker.fetch(new Request("https://admin.exemplo/api/coleta/backlinks", {
      method: "POST", body: "{}", headers: { "X-Coleta-Fonte": "bing", "X-Coleta-Token": "x" } }),
      { ...env, ADMIN_KV: { get: async () => null, put: async () => { throw new Error("não devia gravar"); } } });
    assert.equal(r.status, 401);
  } finally { globalThis.fetch = original; }
});

test("admin não aceita script inline e não tem script inline", () => {
  const html = readFileSync(new URL("../public/index.html", import.meta.url), "utf8");
  assert.doesNotMatch(html, /<script>(?!\s*<\/script>)/);
  const js = readFileSync(new URL("../public/admin.js", import.meta.url), "utf8");
  assert.doesNotMatch(js, /\.href\s*=\s*(l\.origem|n\.url)/);
});
