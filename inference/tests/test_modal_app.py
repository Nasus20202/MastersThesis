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


class FakeVolume:
    committed = False

    def commit(self):
        self.committed = True


@pytest.mark.parametrize(
    ("role", "profiles", "embedding"),
    [("chat", ["qwen35-9b", "gemma-4-e4b"], False), ("embedding", [], True)],
)
def test_a_container_downloads_its_models_keeps_them_and_starts_its_server(
    definition, monkeypatch, role, profiles, embedding
):
    downloaded, started = {}, []
    monkeypatch.setattr(models, "download_all", lambda **kwargs: downloaded.update(kwargs))
    monkeypatch.setattr(
        definition.subprocess, "Popen", lambda args, cwd: started.append((args, cwd))
    )
    monkeypatch.setenv("HF_TOKEN", "hf")
    volume = FakeVolume()

    definition.serve(role, volume)

    assert downloaded == {
        "profiles": profiles,
        "embedding": embedding,
        "repository": Path("/repository"),
        "models": Path("/models"),
        "token": "hf",
    }
    assert volume.committed
    assert started == [(["./serve.sh", role], Path("/repository/inference"))]
