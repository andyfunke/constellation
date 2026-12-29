import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'recovery'))
import genesis as g


class Genesis(unittest.TestCase):
    def test_partial_healing_report_has_rows_only(self):
        h=object.__new__(g.Host)
        h.work=Path('.')
        f=dict(operator='horus.run_suite',only=['Ledger','ROOT'])
        r=dict(evidence='ref',value='part')
        for rows,expected in [([],False),([dict(status='red')],False),([dict(status='green')],True)]:
            with patch.object(g,'read',side_effect=[
                    dict(op=f['operator'],phase='execute',result='part'),dict(rows=rows)]):
                self.assertEqual(h.measure(f,r)['point'],[True,expected,bool(rows)])

    def test_flash_stages_without_overwriting(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as d:
            h=object.__new__(g.Host)
            h.work=Path(d).resolve()
            h.spec=h.work/'spec'
            h.spec.write_bytes(b'approved')
            h.digest=g.sha(h.spec.read_bytes())
            h.run=Mock()
            h.cards=['Ledger']
            f=dict(operator='horus.flash',scope='card:Ledger',ticket='abc')
            rel='own/Ledger/ledger.py'
            dest=h.work/rel
            src=h.work/'staging/healing/abc'/rel
            for p in (src,dest):
                p.parent.mkdir(parents=True)
                p.write_bytes(b'old')
            for bad in [rel,'tests/Ledger/test.py','own/../spec','/other']:
                h.ask=Mock(return_value=dict(files=[bad]))
                self.assertRaises(ValueError,h.patch_files,f)
            src.write_bytes(b'fixed')
            h.ask=Mock(return_value=dict(files=[rel]))
            value,files=h.patch_files(f)
            self.assertEqual(files,{str(dest):str(src)})
            h.run.may_write.assert_called_once_with(files,'card:Ledger',False)
            self.assertEqual(dest.read_bytes(),b'old')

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
