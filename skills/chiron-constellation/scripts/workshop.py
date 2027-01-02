"""SpecGen Workshop. Host transport for registered, pre-build Horus steps."""
import argparse
import hashlib
import json
import re
import sys
import subprocess
import time
from pathlib import Path

from types import SimpleNamespace

import dispatch
from workshop_ada import Boundary, repeated_comparison, validate_transfer
from audit_session import audit


def load_rail(package):
    modules = dispatch.verify(package)
    source = Path(package)/modules['specgen']['files']['specgen.py']['path']
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != modules['specgen']['files']['specgen.py']['sha256']:
        raise ValueError('changed SpecGen source')
    ns = dict(__file__=str(source), __name__='registered_specgen')
    exec(compile(data, str(source), 'exec'), ns)
    return SimpleNamespace(**ns), modules

ROOT = Path(__file__).resolve().parents[3]
TASKS = {
    'janus.compare': ('Keep shared duties. Return rivals and a concrete observation that separates them. '
                      'Reply value fields: shared, rivals (at least two), witness, decision. '
                      'Go to hecate.sentences after the first comparison; close with next "draft" only after hecate.sentences, '
                      'megistus.rules and megistus.cases, the latest of those being megistus.cases. To close, value also holds draft, '
                      'residuals [] and coverage: an object with ROOT and each card name (capitalised, letters and digits only) '
                      'mapping to a nonempty list of rule ids, whose union is exactly every rule id of every earlier megistus.rules '
                      'answer, and every one of those ids appears in the draft. Write the draft without any "## Epochs" or '
                      '"## Ports" heading (the host builds those) and give every rubric row an id that ends with a hyphen and its card name. '
                      'For local Python builds include one ~~~construction block in the draft with an ordered JSON array of '
                      'cards (name, after, rules matching coverage, export with typed parameters and return). End with ~~~. '
                      'Use the card name exactly as written in coverage (for example RB-Cmdparse for the card Cmdparse).'),
    'hecate.sentences': ('Return sentences with given, action and expected effect, exclusions and remaining gaps. '
                         'Supply nonempty preserve and residual explanations even when no gaps remain. '
                         'Reply value fields: sentences, preserve, residual; next megistus.rules.'),
    'megistus.rules': ('Return draft rules keyed to those sentences. Identify what cannot become a rule. '
                       'Reply value.rules is an object mapping each rule id to a nonempty obligation string; next megistus.cases.'),
    'daedalus.construct': ('Attempt direct A to Z. Return available, required, recipient, path and challenge. '
                           'Preserve owner authority. Supply worlds for an exact collision check when available.'),
    'megistus.cases': ('Return positive, adverse and invariant examples for each draft rule. '
                       'Reply value.cases is an object whose keys are exactly the rule ids of the latest megistus.rules answer, '
                       'each a list of exactly three nonempty items in the order positive, adverse, invariant; next janus.compare.'),
    'archimedes.distinguish': 'Compute finite distinctions from the prior comparison.'
}
STOPS = ('ask', 'draft')


def check_draft(draft, coverage):
    """Refuse at the Workshop what Workshop construction would refuse later: its own tables and unmatched rubric rows."""
    heading = re.search(r'^## (Epochs|Ports)\s*$', draft, re.M)
    if heading:
        raise ValueError('draft holds a host-built table heading: ' + heading[1])
    cards = [k for k in coverage if k != 'ROOT']
    for card in cards:
        if not re.fullmatch('[A-Z][A-Za-z0-9]*', card):
            raise ValueError('card name must start with a capital and hold only letters and digits: ' + str(card))
    rows, inside = [], False
    for line in draft.replace('\r\n', '\n').split('\n'):
        if not line.startswith('|'):
            inside = False
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells and cells[0] == 'Row':
            inside = True
        elif inside and cells and not re.fullmatch(r'[-: ]+', cells[0]):
            rows.append(cells[0])
    if rows:
        for card in cards:
            if not any(r.endswith('-' + card) for r in rows):
                raise ValueError('no rubric row for card ' + card)


def construction(draft, coverage):
    blocks=re.findall(r'^~~~construction\r?\n(.*?)^~~~[ \t]*\r?$', draft, re.M|re.S)
    if len(blocks)!=1:
        raise ValueError('expected one construction block in the reviewed draft')
    cards={}
    items=json.loads(blocks[0])
    if not isinstance(items,list) or not items:
        raise ValueError('expected an ordered array of cards')
    for card in items:
        if (not isinstance(card,dict) or set(card)!={'name','after','rules','export'}
                or not isinstance(card['name'],str) or not isinstance(card['after'],list)
                or not all(isinstance(dep,str) for dep in card['after'])
                or len(set(card['after']))!=len(card['after']) or not isinstance(card['export'],str)
                or re.search(r'[|~\r\n`]',card['export'])):
            raise ValueError('invalid construction card')
        name=card['name']
        if name in cards or name=='ROOT' or name not in coverage or not set(card['after'])<=cards.keys():
            raise ValueError('invalid card or dependency order')
        if card['rules']!=coverage[name]:
            raise ValueError('card rules differ from reviewed coverage')
        cards[name]=card
    if cards.keys()!=set(coverage)-{'ROOT'}:
        raise ValueError('incomplete card coverage')
    if len({c.lower() for c in cards})!=len(cards):
        raise ValueError('ambiguous module names')
    return cards


def typed_ports(package,cards):
    # Run the same verified Legis grammar used at execution, isolated from other packages.
    script=Path(package)/'references/patrons/legis/scripts/holes.py'
    check='''import json,sys,holes
for name,op in json.load(sys.stdin).items():
    try:
        parsed=holes.operations(op)
        if not parsed or not all(t.strip() and all(len(a)==2 and all(a) for a in args) for _,args,t in parsed): raise ValueError()
    except (AttributeError,ValueError):
        sys.exit('invalid typed export for '+name+': '+op)
'''
    result=subprocess.run([sys.executable,'-B','-c',check],cwd=script.parent,
        input=json.dumps({k:v['export'] for k,v in cards.items()}),text=True,capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or 'Legis port validation failed')


def compose(session,plan):
    from construction_runtime import sha, read, require, pkg
    proof=audit(session)
    def value(step):
        return read(session/'refs'/step['reply'])['value']
    last=proof['exchanges'][-1]
    final=value(last)
    check_draft(final['draft'],final['coverage'])
    raw=(session/'draft.md').read_bytes()
    require(last['operator']=='janus.compare' and final['draft'].encode()==raw and final['residuals']==[],
            'need the audited final Janus draft')
    require(plan['approval'].strip() and plan['draft']==sha(raw),'approval must bind this draft')
    rules=next(value(x)['rules'] for x in reversed(proof['exchanges']) if x['operator']=='megistus.rules')
    require(set(plan)=={'approval','draft'},'approval cannot supply a second plan')
    cards=construction(final['draft'],final['coverage'])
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
    typed_ports(pkg,cards)
    return '\n'.join(lines).encode(), list(cards)


def package_at(path):
    if path:
        return Path(path).resolve()
    pkg = ROOT / 'runs/package'
    if not (pkg/'references/patrons/specgen/specgen.py').exists():
        sys.path.insert(0, str(ROOT / 'recovery'))
        from materialize import materialize
        materialize()
    return pkg


def worker_orders(frame):
    """Preserve the host's orders and the exact field its reading directive names."""
    return {key: frame[key] for key in ('no_enumeration', 'read_standing_rules', 'standing_rules')
            if key in frame}


def exchange(folder, request):
    """One ticket per question. The host writes one JSON answer and echoes its ticket."""
    name = request['ticket']
    target = folder / (name + '.request.json')
    answer = folder / (name + '.reply.json')
    tmp = target.with_suffix('.tmp')
    tmp.write_text(json.dumps(request, indent=2, ensure_ascii=False), encoding='utf8')
    tmp.replace(target)
    print('READ', target, 'ANSWER', answer, flush=True)
    while True:
        if answer.exists():
            try:
                return json.loads(answer.read_text(encoding='utf-8-sig'))
            except json.JSONDecodeError:
                pass  # the host may still be writing
        time.sleep(.25)


def luna_exchange(folder, request):
    import swarm
    import telemetry
    ticket = request['ticket']
    path = folder/(ticket+'.reply.json')
    if path.exists():
        raise ValueError('prewritten Luna answer')
    context = dict(request)
    guide = (Path(__file__).resolve().parents[1]/'references/workshop.md').read_text(encoding='utf8')
    for key in ('procedure','rules'):
        if request.get(key) and Path(request[key]).is_file():
            context[key] = Path(request[key]).read_text(encoding='utf8')
    if request['operator'] in TASKS:
        guide += ('\nSupply structured value, top-level why and next. Valid next values '
                  + ', '.join((*TASKS,*STOPS)) + '. For next=ask supply value.question as a nonempty string, without comparison.')
    else:
        guide += '\nReturn only ticket, binding and value with the requested decision.'
    base = folder/(ticket+'.turn-0')
    (folder/(ticket+'.request.json')).write_text(json.dumps(request),encoding='utf8')
    observation = telemetry.inbox_start(context)
    result = swarm.invoke(base, context, guide)
    telemetry.inbox_return(observation,result)
    if 'files' in result:
        raise ValueError('Workshop cannot stage files')
    answer = {k:result[k] for k in ('ticket','value','why','next') if k in result}
    with path.open('x',encoding='utf8') as out:
        json.dump(answer,out)
    return answer


def reject_file(folder, ticket, attempt, reason):
    rejected = folder / f'{ticket}.rejected-{attempt+1}.json'
    (folder / f'{ticket}.reply.json').rename(rejected)
    rejected.with_suffix('.txt').write_text(reason, encoding='utf8')
    print('CORRECT', ticket, reason, 'preserved', rejected, flush=True)


def resume_premise(folder, answer):
    """Join an audited question to the new owner answer in a fresh commission."""
    folder = Path(folder)
    last = audit(folder)['exchanges'][-1]
    def read(key):
        return json.loads((folder/'refs'/key).read_bytes())
    request, result = read(last['request']), read(last['reply'])
    if result['continuation'] != 'ask' or not answer.strip():
        raise ValueError('expected an audited owner question and a nonempty answer')
    return json.dumps(dict(premise=read(request['inputs']['premise']['sha256']),
                           prior=read(request['inputs']['previous']['sha256']),
                           ticket=last['ticket'], reply=last['reply'], question=result['value'],
                           owner_answer=answer), ensure_ascii=False)


def start(package, folder, premise, first, respond=exchange, *, consultation=None, lightboard=None):
    rail, modules = load_rail(package)
    if not premise.strip() or first not in (rail.JANUS, rail.HECATE, rail.DAEDALUS):
        raise ValueError('Supply a premise and an intake operation')
    strict = first == rail.DAEDALUS or consultation is not None
    authority = hashlib.sha256(premise.encode()).hexdigest()
    manifest = dict(commission='workshop', execution='workshop', authority=authority,
                    cards=['draft'], crossings=[])
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)

    def actor(code, frame):
        if frame['phase'] != 'execute' or code not in TASKS:
            raise RuntimeError('unbound Workshop request ' + code)
        selection = frame['read_instruction']()
        inputs = boundary.receive(frame) if strict else {
            k: frame['read_reference'](v) for k, v in frame['inputs'].items()}
        request = dict(ticket=frame['ticket'], operator=code, selection=selection,
                       inputs=inputs, task=TASKS[code], procedure=frame['procedure'],
                       rules=frame.get('standing_rules'), contract=frame.get('reply_contract'),
                       **worker_orders(frame))
        if consultation:
            request['task'] += (' Read-only Workshop construction consultation. Answer the bound question in value.finding. '
                                'Include required Patron fields and recommend a normal next operation. No authority to edit or release.')
        if transfer:
            request['task'] += ' Ada intervention. ' + transfer['reason']
            if transfer['target']==rail.DAEDALUS:
                request['task'] += (' Trace one cross-feature failure in the proposed draft. Include value.joined '
                                    '{input, path:[rule IDs touching each feature], expected, counterexample}. '
                                    'Use an actual competing outcome. Return to Janus or supply a comparison.')
        if code==rail.JANUS and any(x['operator']==rail.DAEDALUS and 'joined' in x['value'] for x in previous):
            request['task'] += (' Challenge the latest Daedalus trace. If obligations change, revisit Hecate and lower '
                                'the complete rule set and cases. To close include value.trace_ticket (Daedalus ticket), '
                                'resolution, joined with current rule IDs, and incorporate the example into draft.')
        def accept(answer):
            if (not isinstance(answer, dict) or answer.get('ticket') != frame['ticket']
                    or not answer.get('value') or not str(answer.get('why', '')).strip()
                    or answer.get('next') not in (*TASKS, *STOPS)):
                raise ValueError('missing result, reason, valid next operation or matching ticket')
            if code != rail.ARCH and isinstance(answer['value'], dict) and 'comparison' in answer['value']:
                if answer['next'] == 'ask':
                    raise ValueError('resolve the owner question before supplying a comparison')
                answer['next'] = rail.ARCH
            if code != rail.ARCH and strict:
                rail.validate(code, answer['value'], answer['next'], inputs['previous'])
                if answer['next'] == 'draft':
                    final=answer['value']
                    check_draft(final['draft'],final['coverage'])
                    if '~~~construction' in final['draft']:
                        typed_ports(package,construction(final['draft'],final['coverage']))
                if consultation and not str(answer['value'].get('finding') or '').strip():
                    raise ValueError('missing consultation finding')
                validate_transfer(answer['value'],transfer,code,rail,previous,answer['next'])
            if code == rail.DAEDALUS and isinstance(answer['value'], dict):
                value = answer['value']
                if 'worlds' in value:
                    tool = rail.utility(package, modules, 'daedalus', 'scripts/handshake.py')
                    value['collision'] = tool.collision(value['worlds'])
            extra = {}
            if consultation and answer['next']!=rail.ARCH:
                extra.update(recommendation=answer['next'],caller=consultation['ticket'])
                answer['next']='return'
            if strict and repeated_comparison(answer['value'], previous, rail.ARCH):
                extra['stall'] = 'unchanged blind comparison'
            return dict(**extra, ticket=answer['ticket'], actor=frame['recipient'], current=True, revision=frame['revision'],
                        consumed=True, output=frame['output'], value=answer['value'],
                        evidence=answer['why'], continuation=answer['next'])

        if code == 'archimedes.distinguish':
            comparison = inputs['previous'][-1]['value']['comparison']
            arch = rail.utility(package, modules, 'archimedes', 'archimedes.py')
            value, nxt, why = rail.distinguish(arch, comparison)
            answer = dict(ticket=frame['ticket'], value=value, why=why, next=nxt)
            return accept(answer)
        for attempt in range(3):
            try:
                return dispatch.lightboard_link.exchange(
                    'workshop.reply', request, lambda data: respond(folder, data), accept=accept)
            except ValueError as error:
                if respond is not exchange or attempt == 2 or not (folder/(frame['ticket']+'.reply.json')).exists():
                    raise
                reject_file(folder, frame['ticket'], attempt, str(error))

    routes = json.loads((dispatch.REF/'pantheon-rail.json').read_bytes())['workshop']
    actors = {k: actor for k in ('janus', 'triple-hecate', 'trismegistus', 'daedalus', 'archimedes')}
    if strict:
        actors['lovelace'] = lambda op, frame: boundary.checkpoint(op, frame)
    run = dispatch.bind(package, manifest, folder, actors,
                        tools=lambda *_: ['filesystem'], lightboard=lightboard)
    try:
        # Build pins remain immutable. Workshop uses the registered reciprocal revisions.
        for name in ('daedalus', 'janus', 'triple-hecate', 'archimedes'):
            run.entries[name] = str(Path(package)/modules[name]['entry'])
        run.book['operators'].update(routes)
        previous, needs, code = [], [], first
        coaching = None
        transfer = None
        interventions = 0
        while code not in STOPS and code!='return':
            i = len(previous) + 1
            address = f'Workshop/ROOT/{i:02}'
            node = dict(run.book['operators'][code], operator=code, address=address,
                        requires=needs, job='Workshop', scope='ROOT', position=i)
            run.local.ticket, run.local.address = None, address
            inputs = dict(premise=premise, previous=previous)
            patron = node['recipient']
            inputs['profile'] = modules[patron]['commit']
            inputs['rail'] = modules['specgen']['commit']
            if strict:
                inputs['required_fields'] = list(rail.FIELDS.get(code, ()))
            if code == rail.HECATE:
                # Legis cuts Hecate to charter and hard rules, so carry the reciprocal section too.
                text = Path(run.entries[patron]).read_text(encoding='utf8')
                inputs['handoff'] = text.split('## Interoperation', 1)[1].split('\n## ', 1)[0].strip()
            if code == 'daedalus.construct':
                inputs['doctrine'] = (Path(run.entries[patron]).parent/'references/doctrine.md').read_text(encoding='utf8')
            context = {}
            if strict:
                boundary = Boundary(code, patron, previous, rail)
                run.binding[code] = {'parallax_observer': boundary.observe}
                run.binding['ada.checkpoint'] = {'parallax': boundary.evidence}
                context = boundary.context()
            if transfer:
                inputs['ada_transfer']=transfer
            if coaching:
                inputs['coaching'] = coaching
                context['counterexample'] = coaching
            frame, result, review = run.perform(node, 'workshop', authority, context, inputs)
            if review.get('decision') != 'accept':
                run.record_step(frame, result, status='rejected')
                run.retire(frame, result, review['decision'])
                if (review['decision'] == 'repeat' and review.get('counterexample')
                        and result.get('stall') and not coaching):
                    run.retry(node, 'workshop')
                    coaching = review
                    continue
                raise RuntimeError('unsettled Workshop step ' + address + ': ' + str(review.get('evidence')))
            coaching = None
            run.accept(frame, result)
            run.record_step(frame, result)
            run.retire(frame, result, 'workshop')
            previous.append(dict(operator=code, ticket=frame['ticket'], value=result['value'],
                                 why=result['evidence']))
            needs, code = [address], result['continuation']
            transfer = review.get('redirect')
            if transfer:
                interventions += 1
                if interventions > 4:
                    raise RuntimeError('unresolved Ada handoffs; preserve commission for owner review')
                row=next(x for x in reversed(run.state['ledger']) if x['ticket']==frame['ticket'] and x['phase']=='review')
                transfer=dict(transfer,receipt=row['ada_receipt'])
                code=transfer['target']
        report = audit(folder)
        if consultation:
            if code!='return':
                raise RuntimeError('unsettled consultation')
            return dict(caller=consultation['ticket'],steps=previous,recommendation=result['recommendation'],
                        audit=report['last_line_sha256'])
        if strict and code == 'draft':
            (folder/'draft.md').write_bytes(previous[-1]['value']['draft'].encode('utf8'))
        print(json.dumps(dict(workshop=code, last=previous[-1], build=False,
                              audit=report), ensure_ascii=True))
    finally:
        if run.lightboard and lightboard is None:
            run.lightboard.close()


if __name__ == '__main__':
    if sys.argv[1:2]==['build']:
        sys.path.insert(0,str(ROOT/'recovery'))
        from construction_runtime import launch
        launch(compose,sys.argv[2:])
        sys.exit(0)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('premise', type=Path)
    parser.add_argument('session', type=Path)
    parser.add_argument('--answer-to', type=Path, help='prior audited ask session, premise file now contains the owner answer')
    parser.add_argument('--package', type=Path)
    parser.add_argument('--first', choices=['daedalus.construct', 'janus.compare', 'hecate.sentences'], default='daedalus.construct')
    parser.add_argument('--luna', action='store_true', help='Use a fresh Luna turn for each Workshop request')
    args = parser.parse_args()
    text = args.premise.read_text(encoding='utf-8-sig')
    if args.answer_to:
        text = resume_premise(args.answer_to, text)
    start(package_at(args.package), args.session, text, args.first, luna_exchange if args.luna else exchange)
