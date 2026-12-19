// Reações com emoji nas notícias do Observatório de Taxas.
// Worker público separado, sem login e sem dado pessoal: guarda só a
// contagem por notícia e emoji num KV. O estado de quem reagiu fica no
// navegador do leitor (localStorage), nunca aqui.
const EMOJIS = ["📈", "📉", "😮", "🤔", "👏"];
const ORIGENS = new Set([
  "https://observatoriodetaxas.tec.br",
  "https://www.observatoriodetaxas.tec.br",
]);
const SLUG_OK = /^[a-z0-9][a-z0-9-]{2,120}$/;

function cors(origem) {
  return {
    "Access-Control-Allow-Origin": origem,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, X-Reacao, X-Ouvir",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}

function json(dados, status, origem, cacheSegundos = 0) {
  return new Response(JSON.stringify(dados), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8",
               "Cache-Control": cacheSegundos
                 ? `public, max-age=${cacheSegundos}, s-maxage=${cacheSegundos}`
                 : "no-store", ...cors(origem) },
  });
}

// Cache curto da contagem pública: 30 segundos na borda, por notícia e
// por origem permitida, para a resposta nunca sair com CORS de outra
// origem. Reagir apaga a entrada deste centro de dados na hora; nos
// outros, o teto do atraso é o próprio TTL.
const CACHE_CONTAGEM_SEGUNDOS = 30;
function chaveCacheContagem(slug, origem) {
  return new Request(
    `https://reacoes.observatoriodetaxas.tec.br/cache/${slug}?origem=${encodeURIComponent(origem)}`);
}
async function contagemEmCache(slug, origem) {
  try {
    if (typeof caches === "undefined") return null;
    return await caches.default.match(chaveCacheContagem(slug, origem));
  } catch { return null; }
}
async function guardarContagemEmCache(slug, origem, resposta, ctx) {
  try {
    if (typeof caches === "undefined") return;
    const guardar = caches.default.put(
      chaveCacheContagem(slug, origem), resposta.clone());
    if (ctx?.waitUntil) ctx.waitUntil(guardar); else await guardar;
  } catch { /* cache é otimização, nunca pode derrubar a contagem */ }
}
async function apagarContagemEmCache(slug) {
  try {
    if (typeof caches === "undefined") return;
    await Promise.all([...ORIGENS].map((origem) =>
      caches.default.delete(chaveCacheContagem(slug, origem))));
  } catch { /* o TTL curto cobre a falha */ }
}

async function contagens(env, slug) {
  const saida = {};
  for (const emoji of EMOJIS) {
    const valor = await env.REACOES_KV.get(`reacao:${slug}:${emoji}`);
    saida[emoji] = Math.max(0, parseInt(valor || "0", 10) || 0);
  }
  return saida;
}

// Proteção contra abuso sem guardar IP: guarda só o hash do endereço
// com validade de um minuto, contando pedidos. O IP em si nunca é
// gravado nem devolvido.
async function dentroDoLimite(request, env) {
  const ip = request.headers.get("CF-Connecting-IP") || "sem-ip";
  const bytes = new TextEncoder().encode(`reacoes:${ip}`);
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  const chave = "limite:" + [...new Uint8Array(hash)]
    .map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 32);
  const atual = parseInt((await env.REACOES_KV.get(chave)) || "0", 10) || 0;
  if (atual >= 20) return false;
  await env.REACOES_KV.put(chave, String(atual + 1), { expirationTtl: 60 });
  return true;
}

export default {
  async fetch(request, env, ctx) {
    const origem = request.headers.get("Origin") || "";
    if (!ORIGENS.has(origem)) {
      return json({ erro: "origem não permitida" }, 403, "null");
    }
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors(origem) });
    }
    const url = new URL(request.url);

    // Reproduções da narração "Ouvir esta notícia": o site conta o
    // primeiro play de cada carregamento aqui, na chave audio:{slug}
    // do mesmo KV. Nada aparece publicamente; a leitura é só na admin
    // privada, junto do ranking de reações. Sem dado pessoal, com o
    // mesmo limite de abuso das reações.
    if (url.pathname === "/audio") {
      if (request.method !== "POST") {
        return json({ erro: "método não permitido" }, 405, origem);
      }
      if (request.headers.get("X-Ouvir") !== "1") {
        return json({ erro: "pedido inválido" }, 400, origem);
      }
      let corpoAudio;
      try { corpoAudio = await request.json(); } catch { corpoAudio = null; }
      const slugAudio = corpoAudio && corpoAudio.slug;
      if (!SLUG_OK.test(slugAudio || "")) {
        return json({ erro: "slug inválido" }, 400, origem);
      }
      if (!(await dentroDoLimite(request, env))) {
        return json({ erro: "muitas reproduções, tente daqui a pouco" }, 429, origem);
      }
      const chaveAudio = `audio:${slugAudio}`;
      const atualAudio = Math.max(0,
        parseInt((await env.REACOES_KV.get(chaveAudio)) || "0", 10) || 0);
      await env.REACOES_KV.put(chaveAudio, String(atualAudio + 1));
      return json({ slug: slugAudio, reproducoes: atualAudio + 1 }, 200, origem);
    }

    if (url.pathname !== "/") return json({ erro: "não encontrado" }, 404, origem);

    if (request.method === "GET") {
      const slug = url.searchParams.get("slug") || "";
      if (!SLUG_OK.test(slug)) return json({ erro: "slug inválido" }, 400, origem);
      const emCache = await contagemEmCache(slug, origem);
      if (emCache) return emCache;
      const resposta = json({ slug, contagens: await contagens(env, slug) },
        200, origem, CACHE_CONTAGEM_SEGUNDOS);
      await guardarContagemEmCache(slug, origem, resposta, ctx);
      return resposta;
    }

    if (request.method === "POST") {
      if (request.headers.get("X-Reacao") !== "1") {
        return json({ erro: "pedido inválido" }, 400, origem);
      }
      let corpo;
      try { corpo = await request.json(); } catch { corpo = null; }
      const slug = corpo && corpo.slug;
      const emoji = corpo && corpo.emoji;
      const delta = corpo && corpo.delta;
      if (!SLUG_OK.test(slug || "") || !EMOJIS.includes(emoji)
          || (delta !== 1 && delta !== -1)) {
        return json({ erro: "reação inválida" }, 400, origem);
      }
      if (!(await dentroDoLimite(request, env))) {
        return json({ erro: "muitas reações, tente daqui a pouco" }, 429, origem);
      }
      const chave = `reacao:${slug}:${emoji}`;
      const atual = Math.max(0, parseInt((await env.REACOES_KV.get(chave)) || "0", 10) || 0);
      await env.REACOES_KV.put(chave, String(Math.max(0, atual + delta)));
      await apagarContagemEmCache(slug);
      return json({ slug, contagens: await contagens(env, slug) }, 200, origem);
    }

    return json({ erro: "método não permitido" }, 405, origem);
  },
};
