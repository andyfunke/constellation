from pathlib import Path
import hashlib
import json
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
from run_report import meter, report


class Reconstruction(unittest.TestCase):
    def test_missing_and_open(self):
        data = meter([dict(usage='unknown', charged=40, reserved=40,
                           observations=[dict(status='started', inference={'0': dict(status='started')})])])
        self.assertEqual(data['missing_usage'], 1)
        self.assertEqual(data['open_bindings'], 1)
        self.assertEqual(data['reported_attempts'], 1)
        self.assertIsNone(data['settled_tokens']['input']['subtotal'])
        self.assertIsNone(meter([])['reported_attempts'])

    def test_segment_and_material(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d/'events.jsonl').write_text('{"elapsed":3,"op":"horus.settle"}\n'
                                          '{"elapsed":1,"op":"DELIVERED"}\n')
            (d/'delivery').mkdir()
            raw = '\u00e9\nOK'.encode()
            (d/'delivery/app').write_bytes(raw)
            sha = hashlib.sha256(raw).hexdigest()
            (d/'delivery.json').write_text(json.dumps(dict(files=dict(app=sha))))
            (d/'ast/objects').mkdir(parents=True)
            text = json.dumps(dict(step='spec'))
            rev = hashlib.sha256(json.dumps(dict(text=text), separators=(',', ':')).encode()).hexdigest()
            (d/'ast/objects'/rev).write_text(text)
            state = dict(ast=dict(spec='example:'+'0'*20+'@'+rev), ledger=[])
            (d/'run.json').write_text(json.dumps(state))
            r = report(d)
            self.assertEqual(r, report(d))
            self.assertEqual(r['rail']['segment_last_s'], [3, 1])
            self.assertEqual(len(r['supergit']['nodes']), 1)
            self.assertEqual(r['delivery']['verified']['characters'], 4)
            self.assertEqual(r['delivery']['verified']['lines'], 2)
            state['ast']['spec'] = 'example:1'+'0'*19+'@'+rev
            (d/'run.json').write_text(json.dumps(state))
            (d/'delivery/app').write_text('changed')
            self.assertFalse(report(d)['supergit']['nodes'])
            self.assertEqual(report(d)['delivery']['verified']['objects'], 0)

    def test_nested_workspace_and_interval(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            run = d/'run'
            file = run/'app/own/card/f.py'
            file.parent.mkdir(parents=True)
            other = d/'external'
            other.write_bytes(b'example')
            sha = hashlib.sha256(other.read_bytes()).hexdigest()
            state = dict(owned={str(other): dict(sha=sha)}, files={str(other): 'file-key'},
                         ledger=[dict(ticket=str(i), start=a, end=b) for i,(a,b) in
                                 enumerate([(1,3), (5,7), (8,6)])])
            (run/'run.json').write_text(json.dumps(state))
            for data, count in [(None,0), (b'example',7), (b'changed',0)]:
                if data:
                    file.write_bytes(data)
                item = report(run)
                self.assertEqual(item['supergit']['current']['characters'],count)
                self.assertEqual(item['rail']['clocks']['ledger']['observed_span_s'],6)
                self.assertEqual(item['ledger'][0]['elapsed_s'],2)
                self.assertNotIn('elapsed_s',item['ledger'][2])

    def test_automatic_resume_and_unavailable_export(self):
        from unittest.mock import patch
        from run_report import reporting

        class Host:
            def run(self, capacity):
                return capacity

            def resume(self, capacity):
                raise LookupError('original hold')

        with tempfile.TemporaryDirectory() as tmp:
            runner = reporting(Host)()
            runner.directory = d = Path(tmp)
            state = d/'run.json'
            state.write_text('{"ledger":[]}')
            self.assertEqual(runner.run(2), 2)
            exported = d/'telemetry.json'
            self.assertEqual(json.loads(exported.read_bytes())['accounting']['reservations'], 0)
            state.write_text('{"ledger":[{"charged":50}]}')
            with self.assertRaisesRegex(LookupError, 'original hold'):
                runner.resume()
            prior = exported.read_bytes()
            self.assertEqual(json.loads(prior)['accounting']['reservations'], 1)
            with patch('run_report.os.replace', side_effect=PermissionError):
                self.assertEqual(runner.run(3), 3)
                with self.assertRaisesRegex(LookupError, 'original hold'):
                    runner.resume()
            self.assertEqual(exported.read_bytes(), prior)
            self.assertFalse(list(d.glob('.telemetry-*')))
