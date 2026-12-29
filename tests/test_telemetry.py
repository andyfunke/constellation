import json
import os
from pathlib import Path
from queue import Queue
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'skills/chiron-constellation/scripts'))
import dispatch
import telemetry

RAW = dict(prompt_tokens=13, completion_tokens=7, total_tokens=20,
           prompt_tokens_details=dict(cached_tokens=9),
           completion_tokens_details=dict(reasoning_tokens=2))


class Meter(unittest.TestCase):
    def test_transport_and_settlement(self):
        for connected in (False, True):
            with self.subTest(connected=connected), tempfile.TemporaryDirectory() as d:
                line = object.__new__(dispatch.Line)
                line.session = Path(d)
                queue = Queue()
                line.send = lambda _: queue
                for n, status in enumerate(('limited', 'returned')):
                    queue.put(dict(inference=dict(attempt=n, status='started')))
                    queue.put(dict(inference=dict(attempt=n, status=status,
                                                  usage=RAW if n else None)))
                queue.put(dict(reply={}, usage=dict(RAW, secret='PRIVATE')))
                def actor(code, frame):
                    if connected:
                        return line.act('horus', code, frame)
                    return dict(usage=RAW)
                manifest = dict(commission='smoke', authority='v1', execution='e1',
                                cards=['a'], crossings=[])
                host = dispatch.bind(os.environ['CHIRON_PACKAGE'], manifest, d, {'horus': actor})
                frame = dict(read_instruction=lambda: {}, ticket='test', phase='execute', revision='v1', address='Admission/ROOT/01')
                row = dict(ticket='test', phase='execute', charged=50, reserved=50, usage='unknown')
                host.state['ledger'].append(row)
                host.state['spend']['tokens'] = 50
                reply = host.act('horus', 'horus.admit', frame)
                for _ in range(2):
                    host.settle_usage(row, reply)
                self.assertEqual(host.state['spend']['tokens'], 20)
                self.assertEqual(row['usage'], dict(input=13, output=7))
                observed, = row['observations']
                self.assertEqual(observed['usage']['uncached'], 4)
                self.assertEqual(observed['usage']['reasoning'], 2)
                if connected:
                    self.assertEqual(len(observed['inference']), 2)
                self.assertNotIn('PRIVATE', json.dumps(observed))

    def test_invalid_and_legacy(self):
        for raw in (None, {}, dict(RAW, total_tokens=90), dict(RAW, prompt_tokens=True),
                    dict(RAW, completion_tokens=-1), dict(RAW, prompt_cache_hit_tokens=16)):
            self.assertIsNone(telemetry.usage(raw))
        self.assertEqual(telemetry.usage(dict(input=3, output=4))['total'], 7)
        self.assertIsNone(telemetry.normalize(dict(usage=RAW), dict(usage=dict(input=1, output=2)))['usage'])
        self.assertEqual(telemetry.usage(dict(promptTokenCount=5, totalTokenCount=12,
                                             candidatesTokenCount=3, thoughtsTokenCount=4))['output'], 7)

    def test_genesis_inbox(self):
        from types import SimpleNamespace
        from threading import RLock
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT/'recovery'))
        import genesis
        from run_report import meter
        for second, expected in [(dict(input=3, output=4), 27), (None, None)]:
            with self.subTest(second=second), tempfile.TemporaryDirectory() as tmp:
                row = dict(ticket='sample', phase='execute')
                host = SimpleNamespace(state=dict(ledger=[row]), lock=RLock(), save=lambda: None)
                frame = dict(row, operator='example', payload='PRIVATE')
                actor = object.__new__(genesis.Host)
                actor.work, actor.modules, actor.man = Path(tmp), {}, dict(crossings=[])
                answers = iter([RAW, second])

                def answer(path, data):
                    path.parent.mkdir(exist_ok=True)
                    path.with_suffix('.answer').write_text(json.dumps(dict(
                        ticket='sample', value='PRIVATE', model='m1', provider='p1', usage=next(answers))))

                def call():
                    for suffix in ('-one', '-two'):
                        self.assertEqual(actor.ask(frame, suffix), 'PRIVATE')
                    return dict(value='unchanged')

                with patch.object(genesis, 'write', answer):
                    result = telemetry.observe(host, frame, call)
                self.assertEqual(result['value'], 'unchanged')
                self.assertEqual((result['usage'] or {}).get('total'), expected)
                self.assertNotIn('PRIVATE', json.dumps(row))
                self.assertEqual(row['observations'][0]['inbox'][0]['model'], 'm1')
                self.assertEqual(meter([row])['inbox_tokens']['total']['subtotal'], expected or 20)
