import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'recovery'))
import genesis as g


class Genesis(unittest.TestCase):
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
