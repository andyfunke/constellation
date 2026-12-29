"""Regression for the same-manifest, same-session Workshop collision."""
from contextlib import closing, redirect_stdout
import csv
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"skills/chiron-constellation/scripts"))
import lightboard_store as store
import lightboard_link as link
import workshop
from audit_session import audit


@unittest.skipUnless(os.getenv("LIGHTBOARD_ROOT") and (ROOT/"runs/package").exists(), "requires installed pins")
class Commission(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.old = self.home/"legacy.sqlite"
        self.old.write_bytes(b"historical evidence")
        env = patch.dict(os.environ, CONSTELLATION_LIGHTBOARD=str(self.old))
        env.start()
        self.addCleanup(env.stop)

    def issue(self, name):
        def answer(_, q):
            self.assertTrue(q["inputs"] and q["procedure"])
            return dict(ticket=q["ticket"], value=["observe"], why="controlled identity probe", next="ask")

        def review(_, q):
            return dict(ticket=q["ticket"], value=dict(move="continue", reason="controlled observation",
                        expected="caller", alternative="hold", next_trigger="changed evidence", conflicts=[]))

        work = self.home/name
        with redirect_stdout(io.StringIO()):
            workshop.start(ROOT/"runs/package", work, "identical", "hecate.sentences", answer)
        proof = audit(work)
        self.assertEqual(len(proof["exchanges"]), 1)
        return work

    def test_equal_manifest_disjoint_exports_and_resume(self):
        a = self.issue("A")
        with closing(store.select(a)) as before:
            first = before.atlas()
        b = self.issue("B")
        with closing(store.select(b)) as right, closing(store.select(a)) as left:
            self.assertEqual(first, left.atlas())
            self.assertEqual(left.receipt["binding"], right.receipt["binding"])
            self.assertNotEqual(left.receipt["root"], right.receipt["root"])
            for board in (left, right):
                rows = csv.DictReader(io.StringIO(board.atlas()["exchanges.csv"]))
                self.assertEqual(len(list(rows)), 2)
                self.assertEqual(len(board.events()), 2)
            ids = {row["id"] for row in left.events()}
            self.assertTrue(ids.isdisjoint(row["id"] for row in right.events()))
            with self.assertRaises(sqlite3.OperationalError):
                left.ledger.begin("write", "r")
        with closing(store.acquire(a, resume=True)) as resumed:
            self.assertEqual(ids, {row["id"] for row in resumed.events()})
            with self.assertRaises(sqlite3.OperationalError):
                store.acquire(a, resume=True)
        (a/"lightboard.json").write_bytes((b/"lightboard.json").read_bytes())
        with self.assertRaises(link.Withheld):
            store.acquire(a, resume=True)
        self.assertEqual(self.old.read_bytes(), b"historical evidence")

    def test_lookup_does_not_issue(self):
        work = self.home/"missing"
        with self.assertRaises(sqlite3.OperationalError):
            store.select(work)
        self.assertFalse(store.settings(work)[1].parent.exists())
        with patch.dict(os.environ, CONSTELLATION_LIGHTBOARD="off"):
            self.assertIsNone(store.acquire(work))

    def test_preparation_and_launch(self):
        work = self.home/"work"
        (self.home/"draft.md").write_bytes(b"draft")
        calls = []
        def prepare(plan):
            return link.prepare(self.home, plan, "T", lambda *_: calls.append(1) or b"spec", workspace=work)
        self.assertEqual(prepare({"a":1}), b"spec")
        self.assertEqual(prepare({"a":1}), b"spec")
        self.assertEqual(calls, [1])
        with self.assertRaises(link.Withheld):
            prepare({"a":2})
        with closing(store.select(work, preview=True)) as original:
            root = original.receipt["root"]
        work.mkdir()
        with closing(store.acquire(work)) as board:
            self.assertEqual(board.receipt["root"], root)
            packet = {"decision":{"binding":"B"}}
            with self.assertRaises(link.Withheld):
                store.admit(board, work, packet, "changed")
            store.admit(board, work, packet, store.digest(b"spec"))
            self.assertEqual(len(board.events()), 1)

    def test_interrupted_effect_requires_own_evidence(self):
        a, b = self.issue("A"), self.issue("B")
        with closing(store.acquire(a, resume=True)) as writer:
            root = writer.receipt["root"]
            key = writer.ledger.begin("read", "r")
            writer.ledger.mark(key, "authorized")
            writer.ledger.mark(key, "attempted")
        with closing(store.select(b)) as foreign:
            other = foreign.receipt["root"]
        with self.assertRaises(link.Withheld):
            store.abandon(a, root, "cannot settle")
        with self.assertRaises(link.Withheld):
            store.reconcile(a, other, key, "returned", "wrong", result="foreign")
        store.reconcile(a, root, key, "returned", "original read verified", result="bytes")
        with self.assertRaises(link.Withheld):
            store.reconcile(a, root, key, "returned", "duplicate", result="bytes")
        store.abandon(a, root, "owner stopped after inspection")
        with closing(store.select(a)) as selected:
            self.assertEqual(selected.seal["disposition"], "abandoned")
            self.assertEqual(selected.events()[-1]["history"].count("attempted"), 1)
        with self.assertRaises(link.Withheld):
            link.Board(os.environ["LIGHTBOARD_ROOT"], store.settings(a)[1])

    def test_comparison_has_explicit_witnesses(self):
        witnesses = {}
        works = [self.home/"one", self.home/"two"]
        for work in works:
            work.mkdir()
            packet = {"decision":{"binding":"test"}}
            (work/"chiron.json").write_text(json.dumps(packet))
            with closing(store.acquire(work)) as writer:
                store.admit(writer, work, packet, "r")
                key = writer.ledger.begin("read", "r", payload="source")
                witnesses[writer.receipt["root"]] = {key:"source"}
        report = store.compare(*works, "same read", witnesses, b"k"*32)
        self.assertEqual(report["result"]["recurrent"], 1)
        self.assertEqual(report["roots"], list(witnesses))
        with self.assertRaises(ValueError):
            store.compare(*works, "", witnesses, b"k"*32)
