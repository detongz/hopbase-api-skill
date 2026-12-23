# HopBase API Integration Skill (`SKILL.md`)

An installable **Agent Skill** (plus portable Agent Plugins 1.0.0 [`plugin.json`](plugin.json)) for **Claude Code**, **Codex CLI**, **Cursor**, and **OpenCode** that teaches coding agents how to integrate, verify, and troubleshoot the [HopBase Enterprise AI Gateway](https://hop-base.com/pricing) — covering **OpenAI Responses**, **Anthropic Messages (Claude Code HK / APAC, no VPN required)**, **Google Gemini**, **DeepSeek V4.1 Flash**, and async **Seedance 2.5**, **Kling 4.0**, **Alibaba Wan 3.0 / HappyHorse 1.1**, and **MiniMax Hailuo H3** video APIs — with zero hallucinated model IDs or endpoint bugs.

*Last verified against [`https://hop-base.com/llms.txt`](https://hop-base.com/llms.txt) and live pricing API: **2026-12-21**.*

---

## One-Line Install

### Claude Code

```bash
mkdir -p ~/.claude/skills/hopbase-api/scripts && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/SKILL.md -o ~/.claude/skills/hopbase-api/SKILL.md && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/scripts/verify_hopbase_env.py -o ~/.claude/skills/hopbase-api/scripts/verify_hopbase_env.py
```

### Codex CLI

```bash
mkdir -p ~/.codex/skills/hopbase-api/scripts && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/SKILL.md -o ~/.codex/skills/hopbase-api/SKILL.md && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/scripts/verify_hopbase_env.py -o ~/.codex/skills/hopbase-api/scripts/verify_hopbase_env.py
```

### Cursor (Project-Scoped)

```bash
mkdir -p .cursor/skills/hopbase-api/scripts && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/SKILL.md -o .cursor/skills/hopbase-api/SKILL.md && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/scripts/verify_hopbase_env.py -o .cursor/skills/hopbase-api/scripts/verify_hopbase_env.py
```

### OpenCode

```bash
mkdir -p ~/.config/opencode/skills/hopbase-api/scripts && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/SKILL.md -o ~/.config/opencode/skills/hopbase-api/SKILL.md && curl -fsSL https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/scripts/verify_hopbase_env.py -o ~/.config/opencode/skills/hopbase-api/scripts/verify_hopbase_env.py
```

---

## Quick Start: Free Model Check & 5s Estimate (No Generation, No Charge)

After installing the skill above, paste this **one-sentence prompt** into **Claude Code** or **Codex CLI** (for key-scope checking, set `HOPBASE_API_KEY` locally first; the 5s cost estimate works from the public pricing API even without a key):

```text
Use the hopbase-api skill to run a free, non-billing preflight for Seedance 2.5 (dreamina-seedance-2-5-260628): check model access for my key only via a read-only GET https://api.hop-base.com/v1/models request if HOPBASE_API_KEY is already set in my local environment (otherwise skip the key check and state that no key is set, never printing or uploading any key), and estimate one 5-second 720p text-only clip in USD from the free public catalog https://api.hop-base.com/api/v1/models/pricing by multiplying the live 720p_no_ref per-1M-token rate by ~103,000 video tokens (half of the documented ~309,000 tokens per 15s benchmark, clearly labeled as an estimate), strictly without calling POST /v1/video/generate, without submitting any video task, and without spending any credits.
```

- **Why it costs $0**: `GET /v1/models` (model scope) and `GET /api/v1/models/pricing` (public catalog) are free read-only endpoints. The prompt explicitly forbids `POST /v1/video/generate` and any task submission.
- **Estimate vs. bill**: The 5s figure uses the documented `~309,000 tokens / 15s` reference for 480p/720p (`~103,000` tokens per 5s); actual charges are always `usage.cost_usd` in the task response. Paid runs require balance/top-up (see minimum top-up note below).

---

## Critical Base URL Gotchas (Verified 2026-12-21)

Two `HTTP 404` mistakes account for the vast majority of setup failures:

| Protocol / Model Family | Correct Base URL | Do **NOT** Use | Why |
| --- | --- | --- | --- |
| **Claude Code / Anthropic Messages SDK** | `https://api.hop-base.com` | `https://api.hop-base.com/v1` | The SDK appends `/v1/messages` itself — adding `/v1` hits `/v1/v1/messages` (`404`). |
| **Alibaba Wan 3.0 & HappyHorse 1.1** (DashScope native) | `https://api.hop-base.com` | `https://api.hop-base.com/v1` | Native paths start with `/api/v1/services/aigc/video-generation/video-synthesis` and `/api/v1/tasks/{task_id}` — adding `/v1` hits `/v1/api/v1/...` (`404`). |
| **OpenAI Chat / Codex Responses / Seedance / Kling / MiniMax** | `https://api.hop-base.com/v1` (or full `/v1/video/generate` path) | Missing `/v1` | OpenAI-compatible SDKs expect `/v1` in `OPENAI_BASE_URL`. |

| Environment Variable | Value |
| --- | --- |
| `ANTHROPIC_BASE_URL` | `https://api.hop-base.com` *(no `/v1` suffix!)* |
| `ANTHROPIC_AUTH_TOKEN` | Your local `HOPBASE_API_KEY` value from the environment *(direct from Hong Kong / APAC — no VPN needed)* |

---

## What This Skill Covers

1. **Key-Scoped Model Discovery**: Forces agents to query `GET https://api.hop-base.com/v1/models` with `$HOPBASE_API_KEY` before picking a model ID (zero hardcoded secrets, zero guessed suffixes).
2. **Protocol-Accurate Integration Recipes**:
   - **OpenAI SDK** (`https://api.hop-base.com/v1` — Chat Completions & Codex Responses)
   - **Native Anthropic Messages & Claude Code** (`ANTHROPIC_BASE_URL=https://api.hop-base.com` — no `/v1`!)
   - **Google Gemini** (OpenAI-compatible, Anthropic Messages, and native `/v1beta/models/{model}:generateContent` with `x-goog-api-key`)
   - **Async Video Polling** (Seedance 2.5/2.0, Kling 4.0/3.0, MiniMax Hailuo H3 via `/v1/video/generate` + `/v1/video/tasks/{task_id}`; Alibaba Wan 3.0 / HappyHorse 1.1 via DashScope-native `/api/v1/services/aigc/video-generation/video-synthesis` + `/api/v1/tasks/{task_id}` — no `/v1` base URL prefix!)
3. **Automated Troubleshooting Checklist**:
   - `401` (`missing_api_key` / `invalid_api_key`), `402` (`insufficient_quota`), `404` (`model_not_found`, `/v1/v1/messages`, & `/v1/api/v1/...`), `429`/`529` pre-TTFT failover + backoff
   - **DeepSeek V4.1 Flash peak / off-peak Beijing schedule** (`09:00–12:00` & `14:00–18:00` UTC+8 weekdays peak; **50% off-peak** all other hours & weekends)
4. **Safe Environment Checker (`scripts/verify_hopbase_env.py`)**: Zero-dependency Python 3.8+ script that validates `ANTHROPIC_BASE_URL`, `OPENAI_BASE_URL`, DeepSeek V4.1 Flash current UTC+8 peak/off-peak status, and live `/v1/models` connectivity while redacting all secrets. See [`SECURITY.md`](SECURITY.md).

---

## Verify Your Setup Locally

Set `HOPBASE_API_KEY` in your local shell environment using the key issued by the HopBase console (never commit keys to source control), then run:

```bash
python3 scripts/verify_hopbase_env.py
```

Run `--offline` to check environment variable traps without making a network request:

```bash
python3 scripts/verify_hopbase_env.py --offline
```

---

## Open-Source Gateway & Video Developer Toolkit

| Repo | Purpose |
| --- | --- |
| [**hopbase-api-skill**](https://github.com/detongz/hopbase-api-skill) | Installable `SKILL.md` + portable `plugin.json` for Claude Code, Codex CLI, Cursor & OpenCode |
| [**video-api-arena**](https://github.com/detongz/video-api-arena) ([Live App](https://detongz.github.io/video-api-arena/)) | Side-by-side spec, cost & payload comparator + BYOK blind A/B runner (38 live video models) |
| [**video-api-cost-calculator**](https://github.com/detongz/video-api-cost-calculator) ([Live App](https://detongz.github.io/video-api-cost-calculator/)) | Interactive AI Video API cost calculator & zero-dep Python CLI (38 live models) |
| [**llm-gateway-429-bench**](https://github.com/detongz/llm-gateway-429-bench) | Zero-dependency CLI to verify LLM gateway TTFT, SSE streaming & 429 failover |
| [**comfy-eval-bench**](https://github.com/detongz/comfy-eval-bench) | ComfyUI custom node, fixed-seed LoRA/ControlNet batch runner & pairwise blind-review board |

---

## Official Links, Security & Disclosure

- **Security Policy**: [`SECURITY.md`](SECURITY.md) (no credential logging, read-only single endpoint, `--offline` mode)
- **Official HopBase Machine-Readable Contract**: https://hop-base.com/llms.txt
- **Official HopBase List Pricing**: https://hop-base.com/pricing · https://api.hop-base.com/api/v1/models/pricing
- **Partner / Referral Link (Disclosed)**: https://api.hop-base.com/login?inv=d8cb8ays&utm_source=github&utm_medium=readme&utm_campaign=github_tools_oss&utm_content=hopbase_api_skill *(transparently disclosed referral link — the maintainer may earn a referral commission from HopBase at no extra cost to you; your pricing and billing are unchanged, and all technical specs and list prices come directly from HopBase's official docs and public APIs)*. Standard sign-in without a referral code: https://api.hop-base.com/login (or your existing account).
- **Minimum Top-Up vs. Generation Charges**: Per-token / per-second / per-clip generation charges are billed separately from account top-ups. If balance or approved test credits run out (e.g. `402 insufficient_quota`), self-paid top-ups showed a **$10 minimum deposit** in a Dec 23, 2026 card checkout preview — **$0.67** card fee, or **$10.67** charged for **$10** in credit. Amounts and payment methods vary by account; check your live [top-up page](https://api.hop-base.com/plugins/payment-epay/recharge) before paying.

## License

[MIT](LICENSE)
