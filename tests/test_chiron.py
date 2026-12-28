"""Opposing controls for first entry, recurrence, grants and recipient effects."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
import chiron
from governor import successor


def counsel(q, move='continue', **kw):
    return dict(ticket=q['ticket'], value=dict(move=move, conflicts=[], reason='probe',
                expected='read', alternative='hold', next_trigger='return', **kw))


class Admission(unittest.TestCase):
    def test_rule_and_disagreement(self):
        effects = []
        handlers = {'read':lambda path,_:effects.append(path),
                    'edit':lambda *_:self.fail('unapproved edit')}
        def check(choices, **kw):
            packet = chiron.admit('owner','revision','edit',choices,**kw)
            chiron.realize(packet,handlers,lambda p:effects.append(p['decision']['status']))
        check({'read':'file','edit':'file'},counsel=lambda q:counsel(q,'read'))
        self.assertEqual(effects,['authorized','file'])
        for choice in (None, 'hold', 'edit'):
            with self.assertRaises(chiron.Withheld):
                check({'read':'file'}, counsel=(lambda q:counsel(q,choice)) if choice else None)
        self.assertEqual(effects[2:], ['held']*3)

    def test_changed_binding_or_effect(self):
        packet = chiron.admit('owner','rev','read',{'read':'file'},rule='allowed read')
        effects = []
        packet['decision']['target']='publish'
        with self.assertRaises(ValueError):
            chiron.realize(packet,{},effects.append)
        packet['request']['revision']='superseding'
        with self.assertRaises(ValueError):
            chiron.realize(packet,{},effects.append)
        self.assertFalse(effects)

    def test_trough_even_on_first_clean_proposal(self):
        q=dict(previous=[],proposed='next',options=['next'],current='work',
               revision='revision',caller='caller',phase='review',
               parallax=dict(trajectory='FLOW',causal='PASS'))
        self.assertEqual(successor(q,counsel)['status'],'authorized')
        q['parallax']['trajectory']='TROUGH'
        self.assertEqual(successor(q,counsel)['status'],'held')
        updated=lambda request:counsel(request,operand='read the rejected example',delta='new witness')
        self.assertEqual(successor(q,updated)['operand'],'read the rejected example')
        q['spent']=['read the rejected example']
        self.assertEqual(successor(q,updated)['status'],'held')

    def test_only_one_rule_and_no_cross_caller_replay(self):
        request=dict(previous=[],proposed='return',options=['return'],current='read',
                     revision='revision',caller='first',phase='review',terminal=True,
                     parallax=dict(trajectory='OBSERVE',causal='PASS'))
        decision=successor(request,lambda _:self.fail('unnecessary inference'))
        self.assertIn('rule',decision)
        request['terminal']=False
        old=successor(request,counsel)['reply']
        for key in ('caller','phase','revision'):
            self.assertEqual(successor(dict(request,**{key:'other'}),lambda _:old)['status'],'held')
