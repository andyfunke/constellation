# From approved Workshop draft to local delivery

Use [genesis.py](genesis.py) directly for new local Python tools. It binds the registered Horus host, builds the Legis input, runs the native central report and delivers a directory of modules. An agent supplies the creative work at live tickets. No custom host, fixture or prewritten responses. For a different runtime use [host binding](../skills/chiron-constellation/references/host-binding.md) and disclose any missing binding.

## Bind owner approval

Only after explicit approval and go, create runs/plan.json. Use the actual approval, SHA-256 of draft.md and an ordered object of feature cards. Cover every final Megistus rule ID. Split independently testable features, preserve their real dependencies and include a usable entry point. Example shape only:

~~~json
{"approval":"<actual owner words>","draft":"<64 hex>","cards":{
 "First":{"after":[],"rules":["K1"],"export":"parse(data)"},
 "Second":{"after":["First"],"rules":["K2"],"export":"render(parsed)"}
}}
~~~

Use PascalCase alphanumeric card names with unique lowercase Python module names. Avoid standard library names. Declare earlier cards in after. One named export contract per card may describe multiple functions. Use prose rule values in Workshop. Run in the fresh checkout with runs/package materialized by Workshop. In an installed project, that checkout is `.chiron/constellation`. On Windows run construction in WSL Ubuntu. Use the language, tools and environment approved with the draft. Put runtime/bin on PATH. The release check downloads its pinned False Battery from GitHub and runs it in full before delivery. It needs internet access and takes about three minutes. Do not prepare a battery or set FALSE_BATTERY_HOME. Genesis ignores that setting because it makes the release check fail.

~~~sh
python3 -B recovery/genesis.py runs/workshop-2 runs/plan.json build1
python3 -B -u recovery/genesis.py runs/workshop-2 runs/plan.json build1 --go
~~~

First inspect runs/build1.md and its generated R numbers, modules and edges. The first command only prepares the approved input. The second stays alive. Let it yield while serving requests. Use a new alphanumeric ticket per job.

## Serve the live inbox

At AWAIT read runs/build1/inbox/TICKET.json, its slice, procedure, standing rules and relevant earlier products. Write the answer via atomic rename to inbox/TICKET.answer **inside that run**, JSON {"ticket":"TICKET","value":VALUE}. Never answer in advance. The following describe VALUE.

* hecate.enumerate takes {"title":"suite","children":[{"title":"...","spec":"R01","given":"...","when":"...","then":"..."}]}. Use unique, concrete, nonempty leaves. Number them in order starting at 01. Include a ROOT behavioral test for every crossing and the whole application.
* megistus.testgen and megistus.root_integration_testgen take {"files":["tests/First/test_first.py"]} or {"files":["tests/ROOT/test_root.py"]}. Create the named files in runs/build1/staging/ before replying. Use unittest with exactly one test_p01_description method per sentence in order. For each First to Second crossing include a ROOT method named test_pNN_first_second_description that actually passes the output to the recipient. These methods run early, so import modules inside methods. Feature tests run with only their own module available. Keep dependencies at explicit function boundaries. ROOT receives all module directories on the import path. Test the actual entry point.
* megistus.lower_plan takes {"files":["own/First/plan.md"]}. megistus.lower_code takes {"files":["own/First/first.py"]}. Stage under the same staging directory. Use the actual card name and lowercase module name. Include any local entry point or user guide as additional files in the appropriate card. Never replace an already submitted file. For a command line tool document how to invoke the delivered copy with its sibling modules.
* A closing draft holds no "## Epochs" or "## Ports" heading, and every rubric row id ends with a hyphen and a card name written exactly as the card is named. The Workshop refuses it before the draft closes and Genesis refuses it again at composition.
* horus.flash takes {"value":{"changed":"one sentence naming the fix"},"files":{"ABSOLUTE PRODUCT PATH":"ABSOLUTE PATH OF THE FULL CHANGED COPY under runs/build1/staging/healN/"},"actor":"NAME","notes":"what failed and why the change fixes it"} as the VALUE. files is an object, one entry per changed product file, each holding the whole file, never a patch.
* Lovelace is quiet while the record shows a step flowing: the host accepts a continue in FLOW or PROVISIONAL without a question, and PROVISIONAL is reported as "no reason to speak yet", not as credit. She is asked at inbox/TICKET-ada.json only when the record gives a reason: a stop or detour, an examiner rejection, or no reading yet at the final join. Answer with {"decision":"accept","hold" or "heal" (heal only for an examiner rejection),"imminent":"...","epochal":"...","reason":"...","next_trigger":"...","alternative":"..."}. She never answers in advance and never overrules a hard stop.
* examiner.independent requires a fresh independent agent. Ask for one from the invoking host if necessary. Give it the ticket, approved input and candidate. It must independently exercise the assembled tool and verify every candidate digest. Return its actual {"ticket":"TICKET","candidate":{...},"checks":"observations","unsatisfied":[],"verdict":"PASS"} inside the envelope only on genuine success. For a rejection return "verdict":"FAIL" and list each failure in "unsatisfied" as {"name":"what failed","epoch":"the card at fault","why":"input, expected and observed result"}. The host then asks Lovelace, repairs that card and requests a new examination. Preserve any failure. Other unbound operations require explicit evidence under the live reply contract and remain held if unsupported.

The host runs selected ROOT tests at each crossing and the full ROOT suite against the assembly and delivered files. A full report, independent witness and native battery are required. Inspect delivery.json, delivery/, report/report.md, receipts/records.jsonl and audit.json. Keep all HOLD and FAIL history. The audit checks exchange identity separately from qualification. Its credit count separates steps credited, failed, unseen and not_measured; a HOLD from Parallax is not_measured and earns no credit.

## Copy the app into the project

The host writes the finished app to runs/build1/delivery/ inside the checkout. It does not copy the app into the user's project. Copy it only after the host reports DELIVERED and delivery.json exists. Never copy a HOLD or FAIL result.

Copy the contents of delivery/ into the project directory. If a file with the same name exists there, ask the user before replacing it. Keep the original delivery/ folder unchanged as evidence. Then run the app once from the project directory and tell the user where it is and how to start it.

## Recovery

After a stopped process use the same command and --go --resume. Never run two writers. The host retries transient checkpoint permissions, binds canonical LF bytes and checks the manifest and owned file hashes. It can reconcile interrupted read-only gate and examiner calls before delivery and requests a new witness. It refuses uncertain side effects or a preexisting delivery directory. Preserve the session and report unresolved work. A semantic defect needs repair and qualification, never a forced pass.

## Mechanical work and the Examiner Patron

Use a new ticket for the first build on this revision. Do not migrate an in-flight run between host versions. With the verified package on disk, put Pyright on PATH for the mechanical Python oracle (tested with Pyright 1.1.405 and a Node runtime). A missing executable leaves an unresolved oracle result. Workshop alone does not require these tools.

Genesis enables the pinned Horus tool routes. Eligibility depends on the specification, rows and the registered engines. Horus may request rows or ordinary agent work for open spots. Never answer tool frames through the agent inbox. Worker capacity stays at one. Horus schedules mechanical calls outside that slot. Review tool-return, engine-error and inbox-return events alongside the Horus ledger to measure the split. Durations may overlap.

The local [Examiner Patron](../skills/examiner/SKILL.md) serves the existing independent examiner role. Its text and digest travel with each examination ticket. Have the invoking host supply a fresh independent worker and pass the complete request to it. The examiner controls probes within its instructions. A host deadline bounds waiting. Lovelace still adjudicates the returned result. No timer authorizes delivery.

Use --exam-seconds 300 (the default) or another positive budget agreed before launch. This is per examination, not per build. At AWAIT always use the printed stem, including a possible -exam-<nonce> suffix. Read examiner_patron and exam_budget. Write milestone progress via atomic replacement of the named progress file, using the supplied ticket and nonempty strings for stage, completed and remaining. Progress never extends the deadline. Write the ordinary verdict envelope only to the named answer file. Stop on the deadline or a closed marker. The invoking host is responsible for stopping the external worker and its probes. On timeout retain the closed record and reconcile the worker and ticket before any resume. A later answer cannot satisfy a reissued request.

Use the same candidate and frozen rules to compare old and new examiners on a clean copy, a corrupted store, a changed schema and an attempted write to corrupt data. Record coverage, defects, retries and elapsed times. An expired review remains unresolved. Test the whole delivery separately from the pre-examination build.
