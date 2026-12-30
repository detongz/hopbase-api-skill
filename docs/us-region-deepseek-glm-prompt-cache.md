# US-Region DeepSeek & GLM + Claude Opus 5.6: Multi-Model Routing & Prompt Cache Check

*Verified against HopBase live public pricing API (`GET https://api.hop-base.com/api/v1/models/pricing`) and official docs (`https://hop-base.com/en/docs/protocols/us-region`, `https://hop-base.com/llms.txt`) on 2026-12-29.*

> **Disclosure:** Partner referral links below carry no extra cost to you. Official prices below are USD list prices per 1M tokens fetched from HopBase's public pricing endpoint (enterprise volume billing is handled via HopBase sales).

## Why Prompt Cache Hit Rates Decide Your Real Agent Bill

In multi-turn coding and office agents (Claude Code, Codex CLI, Alma, OpenCode), system prompts and repository context repeat on almost every turn. When prompt caching hits at 90%+, the **cached input rate** dominates your bill — not the headline uncached input price.

HopBase exposes dedicated **US Data Center** IDs (`-us`) for DeepSeek and GLM alongside Anthropic `claude-opus-5-6` and `claude-sonnet-5-6`, all supporting OpenAI Chat Completions, OpenAI Responses, and Anthropic Messages (`/v1/messages`, no `/v1` suffix):

| Model ID | Group | Official List Price (USD / 1M tokens: In / Cached / Out) | Context Window |
|---|---|---|---|
| `deepseek-v4.1-flash-us` | DeepSeek US Data Center | **$0.283** / **$0.028** / **$1.131** | 1M (image input supported) |
| `deepseek-v4-flash-us` | DeepSeek US Data Center | **$0.424** / **$0.042** / **$1.272** | 1M |
| `deepseek-v4-pro-us` | DeepSeek US Data Center | **$1.272** / **$0.127** / **$3.816** | 1M |
| `glm-5.3-us` | GLM US Data Center | **$1.131** / **$0.283** / **$3.957** | 1M |
| `glm-5.2-us` | GLM US Data Center | **$1.10** / **$0.275** / **$3.851** | 1M |
| `claude-opus-5-6` | Claude | **$4.00** / **$0.20** / **$20.00** | 1M |
| `claude-sonnet-5-6` | Claude | **$2.00** / **$0.10** / **$10.00** | 1M |

*The `-us` suffix is part of the model ID — do not strip or rename it. Confirm exact access on your key with a free `GET https://api.hop-base.com/v1/models` call.*

## Claude Code Configuration (`-us` Models with Full 1M Context)

Because Claude Code defaults unknown model IDs to 200K context compaction, explicitly set `CLAUDE_CODE_MAX_CONTEXT_TOKENS=1000000`:

```bash
export ANTHROPIC_BASE_URL="https://api.hop-base.com"
export ANTHROPIC_AUTH_TOKEN="$HOPBASE_API_KEY"
export ANTHROPIC_MODEL="deepseek-v4.1-flash-us"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="deepseek-v4-flash-us"
export CLAUDE_CODE_MAX_CONTEXT_TOKENS="1000000"
claude
```

To switch to `claude-opus-5-6` or `claude-sonnet-5-6` on the same gateway, only change `ANTHROPIC_MODEL` (ensure your key includes the corresponding group in the console).

## Verify Prompt Cache Reads in One Non-Streaming Check

Streaming chat responses omit `usage.cost_usd`, so verify cache reads with a short non-streaming call or Console Usage CSV export:

```bash
curl -sS https://api.hop-base.com/v1/chat/completions   -H "Authorization: Bearer ${HOPBASE_API_KEY:?Set HOPBASE_API_KEY locally}"   -H "Content-Type: application/json"   -d '{
    "model": "deepseek-v4.1-flash-us",
    "messages": [{"role": "user", "content": "Reply with OK only."}]
  }' | python3 -c "import sys,json; u=json.load(sys.stdin).get('usage',{}); print('usage:', u)"
```

Look for `prompt_tokens_details.cached_tokens` (OpenAI format) or `cache_read_input_tokens` (Anthropic `/v1/messages` format) on turn 2+ of a long-context session.

## Get Started on HopBase

- **Create account (partner referral link, no extra cost):** https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=repo&utm_campaign=us_region_prompt_cache
- On Create account, enter your email and the verification code. Review the terms and check the box if you agree, then select Next. (To sign in with Google or GitHub instead, select Login at the bottom of the page, review and check the terms box, then choose your provider.)
- **Backup link without campaign tags:** https://api.hop-base.com/login?tab=register&inv=d8cb8ays
- **Official US Region docs:** https://hop-base.com/en/docs/protocols/us-region
