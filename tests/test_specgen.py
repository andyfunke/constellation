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

    @staticmethod
    def review(folder,q):
        required = q.get('constraint') or {}
        move = required.get('target','continue')
        result = dict(move=move,reason='fixture reviewed',expected='next operation',
                      alternative='hold',next_trigger='next result',conflicts=[])
        if (q.get('proposed') if move=='continue' else move) in q.get('requires_change',[]):
            result.update(operand='Consume updated '+q['current']+' at '+q['address'],
                          delta='New input '+str(q['proposal']))
        return dict(ticket=q['ticket'],value=result)

    def run_steps(self, answer):
        with contextlib.redirect_stdout(io.StringIO()):
            w.start(self.pkg, self.session, 'Parking', self.rail.DAEDALUS, answer, review=self.review)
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

    def test_joined_return(self):
        r=self.rail
        path=dict(available='amount',required='transfer',recipient='clerk',path='apply then render',challenge='loss')
        j=dict(shared='amount',rivals=['exact','rounded'],witness='31',decision='exact')
        draft=dict(j,draft='A1 B2',coverage={'Input':['A1'],'Output':['B2'],'ROOT':['A1','B2']},residuals=[])
        joined=dict(input='31',path=['A1','B2'],expected='31',counterexample='30')
        lower=[(r.HECATE,dict(sentences=['preserve amount'],preserve='identity',residual='none'),r.RULES),
               (r.RULES,dict(rules={'A1':'read','B2':'write'}),r.CASES),
               (r.CASES,dict(cases={i:['p','a','i'] for i in ['A1','B2']}),r.JANUS)]
        seq=iter([(r.DAEDALUS,path,r.JANUS),(r.JANUS,j,r.HECATE),*lower,(r.JANUS,draft,'draft'),
                  (r.DAEDALUS,dict(path,joined=joined),r.JANUS),(r.JANUS,j,r.HECATE),*lower,
                  (r.JANUS,dict(draft,joined=joined,resolution='retain 31',draft='A1 B2 retain 31'),'draft')])
        def answer(_,q):
            op,val,nxt=next(seq)
            self.assertEqual(op,q['operator'])
            if val.get('joined') and op==r.DAEDALUS:
                self.assertEqual(q['inputs']['ada_transfer']['proposed'],'draft')
            if val.get('resolution'):
                val['trace_ticket']=q['inputs']['previous'][6]['ticket']
            return dict(ticket=q['ticket'],value=val,next=nxt,why='test')
        steps=self.run_steps(answer)
        self.assertEqual(steps[5]['ticket'],steps[6]['from_ada'])
        self.assertIn('31',(self.session/'draft.md').read_text())

    def test_early_missing_and_unresolved(self):
        r=self.rail
        j=dict(shared='slot',rivals=['vacant','blocked'],witness='sale',decision='blocked')
        seq=iter([(r.DAEDALUS,dict(available='slot',required='lock',recipient='buyer',path='sale',challenge='race'),r.JANUS),
                  (r.JANUS,dict(j,missing_cases=['race']),r.RULES),
                  (r.HECATE,dict(sentences=['one sale'],preserve='lock',residual='tie',unresolved_cases=['tie']),r.RULES),
                  (r.JANUS,dict(question='Which buyer wins the tie?'),'ask')])
        def answer(_,q):
            op,val,nxt=next(seq)
            self.assertEqual(q['operator'],op)
            return dict(ticket=q['ticket'],value=val,why='fixture',next=nxt)
        steps=self.run_steps(answer)
        self.assertEqual([s['redirect']['mode'] for s in steps if 'redirect' in s],['EXPAND','CHALLENGE'])
        self.assertEqual(steps[2]['ticket'],steps[3]['from_ada'])

    def test_semantic_veto(self):
        from governor import authorize
        r = self.rail
        request=dict(caller='case', revision='current', phase='review', proposed='draft',
                     options=['draft',r.JANUS])
        review=self.review(None,{'ticket':'a'})['value']
        review.update(conflicts=['unapproved spare'])
        def apply():
            return authorize(request,counsel=lambda q:dict(ticket=q['ticket'],value=review))
        self.assertEqual(apply()['status'],'held')
        review['move']=r.JANUS
        self.assertEqual(apply()['target'],r.JANUS)
        review['move']=r.CASES
        self.assertEqual(apply()['status'],'held')

    def test_readonly_child(self):
        import json
        call=dict(ticket='parent')
        def respond(_,q):
            return dict(ticket=q['ticket'],value=dict(shared='x',rivals=['a','b'],decision='a',
                        witness='two',finding='b loses two'),why='fixture',next=self.rail.HECATE)
        child=w.start(self.pkg,self.session,json.dumps(call),self.rail.JANUS,respond,consultation=call)
        self.assertEqual(child['caller'],'parent')
        self.assertEqual(child['steps'][0]['value']['finding'],'b loses two')
        self.assertFalse((self.session/'draft.md').exists())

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
