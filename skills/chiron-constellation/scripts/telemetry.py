"""Observe host returns on the existing Horus ticket. Never log payloads."""
from contextvars import ContextVar
import time
from uuid import uuid4

_current = ContextVar("telemetry", default=None)


def usage(raw):
    """Validate aliases together, including nested provider subcounts."""
    if not isinstance(raw, dict):
        return None
    out = {}
    for key, aliases in {
        'input': ('input', 'input_tokens', 'prompt_tokens', 'promptTokenCount'),
        'output': ('output', 'output_tokens', 'completion_tokens'),
        'total': ('total_tokens', 'totalTokenCount', 'total'),
        'cached': ('cached', 'prompt_cache_hit_tokens', 'cachedContentTokenCount',
                   'prompt_tokens_details.cached_tokens', 'input_tokens_details.cached_tokens'),
        'uncached': ('uncached', 'prompt_cache_miss_tokens'),
        'reasoning': ('reasoning', 'completion_tokens_details.reasoning_tokens',
                      'output_tokens_details.reasoning_tokens', 'thoughtsTokenCount'),
        'candidates': ('candidatesTokenCount',),
    }.items():
        for alias in aliases:
            source = raw
            for field in alias.split('.'):
                if not isinstance(source, dict):
                    return None
                if field not in source:
                    break
                source = source[field]
            else:
                if type(source) is not int or source < 0 or out.get(key, source) != source:
                    return None
                out[key] = source
    if 'input' not in out:
        return None
    if 'promptTokenCount' in raw and 'total' in out:
        out.setdefault('output', out['total'] - out['input'])
    if 'output' not in out or out['output'] < 0:
        return None
    if out.setdefault('total', out['input'] + out['output']) != out['input'] + out['output']:
        return None
    if out.get('reasoning', 0) + out.get('candidates', 0) > out['output']:
        return None
    if 'uncached' in out:
        out.setdefault('cached', out['input'] - out['uncached'])
    if 'cached' in out:
        miss = out['input'] - out['cached']
        if not 0 <= miss <= out['input'] or out.setdefault('uncached', miss) != miss:
            return None
    return out


def normalize(reply, envelope=None):
    if not isinstance(reply, dict):
        return reply
    sources = [usage(d['usage']) for d in (reply, envelope or {}) if 'usage' in d]
    if not sources:
        return reply
    counts = {}
    for source in sources:
        if source is None or any(counts.get(k, v) != v for k, v in source.items()):
            return dict(reply, usage=None)
        counts.update(source)
    return dict(reply, usage=counts)


def inference(event):
    """Hosts call before each physical send and again on its terminal outcome."""
    current = _current.get()
    if current is None:
        return
    host, span = current
    with host.lock:
        kind = event.get('status') if isinstance(event, dict) else None
        key = event.get('attempt') if isinstance(event, dict) else None
        if type(key) is not int or key < 0:
            span['incomplete'] = True
            return
        attempts = span.setdefault('inference', {})
        item = attempts.get(str(key))
        if kind == 'started' and item is None:
            attempts[str(key)] = dict(status=kind, start_ns=time.time_ns())
        elif (kind in ('returned', 'failed', 'limited', 'cancelled', 'timeout')
              and item and item['status'] == 'started'):
            item.update(status=kind, end_ns=time.time_ns(), usage=usage(event.get('usage')))
        else:
            span['incomplete'] = True
        host.save()


def observe(host, frame, invoke):
    """One binding call can contain zero, one or many provider attempts."""
    span = dict(id=uuid4().hex, start_ns=time.time_ns(), status='started')
    for k in ('run', 'address', 'attempt', 'revision', 'scope', 'tool'):
        if isinstance(frame.get(k), (str, int)):
            span[k] = frame[k]
    with host.lock:
        row = next((r for r in reversed(host.state['ledger'])
                    if r['ticket'] == frame['ticket'] and r['phase'] == frame['phase']), None)
        if row is not None:
            row.setdefault('observations', []).append(span)
            host.save()
    token = _current.set((host, span))
    start = time.monotonic_ns()
    result = None
    try:
        result = normalize(invoke())
        return result
    finally:
        _current.reset(token)
        with host.lock:
            span.update(end_ns=time.time_ns(), duration_ns=time.monotonic_ns() - start,
                        status='returned' if isinstance(result, dict) else 'no_reply',
                        usage=usage(result.get('usage')) if isinstance(result, dict) else None)
            host.save()
