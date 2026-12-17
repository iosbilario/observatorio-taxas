// Admin privada do Observatório de Taxas (Cloudflare Worker + KV).
// Login pelo GitHub (OAuth, escopo mínimo), liberado só para o usuário em
// ALLOWED_GITHUB_LOGIN. Sem sessão válida, página e APIs ficam fechadas.
// Segredos só como secrets do Worker: GITHUB_CLIENT_SECRET e SESSION_SECRET.
const HEADERS = {
  "Content-Security-Policy":
    "default-src 'self'; base-uri 'self'; object-src 'none'; form-action 'self'; " +
    "img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; " +
    "connect-src 'self'; frame-ancestors 'none'",
  "X-Frame-Options": "DENY",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "Cache-Control": "no-store",
  "X-Robots-Tag": "noindex, nofollow",
};
const SESSAO = "obs_admin_sessao";
const STATE = "obs_admin_state";
const DURACAO = 7 * 24 * 3600;

function comHeaders(resp) {
  const r = new Response(resp.body, resp);
  for (const [k, v] of Object.entries(HEADERS)) r.headers.set(k, v);
  return r;
}
const b64url = (buf) => btoa(String.fromCharCode(...new Uint8Array(buf)))
  .replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const deB64url = (s) => Uint8Array.from(
  atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));

async function assinar(env, texto) {
  const chave = await crypto.subtle.importKey(
    "raw", new TextEncoder().encode(env.SESSION_SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64url(await crypto.subtle.sign(
    "HMAC", chave, new TextEncoder().encode(texto)));
}
export async function criarSessao(env, login, agora = Math.floor(Date.now() / 1000)) {
  const corpo = b64url(new TextEncoder().encode(
    JSON.stringify({ login, exp: agora + DURACAO })));
  return `${corpo}.${await assinar(env, corpo)}`;
}
export async function sessaoValida(env, valor, agora = Math.floor(Date.now() / 1000)) {
  if (!valor || !env.SESSION_SECRET) return null;
  const [corpo, assinatura] = valor.split(".");
  if (!corpo || !assinatura) return null;
  if (await assinar(env, corpo) !== assinatura) return null;
  try {
    const dados = JSON.parse(new TextDecoder().decode(deB64url(corpo)));
    if (dados.exp < agora) return null;
    if (dados.login !== (env.ALLOWED_GITHUB_LOGIN || "iosbilario")) return null;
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
      const login = (await eu.json()).login;
      if (login !== (env.ALLOWED_GITHUB_LOGIN || "iosbilario")) {
        return comHeaders(new Response("Acesso negado.", { status: 403 }));
      }
      const resp = new Response(null, { status: 302, headers: { Location: "/" } });
      resp.headers.append("Set-Cookie",
        cookieSeguro(SESSAO, await criarSessao(env, login), DURACAO));
      resp.headers.append("Set-Cookie", cookieSeguro(STATE, "", 0));
      return comHeaders(resp);
    }
    if (url.pathname === "/logout") {
      const resp = new Response(null, { status: 302, headers: { Location: "/login" } });
      resp.headers.append("Set-Cookie", cookieSeguro(SESSAO, "", 0));
      return comHeaders(resp);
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
      const valor = env.ADMIN_KV ? await env.ADMIN_KV.get(chave) : null;
      if (!valor) {
        return comHeaders(Response.json(
          { erro: "ainda sem coleta privada" }, { status: 404 }));
      }
      return comHeaders(new Response(valor, {
        headers: { "Content-Type": "application/json; charset=utf-8" },
      }));
    }
    if (url.pathname.startsWith("/api/")) {
      return comHeaders(new Response("Não encontrado.", { status: 404 }));
    }
    return comHeaders(await env.ASSETS.fetch(request));
  },
};
