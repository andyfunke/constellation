from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
from undertaking import combine


class Totals(unittest.TestCase):
    def test_external(self):
        with TemporaryDirectory() as temp:
            d = Path(temp)
            raw = dict(id='r1', message=dict(content='private'), usage=dict(input=2, output=3))
            for f in ['000.json', '001.json']:
                (d/f).write_text(json.dumps(raw))
            result = combine(responses=[d, d])
            self.assertEqual(result['external']['response']['tokens']['total'], 5)
            self.assertNotIn('private', json.dumps(result))
            (d/'001.json').write_text(json.dumps(dict(raw, usage=None)))
            with self.assertRaises(ValueError):
                combine(responses=[d])

    def test_unreadable(self):
        with TemporaryDirectory() as temp:
            d = Path(temp)
            (d/'run.json').write_bytes(b'')
            result = combine(sessions=[d])
            self.assertEqual(len(result['gaps']), 1)
            self.assertEqual(result['sessions'], 0)
            self.assertIsNone(result['physical_total'])
