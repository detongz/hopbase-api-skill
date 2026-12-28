# Running Claude Code in T3 Code, Alma, or Orca Without Mixing Your Subscription (Pay-Per-Token Failover)

> **What this guide adds:** T3 Code (`pingdotgg/t3code`), Alma (`yetone/alma`), and Orca all orchestrate coding agents differently from traditional chat wrappers. Below is the exact per-tool configuration split—showing where to put `CLAUDE_CONFIG_DIR` vs. built-in provider base URLs—so your primary Claude subscription stays untouched and you never hit the `/v1/v1/messages` 404 trap.

[Create a HopBase account](https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=guide&utm_campaign=t3code_alma_orca_failover). On Create account, enter your email and the six-digit verification code. Review the terms and check the box if you agree, then select Next. *(Partner referral link — same official list pricing for you, supports our testing.)*

Backup registration link without campaign tags: https://api.hop-base.com/login?tab=register&inv=d8cb8ays

---

## 1. Why One Generic Setup Guide Breaks Across T3 Code, Alma, and Orca

| Tool | How it actually connects to models | Where HopBase plugs in |
| --- | --- | --- |
| **T3 Code** (`pingdotgg/t3code`) | BYOS control plane around local **Claude Code / Codex CLI** (no built-in API relay dropdown) | Per-instance `CLAUDE_CONFIG_DIR` + `ANTHROPIC_BASE_URL` & `ANTHROPIC_AUTH_TOKEN` |
| **Alma** (`yetone/alma`) | **Two layers:** (1) Built-in chat/agent engine with provider settings; (2) **Herdr** managing local Claude Code / Codex CLI sessions | Built-in engine: Settings → Providers → **Anthropic** (or **OpenAI**) with custom Base URL; Herdr: underlying CLI profile |
| **Orca** | Multi-agent workspace driving local **Claude Code / Codex / OpenCode** sessions | Isolated CLI config dir or shell env per worktree/session |

---

## 2. The Two Failure Modes That Burn Time

1. **The `/v1/v1/messages` 404 trap:** Claude Code appends `/v1/messages` automatically to `ANTHROPIC_BASE_URL`.
   - **Wrong:** `ANTHROPIC_BASE_URL=https://api.hop-base.com/v1` → requests `https://api.hop-base.com/v1/v1/messages` (**HTTP 404**).
   - **Right:** `ANTHROPIC_BASE_URL=https://api.hop-base.com` (no trailing `/v1`).
2. **Global `~/.claude/settings.json` clobbering your main subscription:** Editing your global file switches *every* session at once. Use a dedicated `CLAUDE_CONFIG_DIR` so your normal Claude Pro/Max sessions stay clean and only overflow/parallel workers hit pay-per-token billing.

---

## 3. Isolated Setup for T3 Code, Orca, and Alma (Herdr)

Create a separate Claude Code config folder (keeps your default `~/.claude` untouched):

```bash
mkdir -p ~/.claude-hopbase
cat <<'EOF' > ~/.claude-hopbase/settings.json
{
  "env": {
    "ANTHROPIC_BASE_URL": "https://api.hop-base.com",
    "ANTHROPIC_AUTH_TOKEN": "REPLACE_WITH_YOUR_HOPBASE_KEY"
  }
}
EOF
```

### Verify with a $0 preflight check before sending any paid prompt

```bash
curl -sS https://api.hop-base.com/v1/models   -H "Authorization: Bearer ${HOPBASE_API_KEY:?Set HOPBASE_API_KEY locally}" | head -c 400
```

- **In T3 Code:** Add a dedicated Claude Code instance pointing `CLAUDE_CONFIG_DIR=~/.claude-hopbase` (or inject `ANTHROPIC_BASE_URL=https://api.hop-base.com` and `ANTHROPIC_AUTH_TOKEN` in that instance's environment settings).
- **In Orca / Alma Herdr:** Launch overflow CLI sessions with `CLAUDE_CONFIG_DIR=~/.claude-hopbase claude` so primary subscription sessions keep running uninterrupted.

---

## 4. Alma Built-In Agent Engine (Settings → Providers)

If you use Alma's own built-in model runner (outside Herdr):

1. Open **Settings → Providers → Add Provider**.
2. For Claude models (with tool calling & extended thinking): choose **Anthropic**, set **Base URL** to `https://api.hop-base.com`, paste your HopBase API key, save, and click **Fetch Models**.
3. For OpenAI-compatible models (GPT / DeepSeek / Qwen / Gemini): choose **OpenAI** (or **Custom**), set **Base URL** to `https://api.hop-base.com/v1`, paste your key, and save.

---

## 5. Pricing & Billing Notes (Verified Against Official Docs)

- HopBase bills pay-as-you-go prepaid credits at published official list prices; verify current per-model rates on the [HopBase pricing page](https://hop-base.com/pricing) and check key balance/limits via `$0` `GET https://api.hop-base.com/v1/usage`.
- No subscription is required; check current payment options and any processor fee shown at checkout before topping up.

---

## 中文速查（T3 Code / Alma / Orca 接入 HopBase 避坑）

1. **三家架构别混为一谈**：T3 Code 和 Orca 本身没有「第三方中转站下拉列表」，都是在后台管你本机的 Claude Code / Codex CLI；Alma 分两层——自带引擎可在 `Settings → Providers` 里选 `Anthropic` 或 `OpenAI` 填自定义 `Base URL`，而 Herdr 管本地 CLI 同样走 CLI 配置。
2. **两条铁律**：
   - Claude Code 的 `ANTHROPIC_BASE_URL` 必须填 `https://api.hop-base.com`（**不能带 `/v1`**，否则请求 `/v1/v1/messages` 直接 404）；
   - 用独立目录 `CLAUDE_CONFIG_DIR=~/.claude-hopbase` 放备用 `settings.json`，别直接覆写全局 `~/.claude/settings.json` 把主订阅弄串。
3. **注册入口**：[直达 HopBase 注册页](https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=guide&utm_campaign=t3code_alma_orca_failover)（在创建账户页填写邮箱和六位验证码，阅读并勾选同意条款后点下一步；通过此合作邀请链注册价格不变，支持我们持续实测）。
   - 净备链（参数被截断时直接复制）：`https://api.hop-base.com/login?tab=register&inv=d8cb8ays`
