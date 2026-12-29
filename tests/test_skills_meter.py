import csv
import json
import os
from pathlib import Path
import sys
import unittest

S = Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'
sys.path.insert(0, str(S))
import dispatch
import skill_meter as meter


class Evidence(unittest.TestCase):
    def test_sources(self):
        package = Path(os.environ['CHIRON_PACKAGE'])
        modules = dispatch.verify(package)
        with (S/'capabilities.csv').open(encoding='utf8') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual({r['module'] for r in rows}, set(modules))
        self.assertEqual([(r['module'], r['name']) for r in rows if r['kind']=='spell'],
                         [('lovelace', 'Parallax')])
        for r in rows:
            item = modules[r['module']]['files'][r['file']]
            self.assertEqual(r['sha256'], item['sha256'])
            line = (package/item['path']).read_text(encoding='utf8').splitlines()[int(r['line'])-1]
            self.assertIn(r['anchor'], line)

    def setUp(self):
        self.refs = dict(j=dict(events=[dict(epoch='t',revision='r',action='send'),'seal']),
                         a=dict(ticket='t', revision='r', execution={'sha256':'j'},
                                evidence=dict(operator='janus.compare',ticket='t',revision='r'),
                                result=dict(causal='PASS', trajectory='OBSERVE', verdict='HOLD')))
        self.rows = [dict(ticket='t', operator='janus.compare', phase='execute', actor='janus',
                          execution={'sha256':'j'}, observations=[dict(id='x',revision='r')]),
                     dict(ticket='t', phase='review', actor='lovelace', operator='ada.checkpoint',
                          parallax=dict(reference={'sha256':'a'}))]
        self.gaps = []

    def project(self, replies=()):
        return meter.project(self.rows, replies, lambda ref:self.refs.get(ref['sha256'], {}),self.gaps)

    def test_one_spell(self):
        self.rows *= 2
        data = self.project()
        self.assertEqual(data['parallax']['completed_reviews'], 1)
        self.assertEqual(data['parallax']['events'], {'send':1, 'seal':1})
        self.assertEqual(data['parallax']['reviews'][0]['verdict'], 'HOLD')
        self.assertEqual(data['binding_calls'], {'janus.compare':1})

    def test_wrong_join(self):
        for key,value in [('revision','old'),('ticket','other'),('execution',{}),('result',{})]:
            with self.subTest(key=key):
                original = self.refs['a']
                self.refs['a'] = dict(original, **{key:value})
                self.assertIsNone(self.project()['parallax']['completed_reviews'])
                self.refs['a'] = original
        self.refs['a']['evidence']['operator'] = 'other'
        self.assertIsNone(self.project()['parallax']['completed_reviews'])

    def test_claims_never_establish_execution(self):
        span = self.rows[0]['observations'][0]
        span.update(skills=[dict(seq=i, id='cap-ed0767f2168681') for i in range(2)],
                    method_calls={'fake':99})
        self.refs['b'] = dict(ticket='t', value=dict(trace=[
            dict(move='bloom',cut='',operands=['','','bad'],value='PRIVATE')]))
        result = self.project([('t','janus.compare',{'sha256':'b'})])
        self.assertNotIn('PRIVATE', json.dumps(result))
        self.assertNotIn('spells', result)
        self.assertNotIn('actor_counts', result)
        self.assertEqual(result['unverified_actor_records'],2)
        self.assertEqual(result['unverified_traces'],1)

    def test_two_reviews(self):
        self.refs['b'] = dict(self.refs['a'], result=dict(causal='PASS',trajectory='FLOW',verdict='PASS'))
        self.rows.append(dict(self.rows[1], parallax=dict(reference={'sha256':'b'})))
        self.assertEqual(self.project()['parallax']['completed_reviews'],2)

    def test_time_window_is_separate(self):
        from run_report import host_window
        def sample(n):
            return json.dumps(dict(type='event_msg', timestamp=f'1970-01-01T00:00:0{n}Z',
                                   payload=dict(type='token_count', info=dict(
                                       last_token_usage=dict(input_tokens=n, cached_input_tokens=1),
                                       total_token_usage=dict(input_tokens=900)))))
        window = host_window(map(sample, range(5)), 2, 4)
        self.assertEqual(window['usage_records'], 2)
        self.assertEqual(window['totals']['input_tokens'], 5)
        self.assertIsNone(window['totals']['output_tokens'])

    def test_previous_reply(self):
        refs = {}
        def put(obj):
            key = '%064x' % len(refs)
            refs[key] = obj
            return key
        def step(ticket, op, previous, value):
            req = dict(ticket=ticket, operator=op, revision='r', recipient='trismegistus',
                       inputs=dict(previous=dict(sha256=put(previous))))
            rep = dict(ticket=ticket, revision='r', actor='trismegistus', consumed=True, value=value)
            return ticket, op, put(req), put(rep)
        first = step('one','megistus.rules',[],dict(rules={'A':'read'}))
        prior = dict(ticket='one', operator='megistus.rules', value=dict(rules={'A':'read'}))
        second = step('two','megistus.cases',[prior],dict(cases={'A':['yes','no','same']}))
        def links():
            return meter.workshop_links([first,second], lambda _,k:json.dumps(refs[k]),self.gaps)
        self.assertEqual(links()[0]['matched_rule_triples'], 1)
        prior['value']['rules']['A'] = 'changed'
        self.assertEqual(links(), [])
        self.assertTrue(self.gaps)

    def test_rule_review_on_producer(self):
        execute, review = self.rows
        self.rows = [execute]
        execute.update(parallax=review['parallax'], ada_receipt={'sha256':'ada'})
        self.refs['ada'] = dict(actor='lovelace',phase='execute',parallax=review['parallax'],
                                occurrence=dict(ticket='t',operator='janus.compare',revision='r'))
        self.assertEqual(self.project()['parallax']['completed_reviews'], 1)
        self.refs['ada']['occurrence']['revision']='other'
        self.assertIsNone(self.project()['parallax']['completed_reviews'])
