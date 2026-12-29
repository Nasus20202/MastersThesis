import itertools

import pytest
from conftest import fails

from inference import llama
from inference.vast import api, server

OFFER = api.Offer(1, "RTX 5090", 0.5, "Somewhere", 0.99, 64, 900)
SETTINGS = server.Settings("qwen35-9b", 8, 1, "abc123", "benchmark-run-1", "0.13.12")


def test_a_failed_vast_start_destroys_the_instance_and_shows_its_output(monkeypatch, capsys):
    destroyed = []
    monkeypatch.setattr(api, "create_instance", lambda *args, **kwargs: 42)
    monkeypatch.setattr(api, "show_instance", fails(RuntimeError("gone")))
    monkeypatch.setattr(api, "instance_logs", lambda *_: "CUDA error: out of memory")
    monkeypatch.setattr(api, "destroy_instance", destroyed.append)

    with pytest.raises(RuntimeError, match="gone"):
        server.start(OFFER, SETTINGS, llama_api_key="key", hf_token="")

    assert destroyed == [42]
    assert "CUDA error: out of memory" in capsys.readouterr().out


def test_a_vast_start_is_destroyed_even_when_its_output_cannot_be_read(monkeypatch):
    destroyed = []
    monkeypatch.setattr(api, "create_instance", lambda *args, **kwargs: 42)
    monkeypatch.setattr(server, "wait_for_ports", fails(KeyboardInterrupt))
    monkeypatch.setattr(api, "instance_logs", fails(OSError("down")))
    monkeypatch.setattr(api, "show_instance", fails(OSError("down")))
    monkeypatch.setattr(api, "destroy_instance", destroyed.append)

    with pytest.raises(KeyboardInterrupt):
        server.start(OFFER, SETTINGS, llama_api_key="key", hf_token="")

    assert destroyed == [42]


def test_the_instance_runs_the_image_of_a_local_cuda_run(monkeypatch):
    created = {}
    monkeypatch.setattr(api, "create_instance", lambda offer, **kwargs: created.update(kwargs))
    monkeypatch.setattr(server, "wait_for_ports", fails(SystemExit))
    monkeypatch.setattr(api, "instance_logs", lambda *_: "")
    monkeypatch.setattr(api, "show_instance", fails(OSError))
    monkeypatch.setattr(api, "destroy_instance", lambda _: None)

    with pytest.raises(SystemExit):
        server.start(OFFER, SETTINGS, llama_api_key="key", hf_token="")

    assert created["image"] == llama.image("cuda")
    assert created["image"].startswith("ghcr.io/ggml-org/llama.cpp:server-cuda-")
    assert "/abc123/inference/src/inference/vast/instance.sh" in created["command"]
    assert created["env"]["PROFILES"] == "qwen35-9b"
    assert created["env"]["UV_VERSION"] == "0.13.12"


def instance(
    status="running",
    ip="1.2.3.4",
    ports=None,
    message="",
    start_time=0.0,
    intended_status="running",
):
    return api.Instance(
        id=42,
        label="benchmark-run-1",
        status=status,
        status_message=message,
        public_ip=ip,
        ports=ports or {},
        price_per_hour=0.6,
        start_time=start_time,
        details={},
        intended_status=intended_status,
    )


BOTH_PORTS = {"8080/tcp": [{"HostPort": "41000"}], "8081/tcp": [{"HostPort": "41001"}]}


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(server.time, "sleep", lambda _: None)


def test_the_urls_are_known_once_vast_maps_both_ports(monkeypatch, no_sleep, capsys):
    states = iter(
        [
            instance("loading", ip="", message="pulling image"),
            instance("running", ports={"8080/tcp": [{"HostPort": "41000"}]}),
            instance("running", ports=BOTH_PORTS),
        ]
    )
    monkeypatch.setattr(api, "show_instance", lambda _: next(states))

    started = server.wait_for_ports(42)

    assert started == server.Server(42, "http://1.2.3.4:41000", "http://1.2.3.4:41001")
    assert started.outputs() == {
        "LLAMA_BASE_URL": "http://1.2.3.4:41000",
        "EMBEDDING_BASE_URL": "http://1.2.3.4:41001",
        "VAST_INSTANCE": "42",
    }
    log = capsys.readouterr().out
    assert "instance 42 loading: pulling image" in log
    assert log.count("instance 42 running") == 1  # each status once


def test_an_instance_that_exits_while_starting_is_an_error(monkeypatch, no_sleep):
    monkeypatch.setattr(api, "show_instance", lambda _: instance("exited"))

    with pytest.raises(RuntimeError, match="failed to start"):
        server.wait_for_ports(42)


def test_a_stopped_loading_instance_fails_fast(monkeypatch, no_sleep):
    monkeypatch.setattr(
        api, "show_instance", lambda _: instance("loading", intended_status="stopped")
    )

    with pytest.raises(RuntimeError, match="intended=stopped"):
        server.wait_for_ports(42)


def test_wait_for_ports_times_out_instead_of_hanging(monkeypatch, no_sleep):
    clock = itertools.count(0, 120)
    monkeypatch.setattr(server.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(api, "show_instance", lambda _: instance("loading"))

    with pytest.raises(TimeoutError, match="did not map ports within 10 min"):
        server.wait_for_ports(42, started=0)


SERVER = server.Server(42, "http://chat", "http://embedding")


def test_serving_means_both_servers_answer(monkeypatch, no_sleep):
    answers = iter([False, True, False, True, True])
    calls = []
    monkeypatch.setattr(llama, "healthy", lambda url, key: calls.append(url) or next(answers))

    server.wait_until_serving(SERVER, "key", started=server.time.monotonic())

    assert calls == ["http://chat", "http://chat", "http://embedding", "http://chat",
                     "http://embedding"]  # fmt: skip


def test_a_server_that_never_answers_times_out_and_reports_its_last_output(
    monkeypatch, no_sleep, capsys
):
    clock = itertools.count(0, 60)  # a minute per check
    monkeypatch.setattr(server.time, "monotonic", lambda: next(clock))
    monkeypatch.setattr(llama, "healthy", lambda *_: False)
    monkeypatch.setattr(api, "instance_logs", lambda *_: "downloading model\n")

    with pytest.raises(TimeoutError, match="did not serve within 30 min"):
        server.wait_until_serving(SERVER, "key", started=0)

    assert "last output: ['downloading model']" in capsys.readouterr().out


def test_a_started_server_is_destroyed_on_failure_but_returned_when_it_serves(monkeypatch):
    monkeypatch.setattr(api, "create_instance", lambda *args, **kwargs: 42)
    monkeypatch.setattr(server, "wait_for_ports", lambda *args, **kwargs: SERVER)
    monkeypatch.setattr(server, "wait_until_serving", lambda *_: None)
    monkeypatch.setattr(llama, "load_models", lambda *_: None)
    monkeypatch.setattr(api, "destroy_instance", fails(AssertionError("destroyed")))

    assert server.start(OFFER, SETTINGS, llama_api_key="key", hf_token="") == SERVER


DETAILS = {
    "id": 42, "label": "benchmark-run-1", "machine_id": 9, "host_id": 3,
    "gpu_name": "RTX 5090", "gpu_ram": 32607, "cpu_name": "EPYC", "cpu_ram": 128000,
    "cuda_max_good": 12.9, "driver_version": "575.57", "geolocation": "Poland, PL",
    "dph_total": 0.556, "reliability2": 0.995, "inet_down": 912,
    "ssh_key": "not recorded",
}  # fmt: skip


def test_provenance_records_the_hardware_price_and_build_but_not_the_rest(monkeypatch):
    monkeypatch.setattr(api, "show_instance", lambda _: instance_with(DETAILS))
    monkeypatch.setattr(llama, "build", lambda *_: "b10964-abc")

    record = server.provenance(SERVER, SETTINGS, "key")

    assert record["provider"] == "vast"
    assert record["build"] == "b10964-abc"
    assert record["settings"]["commit"] == "abc123"
    assert record["instance"]["gpu_name"] == "RTX 5090"
    assert "ssh_key" not in record["instance"]


def instance_with(details):
    return api.Instance(42, "benchmark-run-1", "running", "", "1.2.3.4", {}, 0.556, 0.0, details)


def test_the_summary_shows_the_rented_machine_and_who_started_it(monkeypatch):
    monkeypatch.setattr(api, "show_instance", lambda _: instance_with(DETAILS))
    monkeypatch.setattr(llama, "build", lambda *_: "b10964-abc")

    started_here = server.summary(server.provenance(SERVER, SETTINGS, "key"))
    reused = server.summary(server.provenance(SERVER, None, "key"))

    assert "| GPU | RTX 5090, 32 GB |" in started_here
    assert "| Price | $0.556/h with storage |" in started_here
    assert "| Host | Poland, PL, 128 GB RAM, driver 575.57 |" in started_here
    assert "| Profiles | qwen35-9b, 8 slots each |" in started_here
    assert "by an earlier run" in reused


def test_stopping_reports_the_cost_so_far(monkeypatch):
    destroyed = []
    monkeypatch.setattr(api.time, "time", lambda: 3600.0 * 2)
    monkeypatch.setattr(api, "show_instance", lambda _: instance(start_time=3600.0))
    monkeypatch.setattr(api, "destroy_instance", destroyed.append)

    message = server.stop(42)

    assert destroyed == [42]
    assert message == "destroyed instance 42 after 1.00 h, about $0.60 at $0.600/h"


def test_stopping_destroys_even_when_the_cost_is_unknown(monkeypatch):
    destroyed = []
    monkeypatch.setattr(api, "show_instance", fails(LookupError("gone")))
    monkeypatch.setattr(api, "destroy_instance", destroyed.append)

    assert server.stop(42) == "destroyed instance 42"
    assert destroyed == [42]


SAMPLE_PEM = "-----BEGIN CERTIFICATE-----\nMIIBtest\n-----END CERTIFICATE-----\n"


def test_extract_certificate_returns_last_pem_block():
    assert server.extract_certificate("no cert here") is None
    logs = f"boot\n{SAMPLE_PEM}more logs\n"
    assert server.extract_certificate(logs) == SAMPLE_PEM


def test_tls_start_sets_env_extracts_cert_and_uses_https(monkeypatch, tmp_path, no_sleep):
    created = {}
    cert_path = tmp_path / "server-vast.crt"
    tls_settings = server.Settings(
        "qwen35-9b", 8, 1, "abc123", "benchmark-run-1", "0.13.12", tls=True, tls_cert=str(cert_path)
    )
    monkeypatch.setattr(api, "create_instance", lambda *a, **kw: created.update(kw) or 42)
    monkeypatch.setattr(api, "show_instance", lambda _: instance("running", ports=BOTH_PORTS))
    monkeypatch.setattr(api, "instance_logs", lambda *_: f"[instance] cert:\n{SAMPLE_PEM}")
    seen_ca = []
    monkeypatch.setattr(
        llama, "healthy", lambda url, key, ca_file=None: seen_ca.append((url, ca_file)) or True
    )
    monkeypatch.setattr(
        llama, "load_models", lambda url, key, profs, ca_file=None: seen_ca.append((url, ca_file))
    )

    started = server.start(OFFER, tls_settings, llama_api_key="key", hf_token="")

    assert created["env"]["LLAMA_TLS"] == "1"
    assert started.llama_base_url == "https://1.2.3.4:41000"
    assert started.embedding_base_url == "https://1.2.3.4:41001"
    assert started.tls_cert == str(cert_path)
    assert cert_path.read_text() == SAMPLE_PEM
    assert started.outputs()["LLAMA_TLS_CERT"] == str(cert_path)
    assert all(ca == str(cert_path) for _, ca in seen_ca)


def test_fetch_peer_certificate_saves_pem(monkeypatch, tmp_path):
    monkeypatch.setattr(server.ssl, "get_server_certificate", lambda addr: SAMPLE_PEM)
    out = tmp_path / "peer.crt"

    assert server.fetch_peer_certificate("https://1.2.3.4:41000", out) == str(out)
    assert out.read_text() == SAMPLE_PEM

    with pytest.raises(ValueError, match="cannot extract host and port"):
        server.fetch_peer_certificate("https://1.2.3.4", out)
