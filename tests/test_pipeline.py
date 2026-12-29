import json
import sqlite3
import sys
import unittest
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"skills/chiron-constellation/scripts"))
import lightboard_link as link
import lightboard_pipeline as pipe


@unittest.skipUnless((ROOT/"runs/lightboard/lightboard/monitor.py").exists(),"requires pinned board")
class Pipeline(unittest.TestCase):
    def setUp(self):
        self.board=link.Board(ROOT/"runs/lightboard",":memory:")
        self.addCleanup(self.board.close)
        self.t=str(uuid4())

    def test_otlp(self):
        def attrs(**kw):
            return [dict(key=k,value=dict(stringValue=v)) for k,v in kw.items()]
        r=dict(timeUnixNano="123",attributes=attrs(**{"event.name":"codex.api_request",
                "conversation.id":self.t,"call_id":"x","body":"private-text"}))
        data=dict(resourceLogs=[dict(scopeLogs=[dict(logRecords=[r])])])
        self.assertEqual(pipe.ingest(self.board,data),1)
        self.assertEqual(pipe.ingest(self.board,data),0)
        msg=dict(method="item/completed",params=dict(threadId=self.t,item=dict(id="x",type="commandExecution")))
        self.assertEqual(pipe.ingest(self.board,msg),1)
        self.assertEqual(len(self.board.events()),1)
        self.assertNotIn("private-text",str(list(self.board.ledger._db.iterdump())))
        self.assertEqual(pipe.report(self.board,self.t)["with_pre"],0)
        r["attributes"]=attrs(**{"event.name":"codex.tool_result"})
        with self.assertRaises(ValueError):
            pipe.ingest(self.board,data)

    def test_local_scope(self):
        path=ROOT/"runs"/(uuid4().hex+".sqlite")
        db=sqlite3.connect(path)
        db.execute("CREATE TABLE logs(id INTEGER PRIMARY KEY,target TEXT,thread_id TEXT,feedback_log_body TEXT)")
        for t in (self.t,str(uuid4())):
            db.execute("INSERT INTO logs VALUES(NULL,?,?,?)",("codex_core::tools::parallel",t,
                       'event.name="codex.tool_call" call_id="call_abc" content="private-text"'))
        db.commit()
        db.close()
        self.assertEqual(pipe.local(self.board,self.t,path)["added"],1)
        self.assertEqual(pipe.local(self.board,self.t,path)["added"],0)
        self.assertNotIn("private-text",str(list(self.board.ledger._db.iterdump())))
        self.assertEqual(len(self.board.events()),1)

    def test_http_receiver(self):
        import http.client
        import threading
        key="x"*48
        with pipe.receiver(self.board,0,key) as server:
            record=dict(eventName="codex.websocket_event",timeUnixNano="1",
                        attributes=[dict(key="conversation.id",value=dict(stringValue=self.t))])
            body=json.dumps(dict(resourceLogs=[dict(scopeLogs=[dict(logRecords=[record])])]))
            for token,status in (("bad",403),(key,200),(key,200)):
                worker=threading.Thread(target=server.handle_request,daemon=True)
                worker.start()
                c=http.client.HTTPConnection(*server.server_address,timeout=4)
                c.request("POST","/v1/logs",body,{"Content-Type":"application/json","x-lightboard-token":token})
                self.assertEqual(c.getresponse().status,status)
                c.close()
                worker.join(5)
            self.assertEqual(len(self.board.events()),1)
