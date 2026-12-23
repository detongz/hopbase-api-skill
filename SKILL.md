---
name: hopbase-api-skill
description: Integrate, configure, and troubleshoot the HopBase Enterprise AI Gateway across OpenAI-compatible SDKs, native Anthropic Messages (Claude Code), Google Gemini, DeepSeek V4.1 Flash, and async AI video APIs (Seedance 2.5/2.0, Kling 4.0/3.0, Alibaba Wan 3.0 / HappyHorse 1.1, MiniMax Hailuo H3). Use when connecting an app or coding agent to HopBase, discovering live models for an API key, fixing 401/404/429 gateway errors, or implementing async video polling.
---

# HopBase API Integration Skill

Battle-tested integration contract for the **HopBase Enterprise AI Gateway** (`https://api.hop-base.com`), verified against official live docs (`https://hop-base.com/llms.txt`, `2026-12-17`).

## Core Rules (Read Before Editing Code)

1. **Never hardcode or log API keys.** Read credentials only from local environment variables (`HOPBASE_API_KEY`, or existing per-family vars such as `ANTHROPIC_AUTH_TOKEN`, `OPENAI_API_KEY`, `HOPBASE_CLAUDE_API_KEY`). If unset, stop and instruct the user to export it locally—never ask them to paste a real key into chat.
2. **Always discover live models first.** Every HopBase key is scoped to the package/groups selected in the console. Call `GET https://api.hop-base.com/v1/models` and **only use exact model IDs returned for that key**. Never guess, shorten, or strip version/region suffixes (such as `-1214` or `-sg`).
3. **Never add `/v1` to `ANTHROPIC_BASE_URL`.** The Anthropic SDK appends `/v1/messages` itself. Setting `https://api.hop-base.com/v1` causes `/v1/v1/messages` (`HTTP 404`).
4. **Make minimal, reversible edits.** Preserve other providers and unrelated app behavior. Run one minimal non-streaming smoke test (plus one streaming test if the app streams), then report changed files, model ID, endpoint, and HTTP status.

---

## Step 1: Discover Active Models & Verify Environment

Run the bundled read-only checker (logs zero secrets; prints only redacted prefix + discovered model IDs):

```bash
python3 scripts/verify_hopbase_env.py
```

Or query `/v1/models` directly with Python's standard library (reads `HOPBASE_API_KEY` from your environment without logging it):

```python
import json, os, urllib.request

req = urllib.request.Request(
    "https://api.hop-base.com/v1/models",
    headers={"Authorization": f"Bearer {os.environ['HOPBASE_API_KEY']}"},
)
with urllib.request.urlopen(req, timeout=15) as resp:
    models = json.loads(resp.read().decode())
    print([m["id"] for m in models.get("data", [])])
```

---

## Step 2: Copy-Paste Integration Recipes

### 2.1 OpenAI SDK (`/v1` — Chat Completions & Codex Responses)

- **Base URL**: `https://api.hop-base.com/v1`
- **Auth**: `Authorization: Bearer $HOPBASE_API_KEY`
- **Endpoints**: `POST /v1/chat/completions` · `POST /v1/responses` (Codex / OpenAI Responses) · `POST /v1/images/generations`

```python
import os
from openai import OpenAI

client = OpenAI(
    api_key=os.environ["HOPBASE_API_KEY"],
    base_url="https://api.hop-base.com/v1",
)

resp = client.chat.completions.create(
    model="<MODEL_ID_FROM_V1_MODELS>",  # e.g. deepseek-v4.1-flash-1214
    messages=[{"role": "user", "content": "Reply with ok"}],
    max_tokens=64,
)
print(resp.choices[0].message.content)
```

```ts
import OpenAI from "openai";

const client = new OpenAI({
  apiKey: process.env.HOPBASE_API_KEY,
  baseURL: "https://api.hop-base.com/v1",
});
```

### 2.2 Native Anthropic Messages & Claude Code (NO `/v1` Suffix!)

> **CRITICAL**: `ANTHROPIC_BASE_URL` MUST be `https://api.hop-base.com` — **NO `/v1` suffix**!
> Always pass `max_tokens` (if omitted, it defaults to 4096 and truncates long responses).

**Claude Code environment:**

Set these two variables in your local shell environment (without committing secrets):

| Variable | Value |
| --- | --- |
| `ANTHROPIC_BASE_URL` | `https://api.hop-base.com` *(no `/v1` suffix)* |
| `ANTHROPIC_AUTH_TOKEN` | Value of your local `HOPBASE_API_KEY` environment variable |

*(Note: `~/.claude/settings.json` `env` values override shell variables—check both if a 401/404 persists.)*

**Anthropic Python SDK:**

```python
import os
import anthropic

client = anthropic.Anthropic(
    api_key=os.environ["HOPBASE_API_KEY"],
    base_url="https://api.hop-base.com",  # NO /v1 suffix!
)

msg = client.messages.create(
    model="<CLAUDE_MODEL_FROM_V1_MODELS>",  # e.g. claude-sonnet-5-5
    max_tokens=1024,
    messages=[{"role": "user", "content": "Reply with ok"}],
)
print(msg.content[0].text)
```

*Model-specific notes (verified 2026-12-17):*
- On `claude-opus-5-5`, thinking is always on; do not pass `thinking: {"type": "disabled"}` or `budget_tokens` (returns `400`). Control depth via `output_config.effort` and use `tool_choice: "auto"` (not `any`/`tool`).

### 2.3 Google Gemini (OpenAI-Compatible & Native `/v1beta`)

- **OpenAI Chat / Responses / Anthropic Messages**: Supported on both *Gemini Value (AI Studio / Vertex)* and *Gemini Official Direct (Enterprise)* groups.
- **Native Gemini Protocol** (*Gemini Official Direct (Enterprise)* group only):
  - **Base URL**: `https://api.hop-base.com` (`GOOGLE_GEMINI_BASE_URL=https://api.hop-base.com`)
  - **Endpoint**: `POST /v1beta/models/{model}:generateContent` (or `:streamGenerateContent?alt=sse`, `:countTokens`)
  - **Auth**: `x-goog-api-key: $HOPBASE_API_KEY` (or `?key=`)

```python
import json, os, urllib.request

model = "<GEMINI_MODEL_FROM_V1_MODELS>"
url = f"https://api.hop-base.com/v1beta/models/{model}:generateContent"
payload = json.dumps(
    {"contents": [{"role": "user", "parts": [{"text": "Reply with ok"}]}]}
).encode()
req = urllib.request.Request(
    url,
    data=payload,
    headers={
        "x-goog-api-key": os.environ["HOPBASE_API_KEY"],
        "Content-Type": "application/json",
    },
)
with urllib.request.urlopen(req, timeout=30) as resp:
    print(json.loads(resp.read().decode()))
```

### 2.4 Async Video Generation & Polling (Seedance / Kling / MiniMax / Wan 3.0)

All video models are **asynchronous**. Terminal task responses include signed download URLs in `outputs` (**valid for 24 hours**, `410` after — download promptly!) and actual billing in `usage.cost_usd` (USD) / `usage.cost` (CNY).

| Family | Submit Endpoint | Poll Endpoint | Request Shape |
| --- | --- | --- | --- |
| **Seedance 2.5 / 2.0** (`dreamina-seedance-*`, `doubao-seedance-*`) | `POST /v1/video/generate` | `GET /v1/video/tasks/{task_id}` | `{"model", "content": [{"type":"text","text":"..."}], "duration", "resolution", "ratio"}` |
| **Kling 4.0 / 3.0 / 2.6 / Avatar** (`kling-v4`, `kling-v3`, ...) | `POST /v1/video/generate` | `GET /v1/video/tasks/{task_id}` | `{"model", "prompt", "duration", "resolution", "aspect_ratio", "audio"}` |
| **MiniMax Hailuo H3** (`MiniMax-H3`, `MiniMax-H3-Max`, `MiniMax-H3-SelfHosted`) | `POST /v1/video/generate` | `GET /v1/video/tasks/{task_id}` | `{"model", "content": [{"type":"text","text":"..."}], "duration", "resolution", "ratio"}` |
| **Alibaba Wan 3.0 / HappyHorse 1.1** (`wan3.0-video`, `happyhorse-1.1-t2v`) | `POST /api/v1/services/aigc/video-generation/video-synthesis` | `GET /api/v1/tasks/{task_id}` | `{"model", "input": {"prompt": "..."}, "parameters": {"resolution": "1080P", "duration": 5}}` |

> **DashScope / Wan 3.0 Base URL Trap (NO `/v1` suffix!):** Alibaba Wan 3.0 and HappyHorse 1.1 mirror DashScope's native paths (`/api/v1/...`). Set your base URL to `https://api.hop-base.com` **without** `/v1`, otherwise requests become `/v1/api/v1/services/...` and return `HTTP 404`.

**Python Async Video Polling Recipe (Seedance / Kling / MiniMax):**

```python
import json, os, time, urllib.request

API_KEY = os.environ["HOPBASE_API_KEY"]
HEADERS = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}

def req_json(url, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

# Example: Seedance 2.5 (verify model ID via GET /v1/models first)
submit = req_json(
    "https://api.hop-base.com/v1/video/generate",
    {
        "model": "dreamina-seedance-2-5-260628",
        "content": [{"type": "text", "text": "An orange cat running across a sunny meadow"}],
        "duration": 5,
        "resolution": "720p",
        "ratio": "16:9",
        "generate_audio": False,
        "watermark": False,
    },
)
task_id = submit.get("id") or submit.get("task", {}).get("id")

while True:
    task = req_json(f"https://api.hop-base.com/v1/video/tasks/{task_id}")
    status = task.get("status", "").lower()
    if status in ("completed", "failed", "cancelled"):
        print("Status:", status, "Cost USD:", task.get("usage", {}).get("cost_usd"))
        print("Outputs (download within 24h):", task.get("outputs"))
        break
    time.sleep(5)
```

*(Note on Seedance 2.0 real-person reference images: upload via `POST /v1/sd/assets`, poll `GET /v1/sd/assets/{asset_id}` until `Active`, then reference as `asset://<id>` to avoid submit-time `input_sensitive` rejections. Seedance 2.5 does not support the asset route.)*

---

## Step 3: Automated Troubleshooting Checklist

Always branch on **HTTP status + machine error code** (`error.code` on OpenAI-compatible routes; `error.type` on Anthropic `/v1/messages`), never on English/localized `error.message` text.

| Symptom / Status | Root Cause | Action |
| --- | --- | --- |
| **`401` `missing_api_key` / `invalid_api_key`** | Env var unset, whitespace/quotes in key, wrong header, or key revoked. | Run `python3 scripts/verify_hopbase_env.py`. Confirm `HOPBASE_API_KEY` starts with `sk-` and check `~/.claude/settings.json` for stale overrides. |
| **`402` `insufficient_quota`** | Account balance depleted **or** this specific key's spend cap is reached. | Check both account balance and per-key quota in `https://api.hop-base.com/login` before topping up. |
| **`404` on `/v1/v1/messages`** | **`/v1` suffix trap!** `ANTHROPIC_BASE_URL` was set to `https://api.hop-base.com/v1` instead of `https://api.hop-base.com`. | Remove trailing `/v1` from `ANTHROPIC_BASE_URL`. |
| **`404` `model_not_found`** | Model ID is not in the groups attached to this API key, or protocol mismatch (e.g., Claude-only key hitting `/v1/responses`). | Re-run `GET /v1/models` with the active key and pick an exact returned ID; match endpoint to model protocol. |
| **`429` / `529` (`user_concurrency_limit`, `apikey_concurrency_limit`, or upstream overload)** | HopBase automatically executes **pre-TTFT failover** across pooled redundant capacity for classifiable 4xx/5xx errors; if retries exhaust, the original error code is replayed intact (never swallowed). Requests failing before producing output are **not billed**. | Implement bounded exponential backoff with jitter (`1s, 2s, 4s, 8s`, max 3–4 retries) on idempotent calls and inspect per-key concurrency limits. |
| **Unexpected DeepSeek V4.1 Flash bill variance** | **DeepSeek V4.1 Flash peak vs. off-peak schedule (Beijing Time, UTC+8)**: **Peak** is **Monday–Friday `09:00–12:00` and `14:00–18:00` UTC+8** (`$0.2941` in / `$0.005882` cached / `$1.176` out per 1M tokens list price). **All other hours and all weekend hours bill at HALF PRICE** (priced by request completion timestamp). Applies to `deepseek-v4.1-flash-1214`, `deepseek-v4.1-flash-1017`, `deepseek-v4.1-flash`, and `deepseek-v4.1-flash-1017-sg`. (`deepseek-v4-pro*` and `deepseek-v4-flash*` are flat all-day rates.) | Schedule batch / offline DeepSeek V4.1 Flash workloads outside `09:00–12:00` & `14:00–18:00` UTC+8 weekdays to capture 50% off-peak pricing automatically. |

---

## Official References & Disclosure

- Machine-readable contract (`llms.txt`): https://hop-base.com/llms.txt
- Official list pricing & model catalog: https://hop-base.com/pricing · https://api.hop-base.com/api/v1/models/pricing
- AI Video Cost Calculator: https://detongz.github.io/video-api-cost-calculator/
- Partner / referral sign-up link (disclosed): https://api.hop-base.com/login?inv=d8cb8ays — using it may earn the maintainer a referral commission from HopBase at no extra cost to you. Standard sign-in without a referral code: https://api.hop-base.com/login (or use an existing account).
- Minimum top-up vs. generation charges: Per-token / per-second / per-clip generation charges are separate from account top-ups. If balance or approved test credits are insufficient (e.g. `402 insufficient_quota`), self-paid top-ups showed a $10 minimum deposit plus a $0.67 card fee ($10.67 charged for $10 in credit) in a Dec 23, 2026 card checkout preview. Amounts and payment methods vary by account — check the live top-up page (https://api.hop-base.com/plugins/payment-epay/recharge) before paying.
