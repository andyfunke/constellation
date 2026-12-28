import json,sys,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'recovery'))
import crossing as c

class Crossing(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        spec=root/'spec'
        spec.write_text('sort copy')
        self.host=h=SimpleNamespace(work=root,spec=spec,digest=c.hashfile(spec),text='sort copy',
            man={},files=lambda:{},event=Mock(),run=SimpleNamespace(put=lambda key,x:x))
        h.run.receipts=Mock()
        h.run.receipts.of.return_value=SimpleNamespace(id='parent',closed=False)
        h.run.receipts.open.side_effect=lambda eid,*a,**k:SimpleNamespace(id=eid,refs={})
        h.run._receipt_refs=lambda ledger,x,k,value:x.refs.update({k:c.digest(value)})
        self.f=dict(run='R',job='T',operator='megistus.testgen',address='a',ticket='P',scope='card:Desk',
                    revision=h.digest,attempt=1,sentences=[{'number':'P01'}])
        self.reason=dict(obstruction='mutating sort',history=['inplace','inplace'],controls=['preserve input'],
                    alternative='new proposal',negative=['must preserve duplicates'],imminent='sort copy',epochal='consumer keeps original')
        self.calls=[]
        def ask(f,suffix):
            self.calls.append(suffix)
            if suffix=='-govern':
                return dict(ticket=f['ticket'],consumed=True,evidence='observed controls',move='fresh',operand='preserve input',expected='returns sorted copy',fallback='hold',
                            reason='spent mutation',binding=f['binding'])
            return dict(ticket=f['ticket'],consumed=True,evidence='read controls',binding=f['binding'],program=f['program'],files=['tests/Desk/test_copy.py'])
        h.ask=ask
    def test_current(self):
        v,proof=c.recover(self.host,self.f,self.reason)
        self.assertEqual(v['files'],['tests/Desk/test_copy.py'])
        self.assertEqual(proof['frame']['caller'],'a')
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
        self.assertEqual(len(self.calls),2)
        self.assertEqual(proof['handshakes']['intervene']['exchange'],proof['child']+'/intervene')
        self.assertEqual(self.host.run.receipts.close.call_count,2)
        self.assertEqual(self.host.run.receipts.open.call_args.kwargs['parent'],'parent')
    def test_wrong_reader(self):
        ask=self.host.ask
        def swapped(f,s):
            out=ask(f,s)
            if s!='-govern':out['binding']=dict(out['binding'],caller='other')
            return out
        self.host.ask=swapped
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
    def test_authority(self):
        self.host.man['allowance']={'calls':1}
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
        self.assertFalse(self.calls)
    def test_no_recursive_review(self):
        self.reason['ancestors']=['mutating sort']
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
        self.assertFalse(self.calls)
    def test_missing(self):
        self.f['operator']='megistus.unknown'
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
        self.assertFalse(self.calls)

    def test_remaining(self):
        for op,node in [('megistus.lower_plan','megistus.plan'),('megistus.lower_code','megistus.code'),
                        ('megistus.root_integration_testgen','megistus.root_integration_testgen')]:
            self.f.update(operator=op,ticket='ticket'+str(len(self.calls)))
            v,proof=c.recover(self.host,self.f,self.reason)
            self.assertEqual(proof['frame']['node'],node)
    def test_wire(self):
        h=self.host
        h.modules={'A':'a.py','B':'b.py'}
        h.man={'crossings':[{'id':'A:B','from':'A','to':'B'}]}
        h.proofs={'report':{'rows':[dict(test='wiring',ends=['A','B'],status='green')]},
                  'edges':{'A:B':dict(edge='a_b',root_tests=1,modules=h.modules)}}
        self.assertEqual(c.matrix(h),{'A:B':['A','B']})
        h.proofs['report']['rows']*=2
        self.assertRaises(ValueError,c.matrix,h)
        h.proofs['report']['rows']=[dict(test='wiring',ends=['B','A'],status='green')]
        self.assertRaises(ValueError,c.matrix,h)
    def test_bad_program(self):
        ask=self.host.ask
        def swap(f,s):
            out=ask(f,s)
            if s=='-intervene':out['program']='other'
            return out
        self.host.ask=swap
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)

    def test_observe_wire_gate(self):
        h=self.host
        h.man={'crossings':[dict(id='A:B',**{'from':'A','to':'B'})]}
        h.modules={'A':'a.py','B':'b.py'}
        h.proofs={'report':{'rows':[dict(test='wiring',ends=['A','B'],status='green')]}}
        h.run.state={'wire_attempts':[dict(revision=h.digest,edge='A:B')]}
        h.paths=[]
        h.wire=Mock(return_value=dict(edge='a_b',root_tests=1,modules=h.modules))
        h.ask=lambda f,s:dict(ticket=f['ticket'],consumed=True,evidence='missing reader',binding=f['binding'],move='observe',operand='A:B',expected='tests',reason='missing edge',fallback='hold')
        self.f.update(operator='megistus.gates',scope='ROOT')
        effect=c.wire_gate(h,self.f)
        self.assertEqual(effect['read']['matrix'],{'A:B':['A','B']})
        h.wire.assert_called_once_with([],'a_b')
        self.assertIsNone(c.wire_gate(h,self.f))

    def test_every_operand(self):
        original=self.host.ask
        for field in 'run epoch node caller occurrence attempt authority_revision evidence_revision'.split():
            with self.subTest(field=field):
                self.f['ticket']='wrong'+field
                def altered(f,s):
                    answer=original(f,s)
                    if s=='-intervene':
                        answer['binding'][field]='FOREIGN'
                    return answer
                self.host.ask=altered
                self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)

    def test_unknown_write(self):
        original=self.host.ask
        def interrupted(f,s):
            if s=='-intervene':raise RuntimeError('interrupted')
            return original(f,s)
        self.host.ask=interrupted
        self.assertRaises(RuntimeError,c.recover,self.host,self.f,self.reason)
        self.host.ask=original
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
        self.assertEqual(self.calls,['-govern'])

    def test_return_mutation(self):
        v,proof=c.recover(self.host,self.f,self.reason)
        with self.assertRaises(ValueError):
            c.consume(self.host,dict(self.f,address='wrong'),proof,[])

    def test_unobserved_parent(self):
        self.host.run.receipts.of.return_value=None
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
        self.assertFalse(self.calls)

    def test_unconfirmed_read(self):
        ask=self.host.ask
        def silent(f,s):
            v=ask(f,s)
            if s=='-intervene':v.pop('consumed')
            return v
        self.host.ask=silent
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
