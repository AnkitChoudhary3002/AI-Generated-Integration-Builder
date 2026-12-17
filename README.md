# CloudEagle AI Integration Builder

CloudEagle is a Streamlit prototype that turns API documentation into a reviewable, read-only Python connector. It supports a built-in Calendly starter profile and OpenAPI/Swagger specifications for other APIs.

This is an MVP for generating and testing integration starters. It does not connect to a production SaaS account or deploy generated code.

## What it does

The app guides you through this workflow:

1. **Analyze documentation** — use the built-in Calendly profile, upload an OpenAPI JSON/YAML file, or provide an HTTPS URL serving an OpenAPI/Swagger document.
2. **Generate a client** — use the deterministic template, or enable optional AI generation through OpenRouter.
3. **Review and download** — inspect the generated `client.py` and README, then download them with a `requirements.txt` in a ZIP file.
4. **Validate and test** — run static checks and mock-API tests against the generated client.
5. **Review readiness** — complete a checklist and record a demo approval. This does not deploy anything.

Generated clients are intended as starting points. Verify authentication, scopes, endpoint parameters, and behavior against the provider's current documentation before using real credentials.

## Requirements

- Python 3.10 or later
- An OpenRouter API key only if you want to use AI generation
- Internet access to install dependencies and, optionally, fetch an OpenAPI document or call OpenRouter

## Install and run

From the repository root, create a virtual environment and install dependencies.

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { New-Item -ItemType File -Path .env }
```

Add the configuration values shown below to `.env` if using AI generation. Then start the app:

```powershell
streamlit run app.py
```

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
touch .env
```

Add the configuration values shown below to `.env` if using AI generation, then run:

```bash
streamlit run app.py
```

Streamlit prints a local URL (usually `http://localhost:8501`) to open in your browser. Stop the server with `Ctrl+C`.

### Configuration

The supported environment variables are:

| Variable | Purpose |
| --- | --- |
| `OPENROUTER_API_KEY` | Required for AI generation. Not required for the deterministic templates. |
| `OPENROUTER_MODEL` | Primary model slug. If omitted, the code default is `openrouter/free`. |
| `OPENROUTER_FALLBACK_MODEL` | Model tried after two unsuccessful primary attempts during AI generation. The code default is `z-ai/glm-5.3:free`. |

Add the following settings to `.env` for AI generation, replacing the key placeholder. Model availability, pricing, and free-tier limits can change. A model slug in `.env` overrides the code default.

```env
OPENROUTER_API_KEY=your-openrouter-api-key
OPENROUTER_MODEL=openrouter/free
OPENROUTER_FALLBACK_MODEL=z-ai/glm-5.3:free
```

These settings use free-model routing, which may have rate limits or become unavailable. Confirm the current model catalog before relying on them. Other model slugs may incur charges.

The app loads `.env` with override enabled, so values in `.env` take precedence over variables set in the shell. Put the key in `.env`, or remove/adjust that variable in `.env` when you intend to use a shell-provided value. Never commit a real `.env` file or API key.

## Using the app

1. Open **Documentation**. The prefilled Calendly documentation page is JavaScript-rendered, so the app uses its clearly labeled built-in Calendly profile rather than scraping that page.
2. For another service, upload its OpenAPI 3 or Swagger 2 JSON/YAML specification, or enter an HTTPS URL that serves one. If the specification does not provide a usable API base URL, enter the API base URL override.
3. Review the detected application, authentication information, and endpoints. The generator only creates methods for analyzed **GET** endpoints.
4. Open **Code generator**. AI generation is off by default. Leave it off to use a deterministic client template; turn it on to call OpenRouter. Review the selected model and generated code before downloading.
5. Use **Testing center** to run static validation and mock tests.
6. Use **Deployment** to review the readiness checklist. Approval is only recorded in the demo; no deployment or production connection occurs.

The model comparison panel makes a separate request for each model and reports a single-run result. It is not a benchmark.

## Implementation overview

The Streamlit interface in [`app.py`](app.py) holds the current analysis, generated package, validation results, mock-test results, and demo approval in Streamlit session state.

| Module | Responsibility |
| --- | --- |
| [`backend/parser.py`](backend/parser.py) | Loads uploaded or fetched OpenAPI/Swagger specs, extracts API metadata and endpoints, infers the base URL, and uses the built-in Calendly profile when the Calendly docs page cannot be parsed as a spec. URL fetching requires HTTPS, rejects private/reserved DNS results, disables redirects, and caps the document size. |
| [`backend/templates.py`](backend/templates.py) | Defines the Calendly client template, creates generic clients from analyzed GET endpoints, and derives client names, environment-variable names, and provider settings. |
| [`backend/generator.py`](backend/generator.py) | Selects deterministic or OpenRouter-based generation. AI generation uses the configured primary model, validates generated output, retries with feedback, and can try the configured fallback model. |
| [`backend/validator.py`](backend/validator.py) | Parses generated Python and checks for selected dangerous patterns, hard-coded secrets, unapproved hosts, and missing request timeouts. These checks are useful safeguards, not a proof of safety. |
| [`backend/sandbox.py`](backend/sandbox.py) | Runs generated code in a separate Python process against fake API responses. The harness disables socket connections and checks behaviors such as retries, pagination, host restrictions, and GET-only calls. |
| [`backend/package.py`](backend/package.py) | Packages generated files and a `requests` requirement into a downloadable ZIP archive. |
| [`tests/test_backend.py`](tests/test_backend.py) | Covers the built-in template, validation, mock behavior, OpenAPI parsing, malformed uploads, and private URL rejection. |

The generated clients use bearer tokens supplied at runtime through provider-specific environment variables (for example, `CALENDLY_ACCESS_TOKEN`). The OpenRouter key is used for AI generation; it is not the generated provider's API credential.

## Run the tests

With the project environment activated:

```bash
python -m pytest
```

The test suite uses local fixtures and mock responses; it does not verify connectivity to a real provider or OpenRouter.

## Safety and limitations

- Generated clients are designed to use GET requests, request timeouts, bounded pagination, and provider-host checks. Review the generated code before use.
- Static validation uses pattern checks and cannot establish that arbitrary code is safe.
- Mock tests use a separate process and fake API responses, but this is **not a hardened sandbox**. Do not execute untrusted generated code in a production environment.
- No real target-provider API calls are made during analysis, validation, or mock tests. Verify the connector against a provider sandbox before production use.
- Deployment is not implemented. The approval screen records a demo decision only.
- The URL fetcher has basic SSRF protections but does not fully mitigate DNS rebinding.

See [`docs/SECURITY.md`](docs/SECURITY.md) for additional production-hardening guidance and [`docs/PRODUCT_SPEC.md`](docs/PRODUCT_SPEC.md) for the product workflow and design intent.
