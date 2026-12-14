"""Host-based tenant resolution.

Every tenant answers on ``<slug>.<platform_domain>``. A wildcard DNS record and
one wildcard TLS certificate are enough, so creating a restaurant never needs a
new Nginx server block or a DNS change.

Resolution trusts two headers, in order:

1. ``X-TableTap-Host`` — set by the reverse proxy (or by an API client that
   already knows the public hostname).
2. ``Host`` — the request's own host.

The result is *public identity only*. It never grants access: tenant data is
still scoped by ``restaurant_id`` from the database on every query.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from app.core.config import settings

HostKind = Literal["platform", "tenant", "unknown"]

# Labels that must never become a tenant hostname.
RESERVED_SUBDOMAINS = frozenset(
    {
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
    }
)

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_HOST_RE = re.compile(r"^[a-z0-9.-]+$")


@dataclass(frozen=True, slots=True)
class HostResolution:
    """What the request hostname says about the tenant."""

    host: str
    kind: HostKind
    slug: str | None = None

    @property
    def is_tenant(self) -> bool:
        return self.kind == "tenant"

    @property
    def is_platform(self) -> bool:
        return self.kind == "platform"


def normalise_host(value: str | None) -> str:
    """Lowercase a host and drop a port, a trailing dot and any whitespace."""
    host = (value or "").strip().lower()
    if not host:
        return ""
    # IPv6 literals arrive as ``[::1]:15174``.
    if host.startswith("["):
        return host.split("]", 1)[0].lstrip("[")
    host = host.split(",", 1)[0].strip()
    host = host.split(":", 1)[0]
    return host.rstrip(".")


def _domain() -> str:
    return settings.platform_domain.strip().lower().lstrip("*.").rstrip(".")


def resolve_host(request_host: str | None, alt_host: str | None = None) -> HostResolution:
    """Resolve the platform or tenant from ``X-TableTap-Host`` then ``Host``."""
    host = normalise_host(alt_host) or normalise_host(request_host)
    if not host or not _HOST_RE.match(host):
        return HostResolution(host=host, kind="unknown")

    domain = _domain()
    platform = normalise_host(settings.platform_host) or f"tabletap.{domain}"
    local = {"localhost", "127.0.0.1", "0.0.0.0", "testserver"}

    if host in local or host == platform:
        return HostResolution(host=host, kind="platform")
    if domain and host == domain:
        return HostResolution(host=host, kind="platform")

    suffix = f".{domain}"
    if domain and host.endswith(suffix):
        label = host[: -len(suffix)]
        # Only a single label is a tenant: ``a.b.domain`` is not a valid slug.
        if "." in label:
            return HostResolution(host=host, kind="unknown")
        if label in RESERVED_SUBDOMAINS:
            return HostResolution(host=host, kind="platform")
        if SLUG_RE.fullmatch(label):
            return HostResolution(host=host, kind="tenant", slug=label)
        return HostResolution(host=host, kind="unknown")

    # Anything else (an IP, a tunnel hostname, a custom domain) is not a
    # tenant host. Callers fall back to the path-based ``/r/<slug>/...`` routes.
    return HostResolution(host=host, kind="unknown")


def tenant_base_url(slug: str) -> str:
    """The canonical public origin of one tenant."""
    domain = _domain()
    if not domain:
        return settings.public_base_url.rstrip("/")
    scheme = "http" if settings.env in {"development", "dev", "test"} else "https"
    return f"{scheme}://{slug}.{domain}"
