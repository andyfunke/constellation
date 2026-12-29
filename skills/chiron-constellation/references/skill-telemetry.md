# Patron measurements

Workshop writes telemetry.json after audit. Rebuild from the session directory with
`python -B skills/chiron-constellation/scripts/run_report.py SESSION`.
Join skills.by_id against [the catalog](../scripts/capabilities.csv). Null means
unobserved. The catalog includes proposed measurements, outcomes and procedures.
A row is neither permission to dispatch nor evidence that a capability is applicable.

* binding_calls counts observed actor entries including Ada selection and review.
* python_calls counts matching Python call entries in the current actor thread and
  Horus Parallax review using filename and qualified name on Python 3.11+.
  Calls made inside a spell are distinct from explicit moves. Counts are diagnostic,
  may add profiling overhead, and skip threads with another profiler installed.
* janus.traces reads ordered moves from value.trace in a ticket-matched reply with a
  verified digest. Return the cast trace unchanged. Its shape and reference are
  checked. This is still actor evidence, not a verification of semantic correctness.
* parallax.journals and reviews read content-addressed Horus evidence. Workshop
  operators are retained even outside the original wire and suite grid.
* outputs counts bytes, Unicode characters and split lines of strings or compact JSON.
  supergit.workshop_draft requires the final referenced draft to match draft.md exactly.
  Neither character counts nor reservations measure tokens.

## Actor-only occurrences

Use the exact catalog ID at the place the action happens. A connected actor sends a
separate line with the active message id before the reply.

```json
{"id":1,"skill":{"seq":0,"id":"cap-ed0767f2168681","outcome":"returned","duration_ns":3100}}
```

This example reports one Megistus local repair. A Workshop answer may instead carry a
top-level skills array of the inner objects. An in-process binding calls
`telemetry.skill(event)`. Choose one channel per occurrence. Use strictly increasing
integer seq values per binding, up to 4096 events. Supply one outcome per occurrence
(started, returned, failed, held, consumed or invalidated) and optional elapsed
nanoseconds. The actor must own the ID. Unknown fields are discarded by the meter.
Rejected counts include duplicate sequence numbers. Events are saved at binding
settlement and may be lost on abrupt termination. Keep evidence out of free text.

Separate actor testimony from host observations. Never sum overlapping channels.
An external process or guided reasoning step without an emitter remains unobserved.
A proposal, model mention, child request or code diff cannot establish a completed
spawn, repair, removal or consumption. Keep provider attempts and usage on the
existing inference channel. Measurements do not authorize release.
