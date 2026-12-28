import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'recovery'))
import genesis as g


class Genesis(unittest.TestCase):
    def test_exam_rejection_is_a_bound_return_and_blocks_delivery(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            h=object.__new__(g.Host)
            h.work=Path(d)
            (h.work/'records').mkdir()
            h.event=Mock()
            h.digest='rev'
            h.proofs=dict(gate=h.files(),snapshot=h.files())
            frame=dict(ticket='t',revision='rev',phase='execute',output='exam',
                       read_instruction=Mock(),false_battery=dict(verdict='PASS'))
            answer=dict(ticket='t',candidate=h.files()['own'],checks=['observed dispatch'],
                        verdict='FAIL',unsatisfied=[dict(name='rights',why='backdated')])
            h.ask=Mock(return_value=answer)
            actor=h.actor('independent examiner')
            reply=actor('examiner.independent',frame)
            self.assertEqual(reply['unsatisfied'],answer['unsatisfied'])
            self.assertEqual(g.read(h.work/'records'/reply['independent_witness'])['evidence'],answer)
            self.assertNotIn('snapshot',h.proofs)
            for op in ('horus.root_join','horus.deliver'):
                self.assertRaises(ValueError,actor,op,frame)
            self.assertFalse((h.work/'delivery').exists())
            for change in (dict(ticket='wrong'),dict(candidate={'x':'y'}),dict(verdict='PASS'),
                           dict(unsatisfied=[]),dict(unsatisfied=[{}]),dict(verdict='unknown')):
                h.ask.return_value=dict(answer,**change)
                self.assertRaises(ValueError,actor,'examiner.independent',frame)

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
