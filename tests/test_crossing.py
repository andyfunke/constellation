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
        self.f=dict(run='R',job='T',operator='megistus.testgen',address='a',ticket='P',scope='card:Desk',
                    revision=h.digest,attempt=1,sentences=[{'number':'P01'}])
        self.reason=dict(obstruction='mutating sort',history=['inplace','inplace'],controls=['preserve input'],
                    alternative='new proposal',negative=['must preserve duplicates'],imminent='sort copy',epochal='consumer keeps original')
        self.calls=[]
        def ask(f,suffix):
            self.calls.append(suffix)
            if suffix=='-govern':
                return dict(move='fresh',operand='preserve input',expected='returns sorted copy',fallback='hold',
                            reason='spent mutation',binding=f['binding'])
            return dict(binding=f['binding'],program=f['program'],files=['tests/Desk/test_copy.py'])
        h.ask=ask
    def test_current(self):
        v,proof=c.recover(self.host,self.f,self.reason)
        self.assertEqual(v['files'],['tests/Desk/test_copy.py'])
        self.assertEqual(proof['frame']['caller'],'a')
        self.assertRaises(ValueError,c.recover,self.host,self.f,self.reason)
        self.assertEqual(len(self.calls),2)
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
