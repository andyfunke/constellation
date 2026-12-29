"""Transport fixtures exercise the registered Horus boundary, not model quality."""
import json
import os
import subprocess
import sys
import time
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'skills/chiron-constellation/scripts'))
import workshop
from audit_session import audit


class Workshop(unittest.TestCase):
    def test_no_invented_orders(self):
        self.assertEqual(workshop.worker_orders({'operator': 'example'}), {})

    def setUp(self):
        self.session = ROOT/'runs'/uuid.uuid4().hex
        self.package = Path(os.environ.get('CHIRON_PACKAGE', ROOT/'runs/package')).resolve()

    def run_fixture(self, ops):
        def respond(_, req):
            self.assertEqual(req['operator'], ops.pop(0))
            self.assertEqual(req['inputs']['premise'], 'transport fixture')
            return dict(ticket=req['ticket'], value=['fixture', req['operator']],
                        why='transport test only', next=ops[0] if ops else 'ask')
        workshop.start(self.package, self.session, 'transport fixture', ops[0], respond)
        return audit(self.session)

    def test_registered_steps_and_corruption(self):
        ops = [k for k in workshop.TASKS if k != 'archimedes.distinguish']
        report = self.run_fixture(ops.copy())
        self.assertEqual([x['operator'] for x in report['exchanges']], ops)
        (self.session/'refs'/report['exchanges'][0]['reply']).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'changed reference'):
            audit(self.session)

    def test_no_run(self):
        with self.assertRaises(FileNotFoundError):
            audit(self.session)

    def test_cli(self):
        premise = self.session.with_suffix('.txt')
        premise.parent.mkdir(exist_ok=True)
        premise.write_text('A rough idea', encoding='utf8')
        proc = subprocess.Popen([sys.executable, '-B', workshop.__file__, str(premise),
                                 str(self.session), '--package', str(self.package)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        until = time.monotonic() + 30
        try:
            while not list(self.session.glob('*.request.json')):
                if proc.poll() is not None or time.monotonic() > until:
                    self.fail('no live request')
                time.sleep(.1)
            path = next(self.session.glob('*.request.json'))
            req = json.loads(path.read_bytes())
            self.assertEqual(req['inputs']['premise'], 'A rough idea')
            response = dict(ticket=req['ticket'], value={'question':'Which recipient?'},
                            why='Unknown recipient', next='ask')
            (self.session/(req['ticket']+'.reply.json')).write_text(json.dumps(response))
            stdout, stderr = proc.communicate(timeout=30)
            self.assertEqual(proc.returncode, 0, stderr)
            self.assertEqual(json.loads(stdout.splitlines()[-1])['workshop'], 'ask')
            event = audit(self.session)['exchanges'][0]
            self.assertEqual(event['ticket'], req['ticket'])
            frame = json.loads((self.session/'refs'/event['request']).read_bytes())
            for field in ('no_enumeration', 'read_standing_rules', 'standing_rules'):
                self.assertTrue(frame[field])
                self.assertEqual(req.get(field), frame[field], field)
            self.assertEqual(req['rules'], req['standing_rules'])
            self.assertTrue(Path(req['standing_rules']).is_file())
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()

    def test_wrong_ticket(self):
        with self.assertRaisesRegex(ValueError, 'ticket'):
            workshop.start(self.package, self.session, 'x', 'janus.compare',
                           lambda *_: dict(ticket='wrong', value='x', why='x', next='ask'))

    def test_early_question_and_chain(self):
        report = self.run_fixture(['janus.compare'])
        self.assertEqual(len(report['exchanges']), 1)
        log = self.session/'receipts/records.jsonl'
        log.write_bytes(b'\n'.join(log.read_bytes().splitlines()[1:]))
        with self.assertRaisesRegex(ValueError, 'chain'):
            audit(self.session)


class Draft(unittest.TestCase):
    CARDS = {'ROOT': ['S1'], 'First': ['S1'], 'Second': ['S2']}

    def draft(self, rows='| RB-First | a |\n| RB-Second | b |', head='## Rules'):
        return ('# Toy\n\n' + head + '\n\nR01 first.\n\n## Rubric rows\n\n| Row | Positive |\n|---|---|\n' + rows + '\n')

    def test_construction_headings_are_refused(self):
        for name in ('Epochs', 'Ports'):
            with self.assertRaisesRegex(ValueError, name):
                workshop.check_draft(self.draft(head='## ' + name), self.CARDS)

    def test_three_hash_heading_and_prose_pass(self):
        text = self.draft() + '\n### Typed ports\n\nThe Epochs table is built by the host.\n'
        workshop.check_draft(text, self.CARDS)

    def test_rows_are_compared_with_card_names(self):
        refuse = lambda rows, msg, cards=None: self.assertRaisesRegex(
            ValueError, msg, workshop.check_draft, self.draft(rows), cards or self.CARDS)
        refuse('| RB-first | a |\n| RB-second | b |', 'no rubric row for card First')
        workshop.check_draft(self.draft(), self.CARDS)
        workshop.check_draft(self.draft('| RB-First | a |\n| RB-Second | b |\n| RB-extra | c |'), self.CARDS)
        refuse('| RB-First | a |\n| RB-Other | b |', 'no rubric row for card Second')
        refuse('| RB-first | a |', 'card name must start with a capital', {'ROOT': [], 'first': ['S1']})
        workshop.check_draft('# Toy\n\n## Rules\n\nR01 first.\n', self.CARDS)

    def test_other_tables_are_not_rubric_rows(self):
        text = self.draft() + '\n| Port | Producer |\n|---|---|\n| FirstToSecond | First |\n'
        workshop.check_draft(text, self.CARDS)

    def test_large_draft_is_checked_quickly(self):
        rows = '\n'.join('| RB-X%d-First | a |' % n for n in range(1_000_000)) + '\n| RB-Second | b |'
        start = time.monotonic()
        workshop.check_draft(self.draft(rows), self.CARDS)
        self.assertLess(time.monotonic() - start, 30)

    def test_request_text_states_what_the_host_checks(self):
        for op, words in {'janus.compare': ('## Epochs', 'RB-Cmdparse', 'coverage', 'megistus.cases'),
                          'hecate.sentences': ('preserve', 'megistus.rules'),
                          'megistus.rules': ('object mapping each rule id',),
                          'megistus.cases': ('exactly three', 'janus.compare')}.items():
            for word in words:
                self.assertIn(word, workshop.TASKS[op])


if __name__ == '__main__':
    unittest.main()
