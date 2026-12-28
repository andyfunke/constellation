"""SpecGen Workshop. Host transport for registered, pre-build Horus steps."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from types import SimpleNamespace

import dispatch
from workshop_ada import Boundary, repeated_comparison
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
    'janus.compare': 'Keep shared duties. Return rivals and a concrete observation that separates them.',
    'hecate.sentences': 'Return sentences with given, action and expected effect, exclusions and remaining gaps. Supply nonempty preserve and residual explanations even when no gaps remain.',
    'megistus.rules': 'Return draft rules keyed to those sentences. Identify what cannot become a rule.',
    'daedalus.construct': 'Attempt direct A to Z. Return available, required, recipient, path and challenge. Preserve owner authority. Supply worlds for an exact collision check when available.',
    'megistus.cases': 'Return positive, adverse and invariant examples for each draft rule.',
    'archimedes.distinguish': 'Compute finite distinctions from the prior comparison.'
}
STOPS = ('ask', 'draft')


def package_at(path):
    if path:
        return Path(path).resolve()
    pkg = ROOT / 'runs/package'
    if not (pkg/'references/patrons/specgen/specgen.py').exists():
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


def start(package, folder, premise, first, respond=exchange):
    rail, modules = load_rail(package)
    if not premise.strip() or first not in (rail.JANUS, rail.HECATE, rail.DAEDALUS):
        raise ValueError('Supply a premise and an intake operation')
    strict = first == rail.DAEDALUS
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
                       rules=frame.get('standing_rules'), contract=frame.get('reply_contract'))
        if code == 'archimedes.distinguish':
            comparison = inputs['previous'][-1]['value']['comparison']
            arch = rail.utility(package, modules, 'archimedes', 'archimedes.py')
            value, nxt, why = rail.distinguish(arch, comparison)
            answer = dict(ticket=frame['ticket'], value=value, why=why, next=nxt)
        else:
            answer = respond(folder, request)
        for attempt in range(3):
            try:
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
                break
            except ValueError as error:
                if respond is not exchange or code == rail.ARCH or attempt == 2:
                    raise
                # The actor has not returned yet. Preserve rejected input under the live ticket.
                reject_file(folder, frame['ticket'], attempt, str(error))
                answer = respond(folder, request)
        if code == rail.DAEDALUS and isinstance(answer['value'], dict):
            value = answer['value']
            if 'worlds' in value:
                tool = rail.utility(package, modules, 'daedalus', 'scripts/handshake.py')
                value['collision'] = tool.collision(value['worlds'])
        extra = {}
        if strict and repeated_comparison(answer['value'], previous, rail.ARCH):
            extra['stall'] = 'unchanged blind comparison'
        return dict(**extra, ticket=answer['ticket'], actor=frame['recipient'], current=True, revision=frame['revision'],
                    consumed=True, output=frame['output'], value=answer['value'],
                    evidence=answer['why'], continuation=answer['next'])

    routes = json.loads((dispatch.REF/'pantheon-rail.json').read_bytes())['workshop']
    actors = {k: actor for k in ('janus', 'triple-hecate', 'trismegistus', 'daedalus', 'archimedes')}
    if strict:
        actors['lovelace'] = lambda op, frame: boundary.checkpoint(op, frame)
    run = dispatch.bind(package, manifest, folder, actors,
                        tools=lambda *_: ['filesystem'])
    # Build pins remain immutable. Workshop uses the registered reciprocal revisions.
    for name in ('daedalus', 'janus', 'triple-hecate', 'archimedes'):
        run.entries[name] = str(Path(package)/modules[name]['entry'])
    run.book['operators'].update(routes)
    previous, needs, code = [], [], first
    coaching = None
    while code not in STOPS:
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
    report = audit(folder)
    if strict and code == 'draft':
        (folder/'draft.md').write_bytes(previous[-1]['value']['draft'].encode('utf8'))
    print(json.dumps(dict(workshop=code, last=previous[-1], build=False,
                          audit=report), ensure_ascii=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('premise', type=Path)
    parser.add_argument('session', type=Path)
    parser.add_argument('--answer-to', type=Path, help='prior audited ask session, premise file now contains the owner answer')
    parser.add_argument('--package', type=Path)
    parser.add_argument('--first', choices=['daedalus.construct', 'janus.compare', 'hecate.sentences'], default='daedalus.construct')
    args = parser.parse_args()
    text = args.premise.read_text(encoding='utf-8-sig')
    if args.answer_to:
        text = resume_premise(args.answer_to, text)
    start(package_at(args.package), args.session, text, args.first)
