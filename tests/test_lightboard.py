"""Exercise the real registered dispatcher with and without the optional object."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'skills/chiron-constellation/scripts'))
import workshop
from audit_session import audit
import lightboard_link as link


@unittest.skipUnless(os.environ.get("LIGHTBOARD_ROOT"), "set LIGHTBOARD_ROOT to the pinned checkout")
class Integration(unittest.TestCase):
    def setUp(self):
        self.db = ROOT/'runs'/(uuid4().hex+'.sqlite')
        self.board = link.Board(os.environ['LIGHTBOARD_ROOT'], self.db)
        self.addCleanup(self.board.close)

    def exercise(self, board):
        folder = ROOT/'runs'/uuid4().hex
        calls = []
        def respond(_, req):
            calls.append(req["operator"])
            if board:
                self.assertEqual(board.events()[-1]["state"], "attempted")
                self.assertEqual(len(board.occurrences(req['ticket'],"execute")), 1)
            return dict(ticket=req['ticket'],value=["control",req["operator"]],
                        why="controlled transport",next="ask")
        def review(_, q):
            return dict(ticket=q['ticket'], value=dict(move='continue', reason='transport',
                        expected='reader', alternative='hold', next_trigger='return', conflicts=[]))
        workshop.start(ROOT/'runs/package',folder,"transport fixture","hecate.sentences",
                       respond,review=review,lightboard=board)
        report = audit(folder)
        state = json.loads((folder/'run.json').read_bytes())
        return (calls, [(x['operator'],x['phase']) for x in state['ledger']],
                report['contracts'],len(report['handshakes']['bound_pairs']))

    def test_ada_recovery_and_hold(self):
        trace = []
        def decide(q):
            self.assertEqual(q["operator"],"ada.checkpoint")
            self.assertEqual(q["evidence"]["divergence"],"ticket")
            trace.append(q["phase"])
            return dict(ticket=q["ticket"],value=dict(move="continue",reason="independent return",
                        expected="original recipient",alternative="hold",next_trigger="mismatch",conflicts=[]))
        self.board.counsel = decide
        def lookup(query):
            return dict(binding=query["binding"], evidence="independent receipt",
                        reply={"ticket":"T","value":"correct"})
        self.board.lookup = lookup
        with link.scope(self.board,dict(revision="r",ticket="T",phase="execute"),"host"):
            reply = link.exchange("workshop.reply", {"ticket":"T"},
                                  lambda _:trace.append("write") or {"ticket":"wrong"})
        self.assertEqual(reply["value"],"correct")
        self.assertEqual(trace,["write","rescue"])
        original, repair = self.board.events()
        self.assertEqual(repair["parent"],original["id"])
        self.assertEqual([original["state"],repair["state"]],["superseded","consumed"])
        self.board.lookup = None
        with link.scope(self.board,dict(revision="r",ticket="T2",phase="execute"),"host"):
            with self.assertRaises(link.Withheld):
                link.exchange("workshop.reply", {"ticket":"T2"},lambda _:{"ticket":"wrong"})

    def test_changed_specification_cannot_reach_reader(self):
        request = dict(ticket="T",target="browser")
        self.board.expect("r","workshop.reply",request,{"value":{"target":"browser"}})
        with link.scope(self.board,dict(revision="r",ticket="T",phase="execute"),"host"):
            with self.assertRaises(link.Withheld):
                link.exchange("workshop.reply",request,
                              lambda _:dict(ticket="T",value={"target":"python"}))
        self.assertEqual([x["state"] for x in self.board.events()],["superseded","held"])

    def test_hook_no_permission_escalation(self):
        import lightboard_hook as hooks
        call=dict(session_id="s", tool_use_id="c", tool_name="Bash", tool_input={"command":"example"},
                  hook_event_name="PreToolUse")
        self.assertEqual(hooks.handle(call),{})
        self.assertEqual(self.board.events(),[])
        self.assertIn("PreToolUse",hooks.config()["hooks"])

    def test_commitment_before_ticket(self):
        seen = []
        self.assertEqual(self.board.checkpoint("commission","r",{"target":"web"},
                      {"target":"web"},lambda x: seen.append(x)),None)
        with self.assertRaises(link.Withheld):
            self.board.checkpoint("specification","r",{"target":"web"},
                                  {"target":"python"},lambda x: seen.append(x))
        self.assertEqual(seen,[{"target":"web"}])


    def test_rescue_reaches_horus_once(self):
        folder = ROOT/"runs"/uuid4().hex
        receipt, writes, reviews = {}, [], []
        def answer(_, q):
            writes.append(q["ticket"])
            receipt[q["ticket"]] = dict(ticket=q["ticket"],value=["original"],
                                         why="preserved result",next="ask")
            return dict(ticket="wrong",value=["damaged"])
        def recover(q):
            return dict(binding=q["binding"],evidence="separate fixture",
                        reply=receipt[q["ticket"]])
        def counsel(q):
            reviews.append(q["operator"])
            return dict(ticket=q["ticket"],value=dict(move="continue",reason="verified receipt",
                        expected="original recipient",alternative="hold",next_trigger="mismatch",conflicts=[]))
        self.board.lookup = recover
        self.board.counsel = counsel
        workshop.start(ROOT/"runs/package",folder,"controlled rescue","hecate.sentences",
                       answer,review=lambda _,q:counsel(q),lightboard=self.board)
        state = json.loads((folder/"run.json").read_bytes())
        self.assertEqual(len(writes),1)
        self.assertIn("ada.checkpoint",reviews)
        self.assertEqual([row["ticket"] for row in state["ledger"] if row["phase"]=="execute"],writes)
        self.assertEqual(audit(folder)["interrupted"],[])
        self.assertEqual(self.board.occurrences(writes[0],"rescue")[0]["state"],"consumed")
        self.assertEqual(self.board.occurrences(writes[0],"execute")[0]["state"],"superseded")


    def test_consumer_parity(self):
        detached = self.exercise(False)
        self.assertEqual(self.board.events(), [])
        self.assertEqual(self.exercise(self.board), detached)
        rows = self.board.events()
        self.assertTrue(rows)
        self.assertTrue(all(r["ticket"] and r["state"]=="consumed" for r in rows))
        self.assertIsNone(link.current())

    def test_withheld_and_granted_actions(self):
        touched = []
        with link.scope(self.board,dict(revision='r',ticket='t',phase='execute'), 'host'):
            with self.assertRaises(link.Withheld):
                link.perform('unregistered',{},lambda _:touched.append(1))
            self.assertEqual(touched, [])
            self.assertEqual(link.perform('workshop.reply',{'q':'x'},lambda d:d['q']), 'x')
        self.assertEqual([e["state"] for e in self.board.events()], ['held','returned'])

    def test_preparation_precedes_manifest(self):
        called = []
        with self.assertRaises(link.Withheld):
            self.board.prepare("r", "job", {"label":"write plan.json"}, "browser.execute",
                               lambda _:called.append(1))
        self.assertFalse(called)
        self.assertEqual(self.board.prepare("r","job",{"label":"write plan.json"},
                         "python.local",lambda _: "ok"),"ok")
        self.assertEqual([e["state"] for e in self.board.events()],["held","returned"])

    def test_no_unpinned_fallback(self):
        with self.assertRaises((OSError, ValueError)):
            link.Board(self.db.parent, self.db)
        self.assertIsNone(link.current())
        self.assertEqual(self.board.events(),[])

    def test_supporting_action_under_live_ticket(self):
        seen = []
        def diagnostic(value):
            seen.append(value)
            return value.upper()
        self.board.register("probe", "inspect", diagnostic, grant=True)
        with link.scope(self.board, dict(ticket="T", revision="r", phase="execute"), "host"):
            with self.assertRaises(link.Withheld):
                link.action("probe", "reject", required="write")
            self.assertEqual(link.action("probe", "ok", required="inspect", reader=len), 2)
        self.assertEqual(seen, ["ok"])
        self.assertEqual([r['state'] for r in self.board.occurrences("T","execute")], ["held","consumed"])
        import csv
        import io
        exported = self.board.atlas()
        rows = list(csv.DictReader(io.StringIO(exported["exchanges.csv"])))
        self.assertEqual([r["phase"] for r in rows], ["execute", "execute"])
        self.assertEqual([r["exchange"] for r in rows], [r["id"] for r in self.board.events()])
        self.assertEqual(rows[0]["giver"], "host")
        self.assertNotIn("reject", exported["exchanges.csv"])
        with self.assertRaises(link.Withheld):
            link.action("probe", "no ticket")

    def test_late_substitution_is_held_before_compose(self):
        session = ROOT/'runs'/uuid4().hex
        session.mkdir()
        (session/'draft.md').write_text('fixture')
        called = []
        def compose(_, plan):
            called.append(plan)
            return b'output'
        with patch.dict(os.environ, CONSTELLATION_LIGHTBOARD=str(self.db),
                        LIGHTBOARD_REQUIRED="python.local", LIGHTBOARD_PLAN_SHA256="changed"):
            with self.assertRaises(link.Withheld):
                link.prepare(session, {"approval":"yes"}, "target", compose, workspace=session/"target")
        self.assertFalse(called)
        import lightboard_store
        with patch.dict(os.environ, CONSTELLATION_LIGHTBOARD=str(self.db)):
            probe = lightboard_store.select(session/"target", preview=True)
        self.addCleanup(probe.close)
        self.assertEqual(probe.events()[0]["state"],"held")
        self.assertFalse(self.board.events())

    def test_open_choice_goes_to_ada(self):
        observed = []
        def decide(q):
            observed.append(q['operator'])
            return dict(ticket=q['ticket'],value=dict(move='hold',reason='wrong capability',
                        expected='new handler',alternative='preserve current',next_trigger='repair',conflicts=[]))
        self.board.grants["workshop.reply"]="counsel"
        self.board.counsel=decide
        with link.scope(self.board,dict(revision='r',ticket='t',phase='execute'), 'host'):
            with self.assertRaises(link.Withheld):
                link.perform("workshop.reply",{},lambda _:observed.append("unexpected"))
        self.assertEqual(observed,["ada.checkpoint"])

    def test_genesis_inbox_records_the_transport_reader(self):
        sys.path.insert(0, str(ROOT/'recovery'))
        self.addCleanup(sys.path.pop, 0)
        import genesis
        h = object.__new__(genesis.Host)
        h.work = ROOT/'runs'/uuid4().hex
        (h.work/'inbox').mkdir(parents=True)
        h.modules = {"One":"one.py"}
        h.man = {"crossings":[]}
        h.luna = True
        def answer(path, frame, suffix):
            self.assertEqual(self.board.events()[-1]["state"],"attempted")
            return dict(ticket=frame["ticket"], value={"files":["one.py"]})
        h.luna_answer = answer
        frame = dict(revision="r",ticket="a",phase="execute",operator="megistus.lower_code")
        with link.scope(self.board, frame, "trismegistus"):
            self.assertEqual(h.ask(frame), {"files":["one.py"]})
        self.assertEqual(self.board.occurrences("a","execute")[0]["state"],"consumed")
