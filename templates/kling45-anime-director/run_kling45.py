#!/usr/bin/env python3
"""Preview a Kling 4.5 job offline, optionally submit once or resume by ID."""
import argparse
import json
import os
import re
import sys
import time
from decimal import Decimal
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

# Display rates from https://hop-base.com/en/docs/models/kling-v4-5-preview
RATES = {"480p": Decimal("0.05882"), "1080p": Decimal("0.2206")}
TASK_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,255}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def https_url(value):
    try:
        parts = urlsplit(value)
        if (parts.scheme == "https" and parts.hostname and parts.username is None
                and not parts.fragment and not re.search(r"[\s\\]", value)):
            _ = parts.port  # validate port before any request
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected an HTTPS URL without credentials or fragment")


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--execute", action="store_true", help="allow HTTP and billable submission")
    mode.add_argument("--dry-run", action="store_true", help="offline preview (default)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--prompt-file", type=Path)
    source.add_argument("--prompt")
    source.add_argument("--resume", metavar="TASK_ID", help="poll only, never submit")
    parser.add_argument("--base-url", type=https_url, default="https://api.hop-base.com")
    parser.add_argument("--duration", type=int, choices=range(3, 46), metavar="3-45")
    parser.add_argument("--resolution", choices=RATES)
    parser.add_argument("--first-frame", type=https_url)
    parser.add_argument("--last-frame", type=https_url)
    parser.add_argument("--show-output", action="store_true", help="print private result URLs")
    args = parser.parse_args(argv)
    if "?" in args.base_url or urlsplit(args.base_url).path.rstrip("/") not in ("", "/v1"):
        parser.error("use a trusted HTTPS origin with optional /v1")
    root = args.base_url.rstrip("/")
    args.base_url = root if root.endswith("/v1") else root + "/v1"
    if args.resume is not None:
        if not TASK_ID.fullmatch(args.resume):
            parser.error("invalid task ID")
        if any((args.duration, args.resolution, args.first_frame, args.last_frame)):
            parser.error("--resume cannot change a generation request")
        return args, None

    if args.last_frame and not args.first_frame:
        parser.error("--last-frame requires --first-frame")
    try:
        prompt = args.prompt_file.read_text(encoding="utf-8-sig") if args.prompt_file else args.prompt
    except (OSError, UnicodeError):
        parser.error("cannot read UTF-8 prompt file")
    prompt = prompt.strip()
    if not 1 <= len(prompt) <= 2500:
        parser.error("provide 1–2500 prompt characters")
    payload = dict(model="kling-v4-5-preview", prompt=prompt,
                   duration=args.duration or 5, resolution=args.resolution or "480p")
    if args.first_frame:
        payload["images"] = [{"url": url, "usage": role} for role, url in
                             (("first_frame", args.first_frame), ("last_frame", args.last_frame))
                             if url]
    return args, payload


def request(url, key, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = Request(url, data=data, headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        result = json.load(response)
    if not isinstance(result, dict):
        raise ValueError("unexpected response")
    return result


def poll(args, key, task_id):
    print("Task ID:", task_id, " | Resume with --resume", task_id, "--execute", flush=True)
    url = args.base_url + "/video/tasks/" + task_id
    for _ in range(180):
        result = request(url, key)
        task = result.get("task", result)
        if not isinstance(task, dict):
            raise ValueError("missing task")
        status = task.get("status")
        if status in ("completed", "failed"):
            usage = result.get("usage") or task.get("usage") or {}
            cost = usage.get("cost_usd") if isinstance(usage, dict) else None
            print(status, "usage.cost_usd =", cost if isinstance(cost, (float, int)) else "unavailable")
            if status == "failed":
                return 1
            if args.show_output:
                for url in task.get("outputs") or []:
                    if isinstance(url, str) and url.startswith("https://"):
                        print(json.dumps(url.replace(key, "[redacted]")))
            else:
                print("Resume with --show-output to view private links (expire after 24h).")
            return 0
        if status not in ("queued", "processing", "pending", "running"):
            raise ValueError("unknown status")
        time.sleep(5)
    print("Polling limit reached. Resume the same task.", file=sys.stderr)
    return 1


def main(argv=None):
    args, payload = parse_args(argv)
    key = os.getenv("HOPBASE_API_KEY", "").strip()
    if payload:
        rate = RATES[payload["resolution"]]
        seconds = payload["duration"]
        print(f"Official list estimate: {seconds}s × ${rate}/s = ${seconds * rate} USD")
        print("Actual charge = official price × group multiplier")
        print("POST", args.base_url + "/video/generate")
        preview = dict(payload)
        if "images" in preview:
            preview["images"] = [dict(frame, url="[redacted]") for frame in payload["images"]]
        prompt = re.sub(r"https?://\S+|sk-[\w-]+|Bearer\s+\S+", "[redacted]", payload["prompt"], flags=re.I)
        preview["prompt"] = prompt.replace(key, "[redacted]") if key else prompt
        print(json.dumps(preview, ensure_ascii=False, indent=2), flush=True)
    else:
        print("GET", args.base_url + "/video/tasks/" + args.resume)
    if not args.execute:
        print("Dry run. No network requests or spending.")
        return 0
    if not key:
        print("Set HOPBASE_API_KEY locally for --execute.", file=sys.stderr)
        return 2

    task_id = args.resume
    try:
        if payload:
            result = request(args.base_url + "/video/generate", key, payload)
            task_id = result.get("id") or result.get("task_id") or result.get("task", {}).get("id")
            if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id) or task_id == key:
                raise ValueError("missing task ID")
        return poll(args, key, task_id)
    except (OSError, HTTPException, ValueError, AttributeError, KeyboardInterrupt) as error:
        reason = "HTTP " + str(error.code) if isinstance(error, HTTPError) else type(error).__name__
        print(reason, "Check existing tasks before retrying. Use --resume to avoid duplicate charges.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
