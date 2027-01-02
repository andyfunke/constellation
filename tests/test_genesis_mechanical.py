"""Exercise the Genesis actor boundary without a live model or installed patron pack."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'recovery'))
import construction_runtime as g


class MechanicalRouting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        h = self.host = object.__new__(g.Host)
        h.work = Path(tmp.name).resolve()
        h.spec = h.work / 'approved.md'
        h.spec.write_text('approved', encoding='utf8')
        h.digest = g.sha(h.spec.read_bytes())
        h.cards = ['Store']
        h.paths = [str(h.work / 'own' / 'Store')]
        h.proofs = {}
        h.event = Mock()
        h.ask = Mock(side_effect=AssertionError('unexpected agent request'))
        self.script = h.work / 'tool.py'
        self.script.touch()
        h.run = Mock()
        h.run.spec_file.return_value = h.spec
        h.run.tool_script.return_value = self.script

    def frame(self, op, scope='card:Store', **kw):
        return dict(operator=op, scope=scope, phase='execute', ticket='t',
                    revision=self.host.digest, output='result', activity=Mock(),
                    script={'path': str(self.script)}, read_instruction=Mock(), **kw)

    def deliver(self, frame):
        return self.host.actor('bound runner')(frame['operator'], frame)

    def test_tool_frames_precede_same_named_agent_operations(self):
        cases = [
            ('hecate.enumerate', 'mechanical', 'cases', 'card:Store'),
            ('megistus.testgen', 'mechanical', 'write', 'card:Store'),
            ('megistus.root_integration_testgen', 'mechanical', 'write', 'ROOT'),
            ('legis.holes', 'english', 'holes', 'ROOT'),
            ('codegen.emit', 'engine', 'codegen', 'card:Store'),
            ('oracle.check', 'engine', 'oraclecompiler', 'card:Store'),
        ]
        h = self.host
        for i, (op, tool, kind, scope) in enumerate(cases):
            with self.subTest(op=op):
                args = dict(engine=kind) if tool == 'engine' else dict(do=kind)
                frame = self.frame(op, scope, tool=tool, **args)
                frame['ticket'] = 't%d' % i
                name = scope.split(':')[-1]
                with patch.object(g.engine_adapter, 'execute', return_value={'value': 'ok'}) as run:
                    reply = self.deliver(frame)
                frame['read_instruction'].assert_called_once()
                run.assert_called_once()
                self.assertIs(run.call_args.args[0], frame)
                kw = run.call_args.kwargs
                self.assertEqual(Path(kw['own_dir']), h.work / 'own' / name)
                self.assertEqual(Path(kw['tests_dir']), h.work / 'tests' / name)
                self.assertEqual(Path(kw['spec']), h.spec)
                self.assertEqual(kw['paths'], h.paths)
                self.assertEqual(kw['language'], 'python')
                self.assertIs(kw['active'], frame['activity'])
                self.assertEqual(reply['value'], 'ok')
                self.assertEqual(reply['ticket'], frame['ticket'])
                self.assertEqual(g.read(h.work / 'records' / reply['evidence'])['result'], 'ok')

    def test_untagged_english_testgen_uses_staged_agent_output(self):
        h = self.host
        rel = 'tests/Store/test_store.py'
        src = h.work / 'staging' / rel
        src.parent.mkdir(parents=True)
        src.write_text('def test_store(): pass\n', encoding='utf8')
        h.ask = Mock(return_value={'files': [rel]})
        f = self.frame('megistus.testgen')
        del f['script']
        with patch.object(g.engine_adapter, 'execute') as run:
            reply = h.actor('megistus')(f['operator'], f)
        run.assert_not_called()
        h.ask.assert_called_once_with(f)
        self.assertEqual(reply['files'], [str(h.work / rel)])
        self.assertEqual((h.work / rel).read_bytes(), src.read_bytes())

    def test_structured_error_returns_to_horus_without_agent_retry(self):
        frame = self.frame('megistus.testgen', tool='mechanical', do='write')
        result = {'error': 'no admissible rows', 'value': None, 'files': []}
        with patch.object(g.engine_adapter, 'execute', return_value=result):
            reply = self.deliver(frame)
        self.assertEqual(reply['error'], result['error'])
        self.assertIsNone(reply['value'])
        self.assertFalse(reply.get('files'))

    def test_invalid_binding_rejected_before_launch(self):
        for change in (dict(scope='card:Unapproved'), dict(tool='unknown'),
                       dict(script={'path': str(self.host.spec)}), dict(revision='old')):
            with self.subTest(change=change), patch.object(g.engine_adapter, 'execute') as run:
                frame = self.frame('megistus.testgen', tool='mechanical', do='write')
                frame.update(change)
                with self.assertRaises(ValueError):
                    self.deliver(frame)
                run.assert_not_called()

    def test_real_adapter_delivers_engine_file_for_named_card(self):
        # Minimal worker fixture. The host and adapter both run their ordinary code.
        self.script.write_text("""import json, pathlib, sys
job = json.loads(pathlib.Path(sys.argv[1]).read_text())
assert job['node'] == 'Store' and job['language'] == 'python'
assert pathlib.Path(job['spec']).read_text() == 'approved'
pathlib.Path('store.py').write_text('answer = 42')
print(json.dumps({'state': 'written', 'files': ['store.py']}))
""", encoding='utf8')
        reply = self.deliver(self.frame('codegen.emit', tool='engine', engine='codegen', emit='python'))
        target = self.host.work / 'own' / 'Store' / 'store.py'
        self.assertEqual(reply['files'], [str(target)])
        self.assertEqual(target.read_text(), 'answer = 42')
        self.assertEqual(reply['value']['state'], 'written')

    def test_new_commission_enables_the_mechanical_route(self):
        spec = self.host.spec
        spec.write_text('| Store | store.py | contract |\n## Ports\n', encoding='utf8')
        slices = Mock()
        slices.manifest.return_value = {'cards': ['Store']}
        slices.admit.return_value = {'gaps': []}
        with patch.object(g, 'slices', slices, create=True), patch.object(g.dispatch, 'verify', return_value={}), \
                patch.object(g.dispatch, 'bind') as bind, patch.object(g.Host, 'event'), \
                patch.object(g, 'joins_wait_for_tests'):
            g.Host(self.host.work / 'commission', spec, False)
        self.assertIs(bind.call_args.kwargs['settings']['mechanical'], True)
        self.assertIn('bound runner', bind.call_args.args[3])

    def test_tool_cannot_be_used_by_an_agent_or_during_review(self):
        for actor, phase in [('megistus', 'execute'), ('bound runner', 'review')]:
            with self.subTest(actor=actor), patch.object(g.engine_adapter, 'execute') as run:
                frame = self.frame('megistus.testgen', tool='mechanical', do='write')
                frame['phase'] = phase
                with self.assertRaises(ValueError):
                    self.host.actor(actor)(frame['operator'], frame)
                run.assert_not_called()

    def test_real_adapter_passes_testgen_output_and_progress_to_horus(self):
        self.script.write_text("""from pathlib import Path
def perform(frame, tests, paths, active, stop):
    assert not stop()
    active('tool')
    dest = Path(tests) / 'test_store.py'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text('def test_store(): pass')
    return dict(value='suite', files=[str(dest)])
""", encoding='utf8')
        frame = self.frame('megistus.testgen', tool='mechanical', do='write')
        reply = self.deliver(frame)
        frame['activity'].assert_called_once_with('tool')
        self.assertEqual(reply['files'], [str(self.host.work / 'tests/Store/test_store.py')])
        self.assertEqual(reply['value'], 'suite')
