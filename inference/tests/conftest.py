import pytest

from inference import llama


def fails(error: BaseException):
    """A stand-in for a call that raises error."""

    def call(*args, **kwargs):
        raise error

    return call


@pytest.fixture
def outside_actions(monkeypatch):
    """No GitHub Actions files, as when run on a laptop."""
    for variable in ["GITHUB_ACTIONS", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"]:
        monkeypatch.delenv(variable, raising=False)


@pytest.fixture
def actions(tmp_path, monkeypatch):
    """GitHub Actions' output and summary files; returns their paths."""
    files = {"output": tmp_path / "output", "summary": tmp_path / "summary"}
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_OUTPUT", str(files["output"]))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(files["summary"]))
    return files


@pytest.fixture
def modal_env(monkeypatch):
    """What python -m inference.modal up sets before importing the app."""
    values = {
        "INFERENCE_APP": "benchmark-test",
        "INFERENCE_GPU": "L4",
        "INFERENCE_CUDA_IMAGE": llama.image("cuda"),
        "INFERENCE_CPU_IMAGE": llama.image("cpu"),
        "INFERENCE_REPOSITORY_ROOT": str(llama.REPOSITORY_ROOT),
        "INFERENCE_UV_VERSION": "0.13.12",
        "PROFILES": "qwen35-9b,gemma-4-e4b",
        "LLAMA_PARALLEL": "8",
        "LLAMA_MODELS_MAX": "2",
        "LLAMA_API_KEY": "key",
    }
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    return values
