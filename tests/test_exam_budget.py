import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "recovery"))
import exam_budget as exam


class Examiner(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name) / "inbox" / "ticket"
        self.frame = dict(ticket="ticket", candidate={"app.py": "digest"})
        self.events = []
        self.now = 0.0
        self.on_poll = lambda: None

    def run_exchange(self):
        def sleep(delay):
            self.now += delay
            self.on_poll()
        with patch.object(exam.time, "monotonic", lambda: self.now), \
             patch.object(exam.time, "sleep", sleep):
            return exam.examine(self.base, self.frame, 1,
                                lambda op, **data: self.events.append((op, data)))

    def put(self, extension, data):
        stem = self.events[-1][1]["stem"]
        (self.base.parent / (stem + "." + extension)).write_text(json.dumps(data))

    def answer(self, verdict):
        self.put("answer", dict(ticket="ticket", value=dict(verdict=verdict)))

    def test_bound(self):
        for invalid in ("0", "-1", "NaN", "inf"):
            with self.assertRaises(ValueError):
                exam.positive_seconds(invalid)

    def test_progress_cannot_extend_and_late_pass_is_quarantined(self):
        def progress():
            self.put("progress", dict(ticket="ticket", stage="storage",
                                      completed=str(self.now), remaining="CSV"))
            if self.now >= 1:
                self.answer("PASS")
        self.on_poll = progress
        with self.assertRaises(TimeoutError):
            self.run_exchange()
        self.assertEqual(self.now, 1)
        close = json.loads(self.base.with_suffix(".closed").read_bytes())
        self.assertEqual(close["status"], "expired")
        self.assertEqual(close["progress"]["remaining"], "CSV")
        self.on_poll = lambda: self.answer("FAIL")
        self.assertEqual(self.run_exchange()["verdict"], "FAIL")
        self.assertNotEqual(self.events[-1][1]["stem"], "ticket")
        self.assertEqual(json.loads(self.base.with_suffix(".closed").read_bytes()), close)

    def test_preexisting_and_wrong_ticket(self):
        self.base.parent.mkdir()
        path = self.base.with_suffix(".answer")
        path.write_text("{}")
        with self.assertRaisesRegex(ValueError, "prewritten"):
            self.run_exchange()
        path.unlink()
        self.on_poll = lambda: self.put("answer", dict(ticket="other", value="PASS"))
        with self.assertRaisesRegex(ValueError, "wrong answer"):
            self.run_exchange()
        self.assertEqual(self.events[-1][1]["status"], "aborted")

    def test_bound_request_and_unchanged_return(self):
        self.on_poll = lambda: self.answer("PASS")
        self.assertEqual(self.run_exchange(), dict(verdict="PASS"))
        req = json.loads(self.base.with_suffix(".json").read_bytes())
        self.assertEqual(req["candidate"], self.frame["candidate"])
        self.assertEqual(req["exam_budget"]["seconds"], 1)
        self.assertIn("all remaining obligations", req["exam_budget"]["duties"])
        self.assertEqual(self.events[-1][1]["status"], "returned")
        self.assertNotIn("exam_budget", self.frame)
