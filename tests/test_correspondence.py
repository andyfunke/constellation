import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
from correspondence import material, timing
from run_report import magnitude, totals


class Projection(unittest.TestCase):
    def test_overlap(self):
        self.assertEqual(timing([dict(start=a, end=b) for a, b in [(0, 5), (2, 7), (7, 6)]]),
                         dict(timed=2, excluded=1, union_s=7, summed_s=10, peak=2))

    def test_revisions(self):
        store = {hashlib.sha256(b).hexdigest(): b for b in [b'a\nb\nc', b'a\nx\nc']}
        old, new = store
        row = dict(step='build', operator='test', inputs=['k@'+old], outputs=['k@'+new])
        def read():
            return material([row, row], {'k'}, store.get, [dict(sha256=new)], magnitude, totals)
        got = read()
        self.assertEqual(got['transitions'][0]['comparison']['unchanged_lines'], 2)
        self.assertEqual(got['unique_content']['objects'], 2)
        self.assertTrue(got['versions']['k@'+new]['delivery_digest_match'])
        store[old] = b'wrong'
        self.assertIsNone(read()['transitions'][0]['comparison'])
        self.assertEqual(read()['unresolved'], 1)
