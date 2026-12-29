# Host telemetry

The Chiron adapter records a binding observation on each applicable Horus ledger row in run.json. A row reserves an allowance. Its charged amount may be the entire reservation even when usage is unknown. Use observed usage for token reports.

Callable actors return usage inside the reply. Connected hosts can also put usage on the JSON message alongside reply. Supply aggregate input and output for the invocation, including retries where metered. Unknown usage stays unknown. Conflicting counts do not release the reservation. Cached input and reasoning output are included subcounts. Google-style total minus prompt is the non-prompt residual, which may include more than visible output.

For physical attempts a connected host sends messages with the same dispatch id before each send and at its outcome.

~~~json
{"id":1,"inference":{"attempt":0,"status":"started"}}
{"id":1,"inference":{"attempt":0,"status":"limited"}}
{"id":1,"inference":{"attempt":1,"status":"started"}}
{"id":1,"inference":{"attempt":1,"status":"returned","usage":{"input":13,"output":7}}}
{"id":1,"reply":{"ticket":"example","evidence":"example","consumed":true},"usage":{"input":13,"output":7}}
~~~

Callable actors may call telemetry.inference with the inner object on the binding thread. Other terminal states include failed, timeout and cancelled. An unmatched start remains open. A binding can contain several attempts or none. Never add attempt totals to binding totals. Observation times are local nanoseconds. The adapter cannot recover hidden provider traffic. No prompt or response bodies are required for metering.

## Read a session

Run `python -B skills/chiron-constellation/scripts/run_report.py runs/NAME` from this repository. Bound Horus run and resume calls automatically write telemetry.json on return or exception. The Genesis CLI refreshes it after its delivery and audit steps. The export is a replaceable local snapshot. A failed export warns on stderr and can leave the earlier snapshot in place. Rebuild interrupted runs directly. An earlier snapshot may be stale. Treat the export as private operational evidence.

The reader separates host charges, returned usage, physical attempt events and accepted-map membership. The physical total remains null without independent completeness evidence. Patron counts use outer R.run execute receipts. Nested checks, Ada checkpoint events and host ledger activity appear separately. Intervals between settlement markers include waiting. A new segment restarts the local elapsed clock. Never infer a gap duration.

Supergit nodes use Legis Store revisions. Owned files are measured by matching content digests inside the run. Only explicitly marked mechanical TestGen owners enter mechanical_marked. This is current material, not lifetime production. File characters count Unicode code points including newlines. Lines use splitlines. Binary files contribute bytes only. The delivery subtotal covers files verified against delivery.json. Inspect gaps before interpreting a subtotal.

## Genesis inbox

A Genesis .answer may include usage, provider, model and response_id beside ticket and value. Use provider-reported counts for the work covered by that answer. Do not repeat the same usage across answers. The value passed to the operation is unchanged. All responses in the binding must have valid usage before their sum can settle the reservation. If any are missing, inspect inbox_tokens for the reported subtotal and coverage. An inbox answer may cover multiple model requests. It cannot establish the physical attempt count.

Request and response magnitudes are canonical JSON characters, bytes, physical lines and SHA-256, without storing a second copy of the payload. The request measures the Genesis frame, not the full model context. Host activity timestamps describe the signals supplied by the worker. A token activity signal is not a token count.

## Undertaking totals

Run `python -B skills/chiron-constellation/scripts/undertaking.py --sessions runs` for a directory of sessions. Repeat the flag for additional session roots. Pass a single run directory to limit scope. The runs array contains individual Atlas reports, including Ada dispositions, case witnesses, check rows and repair counts when retained. A disposition or recorded effect reference alone cannot prove recipient use.

Optional inputs accept numbered DeepSeek response archives with --responses, a tree containing calls/ATTEMPT/metrics.json with --calls, or a mechanical qualification directory containing results.json and per-spec ledger/events.jsonl with --mechanical. Select only the intended population. These meters remain separate because they can overlap. Repeated record IDs with conflicting evidence fail the import. Session identity for deduplication is the exact run.json digest. Select only one snapshot per run.

Mechanical measurement uses the qualification harness layout for finished trials. Top-level Python files correspond to CodeGen and tests/*.py to TestGen when the matching successful engine events exist. This measures retained files under that convention. It cannot establish historical edits, gross generation or inference savings. External attempts without a saved record remain unknown.

## Revision and clock correspondence

supergit.lineage walks file keys on verified transformation nodes. It checks content hashes against local artifacts or retained refs. A repeated digest contributes once to unique_content. An examination may repeat a revision without generating it. delivery_digest_match establishes byte equality only. Comparisons require exactly one predecessor on the same key and both UTF-8 bodies. The spans are zero-based matching whole lines including terminators. Edited lines count as removed and added. Binary, unavailable or ambiguous inputs and comparisons over four million line pairs have no delta.

rail.clocks shows both summed interval length and the union of valid intervals, separately for scheduler jobs and host ledger rows. Host intervals can include waits. Missing or reversed clocks are excluded. epoch_work attributes ledger activity by receipt ticket. Unmatched tickets stay unattributed. These intervals do not measure the critical path.

The reader also resolves exact digests under app/own and app/tests inside the selected run. It never uses an archived absolute writer path to retrieve a file. The observed ledger span runs from the earliest valid start to the latest valid end and includes gaps. It excludes unobserved setup and teardown. Per-ticket elapsed_s requires a valid pair of times.
