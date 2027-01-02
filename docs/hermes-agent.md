# Configure Hermes Agent with a capped HopBase key

A reply can come from a backup even when your primary route returns 404. Start with an empty fallback list, check the exact model ID and keep the optional Hermes API server off. The CLI can call HopBase directly.

**Offline verification only.** We checked the YAML below against the [Hermes Agent OpenAI gateway starter](https://github.com/detongz/hermes-agent-openai-gateway-starter) using synthetic catalog responses. We did not start Hermes, run live inference or make any paid API calls.

## Configure the outbound model

Use a fresh, isolated profile without tools, scheduled work or saved provider credentials. The default home is `~/.hermes`. If you use a named profile or override `HERMES_HOME`, edit that profile’s files. Follow the [Hermes configuration reference](https://hermesagent.com/docs/user-guide/configuration) and restrict both files to the profile owner.

In `config.yaml`, keep the variable reference literal. The client appends `/chat/completions` to the base URL. The resulting request path should be `/v1/chat/completions`.

```yaml
model:
  provider: custom
  default: deepseek-v4.1-flash-1017
  base_url: "https://api.hop-base.com/v1"
  api_mode: chat_completions
  api_key: "${HERMES_MODEL_API_KEY}"
  context_length: 1000000

agent:
  max_turns: 3
  api_max_retries: 0

fallback_providers: []
```

The [DeepSeek V4.1 Flash 1017 model card](https://hop-base.com/en/docs/models/deepseek-v4.1-flash-1017) gives the sample context length. If you change models, check both the ID and context window. The sample limits agent turns and retries at the agent layer. Other clients and tools can still retry. Set a separate spend limit on the key.

## Reproduce an error offline

From the starter directory with Python 3.10+ and PyYAML 6 installed, save the YAML above as `pilot.yaml`. No key is needed.

```bash
python3 -B scripts/verify_endpoint.py --config pilot.yaml --dry-run
python3 -B scripts/verify_endpoint.py --config pilot.yaml --dry-run --status 404
```

The first command checks for an exact ID in the starter’s fixed mock catalog. The second simulates a 404 and deliberately exits with status 1. Substitute `401`, `402` or `429` for the other cases. To test path validation, change the base suffix to `/v1/v1` in a disposable copy. The checker rejects it with status 2 before reading the mock response.

## Keep the two keys separate

**Outbound, Hermes to HopBase.** Put the following entry in the profile’s private `.env`. Replace the placeholder locally with a dedicated key before using the service. Never commit this file.

```dotenv
HERMES_MODEL_API_KEY=sk-your-hermes-key
```

**Inbound, client to Hermes.** Only clients of the optional [Hermes API server](https://hermesagent.com/docs/user-guide/features/api-server) need its `API_SERVER_KEY`. If you enable it later, generate an independent secret and restrict access to trusted clients. Never reuse the HopBase key. The local server’s model list identifies agents, while HopBase lists upstream models.

Before an authorized run, check `GET /v1/models` and `GET /v1/usage` with the same outbound key on the intended runner. The [HopBase account API](https://hop-base.com/en/docs/reference/account-api) lists both reads as unbilled. Stop if the exact ID is absent, the key is inactive or the available budget is insufficient. Catalog access alone cannot establish that a model will answer.

## Troubleshoot the first failure

Identify the responding server before changing any credentials. Use the [HopBase error reference](https://hop-base.com/en/docs/reference/errors) for outbound failures.

| Status | What to check |
| --- | --- |
| 404 | Inspect the final path for a duplicate `/v1` or a request to `/responses`. If the path is correct, compare `model.default` with the exact ID in the key’s catalog, including the date suffix. |
| 401 | For a local rejection, check the caller’s server key. For HopBase, check the active profile, variable name and key expiry. Restart Hermes after editing the profile. |
| 402 | Stop retries. Check the account balance and remaining key, member and department quotas. A positive account balance can coexist with an exhausted key. |
| 429 | Reduce parallel requests and honor `Retry-After` when supplied. Check whether a tool already completed its work before replaying the turn. |

If you later add [fallback providers](https://hermesagent.com/docs/user-guide/features/fallback-providers), `hermes fallback check` resolves the backup configuration and credentials. Adding `--live` can incur charges. To establish which route served an approved test turn, compare the fallback notice and request logs with a run using only the primary.

## Govern agent spending and access

[HopBase security and enterprise governance](https://hop-base.com/security) describes these controls. Apply them before giving an agent a real key.

1. Issue scoped keys per workflow and environment. Limit model groups, set expiry dates and apply IP restrictions with an allowlist for the runner’s public egress.
2. Set key-level spend limits. If the agent loops, pause its queue and revoke the affected key.
3. Match each job and attempt to the upstream `x-request-id`. Reconcile model, usage, latency and status in the audit logs. Keep credentials and prompt content out of incident reports.

## Create a HopBase account

[Create a HopBase account](https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=pages&utm_campaign=hermes_agent_guide). On Create account, enter your email and the verification code. Review the terms and check the box if you agree, then select Next.

Both registration links are partner referral links. I may earn a commission on qualifying purchases at no extra cost to you.

[Backup registration link without campaign tags](https://api.hop-base.com/login?tab=register&inv=d8cb8ays)
