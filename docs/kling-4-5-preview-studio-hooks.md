# Kling 4.5 Preview Studio Workflow: Three Hooks, One Approved Packshot

*Verified against HopBase live public pricing API (`GET https://api.hop-base.com/api/v1/models/pricing`) and official Kling docs (`https://hop-base.com/en/docs/models/kling-v4-5-preview`) on 2026-12-29.*

> **Disclosure:** Partner referral links below carry no extra cost to you; actual billed spend equals the official USD list price multiplied by your API key's group multiplier and is reconciled in `usage.cost_usd` once a task completes.

## Why studios use `kling-v4-5-preview` for ad hook testing

When a client approves the final product packshot, testing three different opening hooks usually forces a team to re-render the whole spot three times or wrestle with mismatched end frames.

`kling-v4-5-preview` supports **first/last-frame image-to-video** (`3–45s`, `480p` draft or `1080p` final, native sound included at no extra surcharge) over the unified HopBase async endpoint (`POST /v1/video/generate` + `GET /v1/video/tasks/{task_id}`):

- Keep the **approved packshot as `last_frame`** across all three variants.
- Swap only **`first_frame`** (e.g., Hook A: can snap, Hook B: citrus spin, Hook C: ice splash).
- Prepare both frames in **9:16** for vertical ads — with input frames, the output follows the input image's aspect ratio (`aspect_ratio` is ignored).
- Draft in **`480p` ($0.0588/s official list)** to validate pacing, then re-run only the winning hook at **`1080p` ($0.2206/s official list)**.

## 2026-12-29 Official List Pricing Comparison (USD, before group multiplier)

Confirm exact models available to your key first with `$0` `GET https://api.hop-base.com/v1/models`.

| Model ID | Billing Unit | Official List Rate (USD) | Best Studio Role |
|---|---|---|---|
| `kling-v4-5-preview` | Per output second | `480p` **$0.0588/s** · `1080p` **$0.2206/s** (audio included) | 3–45s single takes + first/last-frame ad hook variants |
| `kling-v4` | Per output second | `720p` **$0.1471/s** · `1080p` **$0.2206/s** (audio included) | 3–30s text-to-video & first-frame image-to-video |
| `dreamina-seedance-2-5-260628` | Per 1M video tokens | `720p` no-ref **$10.7/1M** · with-ref **$6.4/1M**; `1080p` no-ref **$11.7/1M** · with-ref **$7.0/1M** | Multi-reference character/scene continuity |
| `MiniMax-H3-SelfHosted` | Per output second | `480p` **$0.0437/s** · `768p` **$0.0552/s** · `1080p` **$0.0735/s** · `4K` **$0.1103/s** | High-volume 1080p/4K background/B-roll generation (slower 3–6 min queue) |

*Note: HopBase does not list `Seedance 2.6` or `Veo` as of 2026-12-29. Media specs on `kling-v4-5-preview` are validated at runtime (failed tasks are not billed); result URLs expire 24 hours after completion.*

## Safe Async Submission & Polling Guard (Zero Double-Billing)

Never blindly retry `POST /v1/video/generate` after a network timeout. Save the returned `task_id` immediately and poll `GET /v1/video/tasks/{task_id}` until terminal state (`completed` / `failed` / `cancelled`), then read `usage.cost_usd`.

```python
import json, os, time, urllib.request

BASE = "https://api.hop-base.com"
KEY = os.environ["HOPBASE_API_KEY"]
HEADERS = {"Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}

def req(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, headers=HEADERS, method=method)
    with urllib.request.urlopen(r, timeout=30) as resp:
        return json.loads(resp.read().decode())

# 1. $0 preflight: confirm kling-v4-5-preview is enabled on this key
models = {m["id"] for m in req("GET", "/v1/models").get("data", [])}
assert "kling-v4-5-preview" in models, "Add Kling Official group to this key first"

# 2. Submit one 480p draft variant (swap first_frame per hook, reuse last_frame packshot)
# Uncomment only when ready to spend balance:
# job = req("POST", "/v1/video/generate", {
#     "model": "kling-v4-5-preview",
#     "prompt": "Fast macro product opening transitioning smoothly into the final packshot.",
#     "first_frame": "https://example.com/hook-a-9x16.png",
#     "last_frame": "https://example.com/approved-packshot-9x16.png",
#     "resolution": "480p",
#     "duration": 5,
# })
# task_id = job["id"]  # Persist task_id before polling!
# while True:
#     st = req("GET", f"/v1/video/tasks/{task_id}")
#     if st.get("status") in ("completed", "failed", "cancelled"):
#         print("status:", st.get("status"), "cost_usd:", st.get("usage", {}).get("cost_usd"))
#         break
#     time.sleep(10)
```

## Get Started on HopBase

- **Create account (partner referral link, no extra cost):** https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=repo&utm_campaign=kling45_studio_hooks
- On Create account, enter your email and the verification code. Review the terms and check the box if you agree, then select Next. (To sign in with Google or GitHub instead, select Login at the bottom of the page, review and check the terms box, then choose your provider.)
- **Backup link without campaign tags:** https://api.hop-base.com/login?tab=register&inv=d8cb8ays
- **Official Kling docs:** https://hop-base.com/en/docs/media/kling · https://hop-base.com/en/docs/models/kling-v4-5-preview
