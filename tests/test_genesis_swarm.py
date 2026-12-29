import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'recovery'))
import genesis as g


class GenesisWorker(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        h=self.h=object.__new__(g.Host)
        h.work=Path(folder.name).resolve()
        h.spec=h.work/'spec'
        h.spec.write_bytes(b'source')
        h.text='source'
        h.digest=g.sha(h.spec.read_bytes())
        h.run=Mock()
        h.cards=['One','Two']
        h.modules={'One':'one.py','Two':'two.py'}
        h.man={'crossings':[]}
        h.luna=True
        self.req=dict(ticket='a',operator='megistus.lower_code',scope='card:One')

    def answer(self,key):
        return dict(ticket='a',value=dict(files=[key]),files={key:'x=2'})

    def test_other_card(self):
        for key in ('own/Two/two.py','own/One/../two.py','tests/One/test.py'):
            with patch('swarm.invoke',return_value=self.answer(key)), self.assertRaises(ValueError):
                self.h.ask(self.req)
        self.assertFalse((self.h.work/'staging').exists())

    def test_flash_copy(self):
        key='own/One/one.py'
        dst=self.h.work/key
        dst.parent.mkdir(parents=True)
        dst.write_bytes(b'x=1')
        with patch('swarm.invoke',return_value=self.answer(key)):
            _,files=self.h.patch_files(dict(self.req,operator='horus.flash'))
        self.assertEqual(dst.read_bytes(),b'x=1')
        self.assertEqual(Path(files[str(dst)]).read_bytes(),b'x=2')
        self.h.run.may_write.assert_called_once()

    def test_rejection(self):
        rules=self.h.work/'refs'/g.sha(b'rules')
        rules.parent.mkdir()
        rules.write_bytes(b'rules')
        self.req.update(standing_rules=str(rules),procedure='independent examiner')
        fail=dict(ticket='a',candidate={},checks='missing export',verdict='FAIL',
                  unsatisfied=[dict(name='export',why='missing')])
        with patch('swarm.invoke',return_value=dict(ticket='a',value=fail,commands=[dict(exit_code=0)])) as worker:
            self.assertEqual(self.h.ask(dict(self.req,operator='examiner.independent')),fail)
            self.assertEqual(worker.call_args.kwargs['subject'],{})

    def test_parallel_cards(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor
        barrier=threading.Barrier(2)
        def respond(base,frame,guide,subject=None):
            barrier.wait(timeout=5)
            name=frame['scope'].split(':')[1]
            return dict(self.answer('own/'+name+'/'+name.lower()+'.py'),ticket=frame['ticket'])
        with patch('swarm.invoke',side_effect=respond), ThreadPoolExecutor(2) as pool:
            answers=list(pool.map(self.h.ask,[self.req,dict(self.req,ticket='b',scope='card:Two')]))
        self.assertEqual([v['files'][0] for v in answers],['own/One/one.py','own/Two/two.py'])
        self.assertEqual(len(list((self.h.work/'staging').rglob('*.py'))),2)

    def test_capacity(self):
        import argparse
        parser=argparse.ArgumentParser()
        g.worker_options(parser)
        args=parser.parse_args(['--luna','--capacity','2'])
        self.assertEqual(g.configure_workers(self.h,args),2)
        self.assertTrue(self.h.luna)
        for opts in (['--capacity','2'],['--luna','--capacity','0']):
            with self.assertRaises(ValueError):
                g.configure_workers(self.h,parser.parse_args(opts))
