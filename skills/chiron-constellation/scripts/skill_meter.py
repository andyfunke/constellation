"""Capability census. Keep binding observations, returned traces and actor reports separate."""
from collections import Counter
import csv
import json
from contextlib import contextmanager
import sys
from pathlib import Path

with Path(__file__).with_name('capabilities.csv').open(encoding='utf8', newline='') as source:
    catalog = {row['id']: (row['owner'], row['surface'], row['operation'])
               for row in csv.DictReader(source)}
names = {v: k for k, v in catalog.items()}
moves = {op.split()[0].lower(): op for owner, kind, op in catalog.values() if kind == 'Janus spell'}
registered = {op: owner for owner, kind, op in catalog.values() if kind == 'Registered'}


def function_map():
    mapping = {}
    for key, (owner, surface, operation) in catalog.items():
        if surface in ('Janus contract', 'Player API', 'Parallax', 'Atlas native'):
            name = operation.split('(')[0]
            if name.startswith(owner + '.'):
                name = name[len(owner)+1:]
            mapping[owner, name] = key
    return mapping


functions = function_map()


@contextmanager
def calls(counts):
    """Thread-local Python call entries only. Never replace an existing profiler."""
    if sys.getprofile() is not None:
        yield
        return

    def observe(frame, event, arg):
        if event != 'call' or not hasattr(frame.f_code, 'co_qualname'):
            return
        code = frame.f_code
        filename = code.co_filename.replace('\\', '/')
        if filename.startswith('janus/'):
            owner = 'janus'
        elif filename.endswith('/parallax.py'):
            owner = 'lovelace'
        elif '/patrons/' in filename:
            owner = filename.split('/patrons/')[-1].split('/')[0]
        else:
            return
        key = functions.get((owner, code.co_qualname))
        if key:
            counts[key] = counts.get(key, 0) + 1

    sys.setprofile(observe)
    try:
        yield
    finally:
        if sys.getprofile() is observe:
            sys.setprofile(None)


def record(span, actor, event):
    """One numbered occurrence per actor observation, never copy opaque payload fields."""
    if isinstance(event, dict):
        seq, key, outcome = (event.get(k) for k in ('seq', 'id', 'outcome'))
        rows = span.get('skills', [])
        duration = event.get('duration_ns')
        if (type(seq) is int and 0 <= seq < 2**63 and len(rows) < 4096
                and (not rows or seq > rows[-1]['seq'])
                and isinstance(key, str) and key in catalog and catalog[key][0] == actor
                and outcome in ('started', 'returned', 'failed', 'held', 'consumed', 'invalidated')
                and (duration is None or type(duration) is int and 0 <= duration < 2**63)):
            span.setdefault('skills', []).append(dict(seq=seq, id=key, outcome=outcome, duration_ns=duration))
            return
    span['skill_rejected'] = span.get('skill_rejected', 0) + 1


def spells(value):
    trace = value.get('trace') if isinstance(value, dict) else None
    if not isinstance(trace, list) or not 1 <= len(trace) <= 64:
        return []
    result = []
    for i, item in enumerate(trace):
        if not isinstance(item, dict) or set(item) != {'move', 'operands', 'cut', 'value'}:
            return []
        op, args = item['move'], item['operands']
        if (not isinstance(op, str) or op not in moves or not isinstance(args, list)
                or len(args) != len(moves[op].split()) - 1
                or not all(isinstance(a, str) for a in args)
                or not isinstance(item['cut'], str) or op == 'bloom' and i != len(trace)-1):
            return []
        result.append(moves[op])
    return result


def project(ledger, replies, resolve, gaps):
    operators = {r['ticket']:r.get('operator') for r in ledger if r.get('phase') == 'execute'}
    methods = Counter()
    journals = []
    bindings, events, reviews, rejected = Counter(), Counter(), [], 0
    reported, traces, sizes, seen = [], [], [], set()
    for row in ledger:
        methods.update({k:n for k,n in row.get('review_calls', {}).items()
                        if k in catalog and type(n) is int and n > 0})
        ticket, op, phase = (row.get(k) for k in ('ticket', 'operator', 'phase'))
        for span in row.get('observations', []):
            if span.get('id') and span['id'] in seen:
                gaps.append('duplicate skill observation')
                continue
            seen.add(span.get('id'))
            bindings[op or 'unknown'] += 1
            methods.update({key:n for key,n in span.get('method_calls', {}).items()
                            if key in catalog and type(n) is int and n > 0})
            clean = {}
            for event in span.get('skills', []):
                record(clean, row.get('actor'), event)
            rejected += clean.get('skill_rejected', 0) + span.get('skill_rejected', 0)
            for event in clean.get('skills', []):
                owner, surface, operation = catalog[event['id']]
                reported.append(dict(event, ticket=ticket, phase=phase, span=span.get('id'),
                                     owner=owner, surface=surface, operation=operation))
        if phase == 'execute' and row.get('execution'):
            journal = resolve(row['execution'])
            actions = []
            journals.append(dict(ticket=ticket, operator=op, events=actions))
            for item in journal.get('events', []):
                action = item.get('action') if isinstance(item, dict) else item
                if (action not in ('send', 'start', 'finish', 'ack', 'seal', 'invalidate')
                        or isinstance(item, dict) and item.get('epoch') != ticket):
                    gaps.append('invalid Parallax event')
                    continue
                actions.append(action)
                events[action] += 1
        if phase == 'review' and row.get('parallax'):
            data = resolve(row['parallax'].get('reference'))
            if data.get('ticket') == ticket and isinstance(data.get('result'), dict):
                result = data['result']
                reviews.append(dict(ticket=ticket, operator=operators.get(ticket),
                                    **{k: result.get(k) for k in ('causal', 'trajectory', 'verdict')}))
            else:
                gaps.append('unmatched Parallax review')
    units = Counter()
    for ticket, op, ref in replies:
        reply = resolve(ref)
        if reply.get('ticket') != ticket:
            gaps.append('unmatched skill reply')
            continue
        value = reply.get('value')
        if value is None:
            continue
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(',', ':'))
        sizes.append(dict(ticket=ticket, operator=op, characters=len(text),
                          bytes=len(text.encode('utf8', 'replace')), lines=len(text.splitlines())))
        if not isinstance(value, dict):
            continue
        if op == 'janus.compare' and 'trace' in value:
            steps = spells(value)
            if not steps:
                gaps.append('unrecognized Janus trace')
            else:
                traces.append(dict(ticket=ticket, moves=steps))
        field = {'hecate.sentences':'sentences', 'megistus.rules':'rules', 'megistus.cases':'cases'}.get(op)
        if field and isinstance(value.get(field), (list, dict)):
            units[field] += len(value[field])
            if field == 'cases' and isinstance(value[field], dict):
                units['examples'] += sum(len(v) for v in value[field].values() if isinstance(v, list))
    evidence = {key: {} for key in catalog}

    def count(owner, surface, operation, source, n=1):
        key = names.get((owner, surface, operation))
        if key:
            evidence[key][source] = evidence[key].get(source, 0) + n

    for op, n in bindings.items():
        count(registered.get(op), 'Registered', op, 'binding', n)
    for trace in traces:
        for move in trace['moves']:
            count('janus', 'Janus spell', move, 'reply_trace')
    for entry in journals:
        for action in entry['events']:
            count('lovelace', 'Parallax event', f"{entry['operator']} / {action}", 'journal')
    for review in reviews:
        if isinstance(review['trajectory'], str):
            count('lovelace', 'Parallax trajectory', review['trajectory'], 'review')
    for event in reported:
        count(event['owner'], event['surface'], event['operation'], 'actor_'+event['outcome'])
    for key, n in methods.items():
        evidence[key]['python_entry'] = n
    return dict(catalog_size=len(catalog), binding_calls=bindings,
                by_id={k:v or None for k,v in evidence.items()},
                unregistered_bindings=sorted(set(bindings)-registered.keys()),
                actor_events=reported, rejected_events=rejected,
                actor_counts=Counter(e['id'] for e in reported),
                janus=dict(traces=traces, spells=Counter(m for t in traces for m in t['moves'])),
                python_calls=[dict(id=k, owner=catalog[k][0], operation=catalog[k][2], calls=n)
                              for k,n in sorted(methods.items())],
                parallax=dict(events=events, journals=journals, reviews=reviews), outputs=sizes, units=units,
                coverage='Observed only. Missing inner events are unknown. Sources may overlap.')
