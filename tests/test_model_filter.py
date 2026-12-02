import sqlite3
import unittest

import brief
from editor import focuses_on_classic_rnn
from sources import Item


class ModelFilterTests(unittest.TestCase):
    def item(self, title, description=""):
        return Item("arXiv cs.AR", title, "https://example.org/" + title.split()[0], 1710000000, description)

    def test_classic_architecture_is_the_subject(self):
        examples = [
            ("Multiplier-less Neural Network Inference for Low-Power Embedded LSTMs", ""),
            ("Accelerating ConvLSTM on FPGA", ""),
            ("Quantization of bidirectional gated recurrent units", ""),
            ("Classic RNN inference on embedded GPUs", ""),
            ("Low-power FPGA workloads", "We present a quantized BiLSTM for sequence prediction."),
            ("Edge inference", "Our design implements a long short-term memory network on FPGA."),
            ("Adaptive forecasting", "A GRU-based forecasting network is proposed for edge devices."),
        ]
        for title, desc in examples:
            with self.subTest(title=title):
                self.assertTrue(focuses_on_classic_rnn(self.item(title, desc)))

    def test_baselines_and_other_recurrent_architectures_stay_eligible(self):
        examples = [
            ("Mamba vs. LSTMs for long sequences", ""),
            ("Transformer inference", "We present a new decoder and compare it with a BiLSTM model."),
            ("Serving a state-space model", "We use an LSTM as a baseline."),
            ("Fast diffusion models", "LSTMs were used in earlier work. We present a diffusion backbone."),
            ("RWKV and xLSTM serving", ""),
            ("Optimizing recurrent neural networks", ""),
        ]
        for title, desc in examples:
            with self.subTest(title=title):
                self.assertFalse(focuses_on_classic_rnn(self.item(title, desc)))

    def test_filter_precedes_ranking_and_releases_the_slot(self):
        old = self.item("FPGA quantization and inference for LSTMs")
        fresh = self.item("RISC-V cache controller")
        for config_override, expected in [({}, old), ({"exclude_classic_rnns": True}, fresh)]:
            with self.subTest(config=config_override):
                db = sqlite3.connect(":memory:")
                self.addCleanup(db.close)
                brief.setup(db)
                config = dict(summary="original", max_items=1, interests=["FPGA", "quantization", "inference"], **config_override)
                with db:
                    result = brief.build(db, config, old.timestamp, {old.source: [old, fresh]},
                                         {old.url: 1000}, [], {}, offline=True)
                self.assertEqual([s["url"] for s in result["items"]], [expected.url])
