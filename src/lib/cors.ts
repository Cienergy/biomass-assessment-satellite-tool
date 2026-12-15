/** Origins allowed to call the public assess API (GitHub Pages + local). */
const ALLOWED_ORIGINS = new Set([
  "https://cienergy.github.io",
  "http://127.0.0.1:3000",
  "http://localhost:3000",
  "http://127.0.0.1:3001",
  "http://localhost:3001",
]);

export function corsHeaders(request: Request): HeadersInit {
  const origin = request.headers.get("origin");
  const allow =
    origin && ALLOWED_ORIGINS.has(origin) ? origin : "https://cienergy.github.io";
  return {
    "Access-Control-Allow-Origin": allow,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "content-type, accept",
    "Access-Control-Max-Age": "86400",
    Vary: "Origin",
  };
}

export function handleCorsPreflight(request: Request): Response {
  return new Response(null, { status: 204, headers: corsHeaders(request) });
}
