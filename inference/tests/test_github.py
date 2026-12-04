from inference import github


def test_outputs_and_summary_are_appended_in_actions(actions):
    github.set_outputs({"LLAMA_BASE_URL": "http://1.2.3.4:41000", "VAST_INSTANCE": "42"})
    github.add_summary("## First\n")
    github.add_summary("## Second")

    assert (
        actions["output"].read_text() == "LLAMA_BASE_URL=http://1.2.3.4:41000\nVAST_INSTANCE=42\n"
    )
    assert actions["summary"].read_text() == "## First\n\n## Second\n\n"


def test_nothing_is_written_or_annotated_outside_actions(outside_actions, tmp_path, capsys):
    github.set_outputs({"KEY": "value"})
    github.add_summary("## Summary")
    github.warning("Title", "message")

    assert list(tmp_path.iterdir()) == []
    assert capsys.readouterr().out == ""


def test_a_warning_is_an_annotation_in_actions(actions, capsys):
    github.warning("No offer", "raise max_price")

    assert capsys.readouterr().out == "::warning title=No offer::raise max_price\n"


def test_a_log_group_folds_in_actions_and_is_marked_elsewhere(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    github.log_group("Instance output", "line 1\nline 2\n")
    monkeypatch.delenv("GITHUB_ACTIONS")
    github.log_group("Instance output", "line 1")

    assert capsys.readouterr().out == (
        "::group::Instance output\nline 1\nline 2\n::endgroup::\n--- Instance output\nline 1\n---\n"
    )


def test_a_table_has_a_heading_and_one_row_per_pair():
    assert github.table("Server", [("GPU", "RTX 5090"), ("Price", "$0.556/h")]) == (
        "## Server\n\n| | |\n|---|---|\n| GPU | RTX 5090 |\n| Price | $0.556/h |"
    )
