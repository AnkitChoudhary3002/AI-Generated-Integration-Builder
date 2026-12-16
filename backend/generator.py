import json
import os
import re
import time

from .sandbox import run_sandbox_tests
from .templates import CLIENT, README
from .validator import validate_package

OPENROUTER_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openrouter/free"  # "openai/gpt-4o-mini"  # "anthropic/claude-sonnet-5.5"  # "meta-llama/llama-3.3-70b-instruct:free"
DEFAULT_FALLBACK = "meta-llama/llama-3.3-70b-instruct:free"

INTERFACE = (
    "Write ONE Python file client.py defining class CalendlyClient (requests-based, read-only, GET only) with: "
    "__init__(token=None, timeout=20, max_pages=50, max_retries=4) reading CALENDLY_ACCESS_TOKEN from the environment; "
    "attribute `truncated`; _get with retries on 429 (honor Retry-After) and 5xx, and network errors; "
    "_paginate following pagination.next_page bounded by max_pages; a check that every URL starts with https://api.calendly.com/ "
    "before sending the token; get_current_user(); get_organization_uri(); list_users(org_uri=None) returning dicts with "
    "uri,name,email,role via /organization_memberships; list_scheduled_events(user_uri, org_uri=None, min_start_time=None); "
    "get_usage_summary(org_uri=None, min_start_time=None) returning list_users rows plus scheduled_events count; "
    "logging via logging.getLogger('calendly_connector') without logging tokens. "
    "Always pass timeout= to every request. No secrets in code. "
)


def _llm():
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("OPENROUTER_API_KEY is not configured. Add it to your environment.")
    from openai import OpenAI
    return OpenAI(base_url=OPENROUTER_URL, api_key=key)


def _extract_code(text: str) -> str:
    m = re.search(r"```(?:python)?\n(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip() + "\n"


def _ask(model: str, analysis: dict, feedback: str = "") -> str:
    prompt = (INTERFACE + "Use only these analyzed endpoints: " + json.dumps(analysis["endpoints"]) +
              ". Application: " + analysis["application"] + ". Reply with a single ```python code block and nothing else.")
    if feedback:
        prompt += "\n\nYour previous attempt failed these checks, fix them:\n" + feedback
    resp = _llm().chat.completions.create(
        model=model, temperature=0, max_tokens=4000,
        messages=[{"role": "system", "content": "You write conservative, read-only API connector code."},
                  {"role": "user", "content": prompt}])
    return _extract_code(resp.choices[0].message.content or "")


def _failures(files: dict, analysis: dict):
    v = validate_package(files)
    s = run_sandbox_tests(files, analysis)
    bad = [f"{c['name']}: {c['detail']}" for c in v["checks"] if not c["passed"]]
    bad += [f"{t['name']}: {t['detail']}" for t in s["tests"] if not t["passed"]]
    return v, s, bad


def generate_integration(analysis: dict, use_ai: bool = False, model: str | None = None, repair: bool = True) -> dict:
    if not use_ai:
        return {"files": {"client.py": CLIENT, "README.md": README}, "model": None, "attempts": 0,
                "generation_mode": "Deterministic Calendly starter template (no AI call)"}
    model = model or os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)
    fallback = os.getenv("OPENROUTER_FALLBACK_MODEL", DEFAULT_FALLBACK)
    try:
        code, feedback, used, attempts = "", "", model, 0
        for current in ([model, model, fallback] if repair else [model]):
            attempts += 1
            used = current
            code = _ask(current, analysis, feedback)
            files = {"client.py": code, "README.md": README}
            _, _, bad = _failures(files, analysis)
            if not bad:
                break
            feedback = "\n".join(bad)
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
