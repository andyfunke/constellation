"""Read native evidence without starting or resuming a job."""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path


def check(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def credit_class(result):
    """Credit only a step Parallax saw and judged better than HOLD."""
    if result['verdict'] == 'FAIL':
        return 'failed'
    if result['causal'] != 'PASS':
        return 'unseen'
    return 'not_measured' if result['verdict'] == 'HOLD' else 'credited'


def case_list_matches(reply, stored, previous=None):
    """A stored case list is its reply, or the previous attempt's list with the turned-back sentences swapped in."""
    if reply == stored:
        return True
    if previous is None:
        return False

    def sentences(tree):
        found = Counter()

        def walk(node):
            if node.get('children'):
                for child in node['children']:
                    walk(child)
            else:
                found[json.dumps({k: v for k, v in node.items() if k != 'number'}, sort_keys=True)] += 1
        walk(tree)
        return found
    old, new, kept = sentences(previous), sentences(reply), sentences(stored)
    return kept - old == new and sum((old - kept).values()) == sum(new.values())


def healed_report(step, steps, node):
    """The ticket that settled a red full report. Horus sends a red one to healing before any review."""
    entry = node(step)
    place, _, attempt = entry['step'].rpartition('#')
    check(step['operator'] == 'horus.run_suite' and entry['status'] == 'failed',
          'missing review ' + step['ticket'])
    for other in steps:
        later = node(other)
        where, _, number = later['step'].rpartition('#')
        if where == place and int(number) > int(attempt) and later['status'] == 'settled':
            return other['ticket']
    raise ValueError('unhealed report ' + step['ticket'])


def audit(folder):
    folder = Path(folder)
    run = json.loads((folder / 'run.json').read_bytes())

    if 'chiron_actions' in run or 'suspended' in run:
        raise ValueError('Use the originating audit reader in recovery/history for this session')

    def read(key, directory='refs'):
        check(isinstance(key, str) and re.fullmatch('[0-9a-f]{64}', key), 'invalid reference')
        data = (folder / directory / key).read_bytes()
        payload = data if directory == 'refs' else json.dumps(
            {'text': data.decode()}, ensure_ascii=False, separators=(',', ':')).encode()
        check(sha(payload) == key, 'changed reference ' + key)
        return json.loads(data)

    trees = {}

    def own_case_list(address, outs):
        """The stored list one Hecate attempt produced, found by the hash its AST node records."""
        if not trees:
            for path in (folder / 'refs').iterdir():
                try:
                    data = json.loads(path.read_bytes())
                except ValueError:
                    continue
                if isinstance(data, dict) and set(data) == {'tree'}:
                    trees[path.name] = data['tree']
        found = [(dict(address=address + '/cases', sha256=name), tree) for name, tree in trees.items()
                 if any(o.endswith('@' + sha(json.dumps(dict(address=address + '/cases', sha256=name),
                                                        sort_keys=True).encode())) for o in outs)]
        check(len(found) == 1, 'changed case source')
        return found[0]

    lists, finals = {}, {}
    rows, previous = [], None
    for line in (folder / 'receipts/records.jsonl').read_bytes().splitlines():
        item = json.loads(line)
        raw = json.dumps(item['record'], ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
        check(item['prev'] == previous and sha(raw) == item['key'], 'broken receipt chain')
        previous = sha(line)
        rows.append(item['record'])
    check(rows, 'no native receipts')
    steps, interrupted = [], []
    construction = run['identity']['commission'] != 'workshop'
    def location(o):
        return f"{o['run']}/{o['address']}#{o['attempt']}"

    for r in rows:
        occ, ran = r['occurrence'], r.get('ran', {})
        if ran.get('mode') not in ('worker', 'script') or occ['phase'] != 'execute' or not occ.get('ticket'):
            continue
        ticket = occ['ticket']
        if ran['mode'] == 'script' and not r['refs']['request'] and not r['refs']['reply']:
            continue
        group = [v for v in rows if v['exchange'] == r['exchange']]
        key = location(occ)
        if construction and key not in run['ast'] and occ['operator'] in ('megistus.gates', 'examiner.independent', 'horus.deliver'):
            retry = next((x['occurrence'] for x in rows if x.get('ran', {}).get('mode') == 'worker'
                          and all(x['occurrence'][k] == occ[k] for k in ('address','scope','run','operator','revision','phase'))
                          and x['occurrence']['attempt'] > occ['attempt']
                          and location(x['occurrence']) in run['ast']), None)
            check(retry and run['complete'] and not any(h[2] == ticket for h in run['history']),
                  'unresolved interruption ' + ticket)
            interrupted.append(dict(ticket=ticket, retry=retry['ticket'], outcome=ran['outcome'], reason=r['reason']))
            if ran['outcome'] == 'crashed':
                check(r['verdict'] == 'FAIL', 'unconfirmed crash')
                continue
            if occ['operator'] == 'horus.deliver':      # the release check held it, so nothing was delivered
                check(ran['outcome'] == 'held_before_send' and ran['ran'] is False and r['verdict'] == 'HOLD'
                      and not r['refs']['reply'], 'unconfirmed delivery ' + ticket)
                continue
        marks = [v['verdict'] for v in group if v['name'] == 'R.readonce']
        check(marks == ['PASS'] and ran['outcome'] == 'returned', 'unconfirmed read or return ' + ticket)
        request, reply = (read(r['refs'][k]) for k in ['request', 'reply'])
        check(request['ticket'] == reply['ticket'] == ticket and reply['consumed'] is True
              and request['operator'] == occ['operator'] and reply['revision'] == occ['revision']
              and request['output'] == reply['output'], 'mismatched exchange ' + ticket)
        if interrupted and ticket == interrupted[-1]['ticket']:
            continue
        node = run['ast'][key]
        entry = read(node.split('@')[1], 'ast/objects')
        check(entry['op'] == occ['operator'] and entry['step'] == key, 'mismatched AST node')
        value = sha(json.dumps(reply['value'], sort_keys=True).encode())
        if occ['operator'] == 'hecate.enumerate' and construction and isinstance(reply['value'], str):
            final = run['case_lists'][occ['scope']]
            check(final['address'] == occ['address'] + '/cases', 'wrong case address')
            ref, tree = own_case_list(occ['address'], entry['out'])
            raw = reply['value']
            if raw == ticket + '-tree' and re.fullmatch('[a-f0-9]{32}', ticket):
                source = folder / 'records' / raw
            else:
                suffix = 'mechanical/' + occ['scope'].replace(':','-') + '/cases.json'
                check(raw.endswith('/' + suffix) and '..' not in suffix and re.fullmatch('[A-Za-z0-9_:-]+', occ['scope']), 'unknown case source')
                source = folder / suffix
            check(source.resolve().is_relative_to(folder.resolve()), 'changed case source')
            previous_list = lists.get((occ['scope'], occ['address']))
            check(case_list_matches(json.loads(source.read_bytes()), tree, previous_list), 'changed case source')
            lists[occ['scope'], occ['address']] = tree
            finals[occ['scope']] = ref['sha256'] == final['sha256']
            value = sha(json.dumps(ref, sort_keys=True).encode())
        check(any(ref.endswith('@' + value) for ref in entry['out']), 'wrong AST output')
        steps.append(dict(ticket=ticket, operator=occ['operator'], request=r['refs']['request'],
                          reply=r['refs']['reply'], node=node))
    expected = [row['ticket'] for row in run['ledger'] if row['phase'] == 'execute']
    check(steps and Counter(expected) == Counter(s['ticket'] for s in steps + interrupted),
          'missing worker execution or unmatched execute ticket')
    check(all(any(x['ticket']==i['retry'] for x in steps) for i in interrupted),'missing settled retry')
    check(not run['active'], 'active tickets remain')
    check(all(finals.values()), 'changed case source')
    credit = Counter()
    if construction and ('ada_windows' in run or any(
            x['name']=='observer.complete' and x['verdict']=='PASS' for x in rows)
            and (folder/'proofs.json').exists()):
        index = {(x['ticket'],x['phase']):x for x in run['ledger']}
        for step in steps:
            t = step['ticket']
            executed = index[t,'execute']
            decided = index.get((t,'review'),executed)
            if 'ada_receipt' not in decided:
                step.update(decision='to healing',
                            retry=healed_report(step, steps, lambda s: read(s['node'].split('@')[1], 'ast/objects')))
                credit['unseen'] += 1
                continue
            ada = read(decided['ada_receipt']['sha256'])
            disposition = read(ada['disposition']['sha256'])
            advice = decided['parallax']
            cast = read(advice['reference']['sha256'])
            journal = read(executed['execution']['sha256'])
            # Credit is withheld where nothing was measured: Parallax must have seen the step and said more than HOLD.
            credit[credit_class(cast['result'])] += 1
            packet = cast['evidence']
            req, reply = read(step['request']), read(step['reply'])
            check(ada['occurrence']['ticket']==disposition['ticket']==cast['ticket']==packet['ticket']==t
                  and cast['execution']==executed['execution'] and ada['parallax']==advice
                  and cast['revision']==packet['revision']==req['revision']
                  and cast['result']['causal']==advice['causal']=='PASS'
                  and cast['result']['verdict']==advice['verdict']
                  and cast['result']['trajectory']==advice['trajectory']
                  and packet['operator']==step['operator'],'unbound governor receipt')
            locator = packet['receipts'][0]['locator']
            effect = read(locator)
            events = journal['events']
            check([e.get('action') if isinstance(e,dict) else e for e in events]
                  == ['send','start','finish','ack','seal']
                  and all(e['epoch']==t and e['ticket']==packet['root'] and e['revision']==req['revision']
                          for e in events[:-1])
                  and events[2]['evidence']==locator and events[2]['passed'] is True
                  and effect['ticket']==t and effect['revision']==req['revision']
                  and effect['value']==reply['value'] and effect['operator']==step['operator']
                  and effect['measurement']['history']==packet['history'],'changed governor effect')
            value=reply['value']
            if isinstance(value,dict) and 'recovery' in value and step['operator'].startswith('megistus.'):
                recovery=read(value['recovery']['sha256'])
                frame=recovery['frame']
                binding=recovery['decision']['binding']
                ret=recovery['returned']
                ack=recovery['read']
                def key(obj):
                    return sha(json.dumps(obj,sort_keys=True,separators=(',',':')).encode())
                check(frame['occurrence']==t==ack['occurrence'] and frame['caller']==req['address']==ack['caller']
                      and frame['authority_revision']==req['revision'] and frame['run']==req['run']
                      and frame['epoch']==req['job'] and frame['attempt']==req['attempt']
                      and recovery['operator']==step['operator'] and ack['scope']==req['scope']
                      and frame['evidence_revision']==key([recovery['before'],recovery['stall']])
                      and binding==ret['binding'] and all(frame[k]==v for k,v in binding.items())
                      and key(recovery['decision'])==ret['program']==recovery['program'],'changed recovery binding')
                check(set(binding)==set('run epoch node caller occurrence attempt authority_revision evidence_revision'.split()),
                      'incomplete recovery identity')
                for phase in ('deciding','selected','claimed','returned'):
                    mark=json.loads((folder/'records'/(t+'-cc-'+phase)).read_bytes())
                    snapshot=read(mark['sha256'])
                    check(snapshot['frame']==frame and all(recovery[k]==v for k,v in snapshot.items()),'changed claim')
                if step['operator']=='megistus.gates':
                    manifest=json.loads((folder/'manifest.json').read_bytes())
                    check(ack['matrix']=={x['id']:[x['from'],x['to']] for x in manifest['crossings']}
                          and set(ret['edges'])==set(ack['matrix']) and all(x['root_tests']>0 for x in ret['edges'].values()),
                          'unbound wire recovery')
                else:
                    check(value['files']==ret['files'] and len(value['files'])==len(ack['files'])
                          and all((folder/p).resolve().is_relative_to(folder.resolve())
                                  and sha((folder/p).read_bytes())==ack['files'][p] for p in value['files']),
                          'changed recovery consumer')
                step['recovery']=value['recovery']['sha256']
            child = disposition.get('value',{}).get('counsel',{}).get('consultation') if isinstance(disposition.get('value'),dict) else None
            if child:
                check(re.fullmatch('[0-9a-f]{32}',t),'invalid caller')
                directory=folder/'consultations'/t
                check(directory.resolve().is_relative_to(folder.resolve()),'invalid consultation path')
                sub=audit(directory)
                def subread(key):
                    check(re.fullmatch('[0-9a-f]{64}',key),'invalid child reference')
                    raw=(directory/'refs'/key).read_bytes()
                    check(sha(raw)==key,'changed child ref')
                    return json.loads(raw)
                first=subread(sub['exchanges'][0]['request'])
                origin=json.loads(subread(first['inputs']['premise']['sha256']))
                check(origin['ticket']==child['caller']==t and origin['revision']==req['revision']
                      and origin['target']==first['operator'] and origin['operator']==req['operator']
                      and sub['last_line_sha256']==child['audit'],'wrong consultation caller')
                actual=[]
                for event in sub['exchanges']:
                    answer=subread(event['reply'])
                    actual.append(dict(ticket=event['ticket'],operator=event['operator'],value=answer['value'],why=answer['evidence']))
                check(child['steps']==actual and child['recommendation']==answer['recommendation']
                      and disposition['value']['counsel']['consumed_ticket']==answer['ticket'],'wrong consumed return')
                step['consultation']=answer['ticket']
            step.update(ada=decided['ada_receipt']['sha256'],parallax=advice['reference']['sha256'],
                        decision=disposition['decision'],trajectory=advice['trajectory'])
    if run['identity']['commission'] == 'workshop':
        prior, coaching, transfer = [], None, None
        reviews = {r['ticket']: r for r in run['ledger'] if r['phase'] == 'review'}
        executions = {r['ticket']: r for r in run['ledger'] if r['phase'] == 'execute'}
        for step in steps:
            req, ans = read(step['request']), read(step['reply'])
            premise = read(req['inputs']['premise']['sha256'])
            check(sha(premise.encode()) == run['identity']['authority'], 'premise changed')
            check(read(req['inputs']['previous']['sha256']) == prior, 'broken continuation')
            if prior:
                check(continuation == step['operator'], 'wrong next recipient')
            if transfer:
                check(read(req['inputs']['ada_transfer']['sha256']) == transfer and
                      transfer['target']==step['operator'] and transfer['caller']==prior[-1]['ticket'],
                      'unbound intervention')
                step['from_ada']=transfer['caller']
            else:
                check('ada_transfer' not in req['inputs'],'unexpected intervention')
            if coaching:
                check(read(req['inputs']['coaching']['sha256']) == coaching, 'missing Ada counterexample')
            else:
                check('coaching' not in req['inputs'], 'unexpected Ada counterexample')
            coaching = None
            row = reviews.get(step['ticket'])
            execution = executions[step['ticket']]
            if execution.get('execution'):
                advice = (row or execution)['parallax']
                cast = read(advice['reference']['sha256'])
                journal = read(execution['execution']['sha256'])
                proof = cast['evidence']
                check(cast['execution'] == execution['execution']
                      and cast['ticket'] == step['ticket'] == proof['ticket']
                      and cast['revision'] == req['revision'] == proof['revision']
                      and proof['operator'] == step['operator']
                      and cast['result']['causal'] == advice['causal'] == 'PASS'
                      and cast['result']['verdict'] == advice['verdict'], 'mismatched Ada cast')
                locator = req['inputs']['previous']['sha256']
                check(len(proof['receipts']) == 1 and proof['receipts'][0]['locator'] == locator
                      and any(isinstance(e, dict) and e.get('action') == 'finish'
                              and e.get('evidence') == locator and e.get('passed') is True
                              for e in journal['events']), 'unjoined Workshop observation')
                step['parallax'] = advice['reference']['sha256']
            if row and row.get('ada_receipt'):
                receipt = read(row['ada_receipt']['sha256'])
                decision = read(receipt['disposition']['sha256'])
                check(decision['ticket'] == step['ticket'] == receipt['occurrence']['ticket'],
                      'wrong Ada ticket')
                check(read(receipt['effect']['sha256']) == ans and receipt['parallax'] == row['parallax'],
                      'unbound Ada decision')
                step['ada'] = row['ada_receipt']['sha256']
                if decision['decision'] == 'repeat':
                    check(decision.get('counterexample') and ans.get('stall'), 'unexplained repeat')
                    coaching = decision
                    continuation = step['operator']
                    continue
                check(decision['decision'] == 'accept', 'unsettled review')
            transfer=None
            continuation = ans['continuation']
            if row and row.get('ada_receipt') and decision.get('redirect'):
                transfer=dict(decision['redirect'],receipt=row['ada_receipt'])
                check(transfer['proposed']==continuation and transfer['caller']==step['ticket'],
                      'changed proposed route')
                continuation=transfer['target']
                step['redirect']=transfer
            if continuation=='return':
                check(json.loads(premise)['ticket']==ans['caller'] and ans['recommendation'],
                      'unbound consultation')
            prior.append(dict(operator=step['operator'], ticket=step['ticket'],
                              value=ans['value'], why=ans['evidence']))
        check(continuation in ('ask', 'draft','return') and transfer is None, 'unfinished Workshop')
        draft = folder/'draft.md'
        if draft.exists():
            check(continuation == 'draft' and isinstance(ans['value'], dict)
                  and isinstance(ans['value'].get('draft'), str)
                  and draft.read_bytes() == ans['value']['draft'].encode('utf8'),
                  'draft differs from accepted return')
    gaps = Counter(x['name'] for x in rows if x['verdict'] != 'PASS')
    return dict(exchanges=steps, interrupted=interrupted, contracts=dict(Counter(x['verdict'] for x in rows)), unresolved=dict(gaps),
                last_line_sha256=previous, credit=dict(credit), scope='worker and script exchanges only, no release judgment')


if __name__ == '__main__':
    try:
        print(json.dumps(audit(sys.argv[1]), indent=2))
    except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        sys.exit('HOLD: ' + str(exc))
