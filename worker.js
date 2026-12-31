// Relais Cloudflare Worker pour Kiosque : récupère les flux RSS et ajoute les en-têtes CORS.
// Usage : https://<ton-worker>.workers.dev/?url=<adresse encodée>
const ALLOWED_ORIGINS = ['https://chrissorbadere.github.io'];

// Déclencheur planifié (Cron Trigger « */30 * * * * ») : demande à GitHub de lancer l'Action
// « Flux Google Actualités », car les planifications de GitHub sont souvent retardées de plusieurs heures.
// Secret requis dans le Worker : GH_TOKEN (jeton GitHub limité au dépôt kiosque, droit Actions : lecture et écriture).
async function triggerFeeds(env) {
  if (!env.GH_TOKEN) { console.log('GH_TOKEN absent'); return; }
  const r = await fetch('https://api.github.com/repos/ChrisSorbadere/kiosque/actions/workflows/feeds.yml/dispatches', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${env.GH_TOKEN}`,
      'Accept': 'application/vnd.github+json',
      'X-GitHub-Api-Version': '2022-11-28',
      'User-Agent': 'kiosque-relais',
    },
    body: JSON.stringify({ ref: 'main' }),
  });
  console.log('Déclenchement des flux :', r.status, r.status === 204 ? 'OK' : await r.text());
}

export default {
  async scheduled(event, env, ctx) {
    ctx.waitUntil(triggerFeeds(env));
  },

  async fetch(request, env, ctx) {
    const origin = request.headers.get('Origin') || '';
    const cors = {
      'Access-Control-Allow-Origin': ALLOWED_ORIGINS.includes(origin) ? origin : ALLOWED_ORIGINS[0],
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Vary': 'Origin',
    };
    if (request.method === 'OPTIONS') return new Response(null, { headers: cors });
    // Seule l'appli peut s'en servir : une requête sans origine (navigateur direct, robot) est refusée aussi
    if (!ALLOWED_ORIGINS.includes(origin)) return new Response('Origine refusée', { status: 403, headers: cors });

    if (request.method !== 'GET') return new Response('Méthode refusée', { status: 405, headers: cors });

    const target = new URL(request.url).searchParams.get('url');
    if (!target || !/^https?:\/\//.test(target)) return new Response('Paramètre url manquant', { status: 400, headers: cors });

    const cache = caches.default;
    const key = new Request(request.url, { method: 'GET' });
    const hit = await cache.match(key);
    if (hit) return hit;

    let upstream;
    try {
      upstream = await fetch(target, {
        headers: { 'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36', 'Accept': 'application/rss+xml, application/xml, text/xml, application/json, */*' },
      });
    } catch (e) {
      return new Response('Erreur de récupération', { status: 502, headers: cors });
    }
    const body = await upstream.arrayBuffer();
    const res = new Response(body, {
      status: upstream.status,
      headers: { ...cors, 'Content-Type': upstream.headers.get('Content-Type') || 'text/xml; charset=utf-8', 'Cache-Control': 'public, max-age=600' },
    });
    if (upstream.ok) ctx.waitUntil(cache.put(key, res.clone()));
    return res;
  },
};
