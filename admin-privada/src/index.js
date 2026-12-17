// Admin privada do Observatório de Taxas (Cloudflare Worker + KV + Access).
// A barreira principal é o Cloudflare Access na frente do subdomínio,
// liberado só para o e-mail do Leandro. Aqui, defesa em profundidade:
// se ALLOWED_EMAILS estiver definida, o e-mail autenticado pelo Access
// precisa estar nela; sem Access na frente e com a lista definida, nega.
const HEADERS = {
  "Content-Security-Policy":
    "default-src 'self'; base-uri 'self'; object-src 'none'; form-action 'none'; " +
    "img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; " +
    "connect-src 'self'; frame-ancestors 'none'",
  "X-Frame-Options": "DENY",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "no-referrer",
  "Cache-Control": "no-store",
  "X-Robots-Tag": "noindex, nofollow",
};

function comHeaders(resp) {
  const r = new Response(resp.body, resp);
  for (const [k, v] of Object.entries(HEADERS)) r.headers.set(k, v);
  return r;
}

function autorizado(request, env) {
  const lista = (env.ALLOWED_EMAILS || "")
    .split(",").map((e) => e.trim().toLowerCase()).filter(Boolean);
  if (!lista.length) return true; // Access sozinho já barra; lista é reforço
  const email = (request.headers.get("Cf-Access-Authenticated-User-Email") || "")
    .trim().toLowerCase();
  return lista.includes(email);
}

export default {
  async fetch(request, env) {
    if (!autorizado(request, env)) {
      return comHeaders(new Response("Acesso negado.", { status: 403 }));
    }
    const url = new URL(request.url);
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
    // Página e admin.js: assets estáticos do próprio Worker.
    return comHeaders(await env.ASSETS.fetch(request));
  },
};
