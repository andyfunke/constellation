"""Approved Workshop to local Python delivery via registered Horus, Legis and Testgen."""
import tempfile
import argparse, hashlib, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
from materialize import dispatch, pkg, ROOT
from workshop import check_draft
from audit_session import audit
from governor import Governor
import engine_adapter
from exam_budget import examine, positive_seconds

def sha(data): return hashlib.sha256(data).hexdigest()
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,default=str))
def read(p): return json.loads(Path(p).read_bytes())
def require(ok,why):
    if not ok: raise ValueError(why)
def inventory(folder):
    return {str(p.relative_to(folder)):sha(p.read_bytes()) for p in sorted(folder.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}

def retry_save(save):
    for n in range(9):
        try:
            return save()
        except PermissionError:
            if n==8: raise
            time.sleep(min(.02*2**n,.5))


class Host:
    # Serialize checkpoint replacement, never the worker or the model call.
    _checkpoint_lock = threading.Lock()
    def __init__(self,work,spec,resume):
        self.work,self.spec=work,spec
        self.loglock=threading.Lock()
        self.start=time.monotonic()
        self.text=self.spec.read_text(encoding='utf8')
        self.digest=sha(self.spec.read_bytes())
        self.man=slices.manifest(self.text,'constellation',authority=self.digest,execution=work.name)
        self.cards=self.man['cards']
        self.modules={c:re.search(r'^\| '+c+r' \| (\w+\.py) \|',self.text,re.M)[1] for c in self.cards}
        self.paths=[str(work/'own'/c) for c in self.cards]
        self.ports=[s for s in self.text.split('## Ports')[1].splitlines() if s.startswith('| ') and '`' in s]
        self.proofs={}
        self.frozen={}
        self.delivered=None
        if resume:
            require(read(work/'manifest.json')==self.man,'changed admission')
            self.proofs=read(work/'proofs.json') if (work/'proofs.json').exists() else {}
            require(not (work/'delivery').exists(),'inspect existing recipient before resume')
            if 'report' in self.proofs:
                require(read(work/'report/report.json')==self.proofs['report'],'changed report')
        else:
            work.mkdir()
            for p in self.paths: Path(p).mkdir(parents=True)
            self.gen=slices.admit(self.text,work/'ast','constellation')
            write(work/'manifest.json',self.man)
            self.event('genesis',gaps=self.gen['gaps'],cards=self.cards)
            require(not self.gen['gaps'],self.gen['gaps'])
        mods=dispatch.verify(pkg)
        actors={a:self.actor(a) for a in [*mods,'chiron-constellation','bound runner','independent examiner','bound reader']}
        self.governor=Governor(self.spec,self.measure,self.counsel)
        self.run=dispatch.bind(pkg,self.man,work,actors,governor=self.governor,record=self.record,tools=self.tools,
            resume=resume,reconcile=self.reconcile,settings=dict(mechanical=True),snapshot=lambda f:sha(json.dumps(self.files(),sort_keys=True).encode()))
        joins_wait_for_tests(self.run.execution['nodes'])
        # A transient Windows sharing violation can interrupt a checkpoint on a mounted drive.
        original=self.run.save
        self.run.save=lambda: retry_save(original)
        if resume:
            self.unchanged()
            if 'gate' in self.proofs:
                require(self.files()==self.proofs['gate'],'changed gated files')

    def unchanged(self):
        require(sha(self.spec.read_bytes())==self.digest and
                Path(self.run.spec_file()).read_bytes()==self.spec.read_bytes(),'changed source')
        for p,row in self.run.state['owned'].items():
            require(sha(Path(p).read_bytes())==row['sha'],'changed owned file')

    def reconcile(self,t,row):
        if row['operator'] not in ('megistus.gates','examiner.independent') or (self.work/'delivery').exists():
            return False
        self.unchanged()
        if row['operator']=='examiner.independent':
            require(self.files()==self.proofs['gate'],'changed examiner subject')
            self.proofs.pop('exam',None)
        self.event('reconcile-read-only',ticket=t,operator=row['operator'])
        return True

    def tools(self,actor,op):
        return ['Read','Write','Bash'] if op in self.run.settings['shell_operators'] else ['Read','Write']
    def event(self,op,**more):
        with self.loglock:
            row=dict(elapsed=round(time.monotonic()-self.start,3),op=op,**more)
            with (self.work/'events.jsonl').open('a') as f: print(json.dumps(row,default=str),file=f)
            print(row,flush=True)
    def save(self,key,value):
        require(re.fullmatch('[A-Za-z0-9_.-]+',key) and key not in ('.','..'),'unsafe key')
        p=self.work/'records'/key
        if p.exists():require(read(p)==value,'changed record '+key)
        else:write(p,value)
        return key
    def record(self,key):
        require(re.fullmatch('[A-Za-z0-9_.-]+',key) and key not in ('.','..'),'unsafe key')
        p=self.work/'records'/key
        if not p.is_file():return None
        raw=p.read_bytes()
        return dict(bytes=raw,sha256=sha(raw))
    def files(self):return {k:inventory(self.work/k) for k in ['own','tests']}
    def wire(self,paths,edge=""):
        # Re-execute the frozen ROOT suite against only these product roots.
        pair=[]
        if edge and self.run.state.get('route',{}).get('ROOT')=='mechanical':
            # Mechanical Testgen numbers its ROOT methods. A matching name alone
            # cannot witness a join. Check the nested handoff in the actual test.
            links=[e for e in self.man['crossings'] if e['id'].lower().replace(':','_')==edge]
            require(len(links)==1,'missing or ambiguous mechanical crossing')
            roots=dict(zip(self.cards,paths,strict=True))
            for role in ('from','to'):
                card=links[0][role]
                pair.append(str((Path(roots[card])/self.modules[card]).resolve()))
        code="""import sys,unittest,json,ast
from pathlib import Path
sys.path[:0]=json.loads(sys.argv[1])
loader=unittest.TestLoader()
pair=json.loads(sys.argv[4])
if sys.argv[3] and not pair:loader.testNamePatterns=['*_'+sys.argv[3]+'*']
suite=loader.discover(sys.argv[2])
if pair:
    source,target=pair
    whole=Path(sys.argv[2])/'test_whole.py'
    # The pinned generator emits lambda *a: consumer(producer(*a)).
    joins={n.lineno for n in ast.walk(ast.parse(whole.read_bytes()))
           if isinstance(n,ast.Lambda) and isinstance(n.body,ast.Call)
           and len(n.body.args)==1 and isinstance(n.body.args[0],ast.Call)}
    pending={}
    witnessed=False
    def observe(frame,event,value):
        global witnessed
        if witnessed or event not in ('return','call'):return
        caller=frame.f_back
        if not caller or caller.f_code.co_name!='<lambda>' or caller.f_code.co_filename!=str(whole):return
        if caller.f_code.co_firstlineno not in joins:return
        if event=='return' and frame.f_code.co_filename==source:
            pending[caller]=value
        if event=='call' and frame.f_code.co_filename==target and caller in pending:
            given=pending.pop(caller)
            args=frame.f_code.co_varnames[:frame.f_code.co_argcount]
            witnessed=any(frame.f_locals[k] is given for k in args)
    sys.setprofile(observe)
result=unittest.TextTestRunner(stream=sys.stderr).run(suite)
if pair:
    sys.setprofile(None)
    if not witnessed:sys.exit('unwitnessed mechanical crossing '+sys.argv[3])
if not result.wasSuccessful() or result.skipped or not result.testsRun:sys.exit(1)
print(result.testsRun)
"""
        r=subprocess.run([sys.executable,'-I','-B','-c',code,json.dumps(paths),str(self.work/'tests/ROOT'),edge,json.dumps(pair)],
                         text=True,capture_output=True,timeout=120,cwd=self.work)
        require(r.returncode==0,(r.stdout,r.stderr))
        return dict(edge=edge,root_tests=int(r.stdout.strip().splitlines()[-1]),modules=self.modules)

    def measure(self, frame, reply):
        """Read the returned record back from the host. Only joined checks establish downstream progress."""
        record=read(self.work/'records'/reply['evidence'])
        require(record['op']==frame['operator'] and record['phase']=='execute' and
                record['result']==json.loads(json.dumps(reply['value'])),'unresolved actor record')
        op=frame['operator']
        result=record['result']
        # A returned record establishes a local handoff. A failed settlement remains failed.
        local=True
        consumed=None
        effect=None
        witness={'record':reply['evidence']}
        if op in ('horus.wire','horus.root_join','horus.deliver'):
            wire=result['wire'] if op=='horus.deliver' else result
            effect=wire['root_tests']>0
            consumed=bool(wire['root_tests'])
            witness['wire']=wire
            if op=='horus.deliver':
                effect=effect and inventory(self.work/'delivery')==result['files']
        elif op=='horus.run_suite':
            report=read(self.work/'records'/result)
            consumed=bool(report['rows'])
            if frame.get('only'):
                effect=consumed and all(row['status']=='green' for row in report['rows'])
                witness.update(only=frame['only'],rows=len(report['rows']))
            else:
                effect=report['green'] and consumed
                witness['summary']=report['summary']
        elif op=='examiner.independent':
            effect=result['candidate']==self.files()['own'] and result['verdict']=='PASS'
            consumed=bool(result['checks']) and result['candidate']==self.files()['own']
            witness['candidate']=result['candidate']
            if result['verdict']=='FAIL' and result['unsatisfied']==reply.get('unsatisfied'):
                witness['unsatisfied']=result['unsatisfied']
        elif op=='horus.settle' and result['open']:
            local=False
            witness['open']=result['open']
        facts=dict(point=[local,effect,consumed],witness=witness,required=effect is False)
        if op in ('horus.root_join','horus.deliver'):
            facts['series']=['assembled ROOT checks',self.digest,self.proofs['gate']]
        if op=='horus.settle' and self.man.get('allowance'):
            remaining=self.man['allowance']['calls']-self.run.state['spend']['calls']
            cap=self.man['allowance']
            by_tokens=(cap['tokens']-self.run.state['spend']['tokens'])//(cap['input']+cap['output'])
            # Three closing reservations plus selection, dispatch and review.
            facts.update(remaining=min(remaining,by_tokens),cost=6)
        return facts

    def counsel(self, frame, reason):
        """Lovelace speaks only where the record gives her a reason to. A continue in flow is quiet."""
        facts=reason['observed']
        point=(facts.get('history') or [[None,None,None]])[-1]
        note=self.proofs.setdefault('ada',{}).setdefault(frame['ticket'],{})
        note['looked']=bool(facts.get('history'))
        note['mode']=reason['mode']
        rejection=(frame['operator']=='examiner.independent' and facts.get('witness',{}).get('unsatisfied')
                   and point==[True,False,True])
        if (reason['move']=='continue' and reason['mode'] in ('FLOW','PROVISIONAL') and point==[True,True,True]
                and not rejection):
            note['counsel_asked']=False
            return dict(decision='accept',observed=facts,
                        quiet=('no reason to speak yet' if reason['mode']=='PROVISIONAL' else reason['mode']))
        note['counsel_asked']=True
        request=dict(frame,governance=reason,approved_source=str(self.spec),
                     current_files=self.files(),examiner=self.proofs.get('exam'),
                     central=(self.proofs.get('report') or {}).get('summary'))
        request['procedure']=str(pkg/'references/patrons/lovelace/PROCEDURE.md')
        original=self.files()
        response=self.ask(request, suffix='-ada')
        require(self.files()==original and sha(self.spec.read_bytes())==self.digest,'edited during review')
        allowed=['accept','hold']
        if rejection:
            allowed.append('heal')
        require(response.get('decision') in allowed and all(
            isinstance(response.get(k),str) and response[k].strip()
            for k in ('imminent','epochal','reason','next_trigger','alternative')),
            'missing semantic disposition')
        return response

    def ask(self,f,suffix=''):
        base=self.work/'inbox'/(f['ticket']+suffix)
        frame={k:v for k,v in f.items() if not callable(v)}
        frame['modules']=self.modules
        frame['crossings']=self.man['crossings']
        if f['operator']=='examiner.independent':
            frame['candidate']=self.files()['own']
            if not suffix and f.get('phase')=='execute':
                return examine(base,frame,getattr(self,'exam_seconds',300),self.event)
        require(not base.with_suffix('.answer').exists(),'prewritten reply')
        start=time.monotonic()
        write(base.with_suffix('.json'),frame)
        print('AWAIT',base,flush=True)
        while not base.with_suffix('.answer').exists():time.sleep(.35)
        response=read(base.with_suffix('.answer'))
        require(response['ticket']==f['ticket'],'wrong answer ticket')
        self.event('inbox-return',operator=f['operator'],ticket=f['ticket'],suffix=suffix,
                   duration_seconds=time.monotonic()-start)
        return response['value']
    def run_tool(self,op,f):
        """Execute Horus's pinned tool. Horus owns fallback and partial results."""
        scope=f['scope']
        require(scope=='ROOT' or (scope.startswith('card:') and scope[5:] in self.cards),
                'unknown engine scope')
        name='ROOT' if scope=='ROOT' else scope[5:]
        require(f['tool'] in ('mechanical','engine','english'),'unknown engine tool')
        require((f.get('script') or {}).get('path')==str(self.run.tool_script(f)),
                'changed engine binding')
        own=self.work/'own'/name
        tests=self.work/'tests'/name
        require(own.resolve()==own and tests.resolve()==tests,'unsafe engine scope')
        started=time.monotonic()
        data=engine_adapter.execute(f,own_dir=own,spec=self.run.spec_file(),language='python',
                                    paths=self.paths,tests_dir=tests,active=f['activity'],
                                    stop=lambda:False,timeout=45)
        self.event('tool-return',operator=op,ticket=f['ticket'],tool=f['tool'],scope=scope,
                   duration_seconds=time.monotonic()-started,reported_error=bool(data.get('error')))
        if data.get('error'):
            self.event('engine-error',operator=op,ticket=f['ticket'],scope=scope,error=data['error'])
        return data

    def actor(self,actor):
        def act(op,f):
            ticket=f['ticket']; phase=f['phase']; scope=f.get('scope','')
            name=scope.partition(':')[2] or 'ROOT'
            self.event(op,phase=phase,scope=scope,tool=f.get('tool'),ticket=ticket)
            if phase=='execute': f['read_instruction']()
            if f.get('standing_rules'):Path(f['standing_rules']).read_bytes()
            if f.get('doctrine'):Path(f['procedure']).read_bytes()
            if f.get('revision')!=self.digest:raise ValueError('wrong revision')
            who=actor+'/'+op
            record=lambda kind,data,gate=None:self.save(ticket+'-'+kind+'-'+str(gate),dict(kind=kind,actor=who,
                ticket=ticket,revision=self.digest,gate=gate,verdict='PASS',evidence=data))
            reply=dict(ticket=ticket,actor=who,revision=self.digest)
            if f.get('agent'):reply['agent']=f['agent']['id']
            if actor=='lovelace':
                if f.get('operator')=='horus.deliver':
                    require('exam' in self.proofs,'missing examination')
                decision=self.governor.decide(f)
                value=decision['evidence']
                reply.update({k:v for k,v in decision.items() if k!='evidence'})
            elif f.get('tool'):
                # Mechanical and agent tickets can share the same operator name.
                require(actor=='bound runner' and phase=='execute','unexpected tool recipient')
                data=self.run_tool(op,f)
                reply.update(data)
                value=data['value']
            elif op=='hecate.enumerate':
                value=self.save(ticket+'-tree',self.ask(f))
            elif op=='megistus.lower_plan' and (f.get('spots') or f.get('filled') or
                                                self.run.state.get('filled',{}).get(scope)):
                # Horus does not classify plans as writers. Only lower_code fills a stub.
                value=self.ask(f)
                require(value and not value.get('files'),'partial plan cannot write files')
            elif op in ('megistus.testgen','megistus.root_integration_testgen','megistus.lower_plan','megistus.lower_code'):
                allowed=None
                if op=='megistus.lower_code':
                    state=self.run.state
                    held=state.get('filled',{}).get(scope)
                    if held or f.get('spots') or f.get('filled'):
                        require(held and f.get('spots')==held['open'] and
                                f.get('filled')==sorted(held['files']),'unbound open spots')
                        allowed={}
                        for spot in held['open']:
                            if not spot.get('file'):continue
                            path=Path(spot['file'])
                            require(path.parent==self.work/'own'/name and path.resolve()==path
                                    and not path.is_symlink() and str(path) not in held['files']
                                    and str(path) not in state.get('owned',{}),'unsafe open spot')
                            allowed[path]=sha(path.read_bytes()) if path.exists() else None
                value=self.ask(f)
                pending={}
                reply['files']=[]
                folder='tests' if 'testgen' in op else 'own'
                require(value['files'],'empty file return')
                for item in value['files']:
                    rel=Path(item)
                    require(len(rel.parts)==3 and rel.parts[:2]==(folder,name) and
                            re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*',rel.name),'wrong file scope')
                    src=self.work/'staging'/rel
                    dst=self.work/rel
                    require(src.resolve()==src and src.is_file() and dst.resolve()==dst and dst not in pending,
                            'unsafe or occupied file')
                    if allowed is None:
                        require(not dst.exists(),'unsafe or occupied file')
                    else:
                        require(dst in allowed and (sha(dst.read_bytes()) if dst.exists() else None)==allowed[dst],
                                'unassigned or changed open spot')
                    pending[dst]=src
                for dst,src in pending.items():
                    dst.parent.mkdir(exist_ok=True,parents=True)
                    if allowed is not None and allowed[dst] is not None:
                        # Replace the stub without following an existing hard link.
                        with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
                            fresh=Path(tmp)/dst.name
                            shutil.copyfile(src,fresh)
                            fresh.replace(dst)
                    else:
                        with src.open('rb') as source, dst.open('xb') as target:
                            shutil.copyfileobj(source,target)
                    reply['files'].append(str(dst))
            elif op=='chiron.install':
                value={n:m['commit'] for n,m in dispatch.verify(pkg).items()}
            elif op=='horus.admit':
                require(sha(self.spec.read_bytes())==self.digest and self.run.packets,'source binding missing')
                value=dict(sha=self.digest,scope=self.cards,endpoint='local')
            elif op=='horus.port_contract':
                require(all(any('| '+c+' |' in x for x in self.ports) for c in self.cards),'port coverage')
                value=self.ports
            elif op=='horus.epochs':
                require(set(self.cards)<=set(self.run.packets),'unknown card');value=self.man
            elif op=='horus.swarm_dispatch':
                require(name in self.cards,'bad card');value=dict(owner=name,slice=self.run.packets[name][0],job=f['job'])
            elif op in ('horus.epoch_join','horus.epoch_qualify'):
                path=self.work/'own'/name/self.modules[name]
                compile(path.read_bytes(),str(path),'exec')
                require(self.run.state['born'][scope]['files'] and not self.run.state['born'][scope]['open'],'missing frozen tests')
                value=dict(module=sha(path.read_bytes()),tests=inventory(self.work/'tests'/name),scope='syntax and frozen inventory')
            elif op=='horus.wire':
                edge=scope.removeprefix('edge:')
                require(edge in [e['id'] for e in self.man['crossings']],'unknown edge')
                value=self.wire(self.paths,edge.lower().replace(':','_'))
                reply['files']=[]
                self.proofs.setdefault('edges',{})[edge]=value
            elif op=='horus.swarm_collect':
                value={c:inventory(Path(p)) for c,p in zip(self.cards,self.paths)}
                require(all(value.values()) and set(self.proofs.get('edges',{}))=={e['id'] for e in self.man['crossings']},'incomplete assembly')
            elif op=='horus.settle':
                def resolve(v):
                    return f['read_reference'](v) if isinstance(v,dict) and 'sha256' in v else v
                residuals=resolve(f.get('residuals'))
                value=dict(cut=list(resolve(f.get('cut',{}))),open=self.run.open_findings(),residuals=residuals)
            elif op=='horus.run_suite':
                from native_report import report
                body=report(f,self.work,self.man,self.modules,self.paths)
                self.proofs['wire']=self.wire(self.paths)
                value=self.save(ticket+'-report',body);reply['report']=value
                self.event('report',summary=body.get('summary'),green=body.get('green'))
                if not f.get('only'):self.proofs['report']=body
            elif op=='megistus.gates':
                checks=self.judge()
                reply.update(claim=f['address'],records={})
                for key,(ok,proof) in checks.items():
                    require(ok,(key,proof));reply[key]='PASS';reply['records'][key]=record('gate',proof,key)
                value=reply['records'];self.proofs['gate']=self.files()
            elif op=='examiner.independent':
                # A previous decision cannot survive an interrupted new examination.
                self.proofs.pop('exam',None)
                value=self.ask(f)
                rejected=value['verdict']=='FAIL'
                require(value['verdict'] in ('PASS','FAIL') and value['candidate']==self.files()['own'] and value['ticket']==ticket and
                        value['checks'] and bool(value['unsatisfied'])==rejected,'exam mismatch')
                require(isinstance(value['unsatisfied'],list) and all(
                    isinstance(u,dict) and all(isinstance(u.get(k),str) and u[k].strip() for k in ('name','why'))
                    and isinstance(u.get('epoch','ROOT'),str) for u in value['unsatisfied']),'unexplained rejection')
                require(self.files()==self.proofs['gate'],'independent evidence or identity missing')
                if rejected:                    # no witness and no exam proof: Horus takes it to healing
                    self.proofs.pop('exam',None);reply['unsatisfied']=value['unsatisfied']
                else:
                    reply['independent_witness']=record('witness',value);self.proofs['exam']=value
            elif op=='horus.root_join':
                require(self.proofs.get('exam') and self.files()==self.proofs['gate'],'join changed')
                value=self.wire(self.paths)
            elif op=='horus.reduce':
                require(self.files()==self.proofs['gate'],'stale build')
                value=self.files();self.proofs['snapshot']=value
            elif op=='horus.deliver':
                require(f['false_battery']['verdict']=='PASS' and self.files()==self.proofs['snapshot'],'unqualified')
                dst=self.work/'delivery'
                dst.mkdir()
                for c in self.cards:
                    shutil.copytree(self.work/'own'/c,dst/c,ignore=shutil.ignore_patterns('__pycache__'))
                files=inventory(dst)
                require(files==self.proofs['snapshot']['own'],'recipient mismatch')
                value=dict(files=files,wire=self.wire([str(dst/c) for c in self.cards]),battery=f['false_battery']['run'])
                require(inventory(dst)==files and value['wire']==self.proofs['wire'],'changed recipient')
                reply['recipient_effect']=record('effect',value);self.delivered=value
            else:
                response=self.ask(f)
                value=response.pop('value')
                reply.update(response)
            # Tool workers have per-ticket records and may run outside the slot limit.
            if actor=='lovelace' or not f.get('tool'):
                with self._checkpoint_lock:
                    tmp=self.work/'proofs.tmp'
                    write(tmp,self.proofs)
                    retry_save(lambda:tmp.replace(self.work/'proofs.json'))
            key=self.save(ticket+'-'+phase,dict(op=op,phase=phase,actor=who,result=value))
            return dict(reply,output=f['output'],value=value,current=True,consumed=True,evidence=key)
        return act
    def judge(self):
        body=self.proofs['report'];rows=body['rows'];files=self.files()
        scopes=['card:'+c for c in self.cards]+['ROOT']
        marks={s:self.run.read(self.run.state['born'][s]['value']) for s in scopes}
        actual={(r['feature'],r['test']) for r in rows if r['test']!='wiring'}
        expected={(s.removeprefix('card:'),m['test']) for s in scopes for m in marks[s]['marks'] if m['verdict']=='ADMITTED'}
        clean=all(sha(Path(p).read_bytes())==d for b in marks.values() for p,d in b['files'].items())
        return {'G1':(all(m['marks'] for m in marks.values()) and all(self.modules[c] in inventory(Path(p)) for c,p in zip(self.cards,self.paths)),self.modules),
                'G2':(actual==expected and all(not m['open'] for m in marks.values()),dict(actual=sorted(actual),expected=sorted(expected))),
                'G3':(body['green'] and all(r['status']=='green' for r in rows) and not body.get('faults'),body['summary']),
                'G4':(self.wire(self.paths)==self.proofs['wire'],self.proofs['wire']),
                'G5':(clean and self.run.spec_file() and Path(self.run.spec_file()).read_bytes()==self.spec.read_bytes(),files),
                'G6':(not self.run.open_findings() and not self.run.state['deferred'] and not any(x['left'] for x in self.run.state.get('compiled',{}).values()),self.run.state.get('compiled',{}))}

def joins_wait_for_tests(nodes):
    """Genesis checks each join with the whole-app tests, so no join may start before they are accepted."""
    tests=[n['address'] for n in nodes if (n['job'],n['scope'])==('Testgen','ROOT')]
    require(tests,'missing whole-app tests')
    started=set()
    for n in nodes:
        if n['job']=='Wiring' and n['scope'].startswith('edge:') and n['scope'] not in started:
            started.add(n['scope'])
            n['requires']=[*n['requires'],*([] if tests[-1] in n['requires'] else tests[-1:])]

def compose(session,plan):
    proof=audit(session)
    def value(step):
        return read(session/'refs'/step['reply'])['value']
    last=proof['exchanges'][-1]
    final=value(last)
    check_draft(final['draft'],dict(plan['cards'],ROOT=None))
    raw=(session/'draft.md').read_bytes()
    require(last['operator']=='janus.compare' and final['draft'].encode()==raw and final['residuals']==[],
            'need the audited final Janus draft')
    require(plan['approval'].strip() and plan['draft']==sha(raw),'approval must bind this draft')
    rules=next(value(x)['rules'] for x in reversed(proof['exchanges']) if x['operator']=='megistus.rules')
    cards=plan['cards']
    require(cards and len(set(c.lower() for c in cards))==len(cards),'ambiguous cards')
    seen=set()
    ports=[]
    epochs=[]
    targets={k:[] for k in rules}
    for c,b in cards.items():
        require(re.fullmatch('[A-Z][A-Za-z0-9]*',c) and c.upper()!='ROOT','bad card')
        deps=b['after']
        require(len(set(deps))==len(deps) and set(deps)<=seen and b['rules'],'order cards by dependency')
        seen.add(c)
        for k in b['rules']:targets[k].append(c)
        op=b['export']
        require(op.strip() and not re.search(r'[|~\r\n`]',op),'bad export')
        epochs.append(f"| {c} | {c.lower()}.py | {', '.join(deps) or 'none'} ~ {op} ~ {', '.join(b['rules'])} |")
        for consumer in [n for n,body in cards.items() if c in body['after']] or ['ROOT']:
            ports.append(f"| {c}To{consumer} | {c} | {consumer} | `{op}` |")
    require(all(targets.values()),'unassigned rule')
    text=raw.decode().replace('\r\n','\n')
    require(not re.search(r'^## (Epochs|Ports)\s*$',text,re.M),'existing construction tables')
    lines=[text,'','## Approved construction','', 'Owner approval',' '.join(plan['approval'].split()),'']
    for i,(k,v) in enumerate(rules.items(),1):
        require(isinstance(v,str) and v.strip(),'need prose rule values')
        lines.extend([f"R{i:02} \u2022 {k} \u2022 {', '.join(targets[k])}. {' '.join(v.split())}",''])
    lines.extend([f"R{len(rules)+1:02} \u2022 Integration \u2022 ROOT. Exercise all approved behavior across the published ports.",
                  '', '## Epochs','','| Epoch | Module | Contract |','|---|---|---|',*epochs,
                  '','## Ports','','| Port | Producer | Consumer | Operations |','|---|---|---|---|',*ports,''])
    return '\n'.join(lines).encode()


def main():
    global slices
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('session',type=Path)
    cli.add_argument('plan',type=Path)
    cli.add_argument('ticket')
    cli.add_argument('--go',action='store_true')
    cli.add_argument('--resume',action='store_true')
    cli.add_argument('--exam-seconds',type=positive_seconds,default=300,
                     help='Seconds per independent examination. Expiry stops delivery.')
    args=cli.parse_args()
    require(re.fullmatch('[A-Za-z][A-Za-z0-9]{1,48}',args.ticket),'bad ticket')
    work=ROOT/'runs'/args.ticket
    plan=read(args.plan)
    data=compose(args.session.resolve(),plan)
    dispatch.verify(pkg)
    pat=pkg/'references/patrons'
    os.environ['SUPERGIT']=str(pat/'supergit/scripts/supergit/hashing.py')
    sys.path[:0]=[str(pat/'legis/scripts'),str(pat/'testgen'),str(pat/'archimedes')]
    import slices
    manifest=slices.manifest(data.decode(),'constellation',sha(data),args.ticket)
    require(manifest['cards']==list(plan['cards']),'unexpected cards')
    spec=work.with_suffix('.md')
    if spec.exists():
        require(spec.read_bytes()==data,'changed commission, use fresh ticket')
    else:
        require(not args.resume,'missing approved specification')
        spec.write_bytes(data)
    print(spec,manifest,flush=True)
    if not args.go:return
    require(sys.platform=='linux','use a prepared Linux or WSL environment')
    # The release check hands this setting on to the older host inside the battery, which then
    # refuses the newer battery it names. Unset, the adapter fetches the pinned battery itself.
    os.environ.pop('FALSE_BATTERY_HOME',None)
    host=Host(work,spec,args.resume)
    host.exam_seconds=args.exam_seconds
    if args.resume:host.run.resume(1)
    else:host.run.run(1)
    require(host.delivered and host.run.complete,'no delivery')
    write(work/'delivery.json',host.delivered)
    host.event('DELIVERED',files=host.delivered['files'])
    write(work/'audit.json',audit(work))


if __name__=='__main__':
    main()
