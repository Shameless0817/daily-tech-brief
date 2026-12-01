import sqlite3
import unittest

import brief
from editor import assess
from sources import Item


class InterestMatchingTests(unittest.TestCase):
    def rank(self, title, interests, description=""):
        item = Item("arXiv cs.AR", title, "https://example.org/paper", 100, description)
        score, matches, _ = assess(item, item.timestamp, interests, 0)
        return score, matches

    def test_common_acronym_plurals_match_in_both_directions(self):
        for term in ("GPU", "FPGA", "TPU", "LLM"):
            for configured, printed in ((term, term + "s"), (term + "s", term.lower())):
                with self.subTest(configured=configured, printed=printed):
                    self.assertEqual(self.rank(f"Measuring {printed}", [configured]), (8, [configured]))

    def test_spaces_and_typographic_hyphens_in_phrases(self):
        for configured, printed in (
            ("KV cache", "KV-cache"), ("KV-cache", "KV  cache"),
            ("RISC-V", "RISC\u2011V"), ("RISC\u2010V", "RISC-V"),
            ("GPU inference", "GPUs\u2013inference"),
        ):
            with self.subTest(configured=configured, printed=printed):
                self.assertEqual(self.rank(printed, [configured]), (8, [configured]))

    def test_body_hit_keeps_the_lower_weight(self):
        self.assertEqual(self.rank("Measuring latency", ["FPGA"], "We compare two FPGAs."), (5, ["FPGA"]))

    def test_equivalent_interests_count_once_and_keep_the_first_label(self):
        interests = ["GPUs", "GPU", "gpu", "KV cache", "KV-cache"]
        result = self.rank("GPU and GPUs", interests, "Profiling KV\u2011cache on GPUs.")
        self.assertEqual(result, (9, ["GPUs", "KV cache"]))

    def test_boundaries_and_significant_punctuation(self):
        for configured, printed in (
            ("GPU", "GPGPU"), ("GPU", "GPUsim"), ("GPU", "GPU_cores"),
            ("KV cache", "KVcache"), ("KV cache", "KV/cache"),
            ("C++", "C"), ("model", "models"),
        ):
            with self.subTest(configured=configured, printed=printed):
                self.assertEqual(self.rank(printed, [configured]), (4, []))
        self.assertEqual(self.rank("An extension for C++", ["C++"]), (8, ["C++"]))

    def test_single_slot_digest_selects_plural_hit_and_displays_configured_label(self):
        now = 1768478400
        items = [
            Item("arXiv cs.AR", "Measuring GPGPU throughput", "https://example.org/a", now, ""),
            Item("arXiv cs.AR", "Measuring GPUs under load", "https://example.org/b", now - 3600, ""),
        ]
        config = {"interests": ["GPU"], "max_items": 1, "summary": "original"}
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        brief.setup(db)
        issue = brief.build(db, config, now, {"arXiv cs.AR": items}, {}, [], {}, offline=True)
        self.assertEqual([(row["url"], row["matches"]) for row in issue["items"]], [(items[1].url, ["GPU"])])
