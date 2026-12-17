"""Mock-API test runner.

Runs the generated client in a separate Python process against a FAKE requests layer.
Network sockets are disabled inside that process. This is NOT a hardened sandbox:
for real customers run it in an ephemeral container (see docs/SECURITY.md).
"""
import json
import os
import subprocess
import sys
import tempfile

from .templates import profile
from .validator import validate_package, allowed_hosts

HARNESS = r'''
import json, socket, sys
def _blocked(*a, **k): raise RuntimeError("network disabled in sandbox")
socket.socket.connect = _blocked
import requests
B = "https://api.calendly.com"
LOG = {"urls": [], "bad_method": 0, "throttled": 0, "loop_calls": 0}
class R:
    def __init__(s, code, data, headers=None): s.status_code, s._d, s.headers = code, data, headers or {}
    def json(s): return s._d
def fake_get(self, url, params=None, timeout=None, **kw):
    assert timeout, "timeout missing"
    LOG["urls"].append(url)
    p = dict(params or {})
    if url.endswith("/users/me"):
        return R(200, {"resource": {"uri": B + "/users/U0", "current_organization": B + "/organizations/O1"}})
    if "/organization_memberships" in url:
        if "page=2" in url:
            return R(200, {"collection": [{"role": "user", "user": {"uri": B + "/users/U3", "name": "C", "email": "c@x.com"}}], "pagination": {"next_page": None}})
        return R(200, {"collection": [{"role": "owner", "user": {"uri": B + "/users/U1", "name": "A", "email": "a@x.com"}},
                                      {"role": "user", "user": {"uri": B + "/users/U2", "name": "B", "email": "b@x.com"}}],
                       "pagination": {"next_page": B + "/organization_memberships?page=2"}})
    if "/scheduled_events" in url:
        if LOG["throttled"] == 0:
            LOG["throttled"] = 1
            return R(429, {}, {"Retry-After": "0"})
        user = p.get("user", "")
        if user.endswith("LOOP") or "loop=1" in url:
            LOG["loop_calls"] += 1
            return R(200, {"collection": [{"uri": "e"}], "pagination": {"next_page": B + "/scheduled_events?loop=1"}})
        if "page=2" in url:
            return R(200, {"collection": [{"uri": "e3"}], "pagination": {"next_page": None}})
        if user.endswith("U1"):
            return R(200, {"collection": [{"uri": "e1"}, {"uri": "e2"}], "pagination": {"next_page": B + "/scheduled_events?page=2"}})
        if user.endswith("U2"):
            return R(200, {"collection": [{"uri": "e4"}], "pagination": {"next_page": None}})
        return R(200, {"collection": [], "pagination": {"next_page": None}})
    return R(404, {})
def bad(*a, **k): LOG["bad_method"] += 1; raise RuntimeError("non-GET call")
requests.Session.get = fake_get
for m in ("post", "put", "patch", "delete", "request"): setattr(requests.Session, m, bad)
import time, os; time.sleep = lambda s: None
sys.path.insert(0, os.getcwd())
import client
out = []
def t(name, ok, detail): out.append({"name": name, "passed": bool(ok), "detail": detail})
try:
    c = client.CalendlyClient(token="fake-test-token", max_pages=3)
    users = c.list_users()
    t("Lists users across pages", len(users) == 3, f"{len(users)} users (expected 3)")
    usage = {u["uri"].rsplit("/", 1)[1]: u["scheduled_events"] for u in c.get_usage_summary()}
    t("Usage summary per user", usage == {"U1": 3, "U2": 1, "U3": 0}, str(usage))
    t("Retries after HTTP 429", LOG["throttled"] == 1, "Throttled call was retried and succeeded")
    c.list_scheduled_events(B + "/users/LOOP")
    t("Pagination stops at max_pages", LOG["loop_calls"] <= 3 and c.truncated, f"{LOG['loop_calls']} calls on an endless cursor (limit 3)")
    t("Only provider host called", all(u.startswith(B + "/") for u in LOG["urls"]), "All requests stayed on api.calendly.com")
    t("No non-GET calls", LOG["bad_method"] == 0, "POST/PUT/PATCH/DELETE never attempted")
    try:
        c._get("https://evil.example.com/x"); t("Blocks foreign hosts", False, "Token could be sent elsewhere")
    except ValueError:
        t("Blocks foreign hosts", True, "Foreign URL refused")
except Exception as e:
    t("Client executes against mock API", False, type(e).__name__ + ": " + str(e)[:200])
print("@@RESULT@@" + json.dumps(out))
'''

GENERIC_HARNESS = r'''
import json, socket, sys, os
def _blocked(*a, **k): raise RuntimeError("network disabled in sandbox")
socket.socket.connect = _blocked
import requests
CFG = json.load(open("config.json"))
B = CFG["base_url"]
LOG = {"urls": [], "bad_method": 0, "throttled": 0, "loop": False, "loop_calls": 0}
class R:
    def __init__(s, code, data, headers=None): s.status_code, s._d, s.headers = code, data, headers or {}
    def json(s): return s._d
def fake_get(self, url, params=None, timeout=None, **kw):
    assert timeout, "timeout missing"
    LOG["urls"].append(url)
    if LOG["throttled"] == 0:
        LOG["throttled"] = 1
        return R(429, {}, {"Retry-After": "0"})
    if LOG["loop"]:
        LOG["loop_calls"] += 1
        return R(200, {"collection": [{"id": 1}], "pagination": {"next_page": B + "/loop?x=1"}})
    return R(200, {"collection": []})
def bad(*a, **k): LOG["bad_method"] += 1; raise RuntimeError("non-GET call")
requests.Session.get = fake_get
for m in ("post", "put", "patch", "delete", "request"): setattr(requests.Session, m, bad)
import time; time.sleep = lambda s: None
sys.path.insert(0, os.getcwd())
import client
out = []
def t(name, ok, detail): out.append({"name": name, "passed": bool(ok), "detail": detail})
try:
    c = getattr(client, CFG["class_name"])(token="fake-test-token", max_pages=3)
    c._get("/__probe")
    t("Retries after HTTP 429", LOG["throttled"] == 1 and len(LOG["urls"]) == 2, "Throttled call was retried and succeeded")
    if hasattr(c, "_paginate"):
        LOG["loop"] = True
        list(c._paginate("/loop"))
        t("Pagination stops at max_pages", LOG["loop_calls"] <= 3 and c.truncated, f"{LOG['loop_calls']} calls on an endless cursor (limit 3)")
    t("Only provider host called", all(u.startswith(B + "/") for u in LOG["urls"]), "All requests stayed on the provider host")
    t("No non-GET calls", LOG["bad_method"] == 0, "POST/PUT/PATCH/DELETE never attempted")
    try:
        c._get("https://evil.example.com/x"); t("Blocks foreign hosts", False, "Token could be sent elsewhere")
    except ValueError:
        t("Blocks foreign hosts", True, "Foreign URL refused")
except Exception as e:
    t("Client executes against mock API", False, type(e).__name__ + ": " + str(e)[:200])
print("@@RESULT@@" + json.dumps(out))
'''


def run_sandbox_tests(files: dict[str, str], analysis: dict | None = None) -> dict:
    static = validate_package(files, allowed_hosts(analysis))
    p = profile(analysis)
    generic = bool(analysis) and not p["is_calendly"]
    if generic and not p["base_url"]:
        return {"passed": static["passed"], "mode": "static-only", "tests": static["checks"],
                "summary": "No base URL in the spec, so mock tests were skipped; static checks were run instead."}
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "client.py"), "w") as f:
            f.write(files.get("client.py", ""))
        with open(os.path.join(tmp, "harness.py"), "w") as f:
            f.write(GENERIC_HARNESS if generic else HARNESS)
        with open(os.path.join(tmp, "config.json"), "w") as f:
            json.dump({"base_url": p["base_url"], "class_name": p["cls"]}, f)
        env = {"PATH": os.environ.get("PATH", ""), p["env"]: "fake-test-token",
       "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")}
        try:
            proc = subprocess.run([sys.executable, "-I", "harness.py"], cwd=tmp, env=env,
                                  capture_output=True, text=True, timeout=15)
            line = next((l for l in proc.stdout.splitlines() if l.startswith("@@RESULT@@")), None)
            tests = json.loads(line[10:]) if line else [{"name": "Harness ran", "passed": False, "detail": (proc.stderr or "no output")[-300:]}]
        except subprocess.TimeoutExpired:
            tests = [{"name": "Finished within 15s", "passed": False, "detail": "Timed out after 15s (possible infinite loop)."}]
    if generic:
        tests = static["checks"] + tests
    passed = all(t["passed"] for t in tests)
    return {"passed": passed, "mode": "executed against mock API", "tests": tests,
            "summary": "Mock API tests passed." if passed else "Mock API tests found issues."}
