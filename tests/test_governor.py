"""Regression controls for deterministic gates. See recovery/qualify_governor.py for live trials."""
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
from governor import governed, route, digest


class Controls(unittest.TestCase):
    def test_no_replay_on_uncertain_effect(self):
        self.assertEqual(route({},dict(causal='HOLD',verdict='HOLD')),('RECONCILE','hold'))
        self.assertEqual(route(dict(changed=True),{}),('REBIND','hold'))

    def test_protect_flow(self):
        clean=dict(causal='PASS',verdict='HOLD',trajectory='FLOW')
        self.assertEqual(route({},clean),('FLOW','continue'))
        self.assertEqual(route(dict(rival=True),clean),('CHALLENGE','distinguish'))
        self.assertEqual(route(dict(cost=4,remaining=3),clean),('CONSERVE','hold'))

    def test_frozen(self):
        run=governed(object,None,ValueError)
        host=Mock()
        host.state={'born':{'ROOT':{'value':'a'}}}
        host.read.return_value=dict(files={'test':digest(b'frozen')})
        host.file_sha.return_value=digest(b'frozen')
        self.assertEqual(run.frozen_hashes(host),host.read.return_value['files'])
        host.file_sha.return_value=digest(b'changed')
        self.assertRaises(ValueError,run.frozen_hashes,host)

    def test_first_save(self):
        class Base:
            save=Mock(side_effect=[PermissionError(),None])
        run=governed(Base,None,ValueError)
        with patch('governor.time.sleep'):
            object.__new__(run).save()
        self.assertEqual(Base.save.call_count,2)
