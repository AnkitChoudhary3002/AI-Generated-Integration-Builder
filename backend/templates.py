import keyword
import re

CLIENT = r'''"""Read-only Calendly API client starter. Review against current provider docs before use."""
import logging
import os
import time
from typing import Any, Iterator

import requests

logger = logging.getLogger("calendly_connector")


class CalendlyAPIError(Exception):
    pass


class CalendlyClient:
    BASE_URL = "https://api.calendly.com"

    def __init__(self, token: str | None = None, timeout: int = 20, max_pages: int = 50, max_retries: int = 4):
        self.token = token or os.getenv("CALENDLY_ACCESS_TOKEN")
        if not self.token:
            raise ValueError("Set CALENDLY_ACCESS_TOKEN in the runtime environment.")
        self.timeout = timeout
        self.max_pages = max_pages
        self.max_retries = max_retries
        self.truncated = False
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})

    def _check_url(self, url: str) -> None:
        # Never send the bearer token to any host other than the provider API.
        if not url.startswith(self.BASE_URL + "/"):
            raise ValueError("Refusing to call a URL outside the Calendly API host.")

    @staticmethod
    def _retry_delay(response, attempt: int) -> float:
        try:
            return min(float(response.headers.get("Retry-After", 2 ** attempt)), 30.0)
        except (TypeError, ValueError):
            return float(min(2 ** attempt, 30))

    def _get(self, path: str, params: dict | None = None) -> dict[str, Any]:
        url = path if path.startswith("http") else f"{self.BASE_URL}{path}"
        self._check_url(url)
        for attempt in range(self.max_retries):
            last = attempt == self.max_retries - 1
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                logger.warning("Network error on %s (attempt %s): %s", path, attempt + 1, type(exc).__name__)
                if last:
                    raise CalendlyAPIError("Network error after retries") from exc
                time.sleep(min(2 ** attempt, 30))
                continue
            status = response.status_code
            if (status == 429 or status >= 500) and not last:
                delay = self._retry_delay(response, attempt)
                logger.warning("HTTP %s on %s, retrying in %.1fs", status, path, delay)
                time.sleep(delay)
                continue
            if status >= 400:
                logger.error("Calendly request failed: status=%s path=%s", status, path)
                raise CalendlyAPIError(f"Calendly API returned HTTP {status}")
            return response.json()
        raise CalendlyAPIError("Retries exhausted")

    def _paginate(self, path: str, params: dict | None = None) -> Iterator[dict[str, Any]]:
        """Follow Calendly's next_page links, bounded by max_pages."""
        url, query, pages = path, dict(params or {}), 0
        self.truncated = False
        while url and pages < self.max_pages:
            payload = self._get(url, params=query or None)
            pages += 1
            yield from payload.get("collection", [])
            url = (payload.get("pagination") or {}).get("next_page")
            query = None  # next_page already carries the query string
        if url:
            self.truncated = True
            logger.warning("max_pages=%s reached; results truncated", self.max_pages)

    def get_current_user(self) -> dict[str, Any]:
        return self._get("/users/me")

    def get_organization_uri(self) -> str:
        return self.get_current_user()["resource"]["current_organization"]

    def list_users(self, org_uri: str | None = None) -> list[dict[str, Any]]:
        org_uri = org_uri or self.get_organization_uri()
        users = []
        for m in self._paginate("/organization_memberships", {"organization": org_uri, "count": 100}):
            u = m.get("user", {})
            users.append({"uri": u.get("uri"), "name": u.get("name"), "email": u.get("email"), "role": m.get("role")})
        return users

    def list_scheduled_events(self, user_uri: str, org_uri: str | None = None, min_start_time: str | None = None) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"user": user_uri, "count": 100}
        if org_uri:
            params["organization"] = org_uri
        if min_start_time:
            params["min_start_time"] = min_start_time
        return list(self._paginate("/scheduled_events", params))

    def get_usage_summary(self, org_uri: str | None = None, min_start_time: str | None = None) -> list[dict[str, Any]]:
        """Scheduled-event count per user: the usage signal for license decisions."""
        org_uri = org_uri or self.get_organization_uri()
        rows = []
        for user in self.list_users(org_uri):
            events = self.list_scheduled_events(user["uri"], org_uri, min_start_time)
            rows.append({**user, "scheduled_events": len(events)})
        return rows
'''

README = """# Calendly integration starter

Read-only Python connector generated by the CloudEagle AI Integration Builder MVP.

## Setup
1. `pip install requests`
2. Set `CALENDLY_ACCESS_TOKEN` in your secret store or environment.
3. Confirm the OAuth scopes and endpoint parameters against the current Calendly docs.
4. Run only in a restricted test environment first.

## Example
```python
from client import CalendlyClient
c = CalendlyClient()
print(c.list_users())
print(c.get_usage_summary())
```

## Safety notes
- GET requests only; bearer token is only sent to api.calendly.com.
- Pagination is bounded by `max_pages`; check `client.truncated` after a call.
- Never commit tokens or `.env` files; use least-privilege scopes.
- This is a starter, not a provider-certified integration.
"""


def profile(analysis=None):
    """Names and base URL derived from the analysis (Calendly stays a special case)."""
    a = analysis or {}
    app = a.get("application") or "Calendly"
    slug = re.sub(r"[^A-Za-z0-9]+", "_", app).strip("_") or "App"
    cls = "".join(w[:1].upper() + w[1:] for w in slug.split("_") if w) + "Client"
    if cls[0].isdigit():
        cls = "Api" + cls
    is_cal = app == "Calendly"
    return {"app": app, "slug": slug.lower(), "cls": cls, "env": slug.upper() + "_ACCESS_TOKEN",
            "logger": slug.lower() + "_connector", "is_calendly": is_cal,
            "base_url": a.get("base_url") or ("https://api.calendly.com" if is_cal else "")}


GENERIC_CLIENT = r'''"""Read-only __APP__ API client starter. Review against current provider docs before use."""
import logging
import os
import time
from typing import Any, Iterator
from urllib.parse import quote

import requests

logger = logging.getLogger("__LOGGER__")


class APIError(Exception):
    pass


class __CLASS__:
    BASE_URL = "__BASE__"

    def __init__(self, token: str | None = None, timeout: int = 20, max_pages: int = 50, max_retries: int = 4):
        self.token = token or os.getenv("__ENV__")
        if not self.token:
            raise ValueError("Set __ENV__ in the runtime environment.")
        self.timeout = timeout
        self.max_pages = max_pages
        self.max_retries = max_retries
        self.truncated = False
        self.session = requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})

    def _check_url(self, url: str) -> None:
        # Never send the bearer token to any host other than the provider API.
        if not url.startswith(self.BASE_URL + "/"):
            raise ValueError("Refusing to call a URL outside the provider API host.")

    @staticmethod
    def _retry_delay(response, attempt: int) -> float:
        try:
            return min(float(response.headers.get("Retry-After", 2 ** attempt)), 30.0)
        except (TypeError, ValueError):
            return float(min(2 ** attempt, 30))

    def _get(self, path: str, params: dict | None = None) -> Any:
        url = path if path.startswith("http") else f"{self.BASE_URL}{path}"
        self._check_url(url)
        for attempt in range(self.max_retries):
            last = attempt == self.max_retries - 1
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                logger.warning("Network error on %s (attempt %s): %s", path, attempt + 1, type(exc).__name__)
                if last:
                    raise APIError("Network error after retries") from exc
                time.sleep(min(2 ** attempt, 30))
                continue
            status = response.status_code
            if (status == 429 or status >= 500) and not last:
                delay = self._retry_delay(response, attempt)
                logger.warning("HTTP %s on %s, retrying in %.1fs", status, path, delay)
                time.sleep(delay)
                continue
            if status >= 400:
                logger.error("Request failed: status=%s path=%s", status, path)
                raise APIError(f"API returned HTTP {status}")
            return response.json()
        raise APIError("Retries exhausted")

    def _paginate(self, path: str, params: dict | None = None) -> Iterator[Any]:
        """Follow pagination.next_page links when the API provides them, bounded by max_pages."""
        url, query, pages = path, dict(params or {}), 0
        self.truncated = False
        while url and pages < self.max_pages:
            payload = self._get(url, params=query or None)
            pages += 1
            if isinstance(payload, list):
                yield from payload
                url = None
            else:
                yield from payload.get("collection", payload.get("items", []))
                url = (payload.get("pagination") or {}).get("next_page")
            query = None
        if url:
            self.truncated = True
            logger.warning("max_pages=%s reached; results truncated", self.max_pages)
__METHODS__
'''

GENERIC_README = """# __APP__ integration starter

Read-only Python connector generated by the CloudEagle AI Integration Builder MVP.

## Setup
1. `pip install requests`
2. Set `__ENV__` in your secret store or environment.
3. Confirm auth scheme, scopes and endpoint parameters against the current provider docs.
4. Run only in a restricted test environment first.

## Example
```python
from client import __CLASS__
c = __CLASS__()
# one method per analyzed GET endpoint, e.g. c.get_...()
```

## Safety notes
- GET requests only; the bearer token is only sent to __BASE__.
- Pagination is bounded by `max_pages`; check `client.truncated` after a call.
- Never commit tokens or `.env` files; use least-privilege scopes.
- This is a starter, not a provider-certified integration.
"""


def _fill(text, p, extra=None):
    vals = {"__APP__": re.sub(r'["\\]', "", p["app"]), "__LOGGER__": p["logger"], "__CLASS__": p["cls"],
            "__BASE__": p["base_url"], "__ENV__": p["env"], **(extra or {})}
    for k, v in vals.items():
        text = text.replace(k, v)
    return text


def readme(analysis):
    p = profile(analysis)
    return README if p["is_calendly"] else _fill(GENERIC_README, p)


def build_generic(analysis):
    """Deterministic client for any analyzed API: one GET method per analyzed GET endpoint."""
    p = profile(analysis)
    if not p["base_url"]:
        raise ValueError("No HTTPS base URL found in the API spec (servers / host), so a client cannot be built.")
    used, methods = set(), []
    for e in analysis.get("endpoints", []):
        path = e.get("path", "/")
        if e.get("method") != "GET" or path == "/":
            continue
        names = re.findall(r"\{([^}]+)\}", path)
        args = []
        for n in names:
            a = re.sub(r"\W", "_", n) or "arg"
            args.append(a + "_" if a in ("self", "query") or keyword.iskeyword(a) else a)
        expr = path
        for n, a in zip(names, args):
            expr = expr.replace("{" + n + "}", "{quote(str(" + a + "), safe='')}")
        name = "get_" + (re.sub(r"[^a-z0-9]+", "_", re.sub(r"\{[^}]+\}", "by", path.lower())).strip("_") or "root")
        base, i = name, 2
        while name in used:
            name, i = f"{base}_{i}", i + 1
        used.add(name)
        purpose = " ".join(str(e.get("purpose", "")).split())[:120]
        sig = ", ".join(["self"] + args + ["query: dict | None = None"])
        methods.append(f"\n    # {purpose}\n    def {name}({sig}) -> Any:\n        return self._get(f\"{expr}\", query)\n")
    return {"client.py": _fill(GENERIC_CLIENT, p, {"__METHODS__": "".join(methods)}), "README.md": readme(analysis)}
