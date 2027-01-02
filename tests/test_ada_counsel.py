"""Lovelace is quiet where the record gives her no reason to speak, and asked where it does."""
import random
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'recovery'))
import construction_runtime as g
from governor import Governor, route, digest

READINGS = 1_000_000
POINTS = [[a, b, c] for a in (True, False) for b in (True, False, None) for c in (True, False, None)]


def host(ask=None):
    return SimpleNamespace(proofs={}, ask=ask or Mock(), files=lambda: {}, spec=Path(__file__),
                           digest=g.sha(Path(__file__).read_bytes()))


def frame(op='horus.root_join'):
    return dict(ticket='t', operator=op, phase='review')


class Quiet(unittest.TestCase):
    def test_flow_and_provisional_are_not_asked(self):
        for mode in ('FLOW', 'PROVISIONAL'):
            h = host()
            reason = dict(mode=mode, move='continue', observed=dict(history=[[True, True, True]]))
            out = g.Host.counsel(h, frame(), reason)
            self.assertEqual(out['decision'], 'accept')
            self.assertEqual(out['quiet'], 'no reason to speak yet' if mode == 'PROVISIONAL' else 'FLOW')
            h.ask.assert_not_called()
            self.assertEqual(h.proofs['ada']['t'], dict(looked=True, mode=mode, counsel_asked=False))

    def test_no_reading_is_never_credit(self):
        h = host(Mock(return_value=dict(decision='accept', imminent='a', epochal='b', reason='c',
                                        next_trigger='d', alternative='e')))
        reason = dict(mode='OBSERVE', move='continue', observed=dict(history=[]))
        g.Host.counsel(h, frame(), reason)
        h.ask.assert_called_once()
        self.assertEqual(h.proofs['ada']['t'], dict(looked=False, mode='OBSERVE', counsel_asked=True))

    def test_a_stop_and_a_rejection_are_asked(self):
        answer = dict(decision='hold', imminent='a', epochal='b', reason='c', next_trigger='d', alternative='e')
        for reason, op in ((dict(mode='TRACE', move='trace', observed=dict(history=[[True, True, False]])), 'horus.root_join'),
                           (dict(mode='FLOW', move='continue', observed=dict(
                               history=[[True, False, True]], witness=dict(unsatisfied=[1]))), 'examiner.independent')):
            h = host(Mock(return_value=answer))
            g.Host.counsel(h, frame(op), reason)
            h.ask.assert_called_once()
            self.assertTrue(h.proofs['ada']['t']['counsel_asked'])


class Readings(unittest.TestCase):
    def test_every_reading_gets_the_rule_engines_answer(self):
        rng = random.Random(7)
        source = Path(__file__)
        rev = digest(source.read_bytes())
        modes = ('FLOW', 'TRACE', 'CAPTURE', 'TROUGH', 'OBSERVE')
        asked = Mock(side_effect=lambda f, r: dict(decision='accept'))
        gov = Governor(source, None, None)
        stats = dict(accept=0, blocked=0, terminal_hold=0)
        for n in range(READINGS):
            facts = dict(history=[rng.choice(POINTS)])
            if rng.random() < .1: facts['rival'] = True
            if rng.random() < .1: facts['saturated'] = True
            if rng.random() < .05: facts['regression'] = True
            if rng.random() < .3: facts['required'] = rng.random() < .5
            advice = dict(causal=rng.choice(('PASS', 'PASS', 'HOLD')), verdict='HOLD',
                          trajectory=rng.choice(modes), reference='r')
            gov.live['t'] = SimpleNamespace(facts=facts)
            out = gov.decide(dict(ticket='t', operator='horus.settle', phase='review', revision=rev, parallax=advice))
            move = route(facts, advice)[1]
            if move == 'continue':
                self.assertEqual(out['decision'], 'accept')
            else:
                self.assertIn(out['decision'], ('blocked', 'terminal_hold'))
            stats[out['decision']] += 1
        self.assertGreater(stats['accept'], 0)
        self.assertGreater(stats['blocked'], 0)
        self.assertGreater(stats['terminal_hold'], 0)


if __name__ == '__main__':
    unittest.main()


class Guide(unittest.TestCase):
    def test_flash_shape_matches_an_accepted_answer(self):
        import json, re
        text = (Path(__file__).resolve().parents[1]/'recovery/Construction.md').read_text()
        shape = json.loads(re.search(r'horus\.flash takes (\{.*?\}) as the VALUE', text)[1]
                           .replace('ABSOLUTE PRODUCT PATH', 'a').replace('ABSOLUTE PATH OF THE FULL CHANGED COPY under runs/build1/staging/healN/', 'b'))
        accepted = dict(value=dict(changed='x'), files={'/a/own/C/c.py': '/a/staging/heal1/c.py'}, actor='n', notes='t')
        self.assertEqual(set(shape), set(accepted))
        self.assertEqual(set(shape['value']), set(accepted['value']))
        self.assertIsInstance(shape['files'], dict)
