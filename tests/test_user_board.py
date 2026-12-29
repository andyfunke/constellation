import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
S = ROOT/"skills/chiron-constellation/scripts"
sys.path.insert(0,str(S))
import lightboard_rollout as feed
import lightboard_link as link


@unittest.skipUnless((ROOT/"runs/lightboard/lightboard/monitor.py").exists(),"requires local pinned board")
class UserAdapter(unittest.TestCase):
    def test_install_and_join(self):
        home = ROOT/"runs"/uuid4().hex
        home.mkdir()
        cfg = home/"hooks.json"
        cfg.write_text('{"hooks":{"SessionStart":[{"hooks":[]}]}}')
        env = dict(os.environ,CODEX_HOME=str(home))
        for _ in range(2):
            subprocess.run([sys.executable,"-B",str(S/"install_lightboard.py")],env=env,check=True)
        hooks = json.loads(cfg.read_bytes())["hooks"]
        self.assertEqual(len(hooks["SessionStart"]),2)
        self.assertEqual(len(hooks["PreToolUse"]),1)
        self.assertNotIn(str(ROOT/"skills"),str(hooks))
        session = str(uuid4())
        folder = home/"sessions/2026/01/01"
        folder.mkdir(parents=True)
        path = folder/("rollout-test-"+session+".jsonl")
        event = dict(type="event_msg",payload=dict(type="item_completed",
                     item=dict(type="CommandExecution",id="cmd",command="sensitive")))
        path.write_text(json.dumps(event)+"\n"+'{"type":')
        root = home/"lightboard"
        for name in ("PreToolUse","PostToolUse"):
            data = dict(hook_event_name=name,session_id=session,tool_use_id="cmd",tool_name="Bash",
                        tool_input={"command":"sensitive"})
            result = subprocess.check_output([sys.executable,"-I","-B",str(root/"adapter/scripts/lightboard_hook.py"),
                        "hook","--user-board"],env=env,input=json.dumps(data).encode())
            self.assertEqual(json.loads(result),{})
        self.assertFalse((root/"lightboard.sqlite").exists())
        board = link.Board(root,root/"lightboard.sqlite")
        self.addCleanup(board.close)
        self.assertEqual(feed.sync(board,session,path)["matched_pre"],0)
        self.assertEqual(feed.sync(board,session,path)["added"],0)
        self.assertNotIn("sensitive",str(list(board.ledger._db.iterdump())))
        with path.open("a") as out:
            out.write('"response_item","payload":{"type":"function_call","call_id":"next"}}\n')
        self.assertEqual(feed.sync(board,session,path)["added"],1)
