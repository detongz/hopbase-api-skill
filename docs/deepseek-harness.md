# DeepSeek Harness (dsh) on HopBase

If `deepseek-chat` returns `404 model_not_found`, first check which IDs your key can use. The [settings.yaml template](../templates/dsh/settings.yaml) gives DeepSeek and GLM one provider and Claude a second one. You can check both without sending a paid prompt.

## 1. List the models your key can use

In Bash, load the key in the terminal that will start `dsh`. Skip the prompt if your secret manager already exports `HOPBASE_API_KEY`.

```bash
read -rsp 'HopBase API key: ' HOPBASE_API_KEY
echo
export HOPBASE_API_KEY
```

Run this read-only **$0** `GET /v1/models` check with Python 3. It lists the exact IDs for each configured key and keeps the key values out of the output.

```python
import json
import os
from urllib.error import HTTPError
from urllib.request import Request, urlopen

for name in ("HOPBASE_API_KEY", "HOPBASE_CLAUDE_API_KEY"):
    key = os.getenv(name, "").strip()
    if not key:
        print(name, "unset, skipping")
        continue
    request = Request("https://api.hop-base.com/v1/models",
                      headers={"Authorization": "Bearer " + key})
    try:
        with urlopen(request, timeout=15) as response:
            ids = sorted(m["id"] for m in json.load(response)["data"])
        print(name, *ids, sep="\n  ")
    except HTTPError as error:
        print(name, "HTTP", error.code)
```

For Claude, repeat the Bash prompt and export with `HOPBASE_CLAUDE_API_KEY`, then rerun the check. If one key covers both families, you can instead run `export HOPBASE_CLAUDE_API_KEY="$HOPBASE_API_KEY"`.

## 2. Configure `$DSH_HOME/settings.yaml`

Copy the [template](../templates/dsh/settings.yaml) below. If `providers` already exists, merge only its children. **Keep only IDs listed under the matching variable in step 1.** Remove a provider if you have no matching models. Keep credentials out of YAML and Git.

```yaml
providers:
  hopbase:
    api: openai-completions
    baseURL: https://api.hop-base.com/v1
    apiKeyEnv: HOPBASE_API_KEY
    models:
      - id: deepseek-v4.1-flash-1214
      - id: deepseek-v4.1-flash-1017-sg
      - id: deepseek-v4.1-flash-us
      - id: deepseek-v4-pro-us
      - id: glm-5.3-us
  hopbase-claude:
    api: anthropic-messages
    baseURL: https://api.hop-base.com
    apiKeyEnv: HOPBASE_CLAUDE_API_KEY
    models:
      - id: claude-sonnet-5-6
```

Restart `dsh` from that terminal and select your provider and model. Stop before sending a prompt if you only want to check setup. Listing a model confirms key access. An actual prompt can incur charges.

## 3. Diagnose a 401 or 404

| Symptom | What to check |
| --- | --- |
| `401 missing_api_key` | Check that `apiKeyEnv` names the variable exported in the terminal that started `dsh`. Restart after exporting it. |
| `401 invalid_api_key` | Check for extra spaces, a truncated key or a revoked credential. Replace the value locally and repeat step 1. |
| `404 model_not_found` | Replace `deepseek-chat` with an exact returned ID. Keep dates and `-sg` or `-us` suffixes. If the ID is missing, check the key’s model groups before retrying. |
| `404` on `/chat/completions` | Set the DeepSeek/GLM base URL to `https://api.hop-base.com/v1` so the path is `/v1/chat/completions`. |
| `404` on `/v1/v1/messages` | Use `anthropic-messages` with `https://api.hop-base.com` for Claude. The client adds `/v1/messages`. |

See HopBase’s [dsh setup](https://hop-base.com/en/docs/tools/deepseek-harness) and [error codes](https://hop-base.com/en/docs/reference/errors).

## Public list prices

[HopBase pricing feed](https://api.hop-base.com/api/v1/models/pricing) checked 2027-01-01. Rates are in **USD per 1M tokens**, rounded to four significant digits where needed. The table shows peak rates for models with time-based pricing.

| Model ID | Route | Input | Cached input | Output |
| --- | --- | ---: | ---: | ---: |
| `deepseek-v4.1-flash-1214` | DeepSeek Official | $0.2941 | $0.005882 | $1.176 |
| `deepseek-v4.1-flash-1017-sg` | DeepSeek Singapore Data Center | $0.2941 | $0.005882 | $1.176 |
| `deepseek-v4.1-flash-us` | DeepSeek US Region | $0.283 | $0.028 | $1.131 |
| `deepseek-v4-pro-us` | DeepSeek US Region | $1.272 | $0.127 | $3.816 |
| `glm-5.3-us` | GLM US Region | $1.131 | $0.283 | $3.957 |

- **[Flash 1214](https://hop-base.com/en/docs/models/deepseek-v4.1-flash-1214) and [Singapore](https://hop-base.com/en/docs/protocols/deepseek)** peak Monday–Friday at 01:00–04:00 and 06:00–10:00 UTC (09:00–12:00 and 14:00–18:00 UTC+8). All three rates drop by 50% outside those windows, including weekends.
- **[US Region](https://hop-base.com/en/docs/protocols/us-region)** has separate pricing. US DeepSeek peaks daily from 08:00 to 22:00 UTC+8, including weekends. Its off-peak rates are 50% lower. [GLM-5.3 US](https://hop-base.com/en/docs/models/glm-5.3-us) has no time-of-day adjustment.

The request completion time determines the rate. For streaming requests, check actual charges in **Console → Usage**.

## Need a key?

[Create a HopBase account](https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=repo&utm_campaign=dsh_2027). Both registration links are partner referrals. I may earn a commission at no extra cost to you.

On **Create account**, enter your email and verification code. Review the terms, check the box if you agree, then select **Next**.

[Backup link without campaign tags](https://api.hop-base.com/login?tab=register&inv=d8cb8ays)
