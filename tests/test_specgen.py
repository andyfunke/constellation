"""Verify real registered worker transitions. Model statements are fixtures."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'skills/chiron-constellation/scripts'))
import workshop as w


class Rail(unittest.TestCase):
    def setUp(self):
        self.pkg = Path(os.getenv('CHIRON_PACKAGE', ROOT/'runs/package')).resolve()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.session = Path(temp.name)/'run'
        self.rail, self.modules = w.load_rail(self.pkg)

    def run_steps(self, answer):
        with contextlib.redirect_stdout(io.StringIO()):
            w.start(self.pkg, self.session, 'Parking', self.rail.DAEDALUS, answer)
        return w.audit(self.session)['exchanges']

    def test_live_correction_preserves_rejection(self):
        from unittest.mock import patch
        calls = []
        def respond(folder, q):
            calls.append(q['ticket'])
            value = {'question': 'What priority?'} if len(calls)>1 else {}
            reply = dict(ticket=q['ticket'],value=value,why='need owner',next='ask')
            (folder/(q['ticket']+'.reply.json')).write_text(json.dumps(reply))
            return reply
        with patch.object(w,'exchange',respond):
            steps = self.run_steps(respond)
        self.assertEqual(calls,[steps[0]['ticket']]*2)
        self.assertEqual(len(steps),1)
        self.assertTrue((self.session/(calls[0]+'.rejected-1.json')).exists())

    def test_collision_and_recovery(self):
        r = self.rail
        def answer(_, q):
            op, prior = q['operator'], q['inputs']['previous']
            self.assertEqual(q['inputs']['rail'], self.modules['specgen']['commit'])
            if op == r.DAEDALUS:
                full = bool(prior)
                if full:
                    self.assertEqual(prior[-1]['value']['collision'], ['exact','rounded'])
                worlds = [dict(world=k, input=150, effect=m) for k,m in [('a',11),('b',30)]]
                predict = dict(exact=[11,150],rounded=[30,150]) if full else dict(exact=150,rounded=150)
                value = dict(available='bill', required='transfer', recipient='Fee', path='read minutes',
                             challenge='round up', worlds=worlds,
                             comparison=dict(models=list(predict), probes={'visit':dict(predict=predict)}))
                return dict(ticket=q['ticket'], value=value, why='test distinguishability', next=r.ARCH)
            self.assertEqual(op, r.JANUS)
            self.assertIn('Daedalus', Path(q['procedure']).read_text(encoding='utf8'))
            self.assertEqual(prior[-1]['value']['minimum'], ['visit'])
            self.assertEqual(prior[-2]['value']['collision'][1]['effect'], 30)
            return dict(ticket=q['ticket'], value={'question':'Which transfer?'}, why='owner policy', next='ask')
        steps = self.run_steps(answer)
        self.assertEqual([x['operator'] for x in steps],[r.DAEDALUS,r.ARCH,r.DAEDALUS,r.ARCH,r.JANUS])
        resumed = json.loads(w.resume_premise(self.session, 'exact'))
        self.assertEqual(resumed['ticket'], steps[-1]['ticket'])
        self.assertEqual(len(resumed['prior']), 4)

    def test_ada_returns_unchanged_comparison_to_caller(self):
        r = self.rail
        calls = []
        def answer(_, q):
            calls.append(q['operator'])
            prior = q['inputs']['previous']
            if q['operator'] == r.JANUS:
                self.assertEqual(prior[-1]['value']['minimum'], ['visit'])
                return dict(ticket=q['ticket'], value={'question':'Which one?'}, why='policy', next='ask')
            self.assertEqual(q['operator'], r.DAEDALUS)
            coaching = q['inputs'].get('coaching')
            if coaching:
                self.assertEqual(coaching['decision'], 'repeat')
                self.assertIn(prior[-1]['ticket'], coaching['counterexample'])
                self.assertEqual(len(prior), 2)
            pred = {'direct':11,'rounded':30} if coaching else {'direct':150,'rounded':150}
            value = dict(available='price', required='exact minutes', recipient='Fee',
                         path='observe argument', challenge='rounding',
                         comparison=dict(models=list(pred), probes={'visit':dict(predict=pred)}))
            return dict(ticket=q['ticket'], value=value, why='challenge transfer', next=r.ARCH)
        got = self.run_steps(answer)
        self.assertEqual([s['operator'] for s in got],
                         [r.DAEDALUS,r.ARCH,r.DAEDALUS,r.DAEDALUS,r.ARCH,r.JANUS])
        self.assertTrue(all('parallax' in s for s in got))
        self.assertIn('ada', got[2])
        self.assertNotIn('ada', got[0])
        (self.session/'refs'/got[2]['parallax']).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'changed reference'):
            w.audit(self.session)

    def test_no_archimedes(self):
        r = self.rail
        janus = dict(shared='quote', rivals=['a','b'], witness='one visit', decision='a')
        steps = iter([
            (r.DAEDALUS, dict(available='a', required='z', recipient='driver', path='direct', challenge='b'), r.JANUS),
            (r.JANUS, janus, r.HECATE),
            (r.HECATE, dict(sentences=['quote'], preserve='amount', residual='none'), r.RULES),
            (r.RULES, dict(rules={'R01':'quote'}), r.CASES),
            (r.CASES, dict(cases={'R01':['positive','adverse','invariant']}), r.JANUS),
            (r.JANUS, dict(janus, draft='R01 quote', coverage={'ROOT':['R01']}, residuals=[]), 'draft')])
        def answer(_, q):
            op, value, nxt = next(steps)
            self.assertEqual(op, q['operator'])
            if op == r.HECATE:
                self.assertIn('Daedalus', q['inputs']['handoff'])
                self.assertIn('Janus', q['inputs']['handoff'])
            return dict(ticket=q['ticket'], value=value, why='fixture', next=nxt)
        got = self.run_steps(answer)
        self.assertEqual(len(got), 6)
        self.assertNotIn(r.ARCH, [x['operator'] for x in got])
        self.assertEqual((self.session/'draft.md').read_text(), 'R01 quote')
        with self.assertRaises(ValueError):
            w.resume_premise(self.session, 'bogus')
        (self.session/'draft.md').write_text('changed after settlement')
        with self.assertRaisesRegex(ValueError, 'draft differs'):
            w.audit(self.session)

    def test_finite_limits_and_observation(self):
        r = self.rail
        arch = r.utility(self.pkg, self.modules, 'archimedes','archimedes.py')
        row = dict(predict={'a':1,'b':True}, observed=1)
        table = dict(models=['a','b'], probes={'case':row})
        self.assertEqual(r.distinguish(arch, table)[0]['survivors'], ['a'])
        row['observed'] = 2
        self.assertEqual(r.distinguish(arch, table)[0]['state'], 'none')
        table['probes'] = {str(i):row for i in range(17)}
        with self.assertRaises(ValueError):
            r.distinguish(arch,table)
