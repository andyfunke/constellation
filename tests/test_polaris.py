"""Acceptance checks with the registered rail and controlled Patron replies."""
import contextlib
import io
import unittest
import uuid

import polaris_trial as fixture
from polaris import distinguish, examine


class PolarisTrial(unittest.TestCase):
    def test_independent_observer(self):
        root = fixture.root / 'runs' / uuid.uuid4().hex
        root.mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            for mode, count in [('baseline',6), ('good',6), ('wrong',12), ('resume',12),
                                ('stale',0), ('unknown',0)]:
                with self.subTest(mode=mode):
                    result=fixture.trial(mode,root/mode)
                    if count:
                        self.assertEqual(len(result),count)
                    else:
                        self.assertEqual(result,'blocked')
                        fixture.audit(root/mode,suspended=True)

    def test_effect_question(self):
        rail,modules=fixture.workshop.load_rail(fixture.package)
        arch=rail.utility(fixture.package,modules,'archimedes','archimedes.py')
        models=['first','alias','echo']
        probes={'single':dict(predict=dict.fromkeys(models,'B')),
                'double':dict(predict=dict(first='B',alias='B',echo='BB'))}
        question=dict(models=models,probes=probes)
        effects=dict(first=True,alias=True,echo=False)
        result,target,_=distinguish(rail,arch,question,effects)
        self.assertEqual((result['minimum'],target),(['double'],rail.JANUS))
        self.assertEqual(distinguish(rail,arch,question,{k:k for k in models})[1],rail.DAEDALUS)
        with self.assertRaises(ValueError):
            distinguish(rail,arch,question,{'first':True})
        probes['double']['observed']='C'
        self.assertEqual(distinguish(rail,arch,question,effects)[0]['survivors'],[])

    def test_changed_witness(self):
        request=dict(ticket='x',operator='y',revision='r',recipient='z',path=['x'],input=True)
        claim=dict(expected='A',counterexample='B')
        for diff in [dict(ticket='y'),dict(recipient='bad'),dict(input=1),dict(path=[]),dict(revision='old')]:
            self.assertEqual(examine(request,dict(request,actual='A',**diff),claim)['status'],'hold')
        self.assertEqual(examine(request,dict(request,actual='A'),dict(claim,counterexample='A'))['status'],'hold')
