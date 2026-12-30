import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'recovery'))
import genesis as g


class Genesis(unittest.TestCase):
    def test_the_release_check_never_inherits_a_battery_path(self):
        seen=[]
        class Stop(Exception): pass
        def host(*_):
            seen.append(os.environ.get('FALSE_BATTERY_HOME'))
            raise Stop
        slices=Mock(manifest=Mock(return_value=dict(cards=['First'])))
        with tempfile.TemporaryDirectory() as temp, patch.object(g,'ROOT',Path(temp)), patch.object(
                g,'read',return_value=dict(cards=dict(First={}))), patch.object(
                g,'compose',return_value=b'spec'), patch.object(g.dispatch,'verify'), patch.object(
                g,'Host',host), patch.object(g,'slices',None,create=True), patch.object(sys,'path',list(sys.path)), patch.dict(
                sys.modules,slices=slices), patch.object(
                sys,'argv',['genesis.py','session','plan.json','build1','--go']):
            (Path(temp)/'runs').mkdir()
            for value in ('/some/battery',None):
                with self.subTest(value), patch.dict(os.environ):
                    os.environ.pop('FALSE_BATTERY_HOME',None)
                    if value: os.environ['FALSE_BATTERY_HOME']=value
                    self.assertRaises(Stop,g.main)
        self.assertEqual(seen,[None,None])

    def test_joins_wait_for_the_whole_app_tests(self):
        node=lambda job,scope,i,*needs:dict(job=job,scope=scope,address=f'{job}/{scope}/{i}',requires=list(needs))
        nodes=[node('Testgen','card:A',1),node('Testgen','ROOT',1),node('Testgen','ROOT',2,'Testgen/ROOT/1'),
               node('Build','card:A',1,'Testgen/card:A/1'),
               node('Wiring','edge:AToB',1,'Build/card:A/1'),node('Wiring','edge:AToB',2,'Wiring/edge:AToB/1')]
        before=[list(n['requires']) for n in nodes]
        for _ in range(2):                    # a resumed run binds again
            g.joins_wait_for_tests(nodes)
            self.assertEqual(nodes[4]['requires'],['Build/card:A/1','Testgen/ROOT/2'])
            self.assertEqual([n['requires'] for i,n in enumerate(nodes) if i!=4],before[:4]+before[5:])
        self.assertRaises(ValueError,g.joins_wait_for_tests,nodes[4:])

    def test_permission_retry_is_bounded(self):
        with patch.object(g.time,'sleep'):
            save=Mock(side_effect=[PermissionError(),None])
            g.retry_save(save)
            self.assertEqual(save.call_count,2)
            save=Mock(side_effect=PermissionError())
            self.assertRaises(PermissionError,g.retry_save,save)
            self.assertEqual(save.call_count,9)
            self.assertRaises(ValueError,g.retry_save,Mock(side_effect=ValueError()))

    def test_approved_graph(self):
        raw=b'Example\r\n'
        plan=dict(approval='Build locally',draft=hashlib.sha256(raw).hexdigest(),
                  cards=dict(Source=dict(after=[],rules=['S'],export='read()'),
                             Output=dict(after=['Source'],rules=['T'],export='render(x)')))
        steps=[dict(operator='megistus.rules',reply='r'),dict(operator='janus.compare',reply='j')]
        replies={'r':dict(rules=dict(S='Read.',T='Render.')),
                 'j':dict(draft=raw.decode(),residuals=[])}
        with patch.object(g,'audit',return_value=dict(exchanges=steps)), patch.object(
                g,'read',side_effect=lambda p:dict(value=replies[p.name])), patch.object(
                Path,'read_bytes',return_value=raw):
            spec=g.compose(Path('.'),plan)
            self.assertNotIn(b'\r',spec)
            self.assertIn(b'| SourceToOutput | Source | Output |',spec)
            plan['cards']['Output']['after']=['Output']
            self.assertRaises(ValueError,g.compose,Path('.'),plan)
            plan['cards']['Output']['after']=[]
            plan['cards']['Output']['rules']=['S']
            self.assertRaises(ValueError,g.compose,Path('.'),plan)
            plan['draft']='stale'
            self.assertRaises(ValueError,g.compose,Path('.'),plan)

    def test_a_draft_with_host_tables_is_refused_clearly(self):
        raw=b'# Toy\n\n## Epochs\n\n| Epoch | Contract |\n'
        plan=dict(approval='Build locally',draft=hashlib.sha256(raw).hexdigest(),
                  cards=dict(First=dict(after=[],rules=['S1'],export='read()')))
        steps=[dict(operator='janus.compare',reply='j'),dict(operator='megistus.rules',reply='r')]
        replies={'j':dict(value=dict(draft=raw.decode(),residuals=[])),'r':dict(value=dict(rules=dict(S1='Read.')))}
        with patch.object(g,'audit',return_value=dict(exchanges=steps[:1])), patch.object(
                g,'read',side_effect=lambda p:replies[p.name]), patch.object(
                Path,'read_bytes',return_value=raw):
            with self.assertRaisesRegex(ValueError,'host-built table heading: Epochs'):
                g.compose(Path('.'),plan)
