# Lightboard on Horus

[Lightboard](https://github.com/andyfunke/lightboard/tree/45be861861aef4468141c56b633dfc451efb2473) owns a separate SQLite journal. Chiron still binds Horus to the registered operator. Inside that call the dispatcher supplies the current ticket, revision and phase to a local Lightboard scope. Native occurrence counts, receipts, retries and completion predicates remain under Horus. A decision may withhold an action before its handler starts.

## Attach

Use a trusted checkout of the linked revision. Set LIGHTBOARD_ROOT to its absolute directory and CONSTELLATION_LIGHTBOARD to an absolute private database filename. Run the usual Workshop or Genesis command. Both workers and host must agree on paths within the executing OS. Windows paths and WSL paths differ.

For a local checkout you can instead clone the pinned revision at `runs/lightboard` and create an empty `runs/lightboard.enabled` marker. The default database there is `runs/lightboard.sqlite`. Remove the marker to detach. Setting CONSTELLATION_LIGHTBOARD to `off` disables automatic attachment for a process. The loader verifies the bytes of the external Host and Ledger before execution. Changed or missing bytes under an active attachment stop the operation. Detached operation needs no Lightboard install.

## What the attachment observes

* Workshop reply and review callbacks on attached Horus tickets, including retries.
* JSON transport handoffs to the line host and Genesis inbox requests. Consumption records the immediate transport reader, never a later product effect.
* The Genesis plan before manifest construction. Set LIGHTBOARD_REQUIRED from the commissioning host. The registered builder can supply `python.local`. A different required capability holds before composition. The default is the selected local Python host. This cannot infer the intended runtime from a prompt.
* To bind a separately approved plan, supply LIGHTBOARD_PLAN_SHA256 from outside the plan. Use SHA-256 of the UTF-8 representation from `json.dumps(plan, ensure_ascii=False, separators=(',', ':'), allow_nan=False)` in its original key order. Do not derive permission from an untrusted candidate. Without this setting there is no independent plan digest check.
* Additional host actions explicitly registered and invoked through the interface below. Native bookkeeping and the board's own bookkeeping are outside this population.

## Embed a host action

With the Constellation scripts directory on the trusted Python import path, configure the board before handing it to `dispatch.bind(..., lightboard=board)` or `workshop.start(..., lightboard=board)`.

```python
import lightboard_link as link

board = link.Board(lightboard_root, private_database)
def inspect_text(text):
    return len(text.splitlines())
board.register("count-lines", "inspect", inspect_text, grant=True)

# Inside a bound actor on the same context
count = link.action("count-lines", text, required="inspect")
```

Use a host-owned Python function. For an unresolved choice use `grant="counsel"` and supply an actual Lovelace reply provider as `Board(..., counsel=provider)`. A missing or conflicting decision withholds the operation. If a consumer is available, pass it as `reader=` to record actual callback application. Query `board.occurrences(ticket, phase)` to join the local observations to Horus. Close the explicit board after the run. Never put a grant or handler in model-produced data.

## Coverage and recovery

This is mediation of the named boundaries. A client can have other capabilities. Independent shell commands, arbitrary subprocesses inside a trusted callback, detached sessions, background work outside the current context and prior bootstrap actions are unobserved. Reader verification, replay and reconciliation use the standalone journal. Preserve incomplete attempts and inspect real effects before retry. Sensitive content can reach the bound handler. Keep the database local and do not publish it.

Run `python skills/chiron-constellation/scripts/lightboard_link.py new-directory` from the attached checkout to project each requesting actor onto its requested activity. The standalone Lightboard CLI offers the complementary host-to-journal view. Import the legend and exchange CSV together in Atlas. Public actor and operation names resolve locally. Other identities stay opaque. The graph retains separate provenance. Lightboard import does not manufacture native receipts.

For short worker deadlines in WSL keep the database on the Linux filesystem. Each proposed, authorized, attempted, returned and consumed transition requires durable storage. Latency on a mounted Windows volume can affect a timing-sensitive test.

## Codex intake

Run `python skills/chiron-constellation/scripts/lightboard_hook.py config` to
generate a project hooks.json for this machine. Merge its arrays with any existing
hooks and review them in Codex. Remove these entries before detaching.
Run the same script with `audit` for paired calls, holds, anomalies and pending
or unmatched IDs. Pipe newline-delimited App Server notifications or OTLP JSON
log exports into `ingest`. Those streams require a separate host connection.
Local hooks leave native permission decisions intact. Duplicate pre-calls are
denied. Sensor events never establish consumption. Hosted tools, interactive
input, hook failures and uninstrumented descendants can escape observation.

## Ada and handoffs

Each attached dispatch compares the selected action with the proposed handoff
and records Chiron admission as its immediate reader. For structured decisions
call board.checkpoint(phase, revision, expected, actual, reader) using independent
host commitments. Before a Workshop exchange use board.expect(revision,
operation, request, commitments) for additional required reply fields.
Ticket matching applies automatically. Prose equivalence needs a host judgment.

On a divergent Workshop reply the board preserves the superseded return and
opens a rescue child. A trusted host can bind Board(â€¦, lookup=lookup,
counsel=counsel). The lookup receives a query with binding, occurrence, ticket,
operation and revision. Return a dict containing the same binding, independently
verified evidence and the original reply. The host must authenticate this
receipt independently. Missing proof holds the exchange. Counsel can withhold
restoration. The ledger reserves one recovery per binding even across restarts.
Reconcile interruptions before further action. No rescue repeats the producer.

## User-wide Codex installation

With the pinned Lightboard checkout in runs/lightboard, run
`python -B skills/chiron-constellation/scripts/install_lightboard.py`.
This copies the adapter, register, governor and verified Lightboard modules
to CODEX_HOME/lightboard. It backs up existing user hooks before merging.
Review the new User entries in Codex Settings → Hooks. Remove redundant project
entries after comparing their definitions. Review the local adapter on update.
The user database is separate from the project database.

To reconcile a local session, run the following from CODEX_HOME.

```text
python -I -B lightboard/adapter/scripts/lightboard_hook.py sync --user-board --session SESSION_UUID
```

When trusted, session start, tool return, compaction, subagent stop and stop
hooks also synchronize complete lines of the corresponding local rollout.
The reader projects occurrence IDs to keyed references and keeps event classes.
It skips reasoning, does not retain messages, arguments or outputs, and never
executes log content. Records without a reliable identity use their file offset.
A rollout notification is evidence of observation only. The matched_pre count
requires a native pre-hook with that exact call ID. Nested process effects and
semantic changes require additional host evidence. No telemetry exporter,
network listener or background service is enabled by this installer.
