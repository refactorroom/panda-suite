import unittest

if __package__:
    from .test_routing_observation import replay
else:
    from test_routing_observation import replay

from scripts.catalog import ROOT, read_json
from scripts.evaluation_manifest import digest
from scripts.routing_capture import capture, probe


class Adapter(unittest.TestCase):
    def test_independent(self):
        class Host:
            def supports(self, signal):
                if signal == "selector":
                    raise TimeoutError()
                return read_json(ROOT / "tests/fixtures/routing-capture/signals.json")[
                    signal
                ]

        caps = probe(Host())
        self.assertEqual(caps["selector"], "failed")
        self.assertEqual(caps["delivery"], "supported")
        cap, t, inv = replay(["delivery"])
        cap["capabilities"] = caps
        t.update(thread="t", inventory=inv, stream_digest=digest(["t", cap]))
        row = capture([{"thread": "t", "event": cap["events"][0]}], t, caps)
        self.assertEqual(row["selection"], "unknown")
        self.assertEqual(row["diagnostics"], ["signal_unavailable"])

    def test_whole_turn(self):
        raw, t, inv = replay()
        t.update(thread="t", inventory=inv, stream_digest=digest(["t", raw]))
        events = [{"thread": "t", "event": e} for e in raw["events"]]
        caps = raw["capabilities"]
        self.assertEqual(capture(events, t, caps)["selection"], "selected")
        self.assertEqual(capture(events[1:], t, caps)["selection"], "invalid")
        events[0]["thread"] = "other"
        with self.assertRaisesRegex(ValueError, "pin_mismatch"):
            capture(events, t, caps)
