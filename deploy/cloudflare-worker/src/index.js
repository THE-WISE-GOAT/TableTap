/**
 * TableTap edge proxy.
 *
 * Azure Container Apps terminates the request with its own hostname. The API
 * reads `X-TableTap-Host` first and falls back to `Host`, so this Worker sends
 * the public hostname in that header on every request. The SPA and the API are
 * served by one container, so a single origin rewrite is enough for /, /t/:n,
 * /takeaway, /admin, /staff and /api/*.
 */

const PLATFORM_SUFFIX = "anupguragain.com.np";
const PLATFORM_HOST = `tabletap.${PLATFORM_SUFFIX}`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    const host = url.hostname.toLowerCase();

    // Only this zone reaches the app. Anything else is a misrouted request.
    if (host !== PLATFORM_HOST && !host.endsWith(`.${PLATFORM_SUFFIX}`)) {
      return new Response("Unknown host", { status: 404 });
    }

    const origin = (env.ORIGIN || "").replace(/\/+$/, "");
    if (!origin) {
      return new Response("ORIGIN is not configured", { status: 500 });
    }

    const target = new URL(origin);
    target.pathname = url.pathname;
    target.search = url.search;

    const headers = new Headers(request.headers);
    headers.set("X-TableTap-Host", host);
    headers.set("X-Forwarded-Host", host);
    headers.set("X-Forwarded-Proto", "https");
    // Do not leak the Cloudflare-internal scheme/host to uvicorn's proxy parser.
    headers.delete("Host");

    const forwarded = new Request(target.toString(), {
      method: request.method,
      headers,
      body:
        request.method === "GET" || request.method === "HEAD"
          ? undefined
          : request.body,
      redirect: "manual",
      // Stream request bodies through to the API.
      duplex: "half",
    });

    const upstream = await fetch(forwarded);

    const response = new Response(upstream.body, upstream);
    response.headers.set("Strict-Transport-Security", "max-age=31536000");
    response.headers.set("X-Content-Type-Options", "nosniff");
    response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");

    // The app shell is user-specific after login: never cache it at the edge.
    const type = response.headers.get("content-type") || "";
    if (type.includes("text/html")) {
      response.headers.set("Cache-Control", "no-store");
    }
    return response;
  },
};
