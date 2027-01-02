#!/usr/bin/env python3
import ast
import base64
import contextlib
import html as html_lib
import io
import json
import os
import pathlib
import re
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import types
import urllib.error
import urllib.parse
import urllib.request
import unittest
from unittest import mock

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL_ROOT = REPO_ROOT / "SKILL.md"
SKILL_NESTED = REPO_ROOT / "skills/hopbase-api/SKILL.md"
SCRIPT_ROOT = REPO_ROOT / "scripts/verify_hopbase_env.py"
SCRIPT_NESTED = REPO_ROOT / "skills/hopbase-api/scripts/verify_hopbase_env.py"
README_PATH = REPO_ROOT / "README.md"
INDEX_HTML = REPO_ROOT / "index.html"
PLUGIN_JSON = REPO_ROOT / "plugin.json"

MOCK_KEY = "sk-mock-skill-key-556677"


class FakeResponse(object):
    def __init__(self, payload, headers=None, status=200):
        self._payload = payload
        self.headers = headers or {}
        self.status = status

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def forbid_network(*args, **kwargs):
    raise AssertionError("Real socket network access is forbidden in mock tests")


class MockUrlopen(object):
    def __init__(self):
        self.calls = []
        self.poll_counts = {}

    def __call__(self, req, timeout=None, **kwargs):
        url = req.full_url
        method = req.get_method()
        headers = {k.lower(): v for k, v in req.header_items()}
        body = json.loads(req.data.decode("utf-8")) if getattr(req, "data", None) else None
        self.calls.append((method, url, body, headers))

        assert "api.hop-base.com" in url, "Unexpected host: " + url

        if url.endswith("/v1/models"):
            assert method == "GET"
            return FakeResponse(
                {
                    "object": "list",
                    "data": [
                        {"id": "kling-v4-5-preview"},
                        {"id": "claude-sonnet-5-6"},
                        {"id": "deepseek-v4.1-flash-1017-sg"},
                        {"id": "gpt-image-2.6-flare"},
                    ],
                }
            )

        if url.endswith("/v1/video/generate") and method == "POST":
            assert body["model"] == "kling-v4-5-preview"
            assert body["resolution"] in ("480p", "1080p"), "Kling 4.5 Preview only supports 480p/1080p"
            assert body["resolution"] != "720p"
            assert 3 <= body["duration"] <= 45
            return FakeResponse({"id": "vid_1", "task": {"id": "vid_1"}})

        if method == "GET" and "/v1/video/tasks/" in url:
            n = self.poll_counts.get(url, 0) + 1
            self.poll_counts[url] = n
            assert n <= 5
            if n < 2:
                return FakeResponse({"status": "processing"})
            return FakeResponse(
                {
                    "status": "completed",
                    "outputs": ["https://cdn.example.com/out.mp4"],
                    "usage": {"cost_usd": 1.02941176, "cost": 7.0, "currency": "CNY"},
                }
            )

        if url.endswith("/v1/images/generations") and method == "POST":
            mid = body["model"]
            if mid.startswith("gpt-image-"):
                assert "response_format" not in body
                assert body["size"] != "1K"
            if headers.get("prefer") == "respond-async":
                return FakeResponse({"task_id": "imgtask_1", "status": "pending"})
            b64 = base64.b64encode(b"fake-image-bytes").decode("ascii")
            return FakeResponse(
                {
                    "created": 1766600000,
                    "data": [{"b64_json": b64}],
                    "usage": {
                        "input_tokens": 10,
                        "output_tokens": 200,
                        "total_tokens": 210,
                        "cost_usd": 0.01234567,
                        "cost": 0.084,
                        "currency": "CNY",
                    },
                }
            )

        if url.startswith("https://api.hop-base.com/v1/images/tasks"):
            parsed = urllib.parse.urlparse(url)
            qs = urllib.parse.parse_qs(parsed.query)
            assert parsed.path == "/v1/images/tasks", "Image task ID must NOT be in path"
            assert qs.get("task_id") == ["imgtask_1"], "task_id query param missing"
            n = self.poll_counts.get("imgtask", 0) + 1
            self.poll_counts["imgtask"] = n
            assert n <= 5
            if n < 2:
                return FakeResponse({"task_id": "imgtask_1", "status": "processing"})
            return FakeResponse(
                {
                    "task_id": "imgtask_1",
                    "status": "completed",
                    "result_content": "![image](/assets-runtime/test.png)",
                    "usage": {"cost_usd": 0.0336, "cost": 0.22848, "currency": "CNY"},
                }
            )

        if url.endswith("/v1/chat/completions") and method == "POST":
            assert body.get("stream") is False
            return FakeResponse(
                {
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
                    "usage": {"prompt_tokens": 5, "completion_tokens": 2, "cost_usd": 0.00012345, "cost": 0.00084, "currency": "CNY"},
                },
                headers={"X-HopBase-Cost-USD": "0.00012345"},
            )

        if "/v1beta/models/" in url and url.endswith(":generateContent") and method == "POST":
            return FakeResponse(
                {
                    "candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}}],
                    "usageMetadata": {"totalTokenCount": 6},
                },
                headers={"X-HopBase-Cost-USD": "0.00005"},
            )

        raise AssertionError("Unexpected URL in mock: {} {}".format(method, url))


def make_fake_openai_module():
    mod = types.ModuleType("openai")

    class FakeCompletions(object):
        def create(self, **kwargs):
            assert kwargs.get("model") == "deepseek-v4.1-flash-1017-sg"
            assert kwargs.get("max_tokens") == 64
            return types.SimpleNamespace(
                choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="ok"))],
                usage=types.SimpleNamespace(cost_usd=0.00012345, cost=0.00084, currency="CNY"),
            )

    class OpenAI(object):
        def __init__(self, api_key=None, base_url=None, **kwargs):
            assert api_key == MOCK_KEY
            assert base_url == "https://api.hop-base.com/v1"
            self.chat = types.SimpleNamespace(completions=FakeCompletions())

    mod.OpenAI = OpenAI
    return mod


def make_fake_anthropic_module():
    mod = types.ModuleType("anthropic")

    class FakeRawResponse(object):
        def __init__(self):
            self.headers = {"x-hopbase-cost-usd": "0.00042", "x-hopbase-cost": "0.002856"}

        def parse(self):
            return types.SimpleNamespace(
                content=[types.SimpleNamespace(text="ok")],
                usage=types.SimpleNamespace(cost_usd=0.00042, cost=0.002856, currency="CNY"),
            )

    class FakeWithRaw(object):
        def create(self, **kwargs):
            assert kwargs.get("max_tokens") == 1024
            assert kwargs.get("model")
            return FakeRawResponse()

    class FakeMessages(object):
        def __init__(self):
            self.with_raw_response = FakeWithRaw()

    class Anthropic(object):
        def __init__(self, api_key=None, base_url=None, **kwargs):
            assert api_key == MOCK_KEY
            assert base_url == "https://api.hop-base.com", "Anthropic base_url must be root URL without /v1"
            self.messages = FakeMessages()

    mod.Anthropic = Anthropic
    return mod


def exec_python_snippet_mocked(code):
    tree = ast.parse(code)
    buf = io.StringIO()
    net = MockUrlopen()
    fake_modules = {
        "openai": make_fake_openai_module(),
        "anthropic": make_fake_anthropic_module(),
    }
    env = {
        "HOPBASE_API_KEY": MOCK_KEY,
        "ANTHROPIC_AUTH_TOKEN": MOCK_KEY,
        "OPENAI_API_KEY": MOCK_KEY,
    }
    with mock.patch.dict(os.environ, env, clear=False), \
         mock.patch.dict(sys.modules, fake_modules, clear=False), \
         mock.patch.object(urllib.request, "urlopen", net), \
         mock.patch.object(socket, "socket", forbid_network), \
         mock.patch.object(socket, "create_connection", forbid_network), \
         mock.patch.object(time, "sleep", lambda _s: None), \
         contextlib.redirect_stdout(buf):
        exec(compile(tree, "<snippet>", "exec"), {"__name__": "__main__"})
    out = buf.getvalue()
    assert MOCK_KEY not in out, "Mock key leaked to stdout!"
    return out, net.calls


def md_blocks(text, lang):
    return re.findall(r"```" + lang + r"\s*\n([\s\S]*?)```", text)


class MirrorAndManifestTests(unittest.TestCase):
    def test_skill_copies_and_scripts_synced(self):
        root_lines = SKILL_ROOT.read_text(encoding="utf-8").splitlines()
        nest_lines = SKILL_NESTED.read_text(encoding="utf-8").splitlines()
        self.assertEqual(root_lines[1], "name: hopbase-api-skill")
        self.assertEqual(nest_lines[1], "name: hopbase-api")
        self.assertEqual(root_lines[0], nest_lines[0])
        self.assertEqual(root_lines[2:], nest_lines[2:], "SKILL.md bodies must be identical after frontmatter name")

        self.assertEqual(SCRIPT_ROOT.read_bytes(), SCRIPT_NESTED.read_bytes())
        self.assertEqual((REPO_ROOT / "SECURITY.md").read_bytes(), (REPO_ROOT / "skills/hopbase-api/SECURITY.md").read_bytes())
        self.assertTrue((REPO_ROOT / ".nojekyll").exists(), ".nojekyll required so GitHub Pages serves raw SKILL.md and scripts")

        plugin = json.loads(PLUGIN_JSON.read_text(encoding="utf-8"))
        self.assertEqual(plugin["version"], "0.4.0")
        self.assertNotIn("homepage", plugin)
        self.assertIsInstance(plugin["author"], dict)
        self.assertEqual(plugin["author"]["name"], "Detong Zhang")
        self.assertEqual(plugin["author"]["url"], "https://github.com/detongz")
        self.assertLessEqual(len(plugin["keywords"]), 10)


class LinkAndDisclosureTests(unittest.TestCase):
    def test_no_forbidden_patterns_and_utm_links(self):
        bad_home_inv = "hop-base.com" + "/?inv="
        bad_dbl_login = "/" + "/login"
        bad_login_user = "misha" + "netizen"
        allowed_prefix = "https://api.hop-base.com/login?tab=register&inv=d8cb8ays&utm_source=github&utm_medium=tool&utm_campaign="
        backup = allowed_prefix.split("&utm_source=")[0]
        source = allowed_prefix.split("&utm_medium=")[0]
        doc_campaigns = {
            "docs/enterprise-coding-video-gateways-2027.md": ("pages", "enterprise_gateways_2027"),
            "docs/hermes-agent.md": ("pages", "hermes_agent_guide"),
            "docs/FAQ.md": ("faq", "hopbase_technical_faq"),
            "docs/deepseek-harness.md": ("repo", "dsh_2027"),
            "docs/kling45-anime-director.md": ("skill", "kling45_anime_director"),
            "docs/kling-4-5-preview-studio-hooks.md": ("repo", "kling45_studio_hooks"),
            "docs/t3code-alma-orca-claude-code.md": ("guide", "t3code_alma_orca_failover"),
            "docs/us-region-deepseek-glm-prompt-cache.md": ("repo", "us_region_prompt_cache"),
        }

        for p in REPO_ROOT.rglob("*"):
            if not p.is_file() or ".git" in p.parts or "__pycache__" in p.parts:
                continue
            if ".test-tmp-" in p.name or ".snip-tmp-" in p.name:
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")
            rel = str(p.relative_to(REPO_ROOT))
            self.assertEqual(text.count(bad_home_inv), 0, "Forbidden home inv URL in " + rel)
            self.assertEqual(text.count(bad_dbl_login), 0, "Forbidden double-slash login in " + rel)
            self.assertEqual(text.count(bad_login_user), 0, "Forbidden login name literal in " + rel)
            urls = re.findall(r"https://[^\s\"'<>)]*inv=[^\s\"'<>)]*", text)
            if rel in doc_campaigns:
                medium, campaign = doc_campaigns[rel]
                primary = source + "&utm_medium=" + medium + "&utm_campaign=" + campaign
                self.assertEqual({url.rstrip("`") for url in urls}, {primary, backup}, rel)
                self.assertIn("partner referral", text.lower(), rel)
                self.assertIn("backup", text.lower(), rel)
                continue
            for url in urls:
                if rel in ("README.md", "index.html") and url == backup:
                    self.assertIn("Backup registration link without campaign tags", text)
                    continue
                self.assertTrue(url.startswith(allowed_prefix), "Bad referral URL in {}: {}".format(rel, url))

        technical_tokens = [
            "kling-v4-5-preview",
            "gpt-image-2.6-flare",
            "gpt-image-2.6-sunburst",
            "gemini-nano-banana-3",
            "deepseek-v4.1-flash-1017-sg",
            "Seedance 2.6",
            "Veo",
            "usage.cost_usd",
            "GET /v1/models",
            "2026-12-25",
        ]
        for rel in ["SKILL.md", "skills/hopbase-api/SKILL.md", "README.md", "index.html"]:
            t = (REPO_ROOT / rel).read_text(encoding="utf-8")
            for tok in technical_tokens:
                self.assertIn(tok, t, "{} missing required token {}".format(rel, tok))
            self.assertNotIn('export ANTHROPIC_BASE_URL="https://api.hop-base.com/v1"', t)

        for rel in ["README.md", "index.html"]:
            t = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertEqual(len(re.findall(re.escape(backup) + r'(?=["\)])', t)), 1)
            self.assertIn(allowed_prefix, t)
            for stale_quote in ["$10.67", "minimum top-up preview", "minimum deposit"]:
                self.assertNotIn(stale_quote, t.lower(), rel)
            for tok in ["https://hop-base.com/blog/ai-api-payment-methods-alipay-wechat-card", "#first-payment", "order number", "amount to be credited", "Example only", "$7.60", "referral commission", "inv=d8cb8ays", "quota.unlimited", "is_active", "/v1/usage", "#check-402"]:
                self.assertIn(tok, t, "{} missing disclosed external-page token {}".format(rel, tok))

        plugin_text = PLUGIN_JSON.read_text(encoding="utf-8")
        for rel in ["SKILL.md", "skills/hopbase-api/SKILL.md"]:
            t = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("partner of HopBase", t)
            self.assertIn("[SECURITY.md](SECURITY.md)", t)
            self.assertTrue((REPO_ROOT / rel).parent.joinpath("SECURITY.md").is_file())
        for rel, t in [
            ("SKILL.md", (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")),
            ("skills/hopbase-api/SKILL.md", (REPO_ROOT / "skills/hopbase-api/SKILL.md").read_text(encoding="utf-8")),
            ("plugin.json", plugin_text),
        ]:
            for forbidden in ["inv=", "utm_", "$10 (~$10.67 w/ card fee)", "$10.67", "card fee", "recharge", "payment-epay", "referral commission"]:
                self.assertNotIn(forbidden, t, "{} must stay free of promo token {}".format(rel, forbidden))

    def test_display_pages_cta_keep_referral_code(self):
        bad_home_inv = "hop-base.com" + "/?inv="
        bad_dbl_login = "/" + "/login"
        for rel in ["index.html", "README.md"]:
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("recharge", text.lower(), rel + " must not expose recharge path")
            self.assertNotIn("payment-epay", text.lower(), rel + " must not expose payment-epay URL")
            self.assertNotIn(bad_home_inv, text)
            self.assertNotIn(bad_dbl_login, text)
            bare = re.findall(r"https://api\.hop-base\.com/login(?![?/\w])", text)
            self.assertEqual(len(bare), 1, rel + " must keep exactly 1 clean backup login link")
            self.assertIn("tab=register", text, rel + " missing tab=register")
            self.assertIn("inv=d8cb8ays", text, rel + " missing inv=d8cb8ays")
            self.assertIn("On Create account, enter your email and the six-digit verification code. Review the terms and check the box if you agree, then select Next.", text, rel + " missing email and terms instructions")
            bare_lines = [
                line for line in text.splitlines()
                if re.search(r"https://api\.hop-base\.com/login(?![?/\w])", line)
            ]
            for line in bare_lines:
                self.assertIn("clean link without referral code", line, rel + " backup link must be labeled")
            import html as html_mod
            import urllib.parse
            for href in re.findall(r'href="([^"]*login[^"]*)"', text):
                href_dec = html_mod.unescape(href)
                if "inv=" not in href_dec:
                    self.assertEqual(href_dec, "https://api.hop-base.com/login", rel + " unexpected login href " + href_dec)
                else:
                    qs = urllib.parse.parse_qs(urllib.parse.urlsplit(href_dec).query)
                    self.assertEqual(qs.get("tab"), ["register"], href_dec)
                    self.assertEqual(qs.get("inv"), ["d8cb8ays"], href_dec)

        html_text = INDEX_HTML.read_text(encoding="utf-8")
        self.assertIn('rel="canonical" href="https://detongz.github.io/hopbase-api-skill/"', html_text)
        for mid in ["kling-v4-5-preview", "gpt-image-2.6-flare", "gpt-image-2.6-sunburst", "gemini-nano-banana-3", "deepseek-v4.1-flash-1017-sg"]:
            self.assertIn('data-skill-row="{}"'.format(mid), html_text)


class EnterpriseGatewayGuideTests(unittest.TestCase):
    path = "docs/enterprise-coding-video-gateways-2027.md"

    def test_evidence_and_procurement_checks(self):
        guide = (REPO_ROOT / self.path).read_text(encoding="utf-8")
        opening = guide.split("## ", 1)[0]
        for phrase in ("Detong · HopBase Partner", "independent HopBase partner",
                       "2027-01-02", "zero live paid benchmarks"):
            self.assertIn(phrase, opening)
        matrix, checks = guide.split("## 5 procurement verification checks")
        for vendor, domain in (
            ("OpenRouter", "openrouter.ai"), ("Portkey", "portkey.ai"),
            ("LiteLLM Proxy", "docs.litellm.ai"), ("fal.ai", "fal.ai"),
            ("LLM Gateway", "docs.llmgateway.io"), ("HopBase", "hop-base.com"),
        ):
            with self.subTest(vendor=vendor):
                self.assertIn("[{}](https://{}/".format(vendor, domain), matrix)
                self.assertEqual(matrix.count("| " + vendor + " |"), 2)
        for term in ("Kling 4.5 Preview", "Seedance 2.5", "MiniMax H3", "HappyWan",
                     "Verify with vendor", "IP allowlists", "CSV"):
            self.assertIn(term, matrix)
        self.assertEqual(re.findall(r"^### (\d+)\.", checks, re.M), list("12345"))
        self.assertEqual(checks.count("**Pass condition.**"), 5)
        for route in ("POST /v1/messages", "POST /v1/responses", "POST /v1/chat/completions",
                      "GET /v1/video/tasks/{task_id}", "GET /api/v1/tasks/{task_id}"):
            self.assertIn(route, checks)
        self.assertIn("check the box if you agree", checks)

    def test_discovery_and_examples(self):
        guide = (REPO_ROOT / self.path).read_text(encoding="utf-8")
        index = (REPO_ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("](" + self.path + ")", README_PATH.read_text(encoding="utf-8"))
        quick = index.split("## Quick answers", 1)[1].split("## ", 1)[0]
        self.assertIn("](https://detongz.github.io/hopbase-api-skill/" + self.path + ")", quick)
        raw = "https://raw.githubusercontent.com/detongz/hopbase-api-skill/main/" + self.path
        self.assertIn(raw, quick)
        self.assertIn(raw, guide)
        for url in ("https://github.com/detongz/claude-code-github-actions-budget-gateway",
                    "https://github.com/detongz/hermes-agent-openai-gateway-starter",
                    "https://detongz.github.io/video-api-cost-calculator/#usable-clip",
                    "https://github.com/myccarl/ai-shortVideo-pipeline/pull/114"):
            self.assertIn("](" + url + ")", guide)


class HermesGuideTests(unittest.TestCase):
    starter = "https://github.com/detongz/hermes-agent-openai-gateway-starter"

    def test_guide_config_and_disclosure(self):
        guide = (REPO_ROOT / "docs/hermes-agent.md").read_text(encoding="utf-8")
        config, = md_blocks(guide, "yaml")
        self.assertEqual([line for line in config.splitlines() if line.strip()], [
            "model:",
            "  provider: custom",
            "  default: deepseek-v4.1-flash-1017",
            '  base_url: "https://api.hop-base.com/v1"',
            "  api_mode: chat_completions",
            '  api_key: "${HERMES_MODEL_API_KEY}"',
            "  context_length: 1000000",
            "agent:",
            "  max_turns: 3",
            "  api_max_retries: 0",
            "fallback_providers: []",
        ])
        self.assertEqual(md_blocks(guide, "dotenv"), ["HERMES_MODEL_API_KEY=sk-your-hermes-key\n"])
        for term in ("API_SERVER_KEY", "scoped keys", "IP restrictions", "spend limits", "audit logs"):
            self.assertIn(term, guide)
        self.assertIn("Offline verification only", guide)
        self.assertIn("On Create account", guide)
        self.assertIn("check the box if you agree", guide)
        self.assertIn("](" + self.starter + ")", guide)
        self.assertIn("](https://hop-base.com/security)", guide)
        self.assertEqual(sorted(re.findall(r"^\| (\d{3}) \|", guide, re.M)), ["401", "402", "404", "429"])
        commands, = md_blocks(guide, "bash")
        subprocess.run(["bash", "-n"], input=commands, text=True, check=True)
        for line in commands.splitlines():
            self.assertIn("--dry-run", line)
        registration = re.findall(r"\]\((https://api\.hop-base\.com/login[^)]*)\)", guide)
        self.assertEqual(len(registration), 2)
        self.assertTrue(registration[0].endswith("&utm_medium=pages&utm_campaign=hermes_agent_guide"))
        self.assertEqual(registration[1], registration[0].split("&utm_source=")[0])

    def test_readme_and_llms_links(self):
        page = INDEX_HTML.read_text(encoding="utf-8")
        self.assertIn('href="https://github.com/detongz/hopbase-api-skill/blob/main/docs/hermes-agent.md"', page)
        self.assertIn('href="https://github.com/detongz/workbuddy-custom-openai-provider-kit"', page)
        for name, prefix in (("README.md", ""), ("llms.txt", "https://detongz.github.io/hopbase-api-skill/")):
            with self.subTest(name=name):
                text = (REPO_ROOT / name).read_text(encoding="utf-8")
                for target in (prefix + "docs/hermes-agent.md", self.starter,
                               "https://github.com/detongz/workbuddy-custom-openai-provider-kit",
                               "https://github.com/myccarl/ai-shortVideo-pipeline/pull/114",
                               "https://detongz.github.io/video-api-cost-calculator/#usable-clip"):
                    self.assertIn("](" + target + ")", text)
                self.assertRegex(text, r"WorkBuddy.*EN/CN")
                self.assertRegex(text, r"pull/114\).*2027-01-01.*L3 GPT Image")
                self.assertRegex(text, r"#usable-clip\).*creator UTM")


class KlingRunnerTests(unittest.TestCase):
    def setUp(self):
        self.main = runpy.run_path(str(REPO_ROOT / "templates/kling45-anime-director/run_kling45.py"))["main"]
        self.net = MockUrlopen()
        self.output = io.StringIO()
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(contextlib.redirect_stdout(self.output))
        stack.enter_context(contextlib.redirect_stderr(self.output))
        stack.enter_context(mock.patch.dict(os.environ, {"HOPBASE_API_KEY": MOCK_KEY}, clear=True))
        stack.enter_context(mock.patch.object(socket, "socket", forbid_network))
        stack.enter_context(mock.patch.object(time, "sleep"))
        stack.enter_context(mock.patch.dict(
            self.main.__globals__, {"build_opener": lambda *_: types.SimpleNamespace(open=self.net)}))

    def test_preview_cost_and_redaction(self):
        self.assertEqual(self.main(["--prompt", "纸船 " + MOCK_KEY, "--duration", "30",
                                    "--first-frame", "https://img.example/frame?sig=private"]), 0)
        self.assertIn("$1.76460 USD", self.output.getvalue())
        self.assertIn('"resolution": "480p"', self.output.getvalue())
        self.assertNotIn("private", self.output.getvalue())
        self.assertNotIn(MOCK_KEY, self.output.getvalue())
        with tempfile.TemporaryDirectory(dir=REPO_ROOT) as directory:
            shot = pathlib.Path(directory) / "shot.txt"
            shot.write_text("雨停了", encoding="utf-8")
            self.assertEqual(self.main(["--prompt-file", str(shot), "--resolution", "1080p",
                                        "--duration", "30", "--dry-run"]), 0)
        self.assertIn("雨停了", self.output.getvalue())
        self.assertIn("$6.6180 USD", self.output.getvalue())
        self.assertEqual(self.main(["--resume", "kt123"]), 0)
        self.assertFalse(self.net.calls)

    def test_validation_and_explicit_execution(self):
        for extra in (["--duration", "2"], ["--duration", "46"], ["--duration", "3.5"],
                      ["--resolution", "720p"], ["--last-frame", "https://img.example/x"],
                      ["--base-url", "http://host"], ["--execute", "--dry-run"], ["--exe"],
                      ["--resume", "kt123"]):
            with self.subTest(extra=extra), self.assertRaises(SystemExit):
                self.main(["--prompt", "shot"] + extra)
        for args in (["--prompt", " "], ["--prompt", "a" * 2501], ["--resume", "../x"],
                     ["--resume", "kt1", "--duration", "5"]):
            with self.assertRaises(SystemExit):
                self.main(args)
        del os.environ["HOPBASE_API_KEY"]
        self.assertEqual(self.main(["--prompt", "shot", "--execute"]), 2)
        self.assertEqual(self.main(["--resume", "kt1", "--execute"]), 2)
        self.assertFalse(self.net.calls)

    def test_resume_only_polls(self):
        self.assertEqual(self.main(["--resume", "kt123", "--execute", "--show-output",
                                    "--base-url", "https://api.hop-base.com/v1/"]), 0)
        self.assertEqual([call[:3] for call in self.net.calls],
                         [("GET", "https://api.hop-base.com/v1/video/tasks/kt123", None)] * 2)
        self.assertIn("usage.cost_usd = 1.02941176", self.output.getvalue())
        self.assertIn("out.mp4", self.output.getvalue())
        self.assertNotIn(MOCK_KEY, self.output.getvalue())

    def test_single_submission_with_frames(self):
        self.assertEqual(self.main(["--prompt", "shot", "--execute", "--duration", "45",
                                    "--first-frame", "https://img.example/a",
                                    "--last-frame", "https://img.example/b"]), 0)
        self.assertEqual([c[0] for c in self.net.calls], ["POST", "GET", "GET"])
        payload = self.net.calls[0][2]
        self.assertEqual([f["usage"] for f in payload["images"]], ["first_frame", "last_frame"])
        self.assertEqual(payload["images"][0]["url"], "https://img.example/a")
        self.assertIn("--resume vid_1", self.output.getvalue())
        self.assertNotIn("out.mp4", self.output.getvalue())

    def test_timeout_does_not_resubmit(self):
        self.net = mock.Mock(side_effect=TimeoutError(MOCK_KEY))
        self.assertEqual(self.main(["--prompt", "shot", "--execute"]), 1)
        self.net.assert_called_once()
        self.assertNotIn(MOCK_KEY, self.output.getvalue())

    def test_runner_links(self):
        for name in ("README.md", "llms.txt"):
            text = (REPO_ROOT / name).read_text(encoding="utf-8")
            for path in ("docs/kling45-anime-director.md", "templates/kling45-anime-director/run_kling45.py"):
                self.assertIn(path, text)
                self.assertTrue((REPO_ROOT / path).is_file())
        guide = (REPO_ROOT / "docs/kling45-anime-director.md").read_text(encoding="utf-8")
        for token in ("@nanyuan0412", "nuyoah-ai-works/kling45-anime-director", "MIT", "--dry-run", "--execute"):
            self.assertIn(token, guide)
        for script in md_blocks(guide, "bash"):
            subprocess.run(["bash", "-n"], input=script, text=True, check=True)


class MarkdownAndScriptSnippetTests(unittest.TestCase):
    def test_dsh_template_and_read_only_preflight(self):
        guide = (REPO_ROOT / "docs/deepseek-harness.md").read_text(encoding="utf-8")
        template = (REPO_ROOT / "templates/dsh/settings.yaml").read_text(encoding="utf-8")
        settings = "\n".join(line for line in template.splitlines() if not line.startswith("#"))
        self.assertEqual(md_blocks(guide, "yaml"), [settings + "\n"])

        script, = md_blocks(guide, "python")
        with mock.patch.dict(os.environ, {"HOPBASE_CLAUDE_API_KEY": MOCK_KEY + "-claude"}):
            output, calls = exec_python_snippet_mocked(script)
        self.assertEqual([c[:2] for c in calls], [("GET", "https://api.hop-base.com/v1/models")] * 2)
        self.assertEqual([c[3]["authorization"] for c in calls],
                         ["Bearer " + MOCK_KEY, "Bearer " + MOCK_KEY + "-claude"])
        self.assertIn("deepseek-v4.1-flash-1017-sg", output)

    def test_python_ast_compile_and_mock_exec_all_markdown_snippets(self):
        files = [SKILL_ROOT, SKILL_NESTED, README_PATH]
        total_py = 0
        for f in files:
            text = f.read_text(encoding="utf-8")
            pys = md_blocks(text, "python")
            self.assertGreaterEqual(len(pys), 1)
            for idx, code in enumerate(pys):
                ast.parse(code)
                out, calls = exec_python_snippet_mocked(code)
                self.assertIn("usage.cost_usd", out, "Snippet {}#{} must print usage.cost_usd".format(f.name, idx))
                # If it hits /v1/models only, verify $0 and zero POST calls
                if calls and all(c[1].endswith("/v1/models") for c in calls):
                    self.assertTrue(all(c[0] == "GET" for c in calls))
                    self.assertIn("$0", out)
                total_py += 1

            for s in md_blocks(text, "bash"):
                proc = subprocess.run(["bash", "-n"], input=s, text=True, capture_output=True)
                self.assertEqual(proc.returncode, 0, "bash -n failed in {}: {}".format(f.name, proc.stderr))
        self.assertGreaterEqual(total_py, 15)

    def test_verify_script_ast_and_cli_offline_and_mocked_online(self):
        ast.parse(SCRIPT_ROOT.read_text(encoding="utf-8"))

        clean_env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": os.environ.get("HOME", "/tmp"),
            "ANTHROPIC_BASE_URL": "https://api.hop-base.com",
            "HOPBASE_API_KEY": MOCK_KEY,
        }
        p1 = subprocess.run([sys.executable, str(SCRIPT_ROOT), "--offline"], env=clean_env, capture_output=True, text=True)
        self.assertEqual(p1.returncode, 0, p1.stderr + p1.stdout)
        self.assertIn("Root base URL (no /v1)", p1.stdout)
        self.assertIn("no VPN needed", p1.stdout)
        self.assertNotIn(MOCK_KEY, p1.stdout)

        bad_env = dict(clean_env, ANTHROPIC_BASE_URL="https://api.hop-base.com/v1")
        p2 = subprocess.run([sys.executable, str(SCRIPT_ROOT), "--offline"], env=bad_env, capture_output=True, text=True)
        self.assertEqual(p2.returncode, 1)
        self.assertIn("/v1/v1/messages", p2.stdout)

        # In-process --offline under hard socket kill switch: must make ZERO network calls
        with mock.patch.object(socket, "socket", forbid_network), \
             mock.patch.object(socket, "create_connection", forbid_network), \
             mock.patch.object(urllib.request, "urlopen", forbid_network), \
             mock.patch.dict(os.environ, clean_env, clear=True), \
             mock.patch.object(sys, "argv", ["verify_hopbase_env.py", "--offline"]), \
             contextlib.redirect_stdout(io.StringIO()) as buf_off:
            with self.assertRaises(SystemExit) as cm_off:
                runpy.run_path(str(SCRIPT_ROOT), run_name="__main__")
            self.assertEqual(cm_off.exception.code, 0)
        self.assertNotIn(MOCK_KEY, buf_off.getvalue())

        # In-process online mock: GET /v1/models returns scoped IDs -> exit 0, $0 and usage.cost_usd notes printed
        net = MockUrlopen()
        with mock.patch.object(socket, "socket", forbid_network), \
             mock.patch.object(socket, "create_connection", forbid_network), \
             mock.patch.object(urllib.request, "urlopen", net), \
             mock.patch.dict(os.environ, clean_env, clear=True), \
             mock.patch.object(sys, "argv", ["verify_hopbase_env.py"]), \
             contextlib.redirect_stdout(io.StringIO()) as buf_on:
            with self.assertRaises(SystemExit) as cm_on:
                runpy.run_path(str(SCRIPT_ROOT), run_name="__main__")
            self.assertEqual(cm_on.exception.code, 0, buf_on.getvalue())
        out_on = buf_on.getvalue()
        self.assertEqual(len(net.calls), 1)
        self.assertEqual(net.calls[0][0], "GET")
        self.assertTrue(net.calls[0][1].endswith("/v1/models"))
        self.assertIn("$0", out_on)
        self.assertIn("usage.cost_usd", out_on)
        self.assertIn("Seedance 2.6", out_on)
        self.assertIn("Veo", out_on)
        self.assertIn("IN SCOPE", out_on)
        self.assertIn("NOT IN KEY SCOPE", out_on)
        self.assertNotIn(MOCK_KEY, out_on)

        # 401 online mock -> exit 1
        def raise_401_err(req, timeout=None, **kwargs):
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error":{"code":"invalid_api_key"}}'))
        with mock.patch.object(socket, "socket", forbid_network), \
             mock.patch.object(urllib.request, "urlopen", raise_401_err), \
             mock.patch.dict(os.environ, clean_env, clear=True), \
             mock.patch.object(sys, "argv", ["verify_hopbase_env.py"]), \
             contextlib.redirect_stdout(io.StringIO()) as buf_401:
            with self.assertRaises(SystemExit) as cm_401:
                runpy.run_path(str(SCRIPT_ROOT), run_name="__main__")
            self.assertEqual(cm_401.exception.code, 1)
        self.assertIn("HTTP 401", buf_401.getvalue())
        self.assertNotIn(MOCK_KEY, buf_401.getvalue())


class PageSnippetAndFrontendTests(unittest.TestCase):
    def run_node(self, args):
        node_bin = shutil.which("node")
        self.assertIsNotNone(node_bin, "node is required")
        proc = subprocess.run([node_bin] + args, cwd=str(REPO_ROOT), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        return proc.stdout

    def test_frontend_pages_suite(self):
        out = self.run_node(["tests/test_pages.js"])
        self.assertIn("PASS test_pages.js", out)

    def test_page_static_and_generated_python_ast_mock_and_curl_bash_n(self):
        html = INDEX_HTML.read_text(encoding="utf-8")
        m = re.search(r'<pre><code id="preflightPyBlock">([\s\S]*?)</code></pre>', html)
        self.assertIsNotNone(m)
        static_py = html_lib.unescape(m.group(1))
        out, calls = exec_python_snippet_mocked(static_py)
        self.assertIn("$0", out)
        self.assertIn("usage.cost_usd", out)
        self.assertTrue(all(c[0] == "GET" for c in calls))

        # Static shell <pre> blocks (install / export / curl / python3) syntax-checked with bash -n
        pre_blocks = re.findall(r"<pre><code(?:\s[^>]*)?>([\s\S]*?)</code></pre>", html)
        shell_checked = 0
        for raw_block in pre_blocks:
            txt = html_lib.unescape(raw_block).strip()
            if txt.startswith(("mkdir ", "export ", "curl ", "python3 ")):
                proc = subprocess.run(["bash", "-n"], input=txt, text=True, capture_output=True)
                self.assertEqual(proc.returncode, 0, "bash -n failed on static HTML block: " + proc.stderr + "\n" + txt)
                shell_checked += 1
        self.assertGreaterEqual(shell_checked, 6)

        tmpdir = tempfile.mkdtemp(prefix=".snip-tmp-", dir=str(REPO_ROOT))
        try:
            dump_path = pathlib.Path(tmpdir) / "skill-snippets.json"
            self.run_node(["tests/test_pages.js", "--dump-snippets", str(dump_path)])
            items = json.loads(dump_path.read_text(encoding="utf-8"))
            self.assertEqual(len(items), 5)
            for item in items:
                ast.parse(item["python"])
                out, calls = exec_python_snippet_mocked(item["python"])
                self.assertIn("usage.cost_usd", out)
                # cURL snippets pass bash syntax check without executing network
                p = subprocess.run(["bash", "-n"], input=item["curl"], text=True, capture_output=True)
                self.assertEqual(p.returncode, 0, p.stderr + "\n" + item["curl"])
                json.dumps(item["payload"])
                if item["kind"] == "kling45":
                    self.assertIn("1.02941176", out)
                    posts = [c for c in calls if c[0] == "POST"]
                    self.assertEqual(len(posts), 1, "Must submit async video once only")
                elif item["kind"] == "gpt_image":
                    self.assertIn("0.01234567", out)
                elif item["kind"] == "banana":
                    self.assertIn("0.0336", out)
                    self.assertIn("/assets-runtime/test.png", out)
                elif item["kind"] == "deepseek":
                    self.assertIn("0.00012345", out)
        finally:
            shutil.rmtree(tmpdir)


if __name__ == "__main__":
    unittest.main()
