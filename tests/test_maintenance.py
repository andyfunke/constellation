"""Admission and qualification controls. The live rail test requires the frozen local journal."""
import json
import os
import subprocess
import sys
import unittest
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'recovery'))
import maintenance as m
import qualify_healing as q


class Maintenance(unittest.TestCase):
    def test_parent_bytes_and_frozen_tests(self):
        with TemporaryDirectory() as d:
            base=object.__new__(m.Baseline)
            base.root=Path(d).resolve()
            for kind in ['tests','delivery']:
                item=base.root/kind/'Desk'/'reader.py'
                item.parent.mkdir(parents=True)
                item.write_bytes(b'initial')
            base.files=base.tests={'Desk/reader.py':m.sha(b'initial')}
            base.check()
            for kind in ['tests','delivery']:
                path=base.root/kind/'Desk'/'reader.py'
                path.write_bytes(b'drift')
                self.assertRaises(ValueError,base.check)
                path.write_bytes(b'initial')
            (base.root/'delivery'/'extra').write_bytes(b'unknown')
            self.assertRaises(ValueError,base.check)

    def test_unfinished_and_qualification_parents(self):
        with TemporaryDirectory() as d:
            p=Path(d)
            for attrs in [dict(complete=False),dict(complete=True,active={'t':1}),
                          dict(complete=True,active={},deferred={'t':1})]:
                m.write(p/'run.json',attrs)
                self.assertRaisesRegex(ValueError,'unfinished',m.Baseline,p)
            m.write(p/'qualification.json',dict(release=False))
            self.assertRaisesRegex(ValueError,'fixture',m.Baseline,p)

    def test_no_unchanged_or_unexamined_delivery(self):
        h=object.__new__(m.Repair)
        h.base=Mock(tests={'test':'sha'})
        h.proofs=dict(maintenance_initial={},rejection='exam')
        h.initial={'code':'old'}
        h.files=Mock(return_value=dict(own=h.initial,tests=h.base.tests))
        with patch.object(m.g.Host,'actor') as call:
            op=h.actor('test')
            self.assertRaisesRegex(ValueError,'no verified change',op,'horus.deliver',dict(phase='execute'))
            h.files.return_value['own']={'code':'new'}
            del h.proofs['rejection']
            self.assertRaisesRegex(ValueError,'no verified change',op,'horus.deliver',dict(phase='execute'))
            h.files.return_value['tests']={}
            self.assertRaisesRegex(ValueError,'frozen',op,'horus.deliver',dict(phase='execute'))
            call.return_value.assert_not_called()

    def test_missing_or_changed_nested_suite(self):
        h=Mock()
        h.run.state={'ledger':[dict(ticket='t',phase='execute')]}
        with patch.object(q,'exchanges',return_value=[('horus.run_suite',dict(ticket='t'),{})]):
            self.assertRaisesRegex(ValueError,'reader coverage',q.verify,h,{})

    @unittest.skipUnless(os.environ.get('CONSTELLATION_HEALING_FIXTURE'),
                         'full healing requires the pinned local evidence and Linux battery')
    def test_two_repair_delivery(self):
        ticket='Healing'+uuid.uuid4().hex
        subprocess.run([sys.executable,'-B',str(ROOT/'recovery/qualify_healing.py'),
                        os.environ['CONSTELLATION_HEALING_FIXTURE'],ticket,'--go'],check=True)
        report=json.loads((ROOT/'runs'/ticket/'qualification.json').read_bytes())
        self.assertEqual(report['regression'],'PASS')
        self.assertFalse(report['release'])
        self.assertEqual([x['outcome'] for x in report['observations']],
                         ['unauthorized dispatch','broken diagnostic','blocked'])
