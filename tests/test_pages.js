"use strict";

const assert = require("assert");
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const REPO_ROOT = path.resolve(__dirname, "..");
const HTML_PATH = path.join(REPO_ROOT, "index.html");

function decodeEntities(s) {
  return String(s)
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

function stripTags(s) {
  return decodeEntities(String(s).replace(/<[^>]*>/g, ""));
}

class MockClassList {
  constructor(initial) { this.set = new Set(initial || []); }
  add(...cls) { cls.forEach((c) => this.set.add(c)); }
  remove(...cls) { cls.forEach((c) => this.set.delete(c)); }
  contains(c) { return this.set.has(c); }
  toggle(c, force) {
    const want = force === undefined ? !this.set.has(c) : Boolean(force);
    if (want) this.set.add(c); else this.set.delete(c);
    return want;
  }
}

class MockElement {
  constructor(id) {
    this.id = id || "";
    this._innerHTML = "";
    this.textContent = "";
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.style = {};
    this.dataset = {};
    this.classList = new MockClassList([]);
    this._listeners = {};
    this._attrs = {};
  }
  get innerHTML() { return this._innerHTML; }
  set innerHTML(v) { this._innerHTML = String(v); }
  setAttribute(k, v) { this._attrs[k] = String(v); }
  getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; }
  addEventListener(type, fn) { (this._listeners[type] = this._listeners[type] || []).push(fn); }
  removeEventListener() {}
  querySelectorAll() { return []; }
  querySelector() { return null; }
  appendChild() {}
}

function createStorage() {
  const map = new Map();
  const writes = [];
  return {
    map,
    writes,
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { map.set(String(k), String(v)); writes.push([String(k), String(v)]); },
    removeItem(k) { map.delete(String(k)); },
    clear() { map.clear(); },
  };
}

function createSandbox(html) {
  const byId = {};
  const openTagRe = /<([a-zA-Z0-9]+)\b([^>]*\bid="([^"]+)"[^>]*)>/g;
  const voidTags = new Set(["input", "img", "meta", "link", "br", "hr"]);
  let m;
  while ((m = openTagRe.exec(html)) !== null) {
    const tag = m[1];
    const tagLower = tag.toLowerCase();
    const attrs = m[2] || "";
    const id = m[3];
    if (byId[id]) continue;
    const openEnd = m.index + m[0].length;
    let inner = "";
    if (!voidTags.has(tagLower)) {
      const closeIdx = html.indexOf("</" + tag + ">", openEnd);
      if (closeIdx !== -1) inner = html.slice(openEnd, closeIdx);
    }
    const el = new MockElement(id);
    const valMatch = attrs.match(/\bvalue="([^"]*)"/);
    const clsMatch = attrs.match(/\bclass="([^"]*)"/);
    if (clsMatch) el.classList = new MockClassList(clsMatch[1].split(/\s+/).filter(Boolean));
    if (valMatch) el.value = decodeEntities(valMatch[1]);
    el.innerHTML = inner;
    el.textContent = (tagLower === "script" || tagLower === "style") ? inner : stripTags(inner);
    byId[id] = el;
  }

  const sessionStorage = createStorage();
  const localStorage = createStorage();
  const fetchCalls = [];
  const fetchState = {
    mode: "ok",
    models: [
      "claude-sonnet-5-6",
      "kling-v4-5-preview",
      "deepseek-v4.1-flash-1017-sg",
      "gpt-image-2.6-flare",
    ],
  };

  async function mockFetch(url, optsArg) {
    const method = (optsArg && optsArg.method) || "GET";
    fetchCalls.push({ url, method, headers: (optsArg && optsArg.headers) || {} });
    assert.strictEqual(url, "https://api.hop-base.com/v1/models", "Page must ONLY fetch /v1/models");
    assert.strictEqual(method, "GET", "Page must ONLY issue GET requests");
    if (fetchState.mode === "throw") {
      throw new Error("mock network failure");
    }
    if (fetchState.mode === "malformed") {
      return {ok: true, status: 200, json: async () => ({unexpected: true})};
    }
    if (["401","402","403","404","429"].includes(fetchState.mode)) {
      return {
        ok: false,
        status: Number(fetchState.mode),
        json: async () => ({ error: { code: "mock_error", message: "mock rejection" } }),
      };
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({ object: "list", data: fetchState.models.map((id) => ({ id })) }),
    };
  }

  const windowObj = {
    location: { pathname: "/hopbase-api-skill/", search: "", href: "https://detongz.github.io/hopbase-api-skill/" },
    history: { replaceState() {}, pushState() {} },
  };
  windowObj.window = windowObj;

  const documentObj = {
    getElementById(id) {
      if (!byId[id]) byId[id] = new MockElement(id);
      return byId[id];
    },
    querySelectorAll() { return []; },
    querySelector() { return null; },
    createElement(tag) { return new MockElement(tag); },
    body: new MockElement("body"),
  };

  const sandbox = {
    window: windowObj,
    document: documentObj,
    sessionStorage,
    localStorage,
    fetch: mockFetch,
    navigator: { clipboard: { writeText: async () => {} } },
    URLSearchParams,
    console: { log() {}, warn() {}, error() {} },
    setTimeout: () => 1,
    clearTimeout: () => {},
    setInterval: () => 1,
    clearInterval: () => {},
  };
  sandbox.globalThis = sandbox;
  return { sandbox, byId, sessionStorage, localStorage, fetchCalls, fetchState, windowObj };
}

function loadPage() {
  const html = fs.readFileSync(HTML_PATH, "utf8");
  const scriptMatch = html.match(/<script>\s*([\s\S]*?)<\/script>/);
  assert(scriptMatch, "Plain IIFE <script> block not found");
  const jsCode = scriptMatch[1];
  new vm.Script(jsCode, { filename: "skill-index.html:inline.js" });
  const ctxObj = createSandbox(html);
  vm.createContext(ctxObj.sandbox);
  vm.runInContext(jsCode, ctxObj.sandbox, { filename: "skill-index.html:inline.js" });
  const api = ctxObj.windowObj.__SKILL_TEST__;
  assert(api, "window.__SKILL_TEST__ missing");
  return Object.assign({ api, jsCode, html }, ctxObj);
}

async function runTests() {
  const env = loadPage();
  const { api, jsCode, byId, sessionStorage, localStorage, fetchCalls, fetchState } = env;

  const readmeText = fs.readFileSync(path.join(REPO_ROOT, "README.md"), "utf8");
  for (const pair of [["index.html", env.html], ["README.md", readmeText]]) {
    const label = pair[0], text = pair[1];
    assert(!text.toLowerCase().includes("recharge"), label + " must not contain recharge");
    assert(!text.toLowerCase().includes("payment-epay"), label + " must not contain payment-epay");
    assert(!text.includes("hop-base.com" + "/?inv="), label + " must not contain home inv URL");
    assert(!text.includes("/" + "/login"), label + " must not contain double-slash login");
    const bareMatches = text.match(/https:\/\/api\.hop-base\.com\/login(?![?/\w])/g) || [];
    assert.strictEqual(bareMatches.length, 1, label + " must keep exactly 1 bare login backup link");
    const bareLine = text.split("\n").find((line) => /https:\/\/api\.hop-base\.com\/login(?![?/\w])/.test(line));
    assert(bareLine && bareLine.includes("clean link without referral code"), label + " backup link must be labeled clean link without referral code");
    assert(text.includes("tab=register"), label + " must contain tab=register");
    assert(text.includes("inv=d8cb8ays"), label + " must contain inv=d8cb8ays");
    assert(text.includes("On Create account, enter your email and the six-digit verification code. Review the terms and check the box if you agree, then select Next."), label + " must show email and terms instructions");
    if (label === "index.html") {
      const m = text.match(/<a class="btn btn-primary" href="([^"]+)"[^>]*>Get a HopBase API key<\/a>/);
      assert(m, "Main CTA button missing");
      const u = new URL(decodeEntities(m[1]));
      assert.strictEqual(u.searchParams.get("tab"), "register", "Main CTA must open register tab");
      assert.strictEqual(u.searchParams.get("inv"), "d8cb8ays", "Main CTA must carry inv code");
      assert.strictEqual(u.searchParams.get("utm_source"), "github", "Main CTA utm_source preserved");
    }
  }
  for (let i = 0; i < 4; i++) {
    const id = "install-" + i;
    const command = byId[id].textContent;
    assert(env.html.includes('data-copy-install="' + id + '"'));
    assert(readmeText.includes(command));
    for (const path of ["SKILL.md", "scripts/verify_hopbase_env.py"]) {
      assert(command.includes("curl -fsSL https://detongz.github.io/hopbase-api-skill/" + path + " -o "));
    }
  }
  assert(!jsCode.includes("localStorage"), "Inline script must never reference localStorage at all");
  assert.strictEqual(api.SPOTLIGHTS.length, 5);
  const ids = api.SPOTLIGHTS.map((m) => m.id).sort();
  assert.strictEqual(JSON.stringify(ids), JSON.stringify([
    "deepseek-v4.1-flash-1017-sg",
    "gemini-nano-banana-3",
    "gpt-image-2.6-flare",
    "gpt-image-2.6-sunburst",
    "kling-v4-5-preview",
  ]));

  assert(byId.spotlightCodeOut.textContent.includes("usage.cost_usd"), "Default Python snippet must show usage.cost_usd");

  for (const m of api.SPOTLIGHTS) {
    const payload = api.buildPayload(m);
    const py = api.buildPython(m, payload);
    const curl = api.buildCurl(m, payload);
    assert(py.includes("usage.cost_usd"), "Python snippet missing usage.cost_usd for " + m.id);
    assert(curl.includes("https://api.hop-base.com/") && curl.includes("usage.cost_usd"), "cURL snippet bad for " + m.id);
    assert(!curl.includes("/" + "/login"), "Bad login substring");
    api.renderSnippetDetail(m.id);
    assert(byId.spotlightMeta.innerHTML.includes("usage.cost_usd"));
    assert(byId.spotlightMeta.innerHTML.includes(m.id));
    api.setTab("json");
    const parsed = JSON.parse(byId.spotlightCodeOut.textContent);
    assert.strictEqual(parsed.model, m.id);
    api.setTab("curl");
    assert(byId.spotlightCodeOut.textContent.startsWith("#"));
    api.setTab("python");
    assert(byId.spotlightCodeOut.textContent.includes("import "));

    if (m.kind === "gpt_image") {
      assert.strictEqual(payload.size, "1024x1024");
      assert(!("response_format" in payload));
    } else if (m.kind === "banana") {
      assert.strictEqual(payload.size, "1K");
      assert(py.includes("task_id="), "Banana async poll must use task_id query parameter");
    } else if (m.kind === "deepseek") {
      assert.strictEqual(payload.stream, false);
      assert.strictEqual(payload.model, "deepseek-v4.1-flash-1017-sg");
    } else if (m.kind === "kling45") {
      assert.strictEqual(payload.resolution, "1080p");
      assert(![480, 720].includes(payload.duration) && payload.duration >= 3 && payload.duration <= 45);
    }
  }

  // Preflight success
  byId.skillKeyInput.value = "sk-skill-secret-998877";
  await api.runSkillPreflight();
  assert.strictEqual(fetchCalls.length, 1, "Preflight must make exactly 1 fetch call");
  assert.strictEqual(fetchCalls[0].url, "https://api.hop-base.com/v1/models");
  assert.strictEqual(fetchCalls[0].method, "GET");
  assert.strictEqual(fetchCalls[0].headers.Authorization, "Bearer sk-skill-secret-998877");
  assert.strictEqual(sessionStorage.getItem("hopbase_skill_preflight_key"), "sk-skill-secret-998877");
  assert.strictEqual(localStorage.writes.length, 0, "localStorage must never be written");
  assert(!byId.skillKeyStatus.innerHTML.includes("sk-skill-secret-998877"), "Key leaked into status HTML");
  assert(!byId.skillScopeResult.innerHTML.includes("sk-skill-secret-998877"), "Key leaked into result HTML");
  assert(byId.skillKeyStatus.innerHTML.includes("$0"));
  assert(byId.skillScopeResult.innerHTML.includes("usage.cost_usd"));
  assert(byId.skillScopeResult.innerHTML.includes("Seedance 2.6"));
  assert(byId.skillScopeResult.innerHTML.includes("Veo"));
  assert(byId.skillScopeResult.innerHTML.includes("In key scope"));
  assert(byId.skillScopeResult.innerHTML.includes("Not in key scope"));

  // Preflight 401
  fetchState.mode = "401";
  await api.runSkillPreflight();
  assert(byId.skillKeyStatus.innerHTML.includes("401"));
  assert(byId.skillKeyStatus.innerHTML.includes("$0"));
  assert(byId.skillKeyStatus.innerHTML.includes("$0 spent, no generation task called"));

  for (const [mode, hint] of [["402","#check-402"], ["403","administrator"],
                              ["404","model group"], ["429","Retry-After"]]) {
    fetchState.mode = mode;
    const previous = fetchCalls.length;
    await api.runSkillPreflight();
    assert.strictEqual(fetchCalls.length, previous + 1, "no second request");
    assert(byId.skillScopeResult.innerHTML.includes(hint), mode);
    assert(!byId.skillScopeResult.innerHTML.includes("sk-skill-secret-998877"));
  }
  fetchState.mode = "malformed";
  await api.runSkillPreflight();
  assert(byId.skillKeyStatus.textContent.includes("unknown"));
  assert(!jsCode.includes("/v1/usage"), "quota check is terminal-only");
  // Preflight network error
  fetchState.mode = "throw";
  await api.runSkillPreflight();
  assert(byId.skillKeyStatus.innerHTML.includes("$0"));

  api.clearSkillKey();
  assert.strictEqual(sessionStorage.getItem("hopbase_skill_preflight_key"), null);

  process.stdout.write("PASS test_pages.js: 5 spotlight models x 3 snippet formats, tabs, $0 preflight mock (200/malformed/401/402/403/404/429/network error), sessionStorage-only key\n");
}

function dumpSnippets(outPath) {
  const { api } = loadPage();
  const items = [];
  for (const m of api.SPOTLIGHTS) {
    const payload = api.buildPayload(m);
    items.push({
      id: m.id,
      kind: m.kind,
      payload,
      python: api.buildPython(m, payload),
      curl: api.buildCurl(m, payload),
    });
  }
  fs.writeFileSync(outPath, JSON.stringify(items, null, 2), "utf8");
  process.stdout.write("Dumped " + items.length + " skill page snippet sets\n");
}

if (require.main === module) {
  const args = process.argv.slice(2);
  if (args[0] === "--dump-snippets") {
    if (!args[1]) process.exit(2);
    dumpSnippets(args[1]);
  } else {
    runTests().catch((err) => {
      console.error(err);
      process.exit(1);
    });
  }
}

module.exports = { loadPage };
