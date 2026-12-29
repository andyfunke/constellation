# Lightboard on Horus

[Lightboard](https://github.com/andyfunke/lightboard/tree/e420231c5bc93773ce7b3344feca707743c23783) owns a separate SQLite journal. Chiron still binds Horus to the registered operator. Inside that call the dispatcher supplies the current ticket, revision and phase to a local Lightboard scope. Native occurrence counts, receipts, retries and completion predicates remain under Horus. A decision may withhold an action before its handler starts.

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
