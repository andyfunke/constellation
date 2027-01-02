"""A bounded, read-only independent-examination exchange for Genesis.

The host controls admission and waiting. Only the external worker owner can kill
an examiner process. A progress message never renews time or counts as evidence.
"""
import hashlib
import json
import math
import time
import uuid
from pathlib import Path


def positive_seconds(value):
    seconds = float(value)
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("exam seconds must be finite and positive")
    return seconds


_DUTIES = (
    "Use a fresh independent examiner. Exercise the assembled app on a private copy; "
    "verify every candidate digest. Keep the approved rules and original tests frozen. "
    "Identify every promised outcome, check its observed recipient effect, and challenge "
    "it with a consequential adverse input and a harmless control where applicable. "
    "On retry prioritize changed behavior, affected dependents and prior failures, then "
    "recheck all remaining obligations independently. Never inherit a verdict. "
    "Prefer distinct failure classes to repeated sampling. Stop extending a probe when "
    "it no longer distinguishes outcomes and its required coverage is complete. "
    "Return PASS only after complete coverage with actual checks. Return FAIL for a "
    "demonstrated defect with its name, owning epoch, input, expected and observed "
    "effect. Preserve mandatory exhaustive checks. Record unfinished work in progress; "
    "missing evidence or elapsed time is neither a pass nor a product defect. "
    "Stop on deadline or closed marker, including any child probes."
)


def _write(path, record):
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex)
    tmp.write_text(json.dumps(record, default=str, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def _progress(path, ticket):
    try:
        with path.open("rb") as fh:
            data = json.loads(fh.read(4097))
        if not isinstance(data, dict) or data.get("ticket") != ticket:
            return None
        keys = ("stage", "completed", "remaining")
        if all(isinstance(data.get(k), str) and data[k].strip() for k in keys):
            return {k: data[k][:512] for k in keys}
    except (OSError, ValueError, RecursionError):
        pass
    return None


def examine(base, frame, seconds, event):
    """Publish a single examination and return its value for normal host validation."""
    seconds = positive_seconds(seconds)
    base = Path(base)
    ticket = frame["ticket"]
    base.parent.mkdir(parents=True, exist_ok=True)
    # Never overwrite or consume a prior occurrence's files on resume.
    if base.with_suffix(".json").exists() or base.with_suffix(".closed").exists():
        base = base.with_name(base.name + "-exam-" + uuid.uuid4().hex)
    answer = base.with_suffix(".answer")
    closed = base.with_suffix(".closed")
    progress = base.with_suffix(".progress")
    if answer.exists() or progress.exists():
        raise ValueError("prewritten examiner reply or progress")
    procedure = Path(__file__).resolve().parents[1] / 'skills' / 'examiner' / 'SKILL.md'
    raw = procedure.read_bytes()
    patron = dict(name='examiner', operator='examiner.independent',
                  sha256=hashlib.sha256(raw).hexdigest(), procedure=raw.decode('utf8'))
    start = time.monotonic()
    end = start + seconds
    policy = dict(seconds=seconds, deadline_unix=time.time() + seconds,
                  duties=_DUTIES, answer=answer.name, closed=closed.name,
                  progress=progress.name, progress_interval_seconds=min(30, seconds / 3),
                  progress_format="Atomically replace with JSON strings ticket, stage, completed, "
                                  "remaining at milestones and each interval. No time extensions.")
    metadata = dict(ticket=ticket, procedure_sha256=patron["sha256"], stem=base.name, seconds=seconds)
    status = "aborted"
    last = None
    try:
        _write(base.with_suffix(".json"), dict(frame, exam_budget=policy, examiner_patron=patron))
        print("AWAIT", base, flush=True)
        event("exam-start", **metadata)
        while time.monotonic() < end:
            if progress.exists():
                current = _progress(progress, ticket)
                if current and current != last:
                    last = current
                    event("exam-progress", **metadata, **last)
            if answer.exists():
                reply = json.loads(answer.read_bytes())
                if not isinstance(reply, dict) or reply.get("ticket") != ticket:
                    raise ValueError("wrong answer ticket")
                value = reply["value"]
                if time.monotonic() >= end:
                    break
                status = "returned"
                return value
            time.sleep(max(0, min(.35, end - time.monotonic())))
        status = "expired"
        raise TimeoutError(f"examiner {ticket} expired after {seconds:g}s; "
                           "no verdict admitted; stop worker and reconcile before --resume")
    finally:
        result = dict(metadata, status=status, progress=last,
                      duration_seconds=time.monotonic() - start)
        _write(closed, result)
        event("exam-closed", **result)
