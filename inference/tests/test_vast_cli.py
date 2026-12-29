import json
import sys

import pytest
from conftest import fails

from inference import llama
from inference.vast import __main__ as cli
from inference.vast import api, server

OFFER = api.Offer(7, "RTX 5090", 0.556, "Poland, PL", 0.995, 128, 912)
SERVER = server.Server(42, "http://1.2.3.4:41000", "http://1.2.3.4:41001")
RECORD = {"provider": "vast", "settings": None}


def run(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["python -m inference.vast", *args])
    cli.main()


@pytest.fixture
def keys(monkeypatch):
    monkeypatch.setenv("LLAMA_API_KEY", "key")
    monkeypatch.setenv("HF_TOKEN", "hf")


@pytest.fixture
def published(monkeypatch):
    monkeypatch.setattr(server, "provenance", lambda *_: RECORD)
    monkeypatch.setattr(server, "summary", lambda record: "## Vast.ai server")


UP = ["up", "--gpu", "RTX 5090", "--max-price", "0.65", "--profiles", "qwen35-9b",
      "--commit", "abc123", "--label", "benchmark-run-1"]  # fmt: skip


def test_up_rents_the_cheapest_offer_and_publishes_the_server(
    monkeypatch, tmp_path, actions, keys, published, capsys
):
    started = []
    monkeypatch.setattr(api, "search_offers", lambda gpu, price: [OFFER, OFFER])
    monkeypatch.setattr(llama, "uv_version", lambda: "0.13.12")
    monkeypatch.setattr(server, "start", lambda *args: started.append(args) or SERVER)

    run(monkeypatch, *UP, "--server-json", str(tmp_path / "server.json"))

    offer, settings, api_key, hf_token = started[0]
    assert offer == OFFER and (api_key, hf_token) == ("key", "hf")
    assert settings == server.Settings("qwen35-9b", 8, 1, "abc123", "benchmark-run-1", "0.13.12")
    assert json.loads((tmp_path / "server.json").read_text()) == RECORD
    assert "VAST_INSTANCE=42" in actions["output"].read_text()
    assert "## Vast.ai server" in actions["summary"].read_text()
    assert "LLAMA_BASE_URL=http://1.2.3.4:41000" in capsys.readouterr().out


def test_up_without_an_offer_under_the_price_fails_before_renting(monkeypatch, actions, keys):
    monkeypatch.setattr(api, "search_offers", lambda *_: [])
    monkeypatch.setattr(server, "start", fails(AssertionError("rented")))

    with pytest.raises(SystemExit, match="No RTX 5090 offer at most \\$0.65/h"):
        run(monkeypatch, *UP)

    assert "raise max_price" in actions["summary"].read_text()


def test_a_failed_up_says_the_instance_was_destroyed(monkeypatch, actions, keys):
    monkeypatch.setattr(api, "search_offers", lambda *_: [OFFER])
    monkeypatch.setattr(llama, "uv_version", lambda: "0.13.12")
    monkeypatch.setattr(server, "start", fails(TimeoutError("no answer")))

    with pytest.raises(TimeoutError):
        run(monkeypatch, *UP)

    assert "instance was destroyed" in actions["summary"].read_text()


def test_up_falls_back_to_the_second_offer_when_the_first_fails_to_start(
    monkeypatch, tmp_path, actions, keys, published
):
    second = api.Offer(8, "RTX 5090", 0.59, "Quebec, CA", 0.99, 64, 800, 0.01)
    tried = []

    def start(offer, *_):
        tried.append(offer.id)
        if offer.id == OFFER.id:
            raise RuntimeError("instance failed to start")
        return SERVER

    monkeypatch.setattr(api, "search_offers", lambda *_: [OFFER, second])
    monkeypatch.setattr(llama, "uv_version", lambda: "0.13.12")
    monkeypatch.setattr(server, "start", start)

    run(monkeypatch, *UP, "--server-json", str(tmp_path / "server.json"))

    assert tried == [OFFER.id, second.id]
    assert "VAST_INSTANCE=42" in actions["output"].read_text()


def test_use_publishes_a_serving_instance_started_earlier(
    monkeypatch, tmp_path, actions, keys, published
):
    loaded = []
    monkeypatch.setattr(server, "wait_for_ports", lambda _: SERVER)
    monkeypatch.setattr(llama, "healthy", lambda *_: True)
    monkeypatch.setattr(llama, "load_models", lambda *args: loaded.append(args))

    run(
        monkeypatch,
        "use",
        "42",
        "--profiles",
        "qwen35-9b",
        "--server-json",
        str(tmp_path / "server.json"),
    )

    assert loaded == [("http://1.2.3.4:41000", "key", "qwen35-9b")]
    assert "EMBEDDING_BASE_URL=http://1.2.3.4:41001" in actions["output"].read_text()


def test_use_with_tls_fetches_missing_cert_and_passes_ca_file(
    monkeypatch, tmp_path, actions, keys, published
):
    https_server = server.Server(42, "https://1.2.3.4:41000", "https://1.2.3.4:41001")
    cert = tmp_path / "server.crt"
    fetched = []
    loaded = []
    monkeypatch.setattr(server, "wait_for_ports", lambda iid, tls=False: https_server)
    monkeypatch.setattr(
        server,
        "fetch_peer_certificate",
        lambda url, dest: fetched.append((url, str(dest))) or str(dest),
    )
    monkeypatch.setattr(llama, "healthy", lambda url, key, ca_file=None: ca_file == str(cert))
    monkeypatch.setattr(
        llama, "load_models", lambda url, key, profs, ca_file=None: loaded.append((url, ca_file))
    )

    run(
        monkeypatch,
        "use",
        "42",
        "--tls",
        "--tls-cert",
        str(cert),
        "--profiles",
        "qwen35-9b",
        "--server-json",
        str(tmp_path / "server.json"),
    )

    assert fetched == [("https://1.2.3.4:41000", str(cert))]
    assert loaded == [("https://1.2.3.4:41000", str(cert))]
    assert f"LLAMA_TLS_CERT={cert}" in actions["output"].read_text()


def test_use_refuses_an_instance_that_does_not_serve(monkeypatch, keys):
    monkeypatch.setattr(server, "wait_for_ports", lambda _: SERVER)
    monkeypatch.setattr(llama, "healthy", lambda url, _: url == SERVER.llama_base_url)

    with pytest.raises(SystemExit, match="instance 42 does not serve"):
        run(monkeypatch, "use", "42")


def test_use_fails_fast_when_the_requested_profile_does_not_load(monkeypatch, keys):
    monkeypatch.setattr(server, "wait_for_ports", lambda _: SERVER)
    monkeypatch.setattr(llama, "healthy", lambda *_: True)
    monkeypatch.setattr(llama, "load_models", fails(RuntimeError("adapter missing")))

    with pytest.raises(RuntimeError, match="adapter missing"):
        run(monkeypatch, "use", "42", "--profiles", "qwen35-9b-lora-qwen35-9b-data")


def test_down_label_destroys_every_instance_of_the_run(monkeypatch, actions):
    monkeypatch.setattr(api, "instance_ids", lambda label: [1, 3])
    monkeypatch.setattr(server, "stop", lambda instance_id: f"destroyed instance {instance_id}")

    run(monkeypatch, "down-label", "benchmark-run-1")

    summary = actions["summary"].read_text()
    assert "- destroyed instance 1\n- destroyed instance 3" in summary


def test_down_label_with_nothing_running_says_so(monkeypatch, actions):
    monkeypatch.setattr(api, "instance_ids", lambda label: [])

    run(monkeypatch, "down-label", "benchmark-run-1")

    assert "No instance was running." in actions["summary"].read_text()


def test_down_destroys_one_instance(monkeypatch, actions):
    monkeypatch.setattr(server, "stop", lambda instance_id: f"destroyed instance {instance_id}")

    run(monkeypatch, "down", "42")

    assert "destroyed instance 42" in actions["summary"].read_text()


def test_plan_lists_the_cheapest_five_offers(monkeypatch, capsys):
    monkeypatch.setattr(api, "search_offers", lambda *_: [OFFER] * 7)

    run(monkeypatch, "plan", "--gpu", "RTX 5090", "--max-price", "0.65")

    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 5
    assert lines[0] == f"7\t{OFFER.describe()}"


def test_status_and_logs_print_what_vast_reports(monkeypatch, capsys):
    monkeypatch.setattr(
        api, "show_instance",
        lambda _: api.Instance(42, "", "running", "", "", {}, 0.6, 0.0, {"id": 42}),
    )  # fmt: skip
    monkeypatch.setattr(api, "instance_logs", lambda instance_id, lines: f"last {lines} lines")

    run(monkeypatch, "status", "42")
    run(monkeypatch, "logs", "42", "--lines", "5")

    assert capsys.readouterr().out == '{\n  "id": 42\n}\nlast 5 lines\n'
