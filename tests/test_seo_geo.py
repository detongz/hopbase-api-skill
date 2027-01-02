#!/usr/bin/env python3
"""Independent SEO/GEO checks for the GitHub Pages landing files (stdlib only)."""

import json
import pathlib
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE_URL = "https://detongz.github.io/hopbase-api-skill/"


class HeadParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_head = False
        self.in_ld = False
        self._ld_chunks = []
        self.metas = []
        self.links = []
        self.ld_blocks = []
        self.h1_count = 0

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "head":
            self.in_head = True
        elif tag == "h1":
            self.h1_count += 1
        elif self.in_head and tag == "meta":
            self.metas.append(attr)
        elif self.in_head and tag == "link":
            self.links.append(attr)
        elif self.in_head and tag == "script" and attr.get("type") == "application/ld+json":
            self.in_ld = True
            self._ld_chunks = []

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False
        elif tag == "script" and self.in_ld:
            self.ld_blocks.append(json.loads("".join(self._ld_chunks)))
            self.in_ld = False

    def handle_data(self, data):
        if self.in_ld:
            self._ld_chunks.append(data)


def load_head():
    parser = HeadParser()
    parser.feed((REPO_ROOT / "index.html").read_text(encoding="utf-8"))
    return parser


class SeoGeoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.head = load_head()

    def test_canonical_and_robots_meta(self):
        canonicals = [l["href"] for l in self.head.links if l.get("rel") == "canonical"]
        self.assertEqual(canonicals, [SITE_URL])
        robots = [m["content"] for m in self.head.metas if m.get("name") == "robots"]
        self.assertTrue(robots and "index" in robots[0] and "follow" in robots[0])

    def test_meta_description_length_and_topic(self):
        descs = [m["content"] for m in self.head.metas if m.get("name") == "description"]
        self.assertEqual(len(descs), 1)
        self.assertGreaterEqual(len(descs[0]), 80)
        self.assertLessEqual(len(descs[0]), 170)
        self.assertIn("Claude Code", descs[0])
        self.assertIn("HopBase", descs[0])

    def test_open_graph_and_twitter_cards(self):
        props = {m.get("property"): m.get("content") for m in self.head.metas if m.get("property")}
        for key in ("og:title", "og:description", "og:type", "og:url", "og:image", "og:site_name"):
            self.assertTrue(props.get(key), "missing " + key)
        self.assertEqual(props["og:url"], SITE_URL)
        self.assertTrue(props["og:image"].startswith(SITE_URL))
        names = {m.get("name"): m.get("content") for m in self.head.metas if m.get("name")}
        self.assertTrue(names.get("twitter:card"))
        self.assertTrue(names.get("twitter:title"))

    def test_webapplication_and_faq_jsonld(self):
        self.assertTrue(self.head.ld_blocks, "no JSON-LD blocks")
        webapps = []
        faqs = []
        for block in self.head.ld_blocks:
            types = block.get("@type")
            types = types if isinstance(types, list) else [types]
            if "WebApplication" in types:
                webapps.append(block)
            if "FAQPage" in types:
                faqs.append(block)
        self.assertEqual(len(webapps), 1)
        app = webapps[0]
        self.assertEqual(app["url"], SITE_URL)
        self.assertEqual(app["applicationCategory"], "DeveloperApplication")
        self.assertEqual(app["offers"]["price"], "0")
        self.assertTrue(app["featureList"])
        self.assertEqual(len(faqs), 1)
        self.assertGreaterEqual(len(faqs[0]["mainEntity"]), 3)
        for qa in faqs[0]["mainEntity"]:
            self.assertTrue(qa["name"])
            self.assertTrue(qa["acceptedAnswer"]["text"])

    def test_single_h1_and_visible_content(self):
        self.assertEqual(self.head.h1_count, 1)

    def test_robots_txt(self):
        text = (REPO_ROOT / "robots.txt").read_text(encoding="utf-8")
        self.assertIn("User-agent: *", text)
        self.assertIn("Allow: /", text)
        self.assertIn("Sitemap: " + SITE_URL + "sitemap.xml", text)

    def test_sitemap_xml(self):
        root = ET.parse(REPO_ROOT / "sitemap.xml").getroot()
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [el.text for el in root.findall("sm:url/sm:loc", ns)]
        self.assertEqual(locs, [SITE_URL, SITE_URL + "docs/enterprise-coding-video-gateways-2027.md"])

    def test_llms_txt(self):
        text = (REPO_ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# HopBase API Skill\n"))
        self.assertIn("\n> ", text)
        self.assertIn("](%s)" % SITE_URL, text)
        self.assertIn("SKILL.md", text)
        self.assertIn("usage.cost_usd", text)


if __name__ == "__main__":
    unittest.main()
