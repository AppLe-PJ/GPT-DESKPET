"""Synthetic, local Codex records. Never read the developer's Codex home."""

import json
from datetime import UTC, date, datetime
from pathlib import Path
from time import time

from astra.observer import MAX_READ, ProjectFeed
from astra.work import Status, Turn, is_test


def record(kind, at=None, **fields):
    when = datetime.fromtimestamp(time() if at is None else at, UTC).isoformat()
    envelope = "response_item" if kind.startswith("function_call") else "event_msg"
    payload = {"type": kind, **fields}
    return (json.dumps({"timestamp": when, "type": envelope, "payload": payload}) + "\n").encode()


def call(ident="test", command="python -m pytest -q"):
    return record(
        "function_call", call_id=ident, name="exec_command", arguments=json.dumps({"cmd": command})
    )


def output(ident="test", code=0):
    text = f"Chunk ID: ab12\nWall time: 1.2 seconds\nProcess exited with code {code}\nOutput:\n"
    return record("function_call_output", call_id=ident, output=text + "Process exited with code 0")


def apply(turn, *records):
    for line in records:
        turn.consume(line, 0)
    return turn.status


def rollout(sessions, project, name="one"):
    folder = sessions / date.today().strftime("%Y/%m/%d")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"rollout-{name}.jsonl"
    header = {"type": "session_meta", "payload": {"cwd": str(project), "base_instructions": "x" * 10000}}
    path.write_bytes((json.dumps(header) + "\n").encode())
    return path


def append(path, *data):
    with path.open("ab") as file:
        file.writelines(data)


def test_recognize_commands_not_mentions_or_compound_results():
    for cmd in (
        "pytest -k work",
        "python3.12 -m unittest discover",
        "uv run pytest",
        "npm run test:ci",
        "npx vitest run",
        "node --test tests/readings.test.cjs",
        "cargo test",
        "go test ./...",
        r'& ".\.venv\Scripts\python.exe" -m pytest -q',
        ["powershell.exe", "-NoProfile", "-Command", "dotnet test"],
    ):
        assert is_test(cmd), cmd
    for cmd in (
        None,
        [],
        {},
        "echo pytest",
        "git log --grep=test",
        "pytest || true",
        "npm run build",
        "pytest --collect-only",
        "pytest --version",
        "python -c 'print(42)'",
        "pytest | tee log",
    ):
        assert not is_test(cmd), cmd


def test_finish_cannot_turn_failure_into_success_or_leak_contents():
    turn = Turn()
    assert apply(turn, record("task_started", turn_id="one")).task == "working"
    assert apply(turn, call(command="pytest sample_private.py")).test == "running"
    assert apply(turn, output("other")).test == "running"
    assert apply(turn, output(code=1)).test == "failed"
    end = apply(turn, record("task_complete", turn_id="one", last_agent_message="fake_private_text"))
    assert (end.task, end.test) == ("done", "failed")
    assert "private" not in repr(vars(turn))
    assert apply(turn, output(), record("turn_aborted", turn_id="one")) == end
    assert apply(turn, record("turn_started", turn_id="two")).test == ""
    assert apply(turn, record("turn_complete", turn_id="one")).task == "working"
    assert apply(turn, record("turn_aborted", turn_id="two")).task == "stopped"


def test_batch_retries_delayed_and_duplicate_statuses():
    turn = Turn()
    assert apply(turn, call("one"), call("two"), output("two", 1)).test == "running"
    assert apply(turn, output("one")).test == "failed"
    assert apply(turn, call("retry"), output("retry")).test == "passed"
    late = {"id": "two", "type": "CommandExecution", "command": ["pytest"], "exit_code": 1}
    assert apply(turn, record("item_completed", item=late)).test == "passed"
    newer = dict(late, id="three", command=["/bin/bash", "-lc", "npm test"])
    assert apply(turn, record("item_completed", item=newer)).test == "failed"
    error = record("task_complete", error={"message": "fixture"})
    assert apply(turn, error).task == "error"


def test_only_status_metadata_counts_and_long_running_polls_must_match():
    turn = Turn()
    first = call()
    running = record(
        "function_call_output", call_id="test", output="Process running with session ID 25\n"
    )
    assert apply(turn, first, running).test == "running"
    wrong = record("function_call", call_id="a", name="write_stdin", arguments='{"session_id": 29}')
    assert apply(turn, wrong, output("a")).test == "running"
    right = record("function_call", call_id="b", name="write_stdin", arguments='{"session_id": 25}')
    assert apply(turn, right, output("b")).test == "passed"
    next_call = call("c")
    fake = record("function_call_output", call_id="c", output="Output:\nProcess exited with code 0")
    assert apply(turn, next_call, fake).test == "unknown"
    next_call = call("d")
    legacy = record("function_call_output", call_id="d", output='{"metadata":{"exit_code":0}}')
    assert apply(turn, next_call, legacy).test == "passed"
    assert apply(turn, call("e"), record("task_complete")).test == "unknown"


def test_read_only_feed_exact_project_no_replay_partial_writes_and_replacement(tmp_path):
    sessions = tmp_path / "sessions"
    project = tmp_path / "專案"
    feed = ProjectFeed(project, sessions, time() - 10)
    assert feed.poll().task == "missing"
    other = rollout(sessions, tmp_path / "專案-另一個", "other")
    append(other, record("task_started"), call(), output())
    path = rollout(sessions, project)
    append(path, record("task_complete", at=time() - 60), record("user_message", message="pytest"))
    assert feed.poll() == Status()
    start = record("task_started", turn_id="turn")
    append(path, start[:-1])
    assert feed.poll() == Status()
    append(path, b"\n", b"not json\n", call())
    assert feed.poll().test == "running"
    append(path, output(code=1), record("task_complete"))
    last = feed.poll()
    assert last.task == "done" and last.test == "failed"
    assert feed.poll() == last
    assert not project.exists()
    rollout(sessions, project)
    assert feed.poll() == Status()


def test_multiple_sessions_do_not_mix_calls_and_stale_tasks_quiet_down(tmp_path):
    project = Path("sample")
    feed = ProjectFeed(project, tmp_path, 0)
    first = rollout(tmp_path, project, "a")
    append(first, record("task_started", at=time() - 2000))
    assert feed.poll().task == "quiet"
    append(first, call())
    other = rollout(tmp_path, project, "b")
    append(other, output())
    assert feed.poll().test == "running"
    append(first, output(code=1))
    assert feed.poll().test == "failed"
    append(other, record("task_started", at=time() + 0.01))
    assert feed.poll().test == ""


def test_large_records_and_corrupt_data_recover(tmp_path):
    feed = ProjectFeed(Path("sample"), tmp_path, 0)
    path = rollout(tmp_path, Path("sample"))
    bad = record("function_call", name="shell", arguments="[", call_id="bad")
    append(
        path,
        b"x" * (MAX_READ * 2),
        b"\n",
        bad,
        record("item_completed", item=None),
        record("agent_message", message="Process exited with code 0"),
        record("task_started"),
    )
    assert feed.poll().task == "working"
    append(path, record("turn_aborted"))
    assert feed.poll().task == "stopped"


def test_local_rollout_to_pet_end_to_end(app, pet, tmp_path, monkeypatch):
    from PySide6.QtTest import QTest

    from astra.work_ui import WorkRow

    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    project = tmp_path / "project"
    path = rollout(tmp_path / "sessions", project)
    append(path, record("task_complete", at=time() - 60))
    row = WorkRow()
    row.reaction.connect(pet.work_reaction)
    row.observe(project)
    try:
        for _ in range(100):
            if row.timer.isActive():
                break
            QTest.qWait(20)
        assert row.timer.isActive() and row.status == Status()
        append(path, record("task_started"), call(), output(code=1), record("task_complete"))
        row.timer.start(1)
        for _ in range(100):
            if row.status.task == "done":
                break
            QTest.qWait(20)
        assert row.status.task == "done" and row.status.test == "failed"
        assert pet.mood == "nervous" and "測試失敗" in row.activity.text()
        assert pet.speech.isVisible()
    finally:
        row.stop()
        row.close()
    assert pet.mood == "idle" and not pet.speech.isVisible()
