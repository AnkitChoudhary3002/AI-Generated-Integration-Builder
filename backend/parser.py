import ipaddress
import json
import socket
from urllib.parse import urljoin, urlparse

import requests
import yaml

CALENDLY_ENDPOINTS = [
    {"method": "GET", "path": "/users/me", "purpose": "Retrieve the authenticated Calendly user"},
    {"method": "GET", "path": "/organization_memberships", "purpose": "List users in the organization"},
    {"method": "GET", "path": "/users/{uuid}", "purpose": "Retrieve a user by UUID"},
    {"method": "GET", "path": "/scheduled_events", "purpose": "Retrieve scheduled events (usage-oriented activity data)"},
]
CAPS = ["API client", "Authentication", "Users", "Usage data", "Pagination", "Error handling", "Logging"]
MAX_BYTES = 2_000_000


def _load_spec(raw: str):
    for loader in (json.loads, yaml.safe_load):
        try:
            spec = loader(raw)
            if isinstance(spec, dict) and "paths" in spec and ("openapi" in spec or "swagger" in spec):
                return spec
        except Exception:
            continue
    return None


def _fetch_spec(url: str):
    """Fetch an OpenAPI document with basic SSRF guards. Returns a spec dict or None."""
    p = urlparse(url)
    if p.scheme != "https" or not p.hostname:
        raise ValueError("Enter a valid HTTPS documentation URL.")
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            raise ValueError("URL resolves to a private or reserved address; refusing to fetch.")
    try:
        r = requests.get(url, timeout=10, allow_redirects=False, stream=True, headers={"User-Agent": "cloudeagle-integration-builder"})
        if r.status_code != 200:
            return None
        data = b""
        for chunk in r.iter_content(65536):
            data += chunk
            if len(data) > MAX_BYTES:
                return None
        return _load_spec(data.decode("utf-8", errors="replace"))
    except requests.RequestException:
        return None


def _from_spec(spec: dict):
    schemes = spec.get("components", {}).get("securitySchemes", {}) or spec.get("securityDefinitions", {})
    auth = ", ".join(x.get("type", "unknown") for x in schemes.values()) or "Review specification"
    endpoints = []
    for path, methods in spec.get("paths", {}).items():
        for method, detail in (methods or {}).items():
            if method.lower() in {"get", "post", "put", "patch", "delete"} and isinstance(detail, dict):
                endpoints.append({"method": method.upper(), "path": path,
                                  "purpose": detail.get("summary") or detail.get("operationId") or "No summary supplied"})
    return spec.get("info", {}).get("title", "Custom SaaS application"), auth, endpoints

def _base_url(spec: dict, spec_url: str = "") -> str:
    """Absolute https base URL. Relative/missing servers resolve against the URL the spec was fetched from."""
    servers = spec.get("servers") or []
    if servers and isinstance(servers[0], dict):
        raw = str(servers[0].get("url", ""))
        for k, v in (servers[0].get("variables") or {}).items():
            raw = raw.replace("{" + k + "}", str((v or {}).get("default", "")))
        if raw.startswith("https://"):
            return raw.rstrip("/")
        if spec_url.startswith("https://") and raw:
            return urljoin(spec_url, raw).rstrip("/")
    elif spec_url.startswith("https://") and "host" not in spec:
        p = urlparse(spec_url)
        return f"https://{p.netloc}"  # OpenAPI 3 default server is "/"
    if spec.get("host") and "https" in (spec.get("schemes") or ["https"]):  # Swagger 2
        return f"https://{spec['host']}{spec.get('basePath', '')}".rstrip("/")
    return ""

def analyze_documentation(url: str, content: bytes | None = None, filename: str | None = None, base_url_override: str = "") -> dict:
    app = "Calendly" if "calendly" in url.lower() or (filename and "calendly" in filename.lower()) else "Custom SaaS application"
    endpoints, auth, source = [], "Review specification", "none"
    note = ""
    base_url = ""
    if content:
        spec = _load_spec(content.decode("utf-8", errors="replace"))
        if not spec:
            raise ValueError("Uploaded file is not a valid OpenAPI 3/Swagger JSON or YAML document.")
        app, auth, endpoints = _from_spec(spec)
        base_url = _base_url(spec)
        source = "uploaded OpenAPI spec"
    else:
        spec = _fetch_spec(url)
        if spec:
            app, auth, endpoints = _from_spec(spec)
            base_url = _base_url(spec, url)
            source = "OpenAPI spec fetched from URL"
        elif app == "Calendly":
            endpoints, auth, source = list(CALENDLY_ENDPOINTS), "Bearer token / OAuth 2.0", "built-in Calendly starter profile"
            base_url = "https://api.calendly.com"
            note = "The Calendly docs page is JavaScript-rendered, so a built-in starter profile was used. Verify it against the live docs."
        else:
            note = "No machine-readable spec found at this URL. Upload an OpenAPI JSON/YAML file."
    override = (base_url_override or "").strip().rstrip("/")
    if override:
        if not override.startswith("https://") or not urlparse(override).hostname:
            raise ValueError("API base URL override must be a valid https:// URL.")
        base_url = override
    if source != "none" and not base_url and app != "Calendly":
        note = (note + " " if note else "") + "No absolute https server URL in the spec: enter the API base URL below and analyze again."
    if not endpoints:
        endpoints = [{"method": "GET", "path": "/", "purpose": "No endpoints detected; provide an OpenAPI specification."}]
    return {"application": app, "source_url": url, "auth": auth, "endpoints": endpoints,
            "capabilities": CAPS, "source": source, "notes": note,
            "base_url": base_url, "host": urlparse(base_url).hostname if base_url else ""}