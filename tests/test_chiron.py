"""Opposing controls for first entry, recurrence, grants and recipient effects."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
import chiron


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
