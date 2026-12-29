"""Reduce Codex rollout events to a project status. No Qt or file access here."""

import json
import re
import shlex
from dataclasses import dataclass
from datetime import datetime
from time import time

# Codex includes messages, source and tool output in the same stream. Filter by
# the envelope before decoding, including the nested type of paginated items.
ENVELOPE = re.compile(
    rb'^\s*\{\s*"timestamp"\s*:\s*"([^"]+)"\s*,\s*(?:"ordinal"\s*:\s*\d+\s*,\s*)?'
    rb'"type"\s*:\s*"(event_msg|response_item)"\s*,\s*"payload"\s*:\s*\{\s*'
    rb'"type"\s*:\s*"(task_started|task_complete|turn_started|turn_complete|turn_aborted|'
    rb'function_call|function_call_output|item_completed)"'
)
COMMAND_ITEM = re.compile(
    rb'"item"\s*:\s*\{\s*(?:"id"\s*:\s*"[^"]+"\s*,\s*)?"type"\s*:\s*"CommandExecution"'
)
PROCESS = re.compile(
    r"^(?:Chunk ID: [^\n]+\n)?(?:Wall time: [^\n]+\n)?"
    r"(?:(?:Process exited with code |Exit code: )(-?\d+)|Process running with session ID (\d+))\s*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class Status:
    task: str = "waiting"
    test: str = ""
    at: float = 0


def is_test(command) -> bool:
    """Classify simple, direct invocations only. A pipeline's exit code is ambiguous."""
    if isinstance(command, list):
        if not all(isinstance(word, str) for word in command):
            return False
        if len(command) >= 3 and command[-2].lower() in {"-lc", "-c", "-command"}:
            command = command[-1]
    if isinstance(command, str):
        command = command.strip().removeprefix("& ")
        if any(char in command for char in "|;&\n\r`"):
            return False
        try:
            command = shlex.split(command.replace("\\", "/"))
        except ValueError:
            return False
    if not command or not isinstance(command, list):
        return False
    words = [word.lower() for word in command]
    if words[:2] in (["uv", "run"], ["poetry", "run"], ["pnpm", "exec"]):
        words = words[2:]
    elif words[0] == "npx":
        words = words[1:]
    if not words or any(
        arg in {"-h", "--help", "--version", "--collect-only", "--listtests", "--list-tests"}
        for arg in words[1:]
    ):
        return False
    exe = words[0].replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".exe").removesuffix(".cmd")
    if re.fullmatch(r"python(?:3(?:\.\d+)?)?|py", exe):
        return len(words) >= 3 and words[1] == "-m" and words[2] in {"pytest", "unittest"}
    if exe in {"npm", "pnpm", "yarn", "bun"}:
        args = words[2:] if words[1:2] == ["run"] else words[1:]
        return bool(args) and (args[0] in {"test", "t"} or args[0].startswith("test:"))
    if exe in {"go", "cargo", "dotnet", "deno", "mvn", "gradle", "gradlew"}:
        return words[1:2] == ["test"]
    return exe in {"pytest", "pytest-3", "jest", "vitest"} or (
        exe == "node" and words[1:2] == ["--test"]
    )


def process_result(output):
    """Only trust tool metadata or the generated preamble, never test stdout."""
    if isinstance(output, str):
        header = PROCESS.match(output[:512])
        if header:
            code, session = header.groups()
            return (int(code) if code else None), session
        if output.startswith("{"):
            output = json.loads(output)
    if isinstance(output, dict) and isinstance(output.get("metadata"), dict):
        return output["metadata"].get("exit_code"), None
    return None, None


class Turn:
    """Per-session correlation. Keep IDs and outcomes, never arguments or messages."""

    def __init__(self):
        self.status = Status()
        self.turn_id = ""
        self.calls = set()
        self.sessions = set()
        self.batch_result = "passed"
        self.completed = set()

    def consume(self, line: bytes, since: float):
        match = ENVELOPE.match(line[:512])
        if not match:
            return
        kind = match[3]
        if kind == b"item_completed" and not COMMAND_ITEM.search(line[:1024]):
            return
        if kind == b"function_call_output" and not self.calls:
            return
        try:
            at = datetime.fromisoformat(match[1].decode()).timestamp()
            if not max(since, self.status.at) <= at <= time() + 5:
                return
            event = json.loads(line)["payload"]
            if not isinstance(event, dict) or event.get("type") != kind.decode():
                return
            if match[2] == b"event_msg":
                self.event(event, at)
            elif self.status.task in {"working", "waiting"}:
                self.tool(event, at)
        except (ValueError, KeyError, TypeError, OSError, OverflowError, RecursionError):
            # Malformed or newer formats must not fabricate a successful result.
            return

    def event(self, event, at):
        kind, turn = event["type"], event.get("turn_id")
        if kind in {"task_started", "turn_started"}:
            if turn and turn == self.turn_id:
                return
            self.turn_id = turn
            self.completed.clear()
            self.calls.clear()
            self.sessions.clear()
            self.status = Status("working", "", at)
            return
        if self.turn_id and turn and turn != self.turn_id:
            return
        if self.status.task not in {"working", "waiting"}:
            return
        if kind == "item_completed":
            item = event["item"]
            call = item["id"]
            if (
                item["type"] == "CommandExecution"
                and item.get("exit_code") is not None
                and call not in self.completed
                and (call in self.calls or is_test(item["command"]))
            ):
                self.finish(call, item["exit_code"], at)
        elif kind in {"task_complete", "turn_complete", "turn_aborted"}:
            task = "stopped" if kind == "turn_aborted" else "error" if event.get("error") else "done"
            test = self.status.test
            self.status = Status(task, "unknown" if test == "running" else test, at)
            self.calls.clear()
            self.sessions.clear()

    def tool(self, event, at):
        call = event.get("call_id")
        if not isinstance(call, str) or not call or call in self.completed:
            return
        if event["type"] == "function_call_output" and call in self.calls:
            code, session = process_result(event["output"])
            if session:
                self.calls.remove(call)
                self.sessions.add(session)
                return
            self.finish(call, code, at)
        elif event["type"] == "function_call":
            name = event["name"]
            if name not in {"exec_command", "shell", "shell_command", "write_stdin"}:
                return
            args = event["arguments"]
            if isinstance(args, str):
                args = json.loads(args)
            if not isinstance(args, dict):
                return
            if name == "write_stdin":
                session = str(args.get("session_id"))
                if session not in self.sessions:
                    return
                self.sessions.remove(session)
            elif not is_test(args.get("cmd", args.get("command"))):
                return
            elif not self.calls and not self.sessions:
                self.batch_result = "passed"
            self.calls.add(call)
            self.status = Status("working", "running", at)

    def finish(self, call, code, at):
        # Modern rollouts can contain both a CommandExecution item and an
        # output for one call. Never count a late duplicate as a new test.
        self.completed.add(call)
        if not self.calls and not self.sessions:
            self.batch_result = "passed"
        self.calls.discard(call)
        if type(code) is not int:
            if self.batch_result != "failed":
                self.batch_result = "unknown"
        elif code != 0:
            self.batch_result = "failed"
        result = "running" if self.calls or self.sessions else self.batch_result
        self.status = Status("working", result, at)
