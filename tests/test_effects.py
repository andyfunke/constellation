import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
import effects
from run_report import magnitude


class Effects(unittest.TestCase):
    def test_settlement(self):
        a, b = 'a'*64, 'b'*64
        node = dict(step='s', operator='megistus.lower_code', status='settled',
                    inputs=['k@'+a], outputs=['k@'+b], reference='node')
        event = dict(step='s', operator=node['operator'], ticket='t', revision='r',
                     reference='node', files=[dict(key='k', before=a, after=b)], actor='trismegistus')
        def project():
            return effects.project([event,event], [node], lambda sha:{a:b'old', b:b'new'}[sha],
                                   lambda _: {}, magnitude, [])
        result = project()
        self.assertEqual(result['counts'], {'lower_code':1})
        self.assertEqual(result['files'][0]['comparison']['removed_lines'],1)
        node['status']='failed'
        self.assertFalse(project()['counts'])
        node['status']='settled'
        node['outputs']=[]
        self.assertFalse(project()['counts'])

    def test_enumeration(self):
        self.assertEqual(effects.leaves(dict(children=[dict(then='one'),dict(then='two')])),2)
        self.assertRaises(ValueError, effects.leaves, dict(children=[]))

    def test_categories(self):
        self.assertEqual(effects.kind('horus.flash', True, None),'repair')
        self.assertEqual(effects.kind('megistus.testgen', False, 'mechanical'),'mechanical_testgen')
        self.assertEqual(effects.kind('megistus.testgen', False, None),'testgen')
        self.assertIsNone(effects.kind('horus.reduce',False,None))

    def test_repair_uses_prelanding_baseline(self):
        a, b = 'a'*64, 'b'*64
        node = dict(step='s', operator='horus.flash', status='settled',
                    inputs=['k@'+b], outputs=['k@'+b], reference='node')
        event = dict(step='s', operator=node['operator'], ticket='t', revision='r',
                     reference='node', files=[dict(key='k', after=b)], actor='horus')
        def report(baseline):
            return effects.project([event], [node],lambda sha:{a:b'old',b:b'new'}[sha],
                                   lambda _: {},magnitude,[],baseline)
        self.assertFalse(report({})['counts'])
        result = report({('t','k'):a})
        self.assertEqual(result['counts'], {'repair':1})
        self.assertEqual(result['files'][0]['before'],a)

    def test_observed_request_only(self):
        import json
        import telemetry
        ticket = '1'*32
        frame = dict(operator='horus.flash',ticket=ticket,
                     baseline=dict(own={'Reader/r.py':'a'*64}, tests={}))
        span = dict(inbox=[dict(request=telemetry.magnitude(frame))])
        state = dict(files={'/here/own/Reader/r.py':'key'},
                     ledger=[dict(phase='execute',operator='horus.flash',
                                  observations=[span],ticket=ticket)])
        read = lambda _:json.dumps(frame)
        self.assertEqual(effects.baselines(state,read,[]),{(ticket,'key'):'a'*64})
        frame['baseline']['own']['Reader/r.py']='b'*64
        self.assertFalse(effects.baselines(state,read,[]))

    def test_rules(self):
        before={'a':'stay','b':'was','c':'delete'}
        after={'a':'stay','b':'now','d':'add'}
        self.assertEqual(effects.rule_changes(before,after),dict(
            added=1,removed=1,revised=1,retained=1))
        self.assertRaises(ValueError,effects.rule_changes,before,{'c':None})
