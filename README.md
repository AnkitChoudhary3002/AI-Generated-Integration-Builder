# CloudEagle AI Integration Builder (MVP v2)

A prototype that turns SaaS API documentation into a reviewed, read-only integration starter. It is an MVP, not a production system.

## What is implemented
- **Parser:** reads an uploaded OpenAPI 3 / Swagger JSON or YAML file, or fetches one from an HTTPS URL (private/loopback addresses blocked, redirects off, 2 MB cap). Calendly's docs page is JavaScript-rendered, so a clearly labelled built-in starter profile is used for it.
- **Generator:** a deterministic Calendly starter template by default. Optionally, AI generation through **OpenRouter** (OpenAI-compatible API) with a default model of `anthropic/claude-sonnet-5.5`, a repair loop (up to 2 retries with the failure report), and an escalation to `anthropic/claude-opus-5.5`. Verify exact model slugs at openrouter.ai/models.
- **Generated client:** GET-only; users listing via organization memberships; bounded pagination (`max_pages`, `truncated` flag); retries on 429 (Retry-After), 5xx and network errors; bearer token only sent to the provider host; logging without secrets.
- **Static validation:** syntax, prohibited constructs (eval/exec/subprocess/sockets/non-GET calls), hard-coded secrets, host allow-list, request timeouts.
- **Mock API tests (Calendly profile):** runs the generated client in a separate Python process against a fake API with sockets disabled. It checks paging across pages, per-user usage counts, 429 retry, endless-cursor stop, foreign-host refusal and GET-only behaviour.
- **Model comparison panel:** generates with several models on the same API and reports static and mock-test results, plus time.
- **Approval gating:** deployment stays locked until validation, mock tests and the checklist pass. Production deployment itself is disabled.
- **Tests:** `python -m pytest` (7 tests, including negative cases).

## Not implemented / limitations
1. No real provider connectivity is tested; mock tests use a fake API. Test against a real sandbox account yourself.
2. The mock-test process is not a hardened container. For customers, run generated code in an ephemeral, network-restricted container (see `docs/SECURITY.md`).
3. Executable mock tests exist for the Calendly profile only; other APIs get static checks.
4. Non-OpenAPI documentation pages are not scraped. Upload a spec.
5. DNS-rebinding is not fully mitigated in the URL fetcher.
6. The model comparison is a small single-run sample, not a benchmark.
7. Confirm OAuth scopes, endpoint parameters and rate limits against current Calendly docs.

## Run
```bash
pip install -r requirements.txt
cp .env.example .env        # add OPENROUTER_API_KEY (never commit it)
export OPENROUTER_API_KEY=... 
streamlit run app.py
python -m pytest
```
Windows PowerShell: `$env:OPENROUTER_API_KEY="your-key"`.
AI generation is off by default, and the app works without a key.
