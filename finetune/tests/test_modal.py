import json
from pathlib import PurePosixPath

import pytest
from modal.volume import FileEntry, FileEntryType

from finetune import modal as launcher

RUN = "run-20261205-120000-poc"


def write_metrics(out, name, metrics):
    folder = out / RUN / name
    folder.mkdir(parents=True)
    (folder / "metrics.json").write_text(json.dumps(metrics))


def test_the_summary_shows_each_variants_held_out_loss_without_and_with_its_adapter(tmp_path):
    write_metrics(
        tmp_path,
        "gemma-4-e4b-lora",
        {"eval_after": {"without_adapter": 1.8313, "with_adapter": 0.9563}, "train_seconds": 2500},
    )
    write_metrics(tmp_path, "qwen35-9b-lora", {"eval_after": None, "error": "CUDA out of memory"})

    summary = launcher.summary(
        RUN, ["gemma-4-e4b-lora", "qwen35-9b-lora", "qwen35-4b-lora"], tmp_path
    )

    assert "| gemma-4-e4b-lora | 1.831 → 0.956 | 42 min |" in summary
    assert "| qwen35-9b-lora | not evaluated (CUDA out of memory) | |" in summary
    assert "| qwen35-4b-lora | no metrics | |" in summary


class FakeVolume:
    def __init__(self, files):
        self.files = files

    def listdir(self, path, recursive):
        assert recursive
        folders = {str(PurePosixPath(f).parent) for f in self.files}
        entries = [FileEntry(f, FileEntryType.FILE, 0, 0) for f in self.files if f.startswith(path)]
        return entries + [FileEntry(d, FileEntryType.DIRECTORY, 0, 0) for d in sorted(folders)]

    def read_file_into_fileobj(self, path, fileobj):
        return fileobj.write(self.files[path])


def test_the_whole_run_folder_is_copied_adapters_included(tmp_path, monkeypatch):
    files = {
        f"{RUN}/session.json": b"{}",
        f"{RUN}/gemma-4-e4b-lora/metrics.json": b"{}",
        f"{RUN}/gemma-4-e4b-lora/adapter/adapter_model.safetensors": b"weights",
        "run-other/session.json": b"{}",
    }
    monkeypatch.setattr(launcher, "results", FakeVolume(files))

    launcher.copy_run(RUN, tmp_path)

    copied = {
        str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()
    }
    assert copied == {name: body for name, body in files.items() if name.startswith(RUN)}


@pytest.mark.parametrize("variable", ["GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"])
def test_github_files_are_appended_only_inside_actions(tmp_path, monkeypatch, variable):
    monkeypatch.delenv(variable, raising=False)
    launcher.github_write(variable, "ignored\n")

    path = tmp_path / "github"
    monkeypatch.setenv(variable, str(path))
    launcher.github_write(variable, "run=a\n")
    launcher.github_write(variable, "run=b\n")

    assert path.read_text() == "run=a\nrun=b\n"
