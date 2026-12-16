# Security model and safeguards

## MVP safeguards
- Generated connector is read-only and uses GET requests.
- Credentials are read from environment variables.
- HTTP requests include timeouts.
- Rate-limit retry and page-count controls are included.
- Code is parsed before package download.
- Production approval is gated on validation, mock tests and human checklist.

## Important distinction
The current "sandbox" runs generated code in a separate Python process against a fake API with sockets disabled. It is not a hardened environment. Before real use, run generated code in an ephemeral container with no secrets, restricted egress (provider host only), CPU/memory/time limits and a read-only filesystem. Never execute untrusted generated code inside the Streamlit process.

## Before production
- Run generated code in an ephemeral container/VM with non-root UID, read-only filesystem, dropped Linux capabilities, seccomp/AppArmor, CPU/memory/PID/time limits.
- Deny network access by default; allow only explicitly approved provider API domains through an egress proxy.
- Resolve DNS and validate every redirect to prevent SSRF and DNS rebinding; block loopback, link-local, RFC1918 and cloud metadata IP ranges.
- Keep secrets outside the LLM prompt, generated source, logs and downloadable artifacts.
- Apply OAuth least privilege; prefer read-only scopes.
- Require human review of generated scopes and endpoint mappings.
- Add dependency/SAST scanning, SBOM, artifact signing and immutable audit logs.
- Add staged rollout, health checks, alerting, kill switch and rollback.
