"""Lovelace boundary adapter. Horus owns the journal, Parallax cast and decision receipts."""
import json


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def repeated_comparison(value, previous, arch):
    """Same finite question and observations after a blind pair cannot change the answer."""
    if not isinstance(value, dict) or 'comparison' not in value:
        return None
    for previous_input, result in zip(previous, previous[1:]):
        if (result['operator'] == arch and result['value']['blind_pairs']
                and canonical(previous_input['value']['comparison']) == canonical(value['comparison'])):
            return result['ticket']
    return None


class Boundary:
    """One synchronous Workshop step. Observe delivery to the adapter, never infer model reasoning."""

    def __init__(self, code, recipient, previous, rail):
        self.code, self.recipient, self.previous, self.rail = code, recipient, previous, rail
        self.prior = canonical(previous)
        self.events = []
        self.receipt = None
        self.trigger = None
        if code == rail.ARCH:
            self.trigger = 'separate finite rivals or return a blind pair'
        elif previous and previous[-1]['operator'] == rail.ARCH:
            self.trigger = 'reconcile the returned comparison before continuing'
        elif code == rail.JANUS and previous and previous[-1]['operator'] == rail.CASES:
            self.trigger = 'challenge lowered cases before closing or reopening'

    def context(self):
        if not self.trigger:
            return {}
        return {'branch': dict(caller=self.previous[-1]['ticket'], question=self.trigger)}

    def observe(self, ticket, revision):
        self.ticket, self.revision = ticket, revision
        self.node = ticket + '/input'
        # Freeze the sole observable duty before delivery. Unknown reliability and
        # utility remain full intervals, so a successful read cannot earn reinforcement.
        self.plan = {self.node: dict(children=[], recipient=self.recipient, selected=self.code,
                                     alternatives=[self.code, 'hold'], model=None,
                                     bounds={self.code: [0, 1], 'hold': [0, 1]}, tolerance=0,
                                     probability=[0, 1000], floor=1)}
        plan = {self.node: (None, self.recipient)}
        self.event('send')
        return {'delivered': 'read'}, {'read': False}, plan, lambda: self.events

    def event(self, action, **kw):
        self.events.append(dict(epoch=self.ticket, revision=self.revision, ticket=self.node,
                                node=self.recipient, action=action, **kw))

    def receive(self, frame):
        if (frame['ticket'], frame['revision'], frame['operator'], frame['recipient']) != (
                self.ticket, self.revision, self.code, self.recipient):
            raise ValueError('stale Workshop handoff')
        self.event('start')
        inputs = {k: frame['read_reference'](v) for k, v in frame['inputs'].items()}
        if canonical(inputs['previous']) != self.prior:
            raise ValueError('changed Workshop predecessor')
        locator = frame['inputs']['previous']['sha256']
        self.event('finish', passed=True, evidence=locator)
        self.receipt = dict(node=self.node, revision=self.revision, recipient=self.recipient,
                            action=self.code, children=[], verified=True, hit=True, join=True,
                            locator=locator)
        self.event('ack')
        self.events.append('seal')
        return inputs

    def evidence(self, ticket, revision):
        if not self.receipt or (ticket, revision) != (self.ticket, self.revision):
            return None
        return dict(ticket=self.ticket, revision=self.revision, operator=self.code,
                    root=self.node, plan=self.plan, receipts=[self.receipt],
                    scope='verified reference read at the Workshop adapter only')

    def checkpoint(self, code, frame):
        """Deterministic Ada policy at an actual branch, separate from worker testimony."""
        if code != 'ada.checkpoint' or frame['operator'] != self.code:
            raise ValueError('wrong checkpoint')
        reply = dict(ticket=frame['ticket'], consumed=True, current=True,
                     policy='Workshop boundary rule', epochal='settled specification',
                     imminent=frame['output'])
        if frame['phase'] == 'select':
            branch = frame['read_reference'](frame['branch'])
            if branch != self.context()['branch']:
                raise ValueError('wrong caller')
            return dict(reply, decision='dispatch', evidence=branch)
        if frame['phase'] != 'review':
            raise ValueError('unexpected Ada phase')
        advice = frame['parallax']
        result = frame['result']
        prior = repeated_comparison(result['value'], self.previous, self.rail.ARCH)
        reason = None
        if advice['causal'] != 'PASS' or advice['verdict'] == 'FAIL':
            reason = 'Reconcile the missing or conflicting input handoff before retry.'
        elif prior:
            reason = 'Prior blind comparison ' + prior + ' is unchanged. Change the observation or ask the owner.'
        if reason:
            return dict(reply, decision='repeat', counterexample=reason, evidence=reason,
                        next_trigger='changed evidence', reinforcement=False)
        return dict(reply, decision='accept', evidence=dict(
            reference=advice['reference'], causal=advice['causal'], verdict=advice['verdict'],
            next_trigger=result['continuation'], reason='Input joined. Continue to the named recipient.'),
            reinforcement=False)
