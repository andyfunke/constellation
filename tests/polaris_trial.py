from pathlib import Path
import sys,json,hashlib
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'skills/chiron-constellation/scripts'))
import workshop
from audit_session import audit
package=root/'runs/package'
D,J,H,R,C='daedalus.construct','janus.compare','hecate.sentences','megistus.rules','megistus.cases'
premise='B B A must deliver B A. Suppress duplicates then route to the original caller.'
revision=hashlib.sha256(premise.encode()).hexdigest()
good={'path':['T1','T2'],'input':'B B A','expected':'B A','counterexample':'B B A'}
bad=dict(good,expected='B B A',counterexample='B A')
def trial(kind,folder,reader=None):
 calls=[];transfers=[]
 def respond(folder,q):
  op=q['operator'];inputs=q['inputs'];prior=inputs['previous']
  calls.append(op);assert len(calls)<24
  if inputs.get('ada_transfer'):transfers.append(inputs['ada_transfer'])
  if op==D:
   v=dict(available='ticket',required=premise,recipient='caller',path='deduplicate then deliver',challenge='B B A')
   if prior:
    assert inputs['ada_transfer']['caller']==prior[-1]['ticket']
    v.update(joined=dict(good,input='B A A',counterexample='B A A') if kind=='resume' else good)
   nxt=J
  elif op==J:
   nxt=H;v=dict(shared='first arrival',rivals=['deduplicate','echo'],witness='B B A',decision='deduplicate')
   if prior[-1]['operator']==C:
    nxt='draft';v.update(draft='T1 deduplicate. T2 deliver. B B A gives B A.',coverage={'ROOT':['T1','T2'],'accept':['T1'],'deliver':['T2']},residuals=[],joined=bad if kind in ('wrong','baseline') and calls.count(D)==1 else good)
    traces=[x for x in prior if x['operator']==D and 'joined' in x['value']]
    if traces:v.update(trace_ticket=traces[-1]['ticket'],resolution='first B only')
  elif op==H:v=dict(sentences=['B B A gives B A'],preserve='identity',residual='none');nxt=R
  elif op==R:v=dict(rules={'T1':'deduplicate','T2':'deliver'});nxt=C
  elif op==C:v=dict(cases={'T1':['BB gives B','reject BB','AA gives A'],'T2':['BA gives BA','reject AB','XY gives XY']});nxt=J
  return dict(ticket=q['ticket'],value=v,next=nxt,why='controlled witness')
 def review(folder,q):
  target=D if q.get('phase')=='resume' else (q.get('constraint') or {}).get('target',q['proposed'])
  reason='Check '+target+' after the actual duplicate outcome'
  return dict(ticket=q['ticket'],value=dict(move='continue' if target==q['proposed'] else target,operand=reason if target in q.get('requires_change',[]) else '',delta=reason,reason=reason,expected='one return per ticket',alternative='hold',next_trigger='receiver',conflicts=[]))
 opts={}
 if kind!='baseline':
  from polaris import Polaris
  def observe(request):
   if kind=='unknown' or kind=='resume' and calls.count(D)==1:return None
   return dict(request,revision='stale' if kind=='stale' else revision,actual=' '.join(dict.fromkeys(request['input'].split())))
  opts['polaris']=Polaris(revision,'ticket-oracle-v1' if reader is None else reader[0],observe if reader is None else reader[1])
 try:workshop.start(package,folder,premise,D,respond,review=review,**opts)
 except RuntimeError as e:
  if kind not in ['unknown','stale','resume'] or 'unsettled Workshop' not in str(e):raise
  assert not (folder/'draft.md').exists()
  if kind!='resume':return 'blocked'
  workshop.start(package,folder,premise,D,respond,review=review,resume='new receiver measurement available',**opts)
 assert kind not in ['unknown','stale']
 a=audit(folder)
 assert len(a['exchanges'])==len(calls)
 assert calls.count(D)==(2 if kind in ('wrong','resume') else 1)
 return calls
if __name__=='__main__':
 out=Path(sys.argv[1]).resolve()
 out.mkdir()
 for k in sys.argv[2:]:
  result=trial(k,out/k)
  print(k,result,file=sys.stderr)
  (out/(k+'.json')).write_text(json.dumps(result))
