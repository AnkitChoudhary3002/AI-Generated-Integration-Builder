import json
import os
import re
import time

from .sandbox import run_sandbox_tests
from .templates import CLIENT, README, build_generic, profile, readme
from .validator import allowed_hosts, validate_package

OPENROUTER_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openrouter/free"  # "openai/gpt-4o-mini"  # "anthropic/claude-sonnet-5.5"  # "meta-llama/llama-3.3-70b-instruct:free"
DEFAULT_FALLBACK = "z-ai/glm-5.3:free"

def _interface(analysis: dict) -> str:
    p = profile(analysis)
    text = (
        f"Write ONE Python file client.py defining class {p['cls']} (requests-based, read-only, GET only) with: "
        f"__init__(token=None, timeout=20, max_pages=50, max_retries=4) reading {p['env']} from the environment; "
        "attribute `truncated`; _get(path, params=None) with retries on 429 (honor Retry-After) and 5xx, and network errors; "
        "_paginate(path, params=None) following pagination.next_page links when present, bounded by max_pages; "
        f"a check that every URL starts with {p['base_url']}/ before sending the token; "
        "one method per analyzed GET endpoint (path parameters as arguments, URL-quoted); "
        f"logging via logging.getLogger('{p['logger']}') without logging tokens. "
        "Always pass timeout= to every request. No secrets in code. "
    )
    if p["is_calendly"]:
        text += ("Also: get_current_user(); get_organization_uri(); list_users(org_uri=None) returning dicts with "
                 "uri,name,email,role via /organization_memberships; list_scheduled_events(user_uri, org_uri=None, min_start_time=None); "
                 "get_usage_summary(org_uri=None, min_start_time=None) returning list_users rows plus scheduled_events count. ")
    return text


def _llm():
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("OPENROUTER_API_KEY is not configured. Add it to your environment.")
    from openai import OpenAI
    return OpenAI(base_url=OPENROUTER_URL, api_key=key)


def _extract_code(text: str) -> str:
    m = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
    if not m:
        m = re.search(r"```(?:python)?\n(.*)", text, re.S)  # fence never closed (truncated reply)
    code = (m.group(1) if m else text).strip()
    return code + "\n" if code else ""


def _ask(model: str, analysis: dict, feedback: str = "") -> str:
    gets = [e for e in analysis["endpoints"] if e.get("method") == "GET"]
    prompt = (_interface(analysis) + "Use only these analyzed endpoints: " + json.dumps(gets) +
              ". Application: " + analysis["application"] + ". Reply with a single ```python code block and nothing else.")
    if feedback:
        prompt += "\n\nYour previous attempt failed these checks, fix them:\n" + feedback
    resp = _llm().chat.completions.create(
        model=model, temperature=0, max_tokens=8000,
        messages=[{"role": "system", "content": "You write conservative, read-only API connector code."},
                  {"role": "user", "content": prompt}])
    return _extract_code(resp.choices[0].message.content or "")


def _failures(files: dict, analysis: dict):
    v = validate_package(files, allowed_hosts(analysis))
    s = run_sandbox_tests(files, analysis)
    bad = [f"{c['name']}: {c['detail']}" for c in v["checks"] if not c["passed"]]
    bad += [f"{t['name']}: {t['detail']}" for t in s["tests"] if not t["passed"]]
    return v, s, bad


def generate_integration(analysis: dict, use_ai: bool = False, model: str | None = None, repair: bool = True) -> dict:
    if not use_ai:
        cal = profile(analysis)["is_calendly"]
        files = {"client.py": CLIENT, "README.md": README} if cal else build_generic(analysis)
        return {"files": files, "model": None, "attempts": 0,
                "generation_mode": "Deterministic Calendly starter template (no AI call)" if cal
                else "Deterministic generic template built from the analyzed GET endpoints (no AI call)"}
    if not profile(analysis)["base_url"]:
        raise ValueError("No HTTPS base URL found in the API spec (servers / host); cannot generate a client.")
    model = model or os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    fallback = os.getenv("OPENROUTER_FALLBACK_MODEL", DEFAULT_FALLBACK)
    try:
        code, feedback, used, attempts = "", "", model, 0
        for current in ([model, model, fallback] if repair else [model]):
            attempts += 1
            used = current
            code = _ask(current, analysis, feedback)
            if not code.strip():
                feedback = "Your previous reply was empty or cut off. Reply with ONLY one complete ```python block."
                continue
            files = {"client.py": code, "README.md": readme(analysis)}
            _, _, bad = _failures(files, analysis)
            if not bad:
                break
            feedback = "\n".join(bad)
        if not code.strip():
            raise ValueError(f"model {used} returned no code after {attempts} attempt(s). Free or reasoning models can spend the whole token budget thinking; try another model.")
        return {"files": files, "model": used, "attempts": attempts,
                "generation_mode": f"LLM via OpenRouter ({used}); {attempts} attempt(s); always review before use"}
    except Exception as exc:
        raise RuntimeError(f"LLM generation failed: {exc}") from exc


def compare_models(analysis: dict, models: list[str]) -> list[dict]:
    rows = []
    for m in models:
        start = time.time()
        try:
            r = generate_integration(analysis, use_ai=True, model=m, repair=False)
            v, s, bad = _failures(r["files"], analysis)
            rows.append({"model": m, "static_checks": v["passed"], "mock_api_tests": s["passed"],
                         "seconds": round(time.time() - start, 1), "first_failure": bad[0] if bad else ""})
        except Exception as exc:
            rows.append({"model": m, "static_checks": False, "mock_api_tests": False,
                         "seconds": round(time.time() - start, 1), "first_failure": str(exc)[:160]})
    return rows
