import sqlite3
import unittest

import brief
from sources import Item, title_key


class EventGroupingTests(unittest.TestCase):
    now = 1768478400

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        brief.setup(self.db)

    def paper(self, number, title):
        return Item("arXiv cs.AR", title, f"https://arxiv.org/abs/{number}", self.now, "")

    def announcement(self, title):
        return Item("Hugging Face", title, "https://example.org/model-release", self.now, "")

    def groups(self, *items, days_later=0):
        batches = {}
        for item in items:
            batches.setdefault(item.source, []).append(item)
        config = {"summary": "original", "max_items": 5, "interests": []}
        with self.db:
            issue = brief.build(self.db, config, self.now + days_later * brief.DAY,
                                batches, {}, [], {}, offline=True)
        return [sorted([entry["url"]] + [r["url"] for r in entry["related"]]) for entry in issue["items"]]

    def test_merge_named_paper_and_model_announcement(self):
        paper = self.paper("2601.00001", "AtlasCache: Bounded memory inference")
        note = self.announcement("Introducing AtlasCache: model weights")
        self.assertEqual(self.groups(paper, note), [sorted([paper.url, note.url])])

    def test_merge_same_paper_id_despite_different_titles(self):
        paper = self.paper("2601.00001", "Measuring inference latency")
        note = self.announcement("Model weights accompanying arXiv:2601.00001v2")
        self.assertEqual(self.groups(paper, note), [sorted([paper.url, note.url])])

    def test_separate_fpga_papers_with_different_ids(self):
        first = self.paper("2601.00001", "FPGA: A DRAM controller for inference")
        second = self.paper("2601.00002", "FPGA: Measuring thermal drift in sensors")
        self.assertCountEqual(self.groups(first, second), [[first.url], [second.url]])

    def test_topic_prefix_is_not_a_release_name_when_a_report_has_no_id(self):
        paper = self.paper("2601.00001", "FPGA: A DRAM controller for inference")
        note = self.announcement("FPGA: New language model weights")
        self.assertCountEqual(self.groups(paper, note), [[paper.url], [note.url]])

    def test_separate_different_ids_even_with_identical_titles(self):
        title = "FPGA: Benchmark results"
        first = self.paper("2601.00001", title)
        second = self.paper("2601.00002", title)
        self.assertCountEqual(self.groups(first, second), [[first.url], [second.url]])

    def test_announcement_cannot_bridge_two_paper_ids(self):
        first = self.paper("2601.00001", "AtlasCache: Bounded memory inference")
        second = self.paper("2601.00002", "AtlasCache: A follow-up study")
        note = self.announcement("Introducing AtlasCache: model weights")
        groups = self.groups(note, first, second)
        self.assertEqual(len(groups), 2)
        self.assertCountEqual([url for group in groups for url in group], [first.url, second.url, note.url])
        self.assertFalse(any(first.url in group and second.url in group for group in groups))

    def test_yesterdays_related_paper_cannot_hide_a_new_id(self):
        first = self.paper("2601.00001", "AtlasCache: Bounded memory inference")
        note = self.announcement("Introducing AtlasCache: model weights")
        self.assertEqual(self.groups(note, first), [sorted([first.url, note.url])])
        later = self.paper("2601.00002", first.title)
        later.timestamp += brief.DAY
        self.assertEqual(self.groups(later, days_later=1), [[later.url]])

    def test_different_id_survives_a_title_saved_by_an_older_install(self):
        first = self.paper("2601.00001", "FPGA: Benchmark results")
        self.assertEqual(self.groups(first), [[first.url]])
        with self.db:
            self.db.execute("UPDATE selections SET title_key=? WHERE url=?",
                            (title_key(first.title), first.url))
        second = self.paper("2601.00002", first.title)
        second.timestamp += brief.DAY
        self.assertEqual(self.groups(second, days_later=1), [[second.url]])
