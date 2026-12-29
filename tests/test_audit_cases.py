import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'skills/chiron-constellation/scripts'))
from audit_session import case_list_matches

N = 1_000_000


def tree(n, spec=lambda i: 'R%d' % (i % 50), numbered=False):
    leaf = lambda i: dict(title='sentence %d' % i, spec=spec(i), **(dict(number='P%d' % i) if numbered else {}))
    return dict(title='suite', children=[dict(title='group %d' % g, children=[leaf(i) for i in range(g * 1000, (g + 1) * 1000)])
                                         for g in range(n // 1000)])


def swapped(base, ids):
    out = dict(base, children=[dict(g, children=[dict(l) for l in g['children']]) for g in base['children']])
    flat = [l for g in out['children'] for l in g['children']]
    for i in ids:
        flat[i]['spec'] = 'Swapped'
    return out, [dict(flat[i]) for i in ids]


class CaseLists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = tree(N)
        cls.ids = list(range(0, N, 1000))
        cls.final, cls.fixed = swapped(cls.first, cls.ids)
        cls.reply = dict(title='suite', children=[dict(number='P%d' % i, **{k: v for k, v in f.items()})
                                                  for i, f in zip(cls.ids, cls.fixed)])

    def test_unchanged_first_attempt(self):
        self.assertTrue(case_list_matches(self.first, self.first))

    def test_swap_of_a_thousand_sentences_passes(self):
        self.assertTrue(case_list_matches(self.reply, self.final, self.first))

    def test_first_attempt_that_differs_stops(self):
        self.assertFalse(case_list_matches(self.first, self.final))

    def test_altered_sentence_outside_swap_stops(self):
        bad, _ = swapped(self.final, [1])
        self.assertFalse(case_list_matches(self.reply, bad, self.first))

    def test_added_sentence_stops(self):
        bad, _ = swapped(self.final, [])
        bad['children'][0]['children'].append(dict(title='extra', spec='R1'))
        self.assertFalse(case_list_matches(self.reply, bad, self.first))

    def test_missing_sentence_stops(self):
        bad, _ = swapped(self.final, [])
        bad['children'][1]['children'].pop()
        self.assertFalse(case_list_matches(self.reply, bad, self.first))

    def test_reply_sentence_absent_from_stored_stops(self):
        reply = dict(self.reply, children=self.reply['children'] + [dict(title='ghost', spec='R2')])
        self.assertFalse(case_list_matches(reply, self.final, self.first))


if __name__ == '__main__':
    unittest.main()


class Credit(unittest.TestCase):
    def test_credit_is_withheld_where_nothing_was_measured(self):
        import itertools
        from audit_session import credit_class
        want = {('PASS', 'PASS'): 'credited', ('PASS', 'HOLD'): 'not_measured'}
        seen = set()
        combos = list(itertools.product(('PASS', 'HOLD', 'FAIL'), repeat=2))
        for n in range(1_000_000):
            causal, verdict = combos[n % len(combos)]
            got = credit_class(dict(causal=causal, verdict=verdict))
            expected = ('failed' if verdict == 'FAIL' else 'unseen' if causal != 'PASS'
                        else want[(causal, verdict)])
            self.assertEqual(got, expected)
            seen.add(got)
        self.assertEqual(seen, {'failed', 'unseen', 'not_measured', 'credited'})
