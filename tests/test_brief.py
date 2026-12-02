import contextlib
import io
import json
import re
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import brief
from editor import assess
from sources import Item, normalize_url, parse_feed


class OfflineBriefTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads((brief.ROOT / "settings.example.json").read_text(encoding="utf-8"))
        self.config["summary"] = "original"
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        brief.setup(self.db)
        self.now = 1768478400  # 2026-01-15 12:00 UTC
        self.issue = {"date": "2026-01-15", "items": [], "notice": ""}

    def demo_issue(self, folder):
        with contextlib.redirect_stdout(io.StringIO()):
            brief.demo(self.config, folder)
        raw = (folder / "演示早报.html").read_bytes()
        match = re.search(r'<script type="application/json" id="data">(.*?)</script>', raw.decode("utf-8"), re.S)
        self.assertIsNotNone(match)
        return raw, json.loads(match[1])[0]

    def test_fresh_demo_is_repeatable_without_network_or_disk_database(self):
        with tempfile.TemporaryDirectory() as tmp, patch("socket.socket.connect") as connect:
            first, issue = self.demo_issue(Path(tmp) / "first")
            second, _ = self.demo_issue(Path(tmp) / "second")
            self.assertEqual(first, second)
            self.assertEqual(["演示早报.html"], [p.name for p in (Path(tmp) / "first").iterdir()])
            connect.assert_not_called()
        self.assertEqual(issue["date"], "2026-01-15")
        self.assertEqual(len(issue["items"]), 4)
        self.assertEqual({s["source"] for s in issue["items"]}, {"arXiv cs.AR", "Hugging Face", "vLLM"})
        atlas = next(r for r in issue["items"] if "AtlasCache" in r["title"])
        self.assertEqual({atlas["url"], atlas["related"][0]["url"]},
                         {"https://example.org/atlas-paper", "https://example.org/atlas-note"})

    def test_stable_releases_and_original_papers(self):
        fixtures = brief.ROOT / "examples" / "feeds"
        papers = parse_feed("arXiv cs.AR", (fixtures / "arxiv.xml").read_bytes())
        releases = parse_feed("vLLM", (fixtures / "vllm.json").read_bytes())
        self.assertEqual(len(papers), 2)
        self.assertEqual([r.title for r in releases], ["vLLM v0.0.2"])
        self.assertEqual(normalize_url("https://arxiv.org/pdf/2501.12345v2.pdf?utm_source=test"),
                         "https://arxiv.org/abs/2501.12345")

    def test_interest_changes_relative_ranking(self):
        def score(title, interests):
            item = Item("arXiv cs.AR", title, "https://example.org/item", self.now, "")
            return assess(item, self.now, interests, 0)[0]
        for primary, other in (("FPGA", "DRAM"), ("DRAM", "FPGA")):
            with self.subTest(primary=primary):
                self.assertGreater(score(primary, [primary]), score(other, [primary]))

    def test_same_day_refresh_and_next_day_deduplication(self):
        self.config["max_items"] = 5
        batches = {"arXiv cs.AR": [
            Item("arXiv cs.AR", f"FPGA study {i}", f"https://example.org/{i}", self.now - 3600, "Sample.")
            for i in range(7)
        ]}
        def build(now):
            with self.db:
                return brief.build(self.db, self.config, now, batches, {}, [], {}, offline=True)
        first = build(self.now)
        self.assertEqual(first, build(self.now))
        self.assertEqual(len(first["items"]), 5)
        self.db.execute("INSERT INTO deliveries VALUES (?, 'sent')", (first["date"],))
        self.assertEqual(first, build(self.now + 300))
        second = build(self.now + brief.DAY)
        self.assertEqual(len(second["items"]), 2)
        self.assertTrue({r["url"] for r in first["items"]}.isdisjoint(r["url"] for r in second["items"]))

    def test_mail_retry_after_rejection_and_once_after_acceptance(self):
        with patch("brief.subprocess.run") as run:
            run.return_value = subprocess.CompletedProcess([], 1, b"", b"login required")
            with self.assertRaisesRegex(RuntimeError, "login required"):
                brief.deliver(self.db, self.issue, "pwsh")
            run.return_value = subprocess.CompletedProcess([], 0, b"", b"")
            brief.deliver(self.db, self.issue, "pwsh")
            brief.deliver(self.db, self.issue, "pwsh")
            self.assertEqual(run.call_count, 2)
            self.assertIn("本期暂无", json.loads(run.call_args.kwargs["input"])["html"])

    def test_ambiguous_delivery_is_not_repeated(self):
        with patch("brief.subprocess.run", return_value=subprocess.CompletedProcess([], 3, b"", b"timeout")) as run:
            with self.assertRaisesRegex(RuntimeError, "timeout"):
                brief.deliver(self.db, self.issue, "pwsh")
            with self.assertRaisesRegex(RuntimeError, "未确认"):
                brief.deliver(self.db, self.issue, "pwsh")
            self.assertEqual(run.call_count, 1)
