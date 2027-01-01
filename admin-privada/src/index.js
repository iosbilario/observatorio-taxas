// Admin privada do Observatório de Taxas (Cloudflare Worker + KV).
// Login pelo GitHub (OAuth, escopo mínimo), liberado só para o usuário em
// ALLOWED_GITHUB_LOGIN. Sem sessão válida, página e APIs ficam fechadas.
// Segredos só como secrets do Worker: GITHUB_CLIENT_SECRET e SESSION_SECRET.
const HEADERS = {
  "Content-Security-Policy":
    "default-src 'self'; base-uri 'self'; object-src 'none'; form-action 'self'; " +
    "img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; " +
    "connect-src 'self'; frame-ancestors 'none'",
  "X-Frame-Options": "DENY",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  // Página e APIs da admin nunca reaproveitam cache do navegador:
  // dado privado e recém-ligado (borda) não pode voltar velho.
  "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
  "Pragma": "no-cache",
  "Expires": "0",
  "X-Robots-Tag": "noindex, nofollow",
};
const SESSAO = "obs_admin_sessao";
const STATE = "obs_admin_state";
const DURACAO = 7 * 24 * 3600;

function comHeaders(resp) {
  const r = new Response(resp.body, resp);
  for (const [k, v] of Object.entries(HEADERS)) r.headers.set(k, v);
  // Sem validadores, o navegador não revalida nem reaproveita cópia
  // antiga da página, do script ou de uma resposta de API.
  r.headers.delete("ETag");
  r.headers.delete("Last-Modified");
  return r;
}
const b64url = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf)))
  .replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const deB64url = (s) => Uint8Array.from(
  atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));

async function chaveHmac(env) {
  return crypto.subtle.importKey(
    "raw", new TextEncoder().encode(env.SESSION_SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}
async function assinar(env, texto) {
  return b64url(await crypto.subtle.sign(
    "HMAC", await chaveHmac(env), new TextEncoder().encode(texto)));
}
// verify do WebCrypto compara em tempo constante; comparar strings com
// !== vaza, pelo tempo de resposta, quantos caracteres já batem.
async function assinaturaConfere(env, texto, assinatura) {
  try {
    return await crypto.subtle.verify("HMAC", await chaveHmac(env),
      deB64url(assinatura), new TextEncoder().encode(texto));
  } catch { return false; }
}
// O login do GitHub pode ser trocado e o nome antigo volta a ficar livre
// para outra pessoa registrar. O id numérico da conta não muda: quando
// ALLOWED_GITHUB_ID está definido, é ele que libera a entrada.
export function contaPermitida(env, login, id) {
  if (login !== (env.ALLOWED_GITHUB_LOGIN || "iosbilario")) return false;
  const idPermitido = String(env.ALLOWED_GITHUB_ID || "").trim();
  return !idPermitido || String(id ?? "") === idPermitido;
}
export async function criarSessao(env, login, agora = Math.floor(Date.now() / 1000), id = null) {
  const corpo = b64url(new TextEncoder().encode(
    JSON.stringify({ login, id, exp: agora + DURACAO })));
  return `${corpo}.${await assinar(env, corpo)}`;
}
export async function sessaoValida(env, valor, agora = Math.floor(Date.now() / 1000)) {
  if (!valor || !env.SESSION_SECRET) return null;
  const [corpo, assinatura] = valor.split(".");
  if (!corpo || !assinatura) return null;
  if (!await assinaturaConfere(env, corpo, assinatura)) return null;
  try {
    const dados = JSON.parse(new TextDecoder().decode(deB64url(corpo)));
    if (dados.exp < agora) return null;
    if (!contaPermitida(env, dados.login, dados.id)) return null;
    return dados.login;
  } catch { return null; }
}
function cookie(request, nome) {
  for (const parte of (request.headers.get("Cookie") || "").split(";")) {
    const [k, ...v] = parte.trim().split("=");
    if (k === nome) return v.join("=");
  }
  return null;
}
const cookieSeguro = (nome, valor, maxAge) =>
  `${nome}=${valor}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${maxAge}`;


// Coleta: os coletores do GitHub Actions gravam no KV sem token do
// Cloudflare e sem editar workflow. Eles apresentam a credencial que já
// têm (token do GoatCounter ou chave do Bing) e o Worker valida na fonte
// antes de aceitar. O valor nunca é guardado nem logado.
// A chave do Bing só vale se a conta dela tiver o site do Observatório
// VERIFICADO. Qualquer um cadastra um site sem verificar, e um endereço
// como observatoriodetaxas.tec.br.exemplo.com "contém" o domínio: por isso
// o host tem que ser exatamente o do site e IsVerified tem que ser true.
const HOSTS_DO_SITE = new Set(["observatoriodetaxas.tec.br", "www.observatoriodetaxas.tec.br"]);
export function siteBingDoObservatorio(site) {
  if (site?.IsVerified !== true) return false;
  try {
    return HOSTS_DO_SITE.has(new URL(String(site?.Url || "")).hostname.toLowerCase());
  } catch { return false; }
}
const MAX_CORPO_COLETA = 1024 * 1024;

async function coletaAutorizada(request, env, chave, metodo) {
  const fonte = request.headers.get("X-Coleta-Fonte") || "";
  const token = request.headers.get("X-Coleta-Token") || "";
  if (!token) return false;
  try {
    if (fonte === "goatcounter") {
      if (metodo === "POST" && chave !== "stats") return false;
      const codigo = env.GOATCOUNTER_CODE || "observatoriotaxas";
      const r = await fetch(`https://${codigo}.goatcounter.com/api/v0/stats/total`,
        { headers: { Authorization: `Bearer ${token}` } });
      return r.ok;
    }
    if (fonte === "bing") {
      if (metodo === "POST" && chave !== "backlinks") return false;
      const r = await fetch(
        "https://ssl.bing.com/webmaster/api.svc/json/GetUserSites?apikey=" +
        encodeURIComponent(token));
      if (!r.ok) return false;
      const corpo = await r.json().catch(() => ({}));
      const sites = Array.isArray(corpo?.d) ? corpo.d
        : corpo?.d?.Sites || corpo?.d?.sites || [];
      return Array.isArray(sites) && sites.some(siteBingDoObservatorio);
    }
  } catch { return false; }
  return false;
}

// Ranking de notícias engajadas: soma as reações com emoji gravadas pelo
// Worker público de reações no mesmo KV, lido aqui só atrás do login.
// Títulos vêm do feed público de notícias; notícia sem reação entra com
// zero, para o ranking mostrar também o que ainda não engajou.
const EMOJIS = ["📈", "📉", "😮", "🤔", "👏"];
const SITE = "https://observatoriodetaxas.tec.br";
function desescaparXml(s) {
  return String(s || "")
    .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'").replace(/&amp;/g, "&").trim();
}
export async function rankingNoticias(env, buscar = fetch) {
  const porSlug = new Map();
  const garantir = (slug) => {
    if (!porSlug.has(slug)) {
      const contagens = {};
      for (const e of EMOJIS) contagens[e] = 0;
      porSlug.set(slug, { slug, titulo: null, url: `${SITE}/noticias/${slug}/`,
        total: 0, contagens, reproducoes: 0, ordem: porSlug.size });
    }
    return porSlug.get(slug);
  };
  try {
    const feed = await buscar(`${SITE}/noticias/feed.xml`);
    if (feed.ok) {
      const xml = await feed.text();
      for (const item of xml.matchAll(/<item>([\s\S]*?)<\/item>/g)) {
        const titulo = desescaparXml((item[1].match(/<title>([\s\S]*?)<\/title>/) || [])[1]);
        const link = desescaparXml((item[1].match(/<link>([\s\S]*?)<\/link>/) || [])[1]);
        const slug = (link.match(/\/noticias\/([a-z0-9-]+)\/?$/) || [])[1];
        if (!slug) continue;
        const n = garantir(slug);
        n.titulo = titulo || n.titulo;
        n.url = link;
      }
    }
  } catch { /* sem feed, o ranking segue só com o que tem reação */ }
  if (env.REACOES_KV) {
    let cursor;
    do {
      const pagina = await env.REACOES_KV.list({ prefix: "reacao:", cursor });
      for (const { name } of pagina.keys) {
        const partes = name.split(":");
        const emoji = partes[partes.length - 1];
        const slug = partes.slice(1, -1).join(":");
        if (!slug || !EMOJIS.includes(emoji)) continue;
        const valor = Math.max(0,
          parseInt((await env.REACOES_KV.get(name)) || "0", 10) || 0);
        const n = garantir(slug);
        n.contagens[emoji] = valor;
        n.total += valor;
      }
      cursor = pagina.list_complete ? null : pagina.cursor;
    } while (cursor);
    // Reproduções da narração "Ouvir esta notícia": o mesmo Worker
    // público grava audio:{slug} no mesmo KV a cada primeiro play por
    // carregamento de página. Aqui é só leitura, atrás do login.
    let cursorAudio;
    do {
      const paginaAudio = await env.REACOES_KV.list({ prefix: "audio:", cursor: cursorAudio });
      for (const { name } of paginaAudio.keys) {
        if (!name.startsWith("audio:")) continue;
        const slug = name.slice("audio:".length);
        if (!slug) continue;
        const valor = Math.max(0,
          parseInt((await env.REACOES_KV.get(name)) || "0", 10) || 0);
        garantir(slug).reproducoes = valor;
      }
      cursorAudio = paginaAudio.list_complete ? null : paginaAudio.cursor;
    } while (cursorAudio);
  }
  const noticias = [...porSlug.values()]
    .sort((a, b) => b.total - a.total || a.ordem - b.ordem)
    .map(({ ordem, ...n }) => ({ ...n, titulo: n.titulo || n.slug.replace(/-/g, " ") }));
  return { noticias,
    total_interacoes: noticias.reduce((s, n) => s + n.total, 0),
    total_reproducoes: noticias.reduce((s, n) => s + (n.reproducoes || 0), 0),
    gerado_em: new Date().toISOString() };
}

// Cache curto só dentro deste Worker e só depois do login: stats,
// backlinks, ranking e borda mudam devagar, então 60 segundos evitam
// reler KV e APIs a cada recarregada sem servir dado velho por muito
// tempo. Nada disto vai para cache compartilhado: a resposta continua
// no-store para o navegador e para qualquer intermediário.
const CACHE_ADMIN_MS = 60_000;
const cacheAdmin = new Map();
async function comCacheAdmin(chave, produzir) {
  const agora = Date.now();
  const guardado = cacheAdmin.get(chave);
  if (guardado && guardado.expira > agora) return guardado.valor;
  const valor = await produzir();
  // Indisponível não entra no cache: senão um token recém-cadastrado
  // ou uma falha passageira da API segura o card por 60 segundos.
  if (valor != null && valor.disponivel !== false) {
    cacheAdmin.set(chave, { valor, expira: agora + CACHE_ADMIN_MS });
  }
  return valor;
}
export function limparCacheAdmin(chave) {
  if (chave) cacheAdmin.delete(chave); else cacheAdmin.clear();
}

// Estatística da borda da Cloudflare, cruzada na tela com o GoatCounter:
// a borda conta todo pedido que chega, inclusive robô, arquivo e erro;
// o GoatCounter conta visita a página. Precisa de token só de leitura
// (Zone Analytics Read) como secret do Worker e do id da zona como
// variável. Sem eles, responde indisponível em vez de quebrar a admin.
export async function estatisticaBorda(env, buscar = fetch, agora = new Date()) {
  const token = String(env.CLOUDFLARE_ANALYTICS_TOKEN || "").trim();
  const zona = String(env.CLOUDFLARE_ZONE_ID || "").trim();
  if (!token || !zona) {
    return { disponivel: false,
      motivo: "Falta cadastrar o token de leitura da Cloudflare e o id da zona no Worker da admin." };
  }
  const fim = agora.toISOString();
  const inicio = new Date(agora.getTime() - 24 * 3600 * 1000).toISOString();
  // A API GraphQL da Cloudflare exige a consulta em uma linha só
  // quando as variáveis vão no objeto variables.
  const consulta = "query ($zoneTag: string, $inicio: Time, $fim: Time) { viewer { zones(filter: { zoneTag: $zoneTag }) { httpRequestsAdaptiveGroups(limit: 1000, filter: { datetime_geq: $inicio, datetime_lt: $fim }) { count sum { visits edgeResponseBytes } dimensions { clientRequestHTTPHost cacheStatus edgeResponseStatus } } } } }";
  try {
    const r = await buscar("https://api.cloudflare.com/client/v4/graphql", {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`,
        "Content-Type": "application/json" },
      body: JSON.stringify({ query: consulta, variables: {
        zoneTag: zona, inicio, fim } }),
    });
    const corpo = await r.json().catch(() => ({}));
    const grupos = corpo?.data?.viewer?.zones?.[0]?.httpRequestsAdaptiveGroups;
    if (!r.ok || !Array.isArray(grupos)) {
      console.error("borda cloudflare falhou", r.status,
        JSON.stringify(corpo?.errors || []).slice(0, 500));
      return { disponivel: false,
        motivo: "A Cloudflare não devolveu a estatística da borda agora." };
    }
    let pedidos = 0, visitas = 0, bytes = 0, emCache = 0, erros5xx = 0;
    const porHost = new Map();
    for (const g of grupos) {
      const n = Number(g.count || 0);
      pedidos += n;
      visitas += Number(g.sum?.visits || 0);
      bytes += Number(g.sum?.edgeResponseBytes || 0);
      if (String(g.dimensions?.cacheStatus || "").toLowerCase() === "hit") emCache += n;
      if (Number(g.dimensions?.edgeResponseStatus || 0) >= 500) erros5xx += n;
      const host = g.dimensions?.clientRequestHTTPHost || "(sem host)";
      porHost.set(host, (porHost.get(host) || 0) + n);
    }
    return { disponivel: true, janela_horas: 24, pedidos, visitas, bytes,
      pedidos_em_cache: emCache,
      percentual_cache: pedidos ? Math.round(1000 * emCache / pedidos) / 10 : 0,
      erros_5xx: erros5xx,
      hosts: [...porHost.entries()].map(([host, n]) => ({ host, pedidos: n }))
        .sort((a, b) => b.pedidos - a.pedidos),
      gerado_em: fim };
  } catch {
    return { disponivel: false,
      motivo: "A Cloudflare não devolveu a estatística da borda agora." };
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/login") {
      const state = b64url(crypto.getRandomValues(new Uint8Array(24)));
      const destino = new URL("https://github.com/login/oauth/authorize");
      destino.searchParams.set("client_id", env.GITHUB_CLIENT_ID || "");
      destino.searchParams.set("redirect_uri", `${url.origin}/auth/callback`);
      destino.searchParams.set("scope", "read:user");
      destino.searchParams.set("state", state);
      const r = Response.redirect(destino.toString(), 302);
      const resp = new Response(null, r);
      resp.headers.append("Set-Cookie", cookieSeguro(STATE, state, 600));
      return comHeaders(resp);
    }
    if (url.pathname === "/auth/callback") {
      const state = url.searchParams.get("state");
      if (!state || state !== cookie(request, STATE)) {
        return comHeaders(new Response("State inválido.", { status: 403 }));
      }
      const troca = await fetch("https://github.com/login/oauth/access_token", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({
          client_id: env.GITHUB_CLIENT_ID,
          client_secret: env.GITHUB_CLIENT_SECRET,
          code: url.searchParams.get("code"),
          redirect_uri: `${url.origin}/auth/callback`,
        }),
      });
      const dadosToken = await troca.json().catch(() => ({}));
      const token = dadosToken.access_token;
      if (!token) {
        // Diagnóstico sem segredo: código de erro do GitHub vai para o log
        // do Worker e para a tela, para distinguir secret errado de
        // redirect_uri divergente sem expor valor nenhum.
        console.error("oauth token falhou", dadosToken.error || troca.status,
          "client_id_presente", Boolean(env.GITHUB_CLIENT_ID),
          "client_secret_presente", Boolean(env.GITHUB_CLIENT_SECRET));
        return comHeaders(new Response(
          `Login falhou (${dadosToken.error || "sem token"}).`, { status: 403 }));
      }
      const eu = await fetch("https://api.github.com/user", {
        headers: { Authorization: `Bearer ${token}`, "User-Agent": "observatorio-admin" },
      });
      const perfil = await eu.json().catch(() => ({}));
      const login = perfil.login;
      if (!contaPermitida(env, login, perfil.id)) {
        return comHeaders(new Response("Acesso negado.", { status: 403 }));
      }
      const resp = new Response(null, { status: 302, headers: { Location: "/" } });
      resp.headers.append("Set-Cookie",
        cookieSeguro(SESSAO, await criarSessao(env, login, undefined, perfil.id), DURACAO));
      resp.headers.append("Set-Cookie", cookieSeguro(STATE, "", 0));
      return comHeaders(resp);
    }
    if (url.pathname === "/logout") {
      const resp = new Response(null, { status: 302, headers: { Location: "/login" } });
      resp.headers.append("Set-Cookie", cookieSeguro(SESSAO, "", 0));
      return comHeaders(resp);
    }
    if (url.pathname.startsWith("/api/coleta/")) {
      const chave = url.pathname.slice("/api/coleta/".length);
      if (!["stats", "backlinks"].includes(chave) || !env.ADMIN_KV) {
        return comHeaders(new Response("Não encontrado.", { status: 404 }));
      }
      if (!await coletaAutorizada(request, env, chave, request.method)) {
        return comHeaders(Response.json({ erro: "coleta não autorizada" }, { status: 401 }));
      }
      if (request.method === "GET") {
        const valor = await env.ADMIN_KV.get(chave);
        if (!valor) return comHeaders(Response.json({ erro: "ainda sem coleta" }, { status: 404 }));
        return comHeaders(new Response(valor,
          { headers: { "Content-Type": "application/json; charset=utf-8" } }));
      }
      if (request.method === "POST") {
        const texto = await request.text();
        if (texto.length > MAX_CORPO_COLETA) {
          return comHeaders(Response.json({ erro: "corpo grande demais" }, { status: 413 }));
        }
        try { JSON.parse(texto); } catch {
          return comHeaders(Response.json({ erro: "JSON inválido" }, { status: 400 }));
        }
        await env.ADMIN_KV.put(chave, texto);
        limparCacheAdmin(chave);
        return comHeaders(Response.json({ ok: true, chave }));
      }
      return comHeaders(new Response("Método não permitido.", { status: 405 }));
    }
    const login = await sessaoValida(env, cookie(request, SESSAO));
    if (!login) {
      if (url.pathname.startsWith("/api/")) {
        return comHeaders(Response.json({ erro: "não autenticado" }, { status: 401 }));
      }
      return comHeaders(Response.redirect(`${url.origin}/login`, 302));
    }
    if (url.pathname === "/api/stats" || url.pathname === "/api/backlinks") {
      const chave = url.pathname.slice("/api/".length);
      const valor = env.ADMIN_KV
        ? await comCacheAdmin(chave, () => env.ADMIN_KV.get(chave)) : null;
      if (!valor) {
        return comHeaders(Response.json(
          { erro: "ainda sem coleta privada" }, { status: 404 }));
      }
      return comHeaders(new Response(valor, {
        headers: { "Content-Type": "application/json; charset=utf-8" },
      }));
    }
    if (url.pathname === "/api/noticias-engajadas") {
      return comHeaders(Response.json(
        await comCacheAdmin("noticias-engajadas", () => rankingNoticias(env))));
    }
    if (url.pathname === "/api/borda") {
      return comHeaders(Response.json(
        await comCacheAdmin("borda", () => estatisticaBorda(env))));
    }
    if (url.pathname.startsWith("/api/")) {
      return comHeaders(new Response("Não encontrado.", { status: 404 }));
    }
    return comHeaders(await env.ASSETS.fetch(request));
  },
};
