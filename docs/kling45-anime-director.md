# Kling 4.5 Anime Director on HopBase · 可灵动漫提示词

Use [nuyoah-ai-works/kling45-anime-director](https://github.com/nuyoah-ai-works/kling45-anime-director) by [@nanyuan0412](https://x.com/nanyuan0412) (南鸢, [MIT](https://github.com/nuyoah-ai-works/kling45-anime-director/blob/main/LICENSE)) to write and lint the prompt. The upstream Skill stays prompt/lint-only. This independent [downstream runner](../templates/kling45-anime-director/run_kling45.py) takes the approved text, with no upstream code bundled. It defaults to **`--dry-run`**. No key, network or spending is needed for previews.

## 1. Check the shot · 检查提示词

Save the final Chinese or English prompt as UTF-8 `shot.txt` (1–2,500 characters). Leave out the review notes, Markdown fences and API settings. Match the duration to the shot. From this repository’s root, use Python 3.8+ with no packages to install.

```bash
runner=templates/kling45-anime-director/run_kling45.py
python3 "$runner" --prompt '雨停了，纸船漂过灯笼的倒影。镜头贴着水面缓缓跟进。' --dry-run
python3 "$runner" --prompt-file shot.txt --duration 30
python3 "$runner" --prompt-file shot.txt --duration 30 --resolution 1080p
```

Inspect the JSON locally. The runner hides frame URLs and common credential patterns. Prompt text is visible, so keep secrets out of it. HopBase uses the exact ID `kling-v4-5-preview` and accepts whole seconds from **3–45** (default 5). Every clip includes sound at no extra charge.

## 2. Budget the draft and final · 先试片再成片

| Pass | Official USD per second | 30 seconds |
| --- | ---: | ---: |
| 480p draft (runner default) | $0.05882 | $1.76460 ≈ $1.76 |
| 1080p final (API default if resolution is omitted) | $0.2206 | $6.6180 ≈ $6.62 |

A **480p draft costs about 73% less** than an equally long 1080p draft. Check the timing and sound before paying for a final. Each render is a separate generation. Both 30-second passes together estimate to **$8.38**. A final can differ from the draft. There is no 720p tier.

The runner multiplies the displayed [model card](https://hop-base.com/en/docs/models/kling-v4-5-preview) rates exactly. The [public pricing feed](https://api.hop-base.com/api/v1/models/pricing) retains more decimals. **Actual charge = official price × group multiplier**. Check terminal `usage.cost_usd` with the creating key. [Public prices](https://hop-base.com/pricing) checked 2027-01-01 · [Enterprise inquiry](https://hop-base.com/#contact).

## 3. Optional first and last frames · 首尾帧

```bash
python3 "$runner" --prompt-file shot.txt --duration 5 \
  --first-frame https://cdn.example.com/start.png \
  --last-frame https://cdn.example.com/end.png
```

Replace the examples with reachable HTTPS images you have rights to use. The runner sets `images[].usage` to `first_frame` and optionally `last_frame`. A last frame needs a first frame. Frames determine aspect ratio. For text-to-video omit both flags. Preview rejects `usage=reference` and reference videos. Media validation may fail after submission. See [Kling parameters](https://hop-base.com/en/docs/media/kling).

## 4. Submit once · 确认后付费生成

Load your own `HOPBASE_API_KEY` from a local secret manager. Check that the **Kling Official** group exposes the exact model via the read-only [environment checker](../scripts/verify_hopbase_env.py) (`GET /v1/models`). For a trusted alternative endpoint, pass `--base-url https://your-gateway.example/v1` consistently. The default is `https://api.hop-base.com/v1`. The selected host receives the key and prompt on execution.

**Paid submission** · Run this only when ready to spend. It sends one `POST /v1/video/generate`, prints the task ID immediately and polls every five seconds. Save the ID.

```bash
python3 "$runner" --prompt-file shot.txt --duration 30 --resolution 480p --execute
```

## 5. Recover and download · 断点续查

If polling stops, use the same key, host and ID. This command only makes `GET /v1/video/tasks/{task_id}` requests. Omit `--execute` to preview the path offline.

```bash
python3 "$runner" --resume ktEXAMPLE --execute --show-output
```

Keep the signed result URL private. Download within 24 hours of completion. Polling again does not extend expiry. If the POST timed out before returning an ID, check `GET /v1/video/tasks?page=1&limit=20` or the console before submitting anything else. A second POST can incur a second charge. See the [video task guide](https://hop-base.com/en/docs/media/video).

## Need a key? · 注册

[Create a HopBase account](https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=skill&utm_campaign=kling45_anime_director) · [Backup link without campaign tags](https://api.hop-base.com/login?tab=register&inv=d8cb8ays)

I’m a HopBase partner. Both links are partner referrals and I may earn a commission at no extra cost to you. The upstream author is independent of this integration.
