import ast
import re

DANGEROUS = [
    r"\beval\s*\(", r"\bexec\s*\(", r"subprocess", r"os\.system\s*\(", r"os\.popen\s*\(",
    r"pickle\.loads?\s*\(", r"__import__\s*\(", r"\bctypes\b", r"\bsocket\b",
    r"requests\.(post|put|patch|delete)\s*\(", r"session\.(post|put|patch|delete)\s*\(",
    r"\.request\s*\(\s*['\"](POST|PUT|PATCH|DELETE)",
]
SECRET = re.compile(r"(?i)(token|secret|api_key|password)\s*=\s*['\"][A-Za-z0-9_\-\.]{16,}['\"]")
URL = re.compile(r"https?://([A-Za-z0-9\.\-]+)")


def validate_package(files: dict[str, str], allowed_hosts: set[str] | None = None) -> dict:
    if allowed_hosts is None:
        allowed_hosts = {"api.calendly.com"}
    checks = []
    for name, source in files.items():
        if not name.endswith(".py"):
            continue
        try:
            ast.parse(source)
            checks.append({"name": f"{name}: Python syntax", "passed": True, "detail": "AST parsing succeeded."})
        except SyntaxError as e:
            checks.append({"name": f"{name}: Python syntax", "passed": False, "detail": str(e)})
        for pattern in DANGEROUS:
            found = bool(re.search(pattern, source))
            checks.append({"name": f"{name}: prohibited pattern {pattern}", "passed": not found,
                           "detail": "Not found." if not found else "Potentially unsafe construct detected."})
        leaked = bool(SECRET.search(source))
        checks.append({"name": f"{name}: no hard-coded secrets", "passed": not leaked,
                       "detail": "None found." if not leaked else "Possible hard-coded credential."})
        hosts = set(URL.findall(source))
        bad = sorted(h for h in hosts if h not in allowed_hosts)
        checks.append({"name": f"{name}: only approved hosts", "passed": not bad,
                       "detail": f"Hosts: {sorted(hosts)}" if not bad else f"Unapproved hosts: {bad}"})
        has_timeout = "timeout=" in source
        checks.append({"name": f"{name}: request timeout", "passed": has_timeout,
                       "detail": "Timeout configured." if has_timeout else "No explicit request timeout found."})
    passed = bool(checks) and all(c["passed"] for c in checks)
    return {"passed": passed, "checks": checks,
            "summary": "All static checks passed." if passed else "One or more static checks failed."}

def allowed_hosts(analysis):
    """Host allow-list taken from the analyzed API's base URL (None = Calendly default)."""
    if analysis is None:
        return None
    host = analysis.get("host")
    return {host} if host else set()