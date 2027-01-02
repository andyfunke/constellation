"""Mechanical Genesis boundary tests. Integration needs a materialized runs/package,
Node and Pyright on PATH. From a Linux checkout run:
RHA_PINNED_TESTS=1 python3 -B -m unittest discover -s tests -p test_genesis_pinned.py

This uses the supplied row fixture. No Workshop, agent answers, battery or delivery.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'recovery'))
import construction_runtime as g


class Crossing(unittest.TestCase):
    def test_mechanical_crossing_needs_the_actual_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = object.__new__(g.Host)
            host.work = Path(tmp).resolve()
            host.cards = ['Producer', 'Consumer']
            host.modules = {'Producer': 'producer.py', 'Consumer': 'consumer.py'}
            host.man = {'crossings': [{'id': 'Producer:Consumer', 'from': 'Producer', 'to': 'Consumer'}]}
            host.run = SimpleNamespace(state={'route': {'ROOT': 'mechanical'}})
            paths = []
            for card in host.cards:
                folder = host.work/'own'/card
                folder.mkdir(parents=True)
                paths.append(str(folder))
                (folder/host.modules[card]).write_text('def call(x): return x + 1\n')
            whole = host.work/'tests/ROOT/test_whole.py'
            whole.parent.mkdir(parents=True)
            def check(expression, expected):
                whole.write_text('import producer, consumer, unittest\n'
                                 'class Whole(unittest.TestCase):\n'
                                 '    def test_01(self):\n'
                                 f'        self.assertEqual((lambda x: {expression})(1), {expected})\n')
                return host.wire(paths, 'producer_consumer')
            self.assertEqual(check('consumer.call(producer.call(x))', 3)['root_tests'], 1)
            for expr in ('producer.call(consumer.call(x))', 'consumer.call(x + 1)',
                         'producer.call(x) + consumer.call(x) - 1'):
                with self.subTest(expr=expr), self.assertRaisesRegex(ValueError, 'unwitnessed'):
                    check(expr, 3)
            # A real crossing must still satisfy the test assertion.
            with self.assertRaises(ValueError):
                check('consumer.call(producer.call(x))', 4)
            host.run.state['route']['ROOT'] = 'english'
            with self.assertRaises(ValueError):
                check('consumer.call(producer.call(x))', 3)


@unittest.skipUnless(os.getenv('RHA_PINNED_TESTS') == '1', 'opt in with RHA_PINNED_TESTS=1')
class PinnedConstruction(unittest.TestCase):
    def test_workshop_uses_legis_grammar(self):
        import workshop
        workshop.typed_ports(g.pkg, {'Bill': {'export': 'render(x: int): str'}})
        for bad in ('render(x)', 'render(x): str', 'render(x: int)'):
            with self.assertRaisesRegex(ValueError,'Bill'):
                workshop.typed_ports(g.pkg, {'Bill': {'export': bad}})

    def test_parking_reaches_independent_examination_mechanically(self):
        self.assertTrue(shutil.which('pyright'), 'Oracle requires Pyright on PATH')
        self.assertTrue((g.pkg/'references/patrons').is_dir(), 'materialize the pinned package first')
        patrons = g.pkg/'references/patrons'
        scripts = [patrons/'legis/scripts', patrons/'testgen', patrons/'archimedes']
        class ExaminerRequired(Exception):
            pass
        def boundary(frame, suffix=''):
            if frame['operator'] != 'examiner.independent' or suffix:
                raise AssertionError(f"unexpected model ticket: {frame['operator']} {suffix}")
            raise ExaminerRequired
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            'SUPERGIT': str(patrons/'supergit/scripts/supergit/hashing.py')
        }), patch.object(sys, 'path', [*map(str, scripts), *sys.path]):
            import slices
            with patch.object(g, 'slices', slices, create=True):
                work = Path(tmp)/'parking'
                host = g.Host(work, ROOT/'tests/rows/parking.md', False)
                host.ask = boundary
                with self.assertRaises(ExaminerRequired):
                    host.run.run(1)
                events = [json.loads(line) for line in (work/'events.jsonl').read_text().splitlines()]
                self.assertFalse([e for e in events if e['op'] == 'engine-error'])
                returned = [i for i,e in enumerate(events) if e['op']=='tool-return'
                            and e.get('operator')=='legis.holes']
                self.assertEqual(len(returned),1)
                self.assertLess(returned[0],next(i for i,e in enumerate(events)
                                                 if e['op']=='hecate.enumerate'))
                for card in ('Duration', 'Fee'):
                    scope = 'card:' + card
                    self.assertEqual(host.run.state['route'][scope], 'mechanical')
                    self.assertTrue(host.run.state['filled'][scope]['files'])
                    self.assertFalse(host.run.state['filled'][scope]['open'])
                    self.assertFalse(host.run.state['compiled'][scope]['left'])
                    for op, tool in [('megistus.testgen','mechanical'), ('codegen.emit','engine'),
                                     ('oracle.check','engine')]:
                        self.assertTrue(any(e['op'] == op and e.get('scope') == scope
                                            and e.get('tool') == tool for e in events), (scope, op))
                self.assertEqual(host.run.state['route']['ROOT'], 'mechanical')
                self.assertGreater(host.proofs['edges']['Duration:Fee']['root_tests'], 0)
                self.assertTrue(host.proofs['report']['green'])
                self.assertGreater(host.proofs['report']['summary']['green'], 0)
                self.assertEqual(host.proofs['gate'], host.files())
                self.assertNotIn('exam', host.proofs)
                self.assertFalse((work/'delivery').exists())


class OpenSpot(unittest.TestCase):
    def test_only_the_current_horus_stub_can_be_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            h=object.__new__(g.Host)
            h.work=Path(tmp).resolve()
            h.digest='revision'
            h.event=lambda *a,**kw: None
            h.save=lambda *a: 'key'
            h.proofs={}
            own=h.work/'own/A'
            stage=h.work/'staging/own/A'
            for directory in (own,stage):
                directory.mkdir(parents=True)
            stub,main=own/'a_open.py',own/'a.py'
            stub.write_text('stub')
            main.write_text('engine')
            for name in ('a.py','a_open.py','other.py'):
                (stage/name).write_text('replacement')
            spots=[{'file':str(stub)}]
            held=dict(files={str(main):'hash'},open=spots)
            h.run=SimpleNamespace(state={'filled':{'card:A':held}})
            f=dict(scope='card:A',ticket='t',phase='execute',revision=h.digest,
                   read_instruction=lambda:None,output='code',spots=spots,filled=[str(main)])
            run=h.actor('megistus')
            for bad in ('a.py','other.py','a_open.py'):
                h.ask=lambda frame:dict(files=['own/A/a_open.py','own/A/'+bad])
                with self.assertRaises(ValueError):
                    run('megistus.lower_code',f)
                self.assertEqual(stub.read_text(),'stub')
                self.assertFalse((own/'other.py').exists())
            h.ask=lambda frame:dict(files=['own/A/a_open.py'])
            with self.assertRaises(ValueError):
                run('megistus.lower_code',dict(f,spots=[{'file':str(main)}]))
            with self.assertRaises(ValueError):
                run('megistus.lower_plan',f)
            self.assertEqual(run('megistus.lower_code',f)['files'],[str(stub)])
            self.assertEqual(stub.read_text(),'replacement')
            self.assertEqual(main.read_text(),'engine')
            h.ask=lambda frame:dict(plan='implement open spot')
            self.assertNotIn('files',run('megistus.lower_plan',f))


if __name__ == '__main__':
    unittest.main()
