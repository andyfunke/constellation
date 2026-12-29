"""SpecGen Workshop. Host transport for registered, pre-build Horus steps."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

import dispatch
from audit_session import audit

ROOT = Path(__file__).resolve().parents[3]
TASKS = {
    'janus.compare': 'Keep shared duties. Return rivals and a concrete observation that separates them.',
    'hecate.sentences': 'Return sentences with given, action and expected effect, exclusions and remaining gaps.',
    'megistus.rules': 'Return draft rules keyed to those sentences. Identify what cannot become a rule.',
    'megistus.cases': 'Return positive, adverse and invariant examples for each draft rule.'
}
STOPS = ('ask', 'draft')


def package_at(path):
    if path:
        return Path(path).resolve()
    pkg = ROOT / 'runs/package'
    if not pkg.exists():
        sys.path.insert(0, str(ROOT / 'recovery'))
        from materialize import materialize
        materialize()
    return pkg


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


def start(package, folder, premise, first, respond=exchange, *, lightboard=None):
    if not premise.strip() or first not in ('janus.compare', 'hecate.sentences'):
        raise ValueError('Supply a premise and an intake operation')
    authority = hashlib.sha256(premise.encode()).hexdigest()
    manifest = dict(commission='workshop', execution='workshop', authority=authority,
                    cards=['draft'], crossings=[])
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=False)

    def actor(code, frame):
        if frame['phase'] != 'execute' or code not in TASKS:
            raise RuntimeError('unbound Workshop request ' + code)
        selection = frame['read_instruction']()
        inputs = {k: frame['read_reference'](v) for k, v in frame['inputs'].items()}
        request = dict(ticket=frame['ticket'], operator=code, selection=selection,
                       inputs=inputs, task=TASKS[code], procedure=frame['procedure'],
                       rules=frame.get('standing_rules'), contract=frame.get('reply_contract'))
        def accept(answer):
            if (not isinstance(answer, dict) or answer.get('ticket') != frame['ticket']
                    or not answer.get('value') or not str(answer.get('why', '')).strip()
                    or answer.get('next') not in (*TASKS, *STOPS)):
                raise ValueError('missing result, reason, valid next operation or matching ticket')
            return dict(ticket=answer['ticket'], actor=frame['recipient'], current=True, revision=frame['revision'],
                        consumed=True, output=frame['output'], value=answer['value'],
                        evidence=answer['why'], continuation=answer['next'])

        return dispatch.lightboard_link.exchange("workshop.reply", request,
                                                 lambda data: respond(folder, data), accept=accept)

    run = dispatch.bind(package, manifest, folder,
                        {k: actor for k in ('janus', 'triple-hecate', 'trismegistus')},
                        tools=lambda *_: ['filesystem'], lightboard=lightboard)
    try:
        previous, needs, code = [], [], first
        while code not in STOPS:
            i = len(previous) + 1
            address = f'Workshop/ROOT/{i:02}'
            node = dict(run.book['operators'][code], operator=code, address=address,
                        requires=needs, job='Workshop', scope='ROOT', position=i)
            run.local.ticket, run.local.address = None, address
            frame, result, review = run.perform(node, 'workshop', authority, {},
                                                 dict(premise=premise, previous=previous))
            if review.get('decision') != 'accept':
                raise RuntimeError('unsettled Workshop step ' + address)
            run.accept(frame, result)
            run.record_step(frame, result)
            run.retire(frame, result, 'workshop')
            previous.append(dict(operator=code, ticket=frame['ticket'], value=result['value'],
                                 why=result['evidence']))
            needs, code = [address], result['continuation']
        print(json.dumps(dict(workshop=code, last=previous[-1], build=False,
                              audit=audit(folder)), ensure_ascii=True))
    finally:
        if run.lightboard and lightboard is None:
            run.lightboard.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('premise', type=Path)
    parser.add_argument('session', type=Path)
    parser.add_argument('--package', type=Path)
    parser.add_argument('--first', choices=list(TASKS)[:2], default='janus.compare')
    parser.add_argument('--luna', action='store_true', help='Use a fresh Luna turn for each Workshop request')
    args = parser.parse_args()
    start(package_at(args.package), args.session, args.premise.read_text(encoding='utf-8-sig'), args.first, luna_exchange if args.luna else exchange)
