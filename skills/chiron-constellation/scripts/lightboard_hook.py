"""Codex command hook and local event-stream reader. No network or tool executor."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import lightboard_link as link


def config():
    command = subprocess.list2cmdline([sys.executable, "-B", str(Path(__file__).resolve()), "hook"])
    if sys.platform != "win32":
        import shlex
        command = shlex.join([sys.executable, "-B", str(Path(__file__).resolve()), "hook"])
    names = ("SessionStart UserPromptSubmit PreToolUse PostToolUse PermissionRequest "
             "SubagentStart SubagentStop PreCompact PostCompact Stop SessionEnd")
    # Omitting matcher receives every supported occurrence of the event.
    return {"hooks":{event:[{"hooks":[{"type":"command","command":command}]}]
                     for event in names.split()}}


def handle(board, data):
    event = data["hook_event_name"]
    def gate(operand):
        # The only available transition is continuing to the existing host policy.
        # Never acknowledge permission on behalf of the user.
        proposal = dict(binding=board.ledger._ref("binding",operand),
                        call=data["tool_use_id"], session=data["session_id"])
        key = board.ledger.begin("host.proposal",link.REVISION,payload=proposal,
                                 actor="host",phase="pre",ticket=data["tool_use_id"])
        return board._route(key,link.REVISION,"observe",proposal,
                            {"source":"PreToolUse"},"refer to native permission policy",
                            lambda value: value == proposal)
    if not board.monitor.hook(event,data,gate=gate):
        return refusal(event)
    return {}


def refusal(event):
    reason = "Lightboard could not bind this occurrence. Check the local audit."
    if event == "PreToolUse":
        return {"hookSpecificOutput":{"hookEventName":event,"permissionDecision":"deny",
                                      "permissionDecisionReason":reason}}
    return {"systemMessage":reason}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("config","hook","ingest","audit"))
    mode = parser.parse_args().mode
    if mode=="config":
        print(json.dumps(config(),indent=2))
        return
    board = None
    event = "PreToolUse"
    try:
        if mode=="hook":
            data = json.load(sys.stdin.buffer)
            event = data["hook_event_name"]
        board = link.configured()
        if board is None:
            raise link.Withheld("Lightboard is detached")
        if mode=="hook":
            output = handle(board,data)
        else:
            if mode=="ingest":
                for line in sys.stdin.buffer:
                    board.monitor.ingest(json.loads(line))
            output = board.monitor.audit()
    except Exception:
        if mode!="hook":
            raise
        output = refusal(event)
    finally:
        if board:
            board.close()
    print(json.dumps(output))


if __name__=="__main__":
    main()
