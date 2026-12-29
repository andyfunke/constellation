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
