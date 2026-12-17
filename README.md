# HopBase API Integration Skill (`SKILL.md`)

An installable **Agent Skill** for **Claude Code**, **Codex CLI**, **Cursor**, and **OpenCode** that teaches coding agents how to integrate, verify, and troubleshoot the [HopBase Enterprise AI Gateway](https://hop-base.com/pricing) with zero hallucinated model IDs or endpoint bugs.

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

## What This Skill Covers

1. **Key-Scoped Model Discovery**: Forces agents to query `GET https://api.hop-base.com/v1/models` with `$HOPBASE_API_KEY` before picking a model ID (zero hardcoded secrets, zero guessed suffixes).
2. **Protocol-Accurate Integration Recipes**:
   - **OpenAI SDK** (`https://api.hop-base.com/v1` — Chat Completions & Codex Responses)
   - **Native Anthropic Messages & Claude Code** (`ANTHROPIC_BASE_URL=https://api.hop-base.com` — explicitly prevents the `/v1/v1/messages` `404` trap!)
   - **Google Gemini** (OpenAI-compatible, Anthropic Messages, and native `/v1beta/models/{model}:generateContent` with `x-goog-api-key`)
   - **Async Video Polling** (Seedance 2.5/2.0, Kling 4.0/3.0, MiniMax Hailuo H3 via `/v1/video/generate` + `/v1/video/tasks/{task_id}`; Alibaba Wan 3.0 / HappyHorse 1.1 via `/api/v1/services/aigc/video-generation/video-synthesis` + `/api/v1/tasks/{task_id}`)
3. **Automated Troubleshooting Checklist**:
   - `401` (`missing_api_key` / `invalid_api_key`), `402` (`insufficient_quota`), `404` (`model_not_found` & `/v1/v1/messages`), `429`/`529` pre-TTFT failover + backoff
   - **DeepSeek V4.1 Flash peak / off-peak Beijing schedule** (`09:00–12:00` & `14:00–18:00` UTC+8 weekdays peak; **50% off-peak** all other hours & weekends)
4. **Safe Environment Checker (`scripts/verify_hopbase_env.py`)**: Zero-dependency Python 3.8+ script that validates `ANTHROPIC_BASE_URL`, `OPENAI_BASE_URL`, DeepSeek V4.1 Flash current UTC+8 peak/off-peak status, and live `/v1/models` connectivity while redacting all secrets.

---

## Verify Your Setup Locally

```bash
export HOPBASE_API_KEY="sk-your-key"
python3 scripts/verify_hopbase_env.py
```

Run `--offline` to check environment variable traps without making a network request:

```bash
python3 scripts/verify_hopbase_env.py --offline
```

---

## Companion Tool & Official Links

- **Interactive AI Video API Cost Calculator**: https://detongz.github.io/video-api-cost-calculator/ ([repo](https://github.com/detongz/video-api-cost-calculator))
- **Official HopBase Machine-Readable Contract**: https://hop-base.com/llms.txt
- **Official HopBase List Pricing**: https://hop-base.com/pricing
- **Partner / Referral Link (Disclosed)**: https://hop-base.com/?inv=d8cb8ays (transparently disclosed referral link; all technical specifications and list prices in this repository come directly from HopBase's official documentation and public APIs).

## License

[MIT](LICENSE)
