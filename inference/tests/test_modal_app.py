import importlib
import sys
from pathlib import Path

import modal
import pytest

from inference import models


@pytest.fixture
def definition(modal_env):
    sys.modules.pop("inference.modal.app", None)
    yield importlib.import_module("inference.modal.app")
    sys.modules.pop("inference.modal.app", None)


def test_the_app_defines_a_gpu_chat_server_and_a_cpu_embedding_server(definition):
    assert definition.app.name == "benchmark-test"
    assert isinstance(definition.Chat, modal.Server)
    assert isinstance(definition.Embedding, modal.Server)


def test_the_containers_get_the_settings_of_the_deploy(definition):
    assert definition.environment["PROFILES"] == "qwen35-9b,gemma-4-e4b"
    assert definition.environment["LLAMA_PARALLEL"] == "8"
    assert definition.environment["INFERENCE_GPU"] == "L4"
    assert definition.environment["INFERENCE_EMBEDDING_GPU"] == ""
    assert "LLAMA_API_KEY" not in definition.environment  # a secret, not plain env


def test_the_embedding_server_runs_on_cpu_unless_given_a_gpu(modal_env, monkeypatch):
    sys.modules.pop("inference.modal.app", None)
    assert importlib.import_module("inference.modal.app").EMBEDDING_GPU is None
    monkeypatch.setenv("INFERENCE_EMBEDDING_GPU", "T4")
    sys.modules.pop("inference.modal.app", None)
    definition = importlib.import_module("inference.modal.app")
    sys.modules.pop("inference.modal.app", None)
    assert definition.EMBEDDING_GPU == "T4"
    assert definition.environment["INFERENCE_EMBEDDING_GPU"] == "T4"


class FakeProcess:
    def __init__(self, exited=None):
        self.returncode = exited

    def poll(self):
        return self.returncode


class FakeVolume:
    committed = False

    def commit(self):
        self.committed = True


@pytest.mark.parametrize(
    ("role", "port", "profiles", "embedding"),
    [("chat", 8080, ["qwen35-9b", "gemma-4-e4b"], False), ("embedding", 8081, [], True)],
)
def test_a_container_downloads_its_models_keeps_them_and_starts_its_server(
    definition, monkeypatch, role, port, profiles, embedding
):
    downloaded, started, asked = {}, [], []
    monkeypatch.setattr(models, "download_all", lambda **kwargs: downloaded.update(kwargs))
    monkeypatch.setattr(
        definition.subprocess,
        "Popen",
        lambda args, cwd: started.append((args, cwd)) or FakeProcess(),
    )
    monkeypatch.setattr(definition.llama, "healthy", lambda url, key: asked.append(url) or True)
    monkeypatch.setenv("HF_TOKEN", "hf")
    volume = FakeVolume()

    definition.serve(role, volume, port)

    assert downloaded == {
        "profiles": profiles,
        "embedding": embedding,
        "repository": Path("/repository"),
        "models": Path("/models"),
        "token": "hf",
    }
    assert volume.committed
    assert started == [(["bash", "serve.sh", role], Path("/repository/inference"))]
    assert asked == [f"http://127.0.0.1:{port}"]


def test_a_server_that_exits_before_answering_reports_the_failure(definition, monkeypatch):
    reported = {}
    monkeypatch.setattr(models, "download_all", lambda **kwargs: None)
    monkeypatch.setattr(definition.subprocess, "Popen", lambda args, cwd: FakeProcess(exited=1))
    monkeypatch.setattr(definition.llama, "healthy", lambda url, key: False)
    monkeypatch.setattr(
        definition.failures, "put", lambda key, value: reported.update({key: value})
    )

    with pytest.raises(RuntimeError, match="exited with code 1"):
        definition.serve("chat", FakeVolume(), 8080)

    assert reported == {"chat": "RuntimeError: serve.sh chat exited with code 1"}
