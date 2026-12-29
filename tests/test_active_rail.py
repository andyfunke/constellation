import os
import sys
import unittest
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/chiron-constellation/scripts"))
import lightboard_link as link
import rail_activity as rail


@unittest.skipUnless(os.environ.get("LIGHTBOARD_ROOT"),"requires pinned board")
class Active(unittest.TestCase):
    def setUp(self):
        home=ROOT/"runs"/uuid4().hex
        self.session=str(uuid4())
        env=patch.dict(os.environ,CODEX_HOME=str(home))
        env.start()
        self.addCleanup(env.stop)
        self.board=link.Board(os.environ["LIGHTBOARD_ROOT"],":memory:")
        self.addCleanup(self.board.close)
        self.board.attach("instance",self.session)
        self.frame=dict(ticket="T",revision="r",phase="execute",operator="hecate.sentences")
        self.call=dict(session_id=self.session,tool_name="Bash",tool_input={"command":"inspect"},
                       tool_use_id="one",cwd="Atlas",hook_event_name="PreToolUse")

    def test_identity_authority_and_close(self):
        self.assertTrue(rail.forward(self.call))
        self.assertEqual(self.board.events(),[])
        with link.scope(self.board,self.frame,"triple-hecate",commission="loom"):
            self.assertTrue(rail.forward(dict(self.call,session_id=str(uuid4()))))
            self.assertEqual(self.board.events(),[])
            rail.allow("Bash",{"command":"inspect"},"Atlas",reason="admitted source read")
            self.assertFalse(rail.forward(dict(self.call,cwd="other",tool_use_id="bad")))
            self.assertTrue(rail.forward(self.call))
            self.assertFalse(rail.forward(dict(self.call,tool_use_id="replay")))
            self.assertTrue(rail.forward(dict(self.call,hook_event_name="PostToolUse",tool_response="ok")))
            self.assertEqual(self.board.monitor.audit()["paired"],1)
        count=len(self.board.events())
        self.assertTrue(rail.forward(self.call))
        self.assertEqual(len(self.board.events()),count)

    def test_loom(self):
        seen=[]
        with link.scope(self.board,self.frame,"triple-hecate",commission="loom"):
            target={"runtime":"browser","patrons":"literal"}
            with self.assertRaises(link.Withheld):
                rail.commit("specification",target,dict(target,runtime="python"),seen.append)
            rail.commit("specification",target,target,seen.append)
        self.assertEqual(seen,[target])
        self.assertEqual([e["state"] for e in self.board.events()],["held","consumed"])

    def test_isolation_compaction_and_worker(self):
        other=link.Board(os.environ["LIGHTBOARD_ROOT"],":memory:")
        self.addCleanup(other.close)
        other.attach("second",str(uuid4()))
        with link.scope(self.board,self.frame,"a",commission="first"):
            rail.allow("Bash",{"command":"inspect"},"Atlas",reason="inspect",agent="worker")
            with link.scope(other,self.frame,"b",commission="second"):
                self.assertTrue(rail.forward(dict(self.call,hook_event_name="PreCompact")))
                self.assertFalse(rail.forward(self.call))
                self.assertTrue(rail.forward(dict(self.call,agent_id="worker",tool_use_id="child")))
                self.assertEqual(other.events(),[])
                self.assertFalse(rail.forward(dict(self.call,session_id=other.session)))
                self.assertEqual(other.monitor.audit()["held"],1)

    def test_counsel_receives_context_and_can_refuse(self):
        heard=[]
        def counsel(q):
            heard.append(q)
            return dict(ticket=q["ticket"],value=dict(move="hold",reason="return to examination",
                        expected="registered examiner",alternative="hold",next_trigger="evidence",conflicts=[]))
        self.board.counsel=counsel
        with link.scope(self.board,self.frame,"a",commission="first"):
            self.assertFalse(rail.forward(self.call))
        self.assertEqual(heard[0]["operator"],"ada.checkpoint")
        self.assertEqual(heard[0]["options"]["support"]["commission"],"first")
        self.assertEqual(heard[0]["options"]["support"]["ticket"],"T")

    def test_broken_binding(self):
        path=rail._path(self.session)
        path.parent.mkdir(parents=True)
        path.write_text("incomplete")
        self.assertFalse(rail.forward(self.call))
        self.assertEqual(self.board.events(),[])

    def test_ambiguous_binding_never_displaces_caller(self):
        second=link.Board(os.environ["LIGHTBOARD_ROOT"],":memory:")
        self.addCleanup(second.close)
        second.attach("other",self.session)
        with link.scope(self.board,self.frame,"a",commission="first"):
            with self.assertRaises(link.Withheld):
                with link.scope(second,self.frame,"b",commission="other"):
                    self.fail("parallel caller took authority")
            rail.allow("Bash",{"command":"inspect"},"Atlas",reason="original host")
            self.assertTrue(rail.forward(self.call))
        self.assertFalse(rail._path(self.session).exists())

    def test_persistent_owner(self):
        db=ROOT/"runs"/(uuid4().hex+".sqlite")
        for owner in ("one","one","two"):
            board=link.Board(os.environ["LIGHTBOARD_ROOT"],db)
            try:
                if owner=="two":
                    with self.assertRaises(link.Withheld):
                        board.attach(owner,self.session)
                else:
                    board.attach(owner,self.session)
            finally:
                board.close()

    def test_workshop_recipient(self):
        import workshop
        from audit_session import audit
        folder=ROOT/"runs"/uuid4().hex
        seen=[]
        def answer(_,q):
            self.assertEqual(q["operator"],"hecate.sentences")
            self.assertTrue(q["procedure"])
            rail.allow("Bash",self.call["tool_input"],"Atlas",reason="controlled inspection")
            self.assertFalse(rail.forward(dict(self.call,tool_use_id="changed",cwd="other")))
            self.assertTrue(rail.forward(self.call))
            self.assertTrue(rail.forward(dict(self.call,hook_event_name="PostToolUse",tool_response="read")))
            target=dict(runtime="browser",patrons="literal")
            with self.assertRaises(link.Withheld):
                rail.commit("specification",target,dict(target,runtime="python"),seen.append)
            rail.commit("specification",target,target,seen.append)
            return dict(ticket=q["ticket"],value=seen,why="preserved owner commitments",next="ask")
        def review(_,q):
            return dict(ticket=q["ticket"],value=dict(move="continue",reason="test handoff",
                        expected="caller",alternative="hold",next_trigger="changed commitment",conflicts=[]))
        workshop.start(ROOT/"runs/package",folder,"preserve Loom browser target","hecate.sentences",
                       answer,review=review,lightboard=self.board)
        self.assertEqual(seen,[dict(runtime="browser",patrons="literal")])
        self.assertFalse(audit(folder)["interrupted"])
        self.assertFalse(rail._path(self.session).exists())
