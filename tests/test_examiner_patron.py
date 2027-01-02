"""Exercise construction dispatch with a real file exchange and a controlled clock."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'recovery'))
import construction_runtime as runtime
import exam_budget


class ExaminerPatron(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.host = object.__new__(runtime.Host)
        self.host.work = Path(tmp.name)
        self.host.modules = {}
        self.host.man = {'crossings': []}
        self.host.exam_seconds = 0.5
        self.host.digest = 'rev'
        self.host.event = Mock()
        self.host.proofs = {'gate': self.host.files()}
        self.f = dict(ticket='x', phase='execute', operator='examiner.independent',
                      revision='rev', scope='ROOT', output='exam', read_instruction=Mock())
        self.now = 0

    def run_ticket(self, reason=None):
        def advance(t):
            self.now += t
            if reason is None:
                return
            base = self.host.work / 'inbox/x.json'
            req = json.loads(base.read_bytes())
            proc = req['examiner_patron']
            raw = (ROOT / 'skills/examiner/SKILL.md').read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), proc['sha256'])
            self.assertEqual(raw.decode(), proc['procedure'])
            self.assertEqual(req['exam_budget']['seconds'], 0.5)
            val = dict(ticket='x', checks='observed', candidate=req['candidate'],
                       verdict='FAIL' if reason else 'PASS',
                       unsatisfied=[dict(name='R1', why=reason)] if reason else [])
            base.with_suffix('.answer').write_text(json.dumps(dict(ticket='x', value=val)))
        with patch.object(exam_budget.time, 'monotonic', lambda: self.now), \
             patch.object(exam_budget.time, 'sleep', advance):
            return self.host.actor('independent examiner')(self.f['operator'], self.f)

    def test_timeout_cannot_authorize_join(self):
        with self.assertRaises(TimeoutError):
            self.run_ticket()
        self.assertNotIn('exam', self.host.proofs)
        self.assertFalse((self.host.work / 'delivery').exists())

    def test_disposition_is_independent_of_budget(self):
        self.assertIn('independent_witness', self.run_ticket(''))

    def test_rejection_reaches_healing(self):
        reply = self.run_ticket('damaged file')
        self.assertEqual(reply['unsatisfied'][0]['why'], 'damaged file')
        self.assertNotIn('independent_witness', reply)

    def test_blank_reason_is_not_a_finding(self):
        with self.assertRaisesRegex(ValueError, 'unexplained rejection'):
            self.run_ticket('  ')
