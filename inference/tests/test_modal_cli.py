import json
import sys

import modal
import pytest
from conftest import fails

from inference import llama
from inference.modal import __main__ as cli

CHAT, EMBEDDING = "https://chat.modal.run", "https://embedding.modal.run"


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["python -m inference.modal", *args])
    cli.main()


class FakeDict(dict):
    def put(self, key, value):
        self[key] = value


class FakeApp:
    def __init__(self):
        self.deployed = False

    def deploy(self):
        self.deployed = True


@pytest.fixture
def deployment(monkeypatch, modal_env):
    """Modal's deploy and URLs, and the stops the command asks for. modal_env
    lets monkeypatch restore the variables up sets."""
    app, stopped = FakeApp(), []
    module = type(sys)("inference.modal.app")
    module.app = app
    monkeypatch.setitem(sys.modules, "inference.modal.app", module)
    urls = {"Chat": CHAT, "Embedding": EMBEDDING}

    class FakeServer:
        def __init__(self, name):
            self.name = name

        def get_url(self):
            return urls[self.name]

    monkeypatch.setattr(modal.Server, "from_name", lambda app, name: FakeServer(name))
    failures = FakeDict()
    monkeypatch.setattr(llama, "load_models", lambda *_: None)
    monkeypatch.setattr(modal.Dict, "from_name", lambda name, **_: failures)
    monkeypatch.setattr(cli, "down", lambda name: stopped.append(name) or f"stopped app {name}")
    monkeypatch.setattr(llama, "uv_version", lambda: "0.13.12")
    monkeypatch.setattr(llama, "build", lambda *_: "b10964-abc")
    monkeypatch.setattr(cli.time, "sleep", lambda _: None)
    return app, stopped, failures


UP = ["up", "--gpu", "A10", "--profiles", "qwen35-9b", "--app", "benchmark-run-1"]


def test_up_deploys_and_publishes_both_urls_once_they_answer(
    monkeypatch, tmp_path, actions, deployment, capsys
):
    app, stopped, _ = deployment
    answers = iter([False, True, True])
    monkeypatch.setattr(llama, "healthy", lambda *_: next(answers))

    run(monkeypatch, *UP, "--server-json", str(tmp_path / "server.json"))

    assert app.deployed and stopped == []
    record = json.loads((tmp_path / "server.json").read_text())
    assert record["provider"] == "modal" and record["build"] == "b10964-abc"
    assert record["settings"]["gpu"] == "A10"
    assert f"LLAMA_BASE_URL={CHAT}" in actions["output"].read_text()
    assert "| GPU | A10 (chat); 2 CPU cores (embedding) |" in actions["summary"].read_text()
    assert f"EMBEDDING_BASE_URL={EMBEDDING}" in capsys.readouterr().out


def test_up_gives_the_app_its_settings_through_the_environment(monkeypatch, tmp_path, deployment):
    monkeypatch.setattr(llama, "healthy", lambda *_: True)

    run(monkeypatch, *UP, "--slots", "4", "--server-json", str(tmp_path / "server.json"))

    assert cli.os.environ["INFERENCE_GPU"] == "A10"
    assert cli.os.environ["LLAMA_PARALLEL"] == "4"
    assert cli.os.environ["INFERENCE_CUDA_IMAGE"] == llama.image("cuda")


def test_an_up_that_never_serves_stops_the_app(monkeypatch, actions, deployment):
    _, stopped, _ = deployment
    clock = iter(range(0, 10**6, 60))
    monkeypatch.setattr(cli.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(llama, "healthy", lambda *_: False)

    with pytest.raises(TimeoutError, match="did not answer within 35 min"):
        run(monkeypatch, *UP)

    assert stopped == ["benchmark-run-1"]
    assert "the app was stopped" in actions["summary"].read_text()


def test_a_failed_deploy_stops_the_app_too(monkeypatch, actions, deployment):
    app, stopped, _ = deployment
    app.deploy = fails(modal.exception.InvalidError("bad image"))

    with pytest.raises(modal.exception.InvalidError):
        run(monkeypatch, *UP)

    assert stopped == ["benchmark-run-1"]


def test_down_stops_the_app_and_tolerates_one_already_gone(monkeypatch, actions):
    stopped = []

    class FakeApp:
        def stop(self):
            stopped.append(True)

    def lookup(name):
        if name == "gone":
            raise modal.exception.NotFoundError(name)
        return FakeApp()

    monkeypatch.setattr(modal.App, "lookup", lookup)
    deleted = []

    def delete(_manager, name, **_):
        deleted.append(name)
        if name == "gone-failures":
            raise modal.exception.NotFoundError(name)

    monkeypatch.setattr(type(modal.Dict.objects), "delete", delete)

    run(monkeypatch, "down", "--app", "benchmark-run-1")
    run(monkeypatch, "down", "--app", "gone")

    assert stopped == [True]
    assert deleted == ["benchmark-run-1-failures", "gone-failures"]
    summary = actions["summary"].read_text()
    assert "stopped app benchmark-run-1" in summary and "no app gone" in summary


def test_up_can_put_the_embedding_server_on_a_gpu(monkeypatch, tmp_path, actions, deployment):
    monkeypatch.setattr(llama, "healthy", lambda *_: True)

    run(monkeypatch, *UP, "--embedding-gpu", "T4", "--server-json", str(tmp_path / "server.json"))

    assert cli.os.environ["INFERENCE_EMBEDDING_GPU"] == "T4"
    record = json.loads((tmp_path / "server.json").read_text())
    assert record["embedding_image"] == llama.image("cuda")
    assert "| GPU | A10 (chat); T4 (embedding) |" in actions["summary"].read_text()


def test_up_stops_the_app_as_soon_as_a_container_reports_a_failed_start(
    monkeypatch, actions, deployment
):
    _, stopped, failures = deployment
    failures.put("chat", "PermissionError: [Errno 13] Permission denied: './serve.sh'")
    monkeypatch.setattr(llama, "healthy", lambda *_: False)

    with pytest.raises(RuntimeError, match="Permission denied"):
        run(monkeypatch, *UP)

    assert stopped == ["benchmark-run-1"]


def test_up_stops_the_app_when_a_model_does_not_load(monkeypatch, actions, deployment):
    _, stopped, _ = deployment
    monkeypatch.setattr(llama, "healthy", lambda *_: True)
    monkeypatch.setattr(llama, "load_models", fails(RuntimeError("did not load: out of memory")))

    with pytest.raises(RuntimeError, match="out of memory"):
        run(monkeypatch, *UP)

    assert stopped == ["benchmark-run-1"]
