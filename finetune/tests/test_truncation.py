import json
import sys
from dataclasses import replace

import yaml

from finetune.data import truncation


def call(i, command):
    return {
        "id": f"c{i}",
        "type": "function",
        "name": "bash",
        "arguments": json.dumps({"command": command}),
    }


def turn(*calls):
    return {"role": "assistant", "content": "", "tool_calls": list(calls)}


def result(i, code=0):
    return {"role": "tool", "tool_call_id": f"c{i}", "content": f"exit_code: {code}\nstdout:\nok"}


CONVERSATION = [
    {"role": "user", "content": "task"},
    turn(call(1, "kubectl get pods")),
    result(1),
    turn(call(2, "kubectl apply -f a.yaml")),
    result(2),
    turn(call(3, "kubectl get pods"), call(4, "kubectl describe pod p")),
    result(3, code=1),
    result(4),
    turn(call(5, "kubectl get pods")),
    result(5),
    {"role": "assistant", "content": "done"},
]


def test_cut_after_the_first_turn_with_a_successful_read_only_call_after_the_last_write():
    # Turn 3 succeeds through call 4; its whole result block stays, later checks go.
    assert truncation.cut_point(CONVERSATION) == 8


def test_no_cut_without_a_write_or_without_a_successful_observation_after_it():
    assert truncation.cut_point(CONVERSATION[:3]) is None
    failing = [*CONVERSATION[:5], turn(call(6, "kubectl get pods")), result(6, code=1)]
    assert truncation.cut_point(failing) is None


def test_a_write_in_the_observing_turn_does_not_count_as_observation():
    messages = [*CONVERSATION[:3], turn(call(2, "kubectl apply -f a.yaml")), result(2)]
    assert truncation.cut_point(messages) is None


def attempt(path, messages):
    body = {
        "scenario_id": "scenario",
        "condition": "prompt",
        "agent": {
            "inference": {"model": "teacher"},
            "token_usage": {"peak_context_tokens": 1},
            "tools": [],
            "messages": messages,
        },
    }
    path.write_text(json.dumps(body))
    return path


def test_the_cut_ends_with_the_original_final_report(tmp_path):
    path = attempt(tmp_path / "001.json", CONVERSATION)

    traj = truncation.cut_trajectory(path)

    assert [m["role"] for m in traj.messages] == [
        *[m["role"] for m in CONVERSATION[:8]],
        "assistant",
    ]
    assert traj.messages[-1]["content"] == "done"


def test_a_record_without_a_final_report_is_refused(tmp_path):
    path = attempt(tmp_path / "001.json", CONVERSATION[:-1])

    try:
        truncation.cut_trajectory(path)
    except ValueError as error:
        assert "final report" in str(error)
    else:
        raise AssertionError("a record without a final report was accepted")


def truncation_dataset(tmp_path, monkeypatch):
    """A frozen teacher dataset of one attempt with a cut and one without, and
    tokenizers that count characters."""
    from tests.test_freeze import CountingTokenizer

    monkeypatch.setattr(truncation, "ROOT", tmp_path)
    monkeypatch.setattr(truncation.dataset, "DATASETS", tmp_path / "datasets")
    monkeypatch.setattr(
        truncation.render, "tokenizer", lambda student: CountingTokenizer(student.family)
    )
    raw = tmp_path / "raw"
    raw.mkdir()
    attempt(raw / "001.json", CONVERSATION)
    attempt(raw / "002.json", [*CONVERSATION[:3], {"role": "assistant", "content": "done"}])
    source = tmp_path / "datasets" / "teacher"
    source.mkdir(parents=True)
    paths = ["raw/001.json", "raw/002.json"]
    manifest = {
        "train": paths,
        "attempts": [{"path": p, "scenario": "scenario", "review": "accepted"} for p in paths],
    }
    (source / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    (source / "freeze.json").write_text(json.dumps({"revision": "source-revision"}))
    return source


def test_the_cut_attempts_are_rendered_for_every_student_and_frozen(tmp_path, monkeypatch):
    source = truncation_dataset(tmp_path, monkeypatch)
    monkeypatch.setattr(sys, "argv", ["truncation", "--name", "teacher"])

    truncation.main()

    directory = tmp_path / "datasets" / "truncation" / "teacher"
    cuts = yaml.safe_load((directory / "cuts.yaml").read_text())
    assert [(c["source"], c["keep_messages"]) for c in cuts] == [("raw/001.json", 8)]
    frozen = json.loads((directory / "freeze.json").read_text())
    assert (frozen["attempts"], frozen["with_cut"]) == (2, 1)
    assert frozen["source_revision"] == "source-revision"
    assert [r["examples"] for r in frozen["rendered"]] == [1] * len(truncation.CONFIG.students)
    row = json.loads((directory / "rendered" / "qwen35-9b.jsonl").read_text())
    assert row["source"] == "raw/001.json"
    assert source.exists()


def test_a_rendering_longer_than_the_limit_is_left_out(tmp_path, monkeypatch):
    source = truncation_dataset(tmp_path, monkeypatch)
    config = truncation.CONFIG
    monkeypatch.setattr(
        truncation, "CONFIG", replace(config, training=replace(config.training, max_len=5))
    )
    directory = tmp_path / "out"

    directory.mkdir()
    (directory / "cuts.yaml").write_text("[]\n")
    result = truncation.render_examples(directory, source, ["raw/001.json"])

    assert [r.examples for r in result.rendered] == [0] * len(config.students)
    assert result.rendered[0].over_length == ["raw/001.json"]
