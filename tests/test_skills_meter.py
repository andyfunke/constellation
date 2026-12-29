import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
import skill_meter as sm


class Meter(unittest.TestCase):
    def test_register(self):
        self.assertEqual(len(sm.catalog), 403)
        for key, (owner, surface, op) in sm.catalog.items():
            span = {}
            sm.record(span, owner, dict(seq=0, id=key, outcome='returned'))
            self.assertEqual(span['skills'][0]['id'], key)

    def test_actor(self):
        span = {}
        e = dict(seq=1, id=sm.names['trismegistus', 'Proposed counter', 'Local repair'],
                 outcome='failed', extra='PRIVATE')
        for event in (e, e, dict(e, seq=True), dict(e, seq=2), dict(e, id='unknown')):
            sm.record(span, 'trismegistus', event)
        sm.record(span, 'janus', dict(e, seq=3))
        self.assertEqual(len(span['skills']), 2)
        self.assertEqual(span['skills'][0]['outcome'], 'failed')
        self.assertNotIn('PRIVATE', str(span))
        self.assertEqual(span['skill_rejected'], 4)

    def test_trace(self):
        move = dict(move='frame', operands=[], cut='rev', value='PRIVATE')
        self.assertEqual(sm.spells(dict(trace=[move, move])), ['Frame']*2)
        for value in ('Frame', {}, dict(trace=[dict(move='frame')]), dict(trace=[move]*65)):
            self.assertEqual(sm.spells(value), [])
        self.assertEqual(sm.spells(dict(trace=[dict(move, move='loom')])), ['Loom'])

    def test_projection(self):
        action = dict(epoch='t', action='send')
        refs = dict(journal=dict(events=[action, 'seal']), review=dict(ticket='t',
                    result=dict(trajectory='OBSERVE', causal='PASS', verdict='HOLD')),
                    reply=dict(ticket='t', value=dict(trace=[
                        dict(move='frame', operands=[], cut='r', value='PRIVATE')]*2)))
        ledger = [dict(ticket='t', phase='execute', operator='janus.compare',
                       execution='journal', observations=[dict(id='a'), dict(id='a')]),
                  dict(ticket='t', phase='review', operator='ada.checkpoint',
                       parallax=dict(reference='review'))]
        gaps = []
        data = sm.project(ledger, [('t','janus.compare','reply')], refs.get, gaps)
        self.assertEqual(data['binding_calls'], {'janus.compare': 1})
        self.assertEqual(data['parallax']['events'], {'send':1, 'seal':1})
        self.assertEqual(data['parallax']['reviews'][0]['operator'], 'janus.compare')
        self.assertEqual(data['janus']['spells'], {'Frame':2})
        self.assertNotIn('PRIVATE', str(data))
        self.assertEqual(gaps, ['duplicate skill observation'])
        self.assertTrue(all(x is None for x in sm.project([], [], refs.get, [])['by_id'].values()))

    def test_local_calls(self):
        counts = {}
        ns = {}
        exec(compile('def cast(): pass', 'janus/spells.py', 'exec'), ns)
        old = sys.getprofile()
        with sm.calls(counts):
            ns['cast']()
        self.assertIs(sys.getprofile(), old)
        if old is None and sys.version_info >= (3, 11):
            self.assertEqual(counts, {sm.names['janus', 'Player API', 'cast']:1})
