# Security Policy

## Scope

This repository ships documentation (`SKILL.md`), a portable plugin manifest (`plugin.json`), and a single read-only, zero-dependency Python environment checker (`scripts/verify_hopbase_env.py`).

## Security & Privacy Guarantees

- **No credential logging:** `scripts/verify_hopbase_env.py` never prints, writes, or transmits full API keys. Local output is redacted to a short prefix and character length (for example, `sk-1*** (len=51)`).
- **No hardcoded secrets:** Credentials are read solely from local environment variables (such as `HOPBASE_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, or `OPENAI_API_KEY`).
- **Transparent endpoint behavior:**
  - The checker makes only **one** optional read-only HTTP request: `GET https://api.hop-base.com/v1/models` with `Authorization: Bearer <key>`.
  - No telemetry, analytics, third-party endpoints, or credential forwarding exist anywhere in this repository.
  - Pass `--offline` (`python3 scripts/verify_hopbase_env.py --offline`) to validate environment variable formatting and base URL traps without making any network request.
- **Zero third-party dependencies:** `scripts/verify_hopbase_env.py` uses the Python 3.8+ standard library only.

## Reporting a Vulnerability

If you discover a security issue (such as accidental secret leakage, unsafe shell instructions, or manifest/script vulnerabilities):

1. **Do not** open a public issue containing real API keys, tokens, or private account details.
2. Report privately via [GitHub Security Advisories](https://github.com/detongz/hopbase-api-skill/security/advisories/new) on this repository (preferred), or open a public issue describing the defect with all secrets redacted.
3. Include reproduction steps, affected file(s), and any suggested fix.

Expected initial acknowledgment is within **72 hours**.

## Rotating Exposed Keys

If you accidentally paste or commit an API key, revoke and rotate it immediately in the provider console (`https://api.hop-base.com/login`). This repository does not store or recover credentials.
