import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
import swarm


def response(**kwargs):
    req = json.loads(kwargs['input'])
    events = [{'type':'thread.started','thread_id':'worker'},
              {'type':'item.completed','item':{'type':'agent_message','text':json.dumps(
                  dict(binding=req['binding'],ticket=req['ticket'],value={'ok':True}))}},
              {'type':'turn.completed','usage':{'input_tokens':10,'output_tokens':2}}]
    return CompletedProcess([],0,'\n'.join(map(json.dumps,events)).encode(),b'')


class Binding(unittest.TestCase):
    def test_once(self):
        with tempfile.TemporaryDirectory() as d, patch('swarm.subprocess.run',side_effect=lambda *a,**k:response(**k)) as run:
            req = dict(ticket='t',revision='a')
            row = swarm.invoke(Path(d)/'t',req,'test')
            self.assertEqual(row['usage']['input'],10)
            with self.assertRaises(FileExistsError):
                swarm.invoke(Path(d)/'t',dict(req,revision='b'),'test')
            self.assertEqual(run.call_count,1)

    def test_reject(self):
        p = response(input=b'{"ticket":"t","binding":"a"}')
        for ticket, binding in [('x','a'),('t','b')]:
            with self.assertRaises(ValueError):
                swarm.decode(p,ticket,binding,False)
        with self.assertRaises(ValueError):
            swarm.decode(p,'t','a',True)
        p.stdout=b'{}'
        with self.assertRaises(ValueError):
            swarm.decode(p,'t','a',False)
