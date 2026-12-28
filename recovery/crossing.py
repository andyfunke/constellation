"""CC-01.1 in the serial Genesis host. Horus owns claims, reads and advancement."""
import hashlib,json,os,uuid
from pathlib import Path
from materialize import dispatch,pkg
from convergence import advance

PORTS={'megistus.testgen':'megistus.testgen'}
def hashfile(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def recover(h,f,stall):
    rail=json.loads((dispatch.REF/'pantheon-rail.json').read_bytes())
    spec=rail['recovery']
    op=f['operator']
    need(op in PORTS and PORTS[op] in spec['origins'],'missing_binding')
    need(isinstance(stall,dict) and all(stall.get(x) for x in
         ['history','obstruction','controls','negative','imminent','epochal','alternative']),'incomplete convergence frame')
    need(isinstance(stall['history'],list) and len(stall['history'])>=2,'need settled attempt history')
    need(not h.man.get('allowance'),'exhausted: no separate child allowance')
    before=h.files()
    def current():
        need(hashfile(h.spec)==f['revision']==h.digest and h.files()==before,'reconcile changed premise')
    current()
    frame=dict(run=f['run'],epoch=f['job'],node=PORTS[op],caller=f['address'],occurrence=f['ticket'],
        attempt=f['attempt'],authority_revision=h.digest,evidence_revision=digest([before,stall]),
        ancestors=stall.get('ancestors',[]),obstruction=stall['obstruction'],history=stall['history'])
    identity={k:frame[k] for k in spec['identity']}
    journal={'frame':frame,'stall':stall,'before':before,'operator':op}
    def mark(phase):
        ref=h.run.put('recovery.'+phase,dict(journal))
        name=h.work/'records'/(f['ticket']+'-cc-'+phase)
        name.parent.mkdir(exist_ok=True)
        try:
            with name.open('x') as out:
                json.dump(ref,out);out.flush();os.fsync(out.fileno())
        except FileExistsError:raise ValueError('reconcile claimed occurrence')
        h.event('recovery.'+phase,ticket=f['ticket'],reference=ref)
    def act(role,arg):
        current()
        if role==spec['decision']:
            mark('deciding')
            q=dict(f,binding=identity,convergence_frame=frame,current_observations=frame,
                stall=stall,approved_source=h.text,protected_files=before,
                procedure=str(pkg/'references/patrons/lovelace/PROCEDURE.md'),
                choices=['fresh','other',*spec['holds']],task='Assess settled obstruction and authority. Return binding, move, operand, expected, reason and fallback. Hold if insufficient.')
            answer=h.ask(q,'-govern')
            need(answer.get('binding')==identity and all(answer.get(k) for k in
                ('move','operand','expected','reason','fallback')),'invalid Ada program')
            need(answer['move'] in q['choices'],'unbound movement')
            journal['decision']=answer
            journal['program']=digest(answer)
            mark('selected')
            return dict(identity,program=journal['program'],move=answer['move'])
        if role==spec['supervisor']:
            child=uuid.uuid4().hex
            journal['child']=child
            choice=journal['decision']
            # Fresh proposals receive the contract and indispensable negatives, never the spent candidate.
            q={k:f[k] for k in ('operator','scope','slice','sentences','procedure','revision','output') if k in f}
            q.update(ticket=child,binding=identity,program=arg['program'],move=arg['move'],
                     operand=choice['operand'],expected=choice['expected'],controls=stall['controls'],
                     negative=stall['negative'],promise=h.text)
            if arg['move']=='other':q['history']=stall['history']
            mark('claimed')
            current()
            result=h.ask(q,'-intervene')
            current()
            need(result.get('binding')==identity and result.get('program')==arg['program'],'wrong child binding')
            journal['returned']=result
            mark('returned')
            return dict(identity,program=arg['program'],effect='returned',result=result)
        need(role==frame['node'] and arg['result']==journal['returned'],'foreign cursor')
        return arg['result']
    result=advance(rail,frame,{},act)
    need(isinstance(result,dict),'CC-01.1 held: '+str(result))
    current()
    return result,journal

def consume(h,f,proof,files):
    need(hashfile(h.spec)==h.digest,'stale authority')
    paths=proof['returned']['files']
    need(len(set(paths))==len(paths)>0 and [str(h.work/p) for p in paths]==files,'wrong destination')
    actual={}
    for key in paths:
        dest=h.work/key
        need(hashfile(dest)==hashfile(h.work/'staging'/key),'recipient mismatch')
        actual[key]=hashfile(dest)
    proof['read']=dict(caller=f['address'],occurrence=f['ticket'],files=actual,scope=f['scope'])
    return h.run.put('recovery_effect',proof)
