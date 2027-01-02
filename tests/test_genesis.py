import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'recovery'))
import construction_runtime as g
import workshop


class Construction(unittest.TestCase):
    def test_the_release_check_never_inherits_a_battery_path(self):
        seen=[]
        class Stop(Exception): pass
        def host(*_):
            seen.append(os.environ.get('FALSE_BATTERY_HOME'))
            raise Stop
        slices=Mock(manifest=Mock(return_value=dict(cards=['First'])))
        with tempfile.TemporaryDirectory() as temp, patch.object(g,'ROOT',Path(temp)), patch.object(
                g,'read',return_value=dict(cards=dict(First={}))), patch.object(
                workshop,'compose',return_value=(b'spec',['First'])), patch.object(g.dispatch,'verify'), patch.object(
                g,'Host',host), patch.object(g,'slices',None,create=True), patch.object(sys,'path',list(sys.path)), patch.dict(
                sys.modules,slices=slices,holes=Mock()), patch.object(
                sys,'argv',['workshop.py','session','approval.json','build1','--go']):
            (Path(temp)/'runs').mkdir()
            for value in ('/some/battery',None):
                with self.subTest(value), patch.dict(os.environ):
                    os.environ.pop('FALSE_BATTERY_HOME',None)
                    if value: os.environ['FALSE_BATTERY_HOME']=value
                    self.assertRaises(Stop,g.launch,workshop.compose,sys.argv[1:])
        self.assertEqual(seen,[None,None])

    def test_joins_wait_for_the_whole_app_tests(self):
        node=lambda job,scope,i,*needs:dict(job=job,scope=scope,address=f'{job}/{scope}/{i}',requires=list(needs))
        nodes=[node('Testgen','card:A',1),node('Testgen','ROOT',1),node('Testgen','ROOT',2,'Testgen/ROOT/1'),
               node('Build','card:A',1,'Testgen/card:A/1'),
               node('Wiring','edge:AToB',1,'Build/card:A/1'),node('Wiring','edge:AToB',2,'Wiring/edge:AToB/1')]
        before=[list(n['requires']) for n in nodes]
        for _ in range(2):                    # a resumed run binds again
            g.joins_wait_for_tests(nodes)
            self.assertEqual(nodes[4]['requires'],['Build/card:A/1','Testgen/ROOT/2'])
            self.assertEqual([n['requires'] for i,n in enumerate(nodes) if i!=4],before[:4]+before[5:])
        self.assertRaises(ValueError,g.joins_wait_for_tests,nodes[4:])

    def test_an_examiner_rejection_is_returned_for_healing(self):
        own={'First/first.py':'a'}
        def examine(**answer):
            host=object.__new__(g.Host)
            host.work,host.digest,host.proofs=Path(temp),'rev',dict(gate=dict(own=own,tests={}),exam='an earlier pass')
            host.event=Mock();host.files=lambda:dict(own=own,tests={})
            host.save=lambda key,value:key
            host.ask=lambda f:dict(dict(ticket='t',candidate=own,checks='pressed every button',unsatisfied=[],verdict='PASS'),**answer)
            frame=dict(ticket='t',phase='execute',scope='ROOT',revision='rev',output='o',read_instruction=Mock())
            return host.actor('independent examiner')('examiner.independent',frame),host.proofs
        found=[dict(name='R1',epoch='First',why='long text shows an error page')]
        with tempfile.TemporaryDirectory() as temp:
            reply,proofs=examine(verdict='FAIL',unsatisfied=found)
            self.assertEqual(reply['unsatisfied'],found)
            self.assertNotIn('independent_witness',reply)
            self.assertNotIn('exam',proofs)             # delivery needs this proof
            reply,proofs=examine()
            self.assertNotIn('unsatisfied',reply)
            self.assertTrue(reply['independent_witness'])
            self.assertEqual(proofs['exam']['verdict'],'PASS')
            for wrong in (dict(verdict='FAIL'),dict(unsatisfied=found),dict(verdict='MAYBE'),dict(checks=''),
                          dict(verdict='FAIL',unsatisfied=[dict(name='R1')]),
                          dict(verdict='FAIL',unsatisfied=found,candidate={}),
                          dict(verdict='FAIL',unsatisfied=found,ticket='other')):
                with self.subTest(wrong): self.assertRaises(ValueError,examine,**wrong)

    def test_the_audit_accepts_a_release_check_that_was_held_and_resumed(self):
        def session(folder,**held):
            for name in ('refs','receipts','ast/objects'): (folder/name).mkdir(parents=True)
            raw=lambda v:json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
            def put(value):
                data=raw(value);(folder/'refs'/g.sha(data)).write_bytes(data);return g.sha(data)
            def occurrence(ticket,attempt):
                return dict(run='b',address='Delivery/DELIVER/01',attempt=attempt,scope='DELIVER',ticket=ticket,
                            operator='horus.deliver',phase='execute',revision='rev')
            def row(ticket,attempt,name,verdict,outcome,ran,reply):
                return dict(occurrence=occurrence(ticket,attempt),exchange=ticket,name=name,verdict=verdict,reason='why',
                            ran=dict(mode='worker' if name=='R.run' else 'none',outcome=outcome,ran=ran),
                            refs=dict(request=put(dict(ticket=ticket,operator='horus.deliver',output='o')),reply=reply))
            sent=put(dict(ticket='t2',consumed=True,revision='rev',output='o',value='app'))
            first=row('t1',1,'R.run','HOLD','held_before_send',False,None)
            for key,value in held.items():
                part=next(d for d in (first['ran'],first['refs'],first) if key in d);part[key]=value
            entry=json.dumps(dict(op='horus.deliver',step='b/Delivery/DELIVER/01#2',status='settled',
                                  out=['x@'+g.sha(json.dumps('app').encode())]))
            key=g.sha(json.dumps(dict(text=entry),ensure_ascii=False,separators=(',',':')).encode())
            (folder/'ast/objects'/key).write_text(entry)
            previous,lines=None,[]
            for r in (first,row('t2',2,'R.run','PASS','returned',True,sent),row('t2',2,'R.readonce','PASS','returned',True,sent)):
                lines.append(raw(dict(prev=previous,key=g.sha(raw(r)),record=r)));previous=g.sha(lines[-1])
            (folder/'receipts/records.jsonl').write_bytes(b'\n'.join(lines)+b'\n')
            (folder/'run.json').write_text(json.dumps(dict(identity=dict(commission='c'),complete=True,active={},history=[],
                ast={'b/Delivery/DELIVER/01#2':'n@'+key},ledger=[dict(ticket=x,phase='execute') for x in ('t1','t2')])))
            return g.audit(folder)
        with tempfile.TemporaryDirectory() as temp:
            proof=session(Path(temp)/'held')
            self.assertEqual([(i['ticket'],i['retry']) for i in proof['interrupted']],[('t1','t2')])
            self.assertEqual([s['ticket'] for s in proof['exchanges']],['t2'])
            # Anything that may have delivered something is not a held release check.
            for n,wrong in enumerate((dict(ran=True),dict(outcome='returned'),dict(verdict='PASS'),dict(reply='0'*64))):
                with self.subTest(wrong), self.assertRaisesRegex(ValueError,'unconfirmed delivery'):
                    session(Path(temp)/str(n),**wrong)

    def test_the_audit_needs_a_red_report_to_be_healed(self):
        from audit_session import healed_report
        entry=lambda n,status,place='b/Examination/ROOT/01':dict(step=f'{place}#{n}',status=status)
        nodes=dict(red=entry(1,'failed'),again=entry(2,'failed'),green=entry(3,'settled'),
                   earlier=entry(0,'settled'),elsewhere=entry(4,'settled','b/Wiring/ROOT/01'))
        steps={k:dict(ticket=k,operator='horus.run_suite') for k in nodes}
        find=lambda step,*names:healed_report(step,[steps[n] for n in names],lambda s:nodes[s['ticket']])
        self.assertEqual(find(steps['red'],'earlier','red','again','elsewhere','green'),'green')
        with self.assertRaisesRegex(ValueError,'unhealed report red'):
            find(steps['red'],'earlier','red','again','elsewhere')
        for step in (steps['green'],dict(steps['red'],operator='megistus.gates')):
            with self.assertRaisesRegex(ValueError,'missing review'): find(step,'red','green')

    def test_permission_retry_is_bounded(self):
        with patch.object(g.time,'sleep'):
            save=Mock(side_effect=[PermissionError(),None])
            g.retry_save(save)
            self.assertEqual(save.call_count,2)
            save=Mock(side_effect=PermissionError())
            self.assertRaises(PermissionError,g.retry_save,save)
            self.assertEqual(save.call_count,9)
            self.assertRaises(ValueError,g.retry_save,Mock(side_effect=ValueError()))

    def test_approved_graph(self):
        raw=b'Example\r\n~~~construction\n[{"name":"Source","after":[],"rules":["S"],"export":"read(): int"},{"name":"Output","after":["Source"],"rules":["T"],"export":"render(x: int): str"}]\n~~~\n'
        plan=dict(approval='Build locally',draft=hashlib.sha256(raw).hexdigest(),
                  cards=dict(Source=dict(after=[],rules=['S'],export='read()'),
                             Output=dict(after=['Source'],rules=['T'],export='render(x)')))
        steps=[dict(operator='megistus.rules',reply='r'),dict(operator='janus.compare',reply='j')]
        replies={'r':dict(rules=dict(S='Read.',T='Render.')),
                 'j':dict(draft=raw.decode(),residuals=[],coverage=dict(Source=["S"],Output=["T"],ROOT=["S","T"]))}
        with patch.object(workshop,'typed_ports'), patch.object(workshop,'audit',return_value=dict(exchanges=steps)), patch.object(
                g,'read',side_effect=lambda p:dict(value=replies[p.name])), patch.object(
                Path,'read_bytes',return_value=raw):
            plan.pop('cards')
            spec,cards=workshop.compose(Path('.'),plan)
            self.assertNotIn(b'\r',spec)
            self.assertIn(b'| SourceToOutput | Source | Output |',spec)
            plan['cards']={}
            self.assertRaises(ValueError,workshop.compose,Path('.'),plan)
            del plan['cards']
            with self.assertRaises(ValueError): workshop.construction(raw.decode().replace('["Source"]','["Output"]'),replies['j']['coverage'])
            with self.assertRaises(ValueError): workshop.construction(raw.decode().replace('["T"]','["S"]'),replies['j']['coverage'])
            plan['draft']='stale'
            self.assertRaises(ValueError,workshop.compose,Path('.'),plan)

    def test_a_draft_with_host_tables_is_refused_clearly(self):
        raw=b'# Toy\n\n## Epochs\n\n| Epoch | Contract |\n'
        plan=dict(approval='Build locally',draft=hashlib.sha256(raw).hexdigest(),
                  cards=dict(First=dict(after=[],rules=['S1'],export='read()')))
        steps=[dict(operator='janus.compare',reply='j'),dict(operator='megistus.rules',reply='r')]
        replies={'j':dict(value=dict(draft=raw.decode(),residuals=[],coverage=dict(Source=["S"],Output=["T"],ROOT=["S","T"]))),'r':dict(value=dict(rules=dict(S1='Read.')))}
        with patch.object(workshop,'audit',return_value=dict(exchanges=steps[:1])), patch.object(
                g,'read',side_effect=lambda p:replies[p.name]), patch.object(
                Path,'read_bytes',return_value=raw):
            with self.assertRaisesRegex(ValueError,'host-built table heading: Epochs'):
                workshop.compose(Path('.'),plan)
