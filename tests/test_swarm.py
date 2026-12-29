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

    def test_examiner_plan_and_rejected_usage(self):
        with tempfile.TemporaryDirectory() as d, patch('swarm.subprocess.run') as run:
            def check(**kw):
                self.assertEqual((Path(kw['cwd'])/'own/Reader/plan.md').read_text(), 'Plan')
                return response(**kw)
            run.side_effect = lambda cmd, **kw: check(**kw)
            # The mock has no examination command. Keep its usage but reject its verdict.
            with self.assertRaisesRegex(ValueError, 'missing examination'):
                swarm.invoke(Path(d)/'a', {'ticket':'a'}, 'inspect',
                             subject={'own/Reader/plan.md':'Plan'})
            info = json.loads((Path(d)/'a.luna/rejected.json').read_bytes())
            self.assertEqual(info['turns'][0]['input'], 10)
            self.assertFalse((Path(d)/'a.luna/return.json').exists())
            for n, name in enumerate(['own/Reader/other.md','../plan.md','own/../plan.md','plan.md']):
                with self.assertRaisesRegex(ValueError, 'invalid examination path'):
                    swarm.invoke(Path(d)/str(n), {'ticket':'b'}, 'inspect', subject={name:'bad'})
            self.assertEqual(run.call_count, 1)

    def test_cli_marker_requires_exam_command(self):
        p = response(input=b'{"ticket":"t","binding":"a"}')
        prefix = [dict(type='agent_message', phase='commentary', text='Checking'),
                  dict(type='command_execution', exit_code=0), dict(type='tool_call', tool='exec')]
        raw = p.stdout
        def decode(items):
            p.stdout = b'\n'.join([json.dumps(dict(type='item.completed', item=i)).encode()
                                  for i in items] + [raw])
            return swarm.decode(p, 't', 'a', True)
        self.assertEqual(len(decode(prefix)['commands']), 1)
        with self.assertRaises(ValueError):
            decode(prefix[2:])
        with self.assertRaises(ValueError):
            decode(prefix + [dict(type='tool_call', tool='other')])
