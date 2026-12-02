import sqlite3
import unittest
from collections import Counter
from datetime import datetime

import brief
from sources import Item, parse_feed, stamp


class CoverageTests(unittest.TestCase):
    now = stamp("Tue, 01 Dec 2026 17:00:00 GMT")

    def issue(self, entries, limit=8):
        batches = {}
        for entry in entries:
            batches.setdefault(entry.source, []).append(entry)
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        brief.setup(db)
        config = {"summary": "original", "interests": ["FPGA", "GPU", "LLM", "inference"], "max_items": limit}
        with db:
            return brief.build(db, config, self.now, batches, {}, [], {}, offline=True)["items"]

    def stories(self, source, prefix, count):
        return [Item(source, f"{prefix} {i}", f"https://example.org/{prefix.split()[0]}/{i}",
                     self.now - 60, "") for i in range(count)]

    def test_competing_topics_and_publishers_get_space(self):
        entries = (self.stories("arXiv cs.AR", "FPGA inference on GPUs for LLM serving", 12)
                   + self.stories("arXiv cs.AR", "RISC-V cache design", 2)
                   + self.stories("arXiv cs.CL", "Transformer model evaluation", 4)
                   + self.stories("Kubernetes", "Scheduling workloads", 4)
                   + self.stories("AWS News", "Distributed storage", 3))
        stories = self.issue(entries)
        self.assertEqual(len(stories), 8)
        counts = Counter(s["domains"][0] for s in stories)
        self.assertTrue(all(counts[d] >= 2 for d in ("硬件", "LLM", "Infra")))
        self.assertEqual(sorted(counts.values()), [2, 3, 3])
        self.assertLessEqual(sum("FPGA" in s["original"] for s in stories), 2)
        self.assertTrue({"企业", "学术"} <= {s["perspective"] for s in stories})

    def test_scarce_domains_free_slots_without_duplicates_or_future_news(self):
        papers = self.stories("arXiv cs.AR", "FPGA inference", 7)
        papers[-1].timestamp = self.now + 60
        self.assertEqual(len(self.issue(papers)), 6)
        self.assertEqual(len(self.issue(papers, limit=2)), 2)

    def test_joint_release_uses_one_slot_and_preserves_both_originals(self):
        title = "Cerebras and NVIDIA Collaborate to Accelerate Agentic Inference"
        site = f'<a href="/press-release/joint">{title} &gt;&gt;</a>'
        site += f'<a href="/press-release/joint"><h3>{title}</h3><p>December 01, 2026</p><span>Press Release</span></a>'
        cerebras = parse_feed("Cerebras", site.encode())
        self.assertEqual(len(cerebras), 1)
        self.assertEqual(datetime.fromtimestamp(cerebras[0].timestamp).date().isoformat(), "2026-12-01")
        nvidia = Item("NVIDIA Newsroom", title, "https://example.org/joint", self.now - 7*3600,
                      "A joint GPU and wafer-scale system for large language models.")
        stories = self.issue(self.stories("arXiv cs.AR", "FPGA inference", 10) + cerebras + [nvidia])
        joint = [s for s in stories if s["original"] == title]
        self.assertEqual(len(joint), 1)
        self.assertEqual({joint[0]["source"], joint[0]["related"][0]["source"]}, {"NVIDIA Newsroom", "Cerebras"})
        self.assertEqual(set(joint[0]["domains"]), {"LLM", "硬件", "Infra"})

    def test_unrelated_corporate_news_does_not_claim_industry_slot(self):
        entries = self.stories("NVIDIA Newsroom", "Quarterly financial results for GPU sales", 2)
        entries += self.stories("Cerebras", "Annual shareholder meeting", 1)
        entries += self.stories("arXiv cs.CL", "Pronoun usage in poetry", 1)
        self.assertEqual(self.issue(entries), [])

    def test_two_slots_can_cover_industry_and_research(self):
        entries = (self.stories("Hugging Face", "LLM inference with GPUs on FPGA", 2)
                   + self.stories("arXiv cs.AR", "Cache architecture", 1)
                   + self.stories("AWS News", "Distributed storage", 1))
        self.assertEqual({s["perspective"] for s in self.issue(entries, limit=2)}, {"企业", "学术"})
