import sqlite3
import unittest

import brief
from editor import engineering_agent_topic
from sources import Item


class EngineeringAgentTests(unittest.TestCase):
    now = 1768478400

    def item(self, source, title, body=""):
        return Item(source, title, "https://example.org/" + title.replace(" ", "-"), self.now, body)

    def test_direction_of_application(self):
        examples = [
            ("Multi-agent RTL generation and repair", "", "Agent for Chip"),
            ("VeriPower", "Coding agents automate chip design and verification.", "Agent for Chip"),
            ("SRE incident investigation using AI agents", "", "Agent for Infra"),
            ("Cloud assistant", "An agent diagnoses production incidents.", "Agent for Infra"),
            ("Chip design for agentic inference", "", ""),
            ("Cluster scheduling for AI agents", "", ""),
            ("Kubernetes hosting autonomous agents", "", ""),
            ("Installing a monitoring agent for Kubernetes troubleshooting", "", ""),
            ("EDA accelerator", "A separate article covers travel agents.", ""),
        ]
        for title, body, expected in examples:
            with self.subTest(title=title):
                self.assertEqual(engineering_agent_topic(self.item("Hugging Face", title, body)), expected)

    def test_two_focuses_share_existing_slots_and_disabled_feeds_are_ignored(self):
        chip = self.item("arXiv cs.SE", "Agentic chip design and verification")
        infra = self.item("AWS Cloud Operations", "DevOps agent for incident response")
        noise = self.item("Cadence AI", "Memory chips for agentic inference")
        ordinary = [self.item("arXiv cs.AR", "GPU memory benchmark"),
                    self.item("Hugging Face", "An open language model"),
                    self.item("Kubernetes", "Distributed GPU scheduling")]
        entries = [chip, infra, noise, *ordinary]
        for enabled in (True, False):
            with self.subTest(enabled=enabled):
                db = sqlite3.connect(":memory:")
                self.addCleanup(db.close)
                brief.setup(db)
                config = dict(max_items=3, summary="original", interests=["GPU"], track_engineering_agents=enabled)
                issue = brief.build(db, config, self.now, {i.source: [i] for i in entries},
                                    {i.url: 200 for i in ordinary}, [], {}, offline=True)
                self.assertEqual(len(issue["items"]), 3)
                marked = {s["agent_topic"]: s["domains"][0] for s in issue["items"] if s["agent_topic"]}
                self.assertEqual(marked, {"Agent for Chip": "硬件", "Agent for Infra": "Infra"} if enabled else {})
                self.assertNotIn(noise.url, [s["url"] for s in issue["items"]])
                self.assertEqual("Agent for Chip" in brief.email_content(issue)["html"], enabled)
