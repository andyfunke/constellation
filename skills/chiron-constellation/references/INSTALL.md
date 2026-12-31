# INSTALL · Chiron execution node

Execute on load. This is an agent-operated installation procedure in the current host, independent of a scripting language or a second controller. Input is the selected constellation package and authorized working environment. Output is an active `universe` record and the bound rail, ready to receive an uberspec and `go`.

For session installation, use the [entry skill](../SKILL.md) and [Horus controls](narrator.md). Resolve all paths against the same selected revision. The [public map](../../../README.md#constellation-map) lists every pinned source. A compatible host retrieves missing files, provides authorized tools and checks the bindings. The local dispatcher verifies the supplied package and does not download it. A missing required binding prevents READY. Log and narration commands never start construction.

## 1. Resolve the complete universe

Discovery, materialization, verification and binding are distinct from admission and execution. Before reporting a run, locate its native tickets, receiving reads, returns and recorded products. Never infer execution from an installation receipt.

Before you start, check that Git and Python 3.11+ are available. If either is missing, tell the user and ask before installing it.

**Put Constellation inside the project.** Keep the whole Constellation copy in `.chiron/constellation/` in the project directory. Run these commands from the project directory:

```sh
git clone https://github.com/andyfunke/constellation.git .chiron/constellation
printf '*\n' > .chiron/.gitignore
python3 -B .chiron/constellation/recovery/materialize.py
```

* If the user gave a local clone, use its path in place of the URL. Never write into the user's own clone.
* If the current workspace is itself the Constellation clone, ask the user which project folder to use.
* If `.chiron/constellation/` already exists, keep it and its `runs/` folder. Run only the last command.
* The `.gitignore` line keeps `.chiron/` out of the project's Git history.
* [materialize.py](../../../recovery/materialize.py) performs steps 1 to 3 below. It downloads the registered files into `.chiron/constellation/runs/package` and checks every SHA-256. It must end with a line that starts with `Verified` and gives the number of modules in the register. If it fails, stop and report the error.

Complete these steps in order:

1. **Read the register.** Read [constellation-lock.json](constellation-lock.json). It lists every module with its repository, commit, repository path and SHA-256.
2. **Retrieve missing files.** Fetch each missing file from its exact registered repository, commit and repository path, using the user's authorized host facility. Do not substitute a local file because its name matches.
3. **Verify every file.** Compare each file's SHA-256 with the register. Stop and report any mismatch.
4. **Load or generate the compendium.** If `compendium.md` is present, verify its digest and use it. If it is missing, generate it from the verified files using the format below.
5. **Use the bundled index.** Read [compendium-index.json](compendium-index.json) and check the compendium against it. Generate an index only if it is missing. Never overwrite the bundled index to hide a mismatch.

The compendium holds the exact text of every procedure document in one file. The index records where each document starts and its length. Identical documents share one block. Never summarize or rewrite a procedure.

**Compendium format.** Join the verified files in register order. Write UTF-8 without a BOM. Start with the following literal header and two LF characters after its second paragraph.

```text
# Chiron Constellation - compiled literal operator compendium

Selected immutable source documents. Each block preserves exact source bytes; index aliases map repeated identical content. Executable object utilities remain bound through constellation-lock.json.
```

Traverse `skills` and each module's `files` in the serialized manifest order. For each `.md`, `.tsv` or `.json` file, append the following exact UTF-8 header with LF delimiters, substantiating placeholders from the manifest. Prefix it with two LF characters; end it with two LF characters. Then append the original raw document bytes unchanged. If the actual SHA-256 has already appeared, record the alias to its existing block instead of appending a second copy. Keep other files as exact object utility/reference bindings.

```text
## {module} / {relative}
Source: {repo}@{commit} {repository_path}
SHA256: {sha256}
Exact literal begins:
```

Index the starting byte position and length of each document block, exact source digest and package-relative references. Use host file and hashing tools when available. Compare the resulting compendium digest with the one in the current universe template. If storage or hashing is unavailable, mark that part provisional and retain the available originals. Loading the bundled, verified compendium is the same installation action without reconstructing it.

## 2. Instantiate distinct bindings

Instantiate [the universe template](universe-template.json) into the working environment. Its module bindings start unbound; fill their actual host actor or object bindings, readiness and installation receipts after checking the selected source revision and entry. The template is a schema and initial state, not evidence that installation has occurred.

The table describes the main components. The template lists every module that needs a binding.

| Component | Kind | Entry identity | Actual binding |
|---|---|---|---|
| Chiron Constellation | Installation/execution node | chiron.install | Acting host agent installs the universe and opens the rail |
| Horus | Actor / supervisor | horus.admit | Current responsible agent or authorized supervisory agent |
| Legis | Actor/operator | legis.compile | Verify the instruction book and bind the compiler to Horus |
| Hecate | Actor/operator | triple-hecate | Testgen only: one capped suite of English sentences |
| Jacquard | Actor/operator | jacquard | Agent applies the pinned authorized rubric procedure |
| Ada Lovelace | Actor/operator | lovelace | Agent performs Bind, Order, Select at actual boundaries |
| Megistus | Actor/operator | trismegistus | Agent applies Testgen, bidirectional lowering and six judgments |
| Janus | Actor/operator | janus | Agent compares genuinely material alternatives |
| Ariadne | Actor/auditor | ariadne | Names the owner of a fault at every cut, in Healing and on a stop: rules from witnesses, repairs nothing |
| Supergit | Object | supergit | Host-backed identity, revision, raw evidence and correspondence operations |
| Chiron ledgers | Object utility | chiron-ledgers | Host-backed event, telemetry and metatelemetry records |

An actor may execute within the current agent, an isolated delegated agent or another authorized intelligence, according to the required independence and actual host capabilities. Record the selected actor and callable procedure at each occurrence. A binding establishes a role and available procedure; distinct agents and concurrency receive credit when they actually occur.

Initialize durable storage in the current authorized workspace, defaulting to `.chiron/` when accessible. Keep the skill files and runtime state there too. Save the active universe, compendium/index, exact source manifest, bindings and Pantheon rail alongside the Supergit registry, receipts and tracking ledgers. Record installation provenance, selected procedures, scope and any installation gaps. If a backend exposes no filesystem, use an authorized durable file or artifact facility and record actual persistence and replay limits.

**Create the ledgers.** Run this command from the project directory. Keep `</dev/null`, because the command can wait forever for input without it.

```sh
python3 -B .chiron/constellation/runs/package/references/patrons/chiron-ledgers/scripts/chiron_ledgers.py init </dev/null
```

**Register the skill.** Claude Code finds project skills only in `.claude/skills/`. Create `.claude/skills/chiron-constellation/SKILL.md` in the project directory with this content:

```markdown
---
name: chiron-constellation
description: Use for a Constellation link with a rough premise, Workshop, SpecGen, installation, Genesis, execution, log and handoff audit requests.
---

Read `.chiron/constellation/skills/chiron-constellation/SKILL.md` in this project and follow it. Resolve its links from that file's own folder. Run its commands from `.chiron/constellation`.
```

This file only points to the installed copy. Do not copy the skill folder by itself, because its links to Genesis and Horus would break. If the file already exists with different content, ask the user before replacing it. For another host, use that host's project skill folder. Tell the user to start a new session if the skill does not appear in the list.

## 3. Bind instruction order and routing contracts

Resolve Legis before accepting construction. Verify the pinned compiler, book and Horus bridge, and bind Ada selection and consumption. Never treat the static Pantheon contracts as a replacement schedule.

Read `pantheon-rail.json`. For each node resolve its actor or object pointer through bindings. Independently check every named output port against the destination input, guard, occurrence scope, receipt identity and actual reader. Bind global hooks to actual dispatch, read, return, checkpoint, diagnostic and termination boundaries. An absent automated event source means Horus must trigger the applicable operation directly at that boundary. Observer and ledger internals must not recursively observe themselves; their externally consumed records remain observable.

Register expected mandatory and guarded nodes and returns before queueing work. Validate dependency and event graph, module availability and capability limits. Freeze the `universe` installation receipt with selected module revisions, compendium/index digests, rail revision, expected node catalog, actual bindings and open installation gaps. READY means the rail is installed with the exact admitted module procedures and an actual host binding for every applicable operation. A partial installation keeps unavailable work explicit and admits independently available actions.

The host is ready to compile. An approved uberspec and go starts legis.compile. The user's combined command `constellation install <Jacquard specification>` supplies go for that named local commission unless the user limits the endpoint. Bind the resulting Admission instructions to the verified installation and actual commission. Otherwise remain ready for the next authorized construction instruction. Installation and activation grant no independent authority to transmit data, incur costs or alter a user's product specification.

**Check the installation.** After READY, ask the user before running any tests. Say which tests will run and about how long they take. If the user agrees, run the quick checks and report the result. If the user declines, report that the tests were not run.

The quick checks are the test files named in the command below. They take a few seconds. Run them from `.chiron/constellation`.

```sh
export CHIRON_PACKAGE="$PWD/runs/package"
for name in chiron doctrine governor genesis swarm legis_binding scheduler specgen; do
  python3 -B -m unittest discover -s tests -p "test_$name.py" || echo "FAILED: $name"
done
```

**Offer Lightboard (optional).** [Lightboard](lightboard.md) keeps an extra log of when each step started, was attempted and returned. It helps find the step where a run is stuck. Constellation works without it, and the normal run records are kept either way. After the installation, explain it to the user in their own language before asking. For example:

> Lightboard is an optional log book for Constellation. While an app is being built, it records when each step starts, is attempted and returns. If a build gets stuck, it shows which step stopped. It is about 300 KB, stays inside this project and needs no other package. Builds work without it, and the normal run records are kept either way. Do you want to add it?

Install it only if they agree. If they decline, continue without it.

Run these commands from `.chiron/constellation`:

```sh
git clone https://github.com/andyfunke/lightboard.git runs/lightboard
git -C runs/lightboard checkout --detach 45be861861aef4468141c56b633dfc451efb2473
touch runs/lightboard.enabled
```

* Lightboard reads `.chiron/universe.json`. Check that it has `state` set to `INSTALLED`, a nonempty `instance`, and `package` set to the absolute path of `.chiron/constellation/runs/package`.
* It records only runs that start after it is turned on. Tell the user to turn it on before a build they want to follow.
* To turn it off, delete `runs/lightboard.enabled`.
* Finish any run in progress before turning it on or off. A run can resume only with the same Lightboard setting it started with.
* These commands are enough in both Claude Code and Codex. `install_lightboard.py` is a separate extra for Codex only. It adds hooks to the user's personal Codex settings, which affect every Codex project. Never run it in Claude Code. In Codex, run it only if the user asks for it.
* Its tests are optional too. Ask before running them. They are the test files named in the command below and take a few seconds. They leave temporary folders in `runs/`. List `runs/` before the tests. Afterwards, remove only the new folders that hold test output. Never remove `package`, `sources`, `lightboard` or a real run.

```sh
export CHIRON_PACKAGE="$PWD/runs/package" LIGHTBOARD_ROOT="$PWD/runs/lightboard"
for name in lightboard active_rail pipeline commission_board user_board; do
  python3 -B -m unittest discover -s tests -p "test_$name.py" || echo "FAILED: $name"
done
```

## CC-01.1 · Recovery binding
For dependency records with explicit repo and commit use those instead of the enclosing module in retrieval and literal headers. Before READY verify every recovery origin listed in `pantheon-rail.json` feeds the current Ada frame, observations and Horus intervention, Ada feeds the intervention and its ordinary result routes back to the saved caller. Bind the event in every host including agent-only installations. Require a live dispatch and return capability or record the gap.
