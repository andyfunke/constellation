"""Regression controls for deterministic gates. See recovery/qualify_governor.py for live trials."""
import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/chiron-constellation/scripts'))
from governor import Governor, governed, route, digest


class Controls(unittest.TestCase):
    def test_only_accept_the_finding_for_healing(self):
        counsel=Mock(return_value=dict(decision='heal'))
        gov=Governor(__file__,None,counsel)
        facts=dict(history=[[True,False,True]],witness=dict(unsatisfied=[dict(name='dispatch')]))
        gov.live['ticket']=Mock(facts=facts)
        frame=dict(ticket='ticket',operator='examiner.independent',phase='review',
                   revision=digest(Path(__file__).read_bytes()),
                   parallax=dict(causal='PASS',trajectory='TRACE',verdict='HOLD',reference='ref'))
        out=gov.decide(frame)
        self.assertEqual((out['decision'],out['evidence']['move']),('accept','heal'))
        self.assertFalse(out['reinforcement'])
        for word in ['hold','accept']:
            counsel.return_value=dict(decision=word)
            self.assertEqual(gov.decide(frame)['decision'],'blocked')
        counsel.reset_mock()
        facts['regression']=True
        self.assertEqual(gov.decide(frame)['decision'],'terminal_hold')
        counsel.assert_not_called()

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

    def test_only_independent_recheck_clears(self):
        from governor import Governor
        from types import SimpleNamespace
        source=Path(__file__)
        f=dict(ticket='p',phase='review',revision=digest(source.read_bytes()),operator='horus.root_join',
               parallax=dict(causal='PASS',verdict='HOLD',trajectory='TRACE',reference='r'))
        consult=lambda *_:dict(decision='accept',consultation={'steps':[dict(ticket='child')]},consumed_ticket='child')
        gov=Governor(source,None,consult)
        gov.live['p']=SimpleNamespace(facts={})
        self.assertEqual(gov.decide(f)['decision'],'blocked')
        gov.recheck=lambda *_:dict(point=[True,True,False])
        self.assertEqual(gov.decide(f)['decision'],'blocked')
        gov.recheck=lambda *_:dict(point=[True,True,True],witness='frozen reader')
        self.assertEqual(gov.decide(f)['decision'],'accept')
        gov.live['p'].facts['regression']=True
        self.assertEqual(gov.decide(f)['decision'],'terminal_hold')

    def test_history_survives_window(self):
        from governor import Governor
        import json, threading
        run=Mock()
        run.lock=threading.Lock()
        run.state={'ada_windows':{json.dumps(['r','s']):dict(point=[False,False,False],
                    history=[[False,False,False]]*2,ticket='last')}}
        g=Governor(__file__,lambda *_:dict(point=[False,False,False],series='s'))
        req=dict(revision='r',operator='op',scope='card',address='a')
        self.assertEqual(len(g.sample(run,req,{})['history']),3)
        self.assertEqual(len(g.sample(run,dict(req,revision='other'),{})['history']),1)
