import hashlib
import sys
from pathlib import Path

import pytest

from inference import llama, models

REPOSITORY = llama.REPOSITORY_ROOT


def test_an_adapter_profile_downloads_its_model_drafter_and_adapter_in_the_preset_layout(
    tmp_path,
):
    artifacts = models.profile_artifacts(REPOSITORY, "gemma-4-e4b-lora-qwen35-9b-data", tmp_path)

    assert [a.destination.relative_to(tmp_path) for a in artifacts] == [
        Path("gemma-4-E4B-it-qat-UD-Q4_K_XL.gguf"),
        Path("drafts/mtp-gemma-4-E4B-it-Q8_0.gguf"),
        Path("adapters/gemma-4-E4B-it-qat-UD-Q4_K_XL-lora-qwen35-9b-data.gguf"),
    ]
    assert artifacts[1].file == "MTP/mtp-gemma-4-E4B-it-Q8_0.gguf"
    preset = (REPOSITORY / "inference/models-preset.ini").read_text()
    for artifact in artifacts[1:]:
        assert f"/models/{artifact.destination.relative_to(tmp_path)}" in preset


def test_a_verified_file_is_kept_without_downloading(tmp_path, monkeypatch):
    destination = tmp_path / "model.gguf"
    destination.write_bytes(b"weights")
    artifact = models.Artifact(
        "org/model", "a" * 40, "model.gguf", hashlib.sha256(b"weights").hexdigest(), destination
    )
    monkeypatch.setattr(models, "hf_hub_download", lambda **_: pytest.fail("downloaded"))

    models.download(artifact, token=None)

    assert destination.read_bytes() == b"weights"


def test_a_download_with_the_wrong_hash_is_refused_and_left_out(tmp_path, monkeypatch):
    def hf_hub_download(repo_id, filename, revision, local_dir, token):
        path = Path(local_dir) / filename
        path.write_bytes(b"tampered")
        return str(path)

    monkeypatch.setattr(models, "hf_hub_download", hf_hub_download)
    destination = tmp_path / "model.gguf"
    artifact = models.Artifact(
        "org/model", "a" * 40, "model.gguf", hashlib.sha256(b"weights").hexdigest(), destination
    )

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        models.download(artifact, token=None)

    assert not destination.exists()
    assert list(tmp_path.iterdir()) == []


def test_a_profile_without_drafter_or_adapter_downloads_only_its_model(tmp_path):
    artifacts = models.profile_artifacts(REPOSITORY, "qwen35-9b", tmp_path)

    assert [a.destination for a in artifacts] == [tmp_path / "Qwen3.5-9B-Q4_K_M.gguf"]
    assert len(artifacts[0].revision) == 40 and len(artifacts[0].sha256) == 64


def test_every_profile_pins_a_revision_and_hash_for_each_file(tmp_path):
    for path in (REPOSITORY / "benchmark/model-profiles").glob("*.env"):
        if "LLAMA_MODEL_REPOSITORY" not in models.read_env(path):
            continue  # an API model, nothing to download
        for artifact in models.profile_artifacts(REPOSITORY, path.stem, tmp_path):
            assert len(artifact.revision) == 40, artifact
            assert len(artifact.sha256) == 64, artifact


def test_the_embedding_model_goes_to_its_own_folder(tmp_path):
    artifact = models.embedding_artifact(REPOSITORY, tmp_path)

    assert artifact.destination.parent == tmp_path / "embedding"
    assert artifact.destination.name == artifact.file


def test_profile_files_ignore_comments_and_blank_lines(tmp_path):
    path = tmp_path / "profile.env"
    path.write_text("# a comment\n\nKEY=value=with=equals\n  OTHER=2  \n")

    assert models.read_env(path) == {"KEY": "value=with=equals", "OTHER": "2"}


def fake_hub(contents: dict[str, bytes], requests: list):
    def hf_hub_download(repo_id, filename, revision, local_dir, token):
        requests.append((repo_id, filename, revision, token))
        path = Path(local_dir) / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(contents[filename])
        return str(path)

    return hf_hub_download


def test_a_verified_download_is_moved_into_place_and_nothing_else_is_left(tmp_path, monkeypatch):
    requests = []
    monkeypatch.setattr(models, "hf_hub_download", fake_hub({"MTP/draft.gguf": b"d"}, requests))
    destination = tmp_path / "drafts/draft.gguf"
    artifact = models.Artifact(
        "org/model", "a" * 40, "MTP/draft.gguf", hashlib.sha256(b"d").hexdigest(), destination
    )

    models.download(artifact, token="hf")

    assert requests == [("org/model", "MTP/draft.gguf", "a" * 40, "hf")]
    assert destination.read_bytes() == b"d"
    assert list((tmp_path / "drafts").iterdir()) == [destination]


def test_a_file_with_the_wrong_hash_in_place_is_downloaded_again(tmp_path, monkeypatch):
    requests = []
    monkeypatch.setattr(models, "hf_hub_download", fake_hub({"model.gguf": b"weights"}, requests))
    destination = tmp_path / "model.gguf"
    destination.write_bytes(b"partial")
    artifact = models.Artifact(
        "org/model", "a" * 40, "model.gguf", hashlib.sha256(b"weights").hexdigest(), destination
    )

    models.download(artifact, token=None)

    assert len(requests) == 1
    assert destination.read_bytes() == b"weights"


def test_download_all_fetches_the_profiles_then_the_embedding_model(tmp_path, monkeypatch):
    fetched = []
    monkeypatch.setattr(models, "download", lambda artifact, token: fetched.append(artifact))

    models.download_all(["qwen35-9b"], True, REPOSITORY, tmp_path, token=None)

    assert [a.destination.relative_to(tmp_path).parts[0] for a in fetched] == [
        "Qwen3.5-9B-Q4_K_M.gguf",
        "embedding",
    ]


def test_the_command_needs_something_to_download(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["python -m inference.models"])

    with pytest.raises(SystemExit):
        models.main()


def test_the_command_passes_the_profiles_and_token(tmp_path, monkeypatch):
    called = {}
    monkeypatch.setattr(models, "download_all", lambda *args: called.update(args=args))
    monkeypatch.setenv("HF_TOKEN", "hf")
    monkeypatch.setattr(
        sys,
        "argv",
        ["python -m inference.models", "--profiles", "qwen35-9b,gemma-4-e4b", "--embedding",
         "--models-dir", str(tmp_path)],
    )  # fmt: skip

    models.main()

    assert called["args"] == (["qwen35-9b", "gemma-4-e4b"], True, REPOSITORY, tmp_path, "hf")
