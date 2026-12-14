/**
 * Which tenant does the current hostname belong to?
 *
 * `himalayan-spice.anupguragain.com.np` → "himalayan-spice"
 * `tabletap.anupguragain.com.np`       → null (the platform)
 * `localhost`, an IP or a tunnel host  → null (path-based routes)
 *
 * The slug is public identity only. Every API call is still scoped by the
 * restaurant resolved on the server.
 */

const PLATFORM_DOMAIN = (
  import.meta.env.VITE_PLATFORM_DOMAIN || "anupguragain.com.np"
)
  .trim()
  .toLowerCase()
  .replace(/^\*\./, "")
  .replace(/\.$/, "");

const RESERVED = new Set([
  "tabletap",
  "www",
  "admin",
  "api",
  "app",
  "static",
  "assets",
  "support",
  "help",
  "billing",
]);

const SLUG_PATTERN = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

function labelToSlug(label: string): string | null {
  if (!label || label.includes(".") || RESERVED.has(label)) return null;
  return SLUG_PATTERN.test(label) ? label : null;
}

export function tenantSlugFromHost(hostname: string): string | null {
  const host = hostname.trim().toLowerCase().replace(/\.$/, "");
  if (!host) return null;

  // Local testing without DNS: Chrome resolves *.localhost to loopback, so
  // http://himalayan-spice.localhost:15174 behaves like a tenant subdomain.
  if (import.meta.env.DEV && host.endsWith(".localhost")) {
    return labelToSlug(host.slice(0, -".localhost".length));
  }

  if (!PLATFORM_DOMAIN || host === PLATFORM_DOMAIN) return null;
  const suffix = `.${PLATFORM_DOMAIN}`;
  if (!host.endsWith(suffix)) return null;
  return labelToSlug(host.slice(0, -suffix.length));
}

export function currentTenantSlug(): string | null {
  if (typeof window === "undefined") return null;
  return tenantSlugFromHost(window.location.hostname);
}

export function platformDomain(): string {
  return PLATFORM_DOMAIN;
}

/** The public URL of one tenant, used when building QR links in the UI. */
export function tenantOrigin(slug: string): string {
  if (typeof window === "undefined") return "";
  const { protocol, hostname, port } = window.location;
  if (!PLATFORM_DOMAIN || !hostname.endsWith(PLATFORM_DOMAIN)) {
    return `${protocol}//${hostname}${port ? `:${port}` : ""}`;
  }
  const suffix = port ? `:${port}` : "";
  return `${protocol}//${slug}.${PLATFORM_DOMAIN}${suffix}`;
}
