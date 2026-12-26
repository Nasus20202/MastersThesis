import time

import pytest

from inference.vast import api

RECORD = {
    "id": 42,
    "label": "benchmark-run-1",
    "actual_status": "running",
    "status_msg": "  success, running ghcr.io/ggml-org/llama.cpp  ",
    "public_ipaddr": "1.2.3.4",
    "ports": {"8080/tcp": [{"HostIp": "0.0.0.0", "HostPort": "41000"}]},
    "dph_total": 0.556,
    "start_date": 1000.0,
}


class FakeVast:
    """Vast's SDK client: records the calls and answers like the real one."""

    def __init__(self, offers=(), instances=(), record=None):
        self.calls = []
        self.offers, self.instances, self.record = list(offers), list(instances), record

    def search_offers(self, **kwargs):
        self.calls.append(("search_offers", kwargs))
        return self.offers

    def create_instance(self, offer_id, **kwargs):
        self.calls.append(("create_instance", offer_id, kwargs))
        return {"success": True, "new_contract": 42}

    def show_instance(self, instance_id):
        return self.record

    def show_instances(self):
        return self.instances

    def logs(self, instance_id, tail):
        self.calls.append(("logs", instance_id, tail))
        return "llama-server listening"

    def destroy_instance(self, instance_id):
        self.calls.append(("destroy_instance", instance_id))


@pytest.fixture
def vast(monkeypatch):
    fake = FakeVast()
    monkeypatch.setattr(api, "client", lambda: fake)
    return fake


def test_offers_are_searched_for_the_named_gpu_under_the_price_cheapest_first(vast):
    vast.offers = [
        {"id": 7, "gpu_name": "RTX 5090", "dph_total": 0.556, "geolocation": "Poland, PL",
         "reliability2": 0.995, "cpu_ram": 128000, "inet_down": 912.4, "inet_down_cost": 0.003},
        {"id": 8, "gpu_name": "RTX 5090", "dph_total": 0.6, "cpu_ram": 64000, "inet_down": 600,
         "reliability": 0.99},
    ]  # fmt: skip

    offers = api.search_offers("RTX 5090", 0.65)

    _, search = vast.calls[0]
    terms = search["query"].split()
    assert "gpu_name=RTX_5090" in terms
    assert "dph_total<=0.65" in terms
    assert "num_gpus=1" in terms
    assert f"inet_down_cost<={api.MAX_DOWNLOAD_COST_PER_GB}" in terms
    assert "geolocation!=CN" in terms
    assert search["order"] == "dph_total" and search["storage"] == api.DISK_GB
    assert offers[0] == api.Offer(7, "RTX 5090", 0.556, "Poland, PL", 0.995, 128, 912, 0.003)
    assert offers[1].location == "unknown location" and offers[1].reliability == 0.99
    assert offers[1].download_cost_per_gb == 0.0


def test_an_offer_describes_what_a_run_rents():
    offer = api.Offer(7, "RTX 5090", 0.556, "Poland, PL", 0.995, 128, 912, 0.003)

    assert offer.describe() == (
        "RTX 5090, $0.556/h, Poland, PL, reliability 99.5%, 128 GB RAM, 912 Mbps down ($0.003/GB)"
    )


def test_an_instance_runs_the_command_as_the_images_entrypoint_with_both_ports_open(vast):
    instance_id = api.create_instance(
        7, image="llama:cuda", label="benchmark-run-1", env={"PROFILES": "qwen35-9b"},
        command="echo hi",
    )  # fmt: skip

    _, offer_id, created = vast.calls[0]
    assert (instance_id, offer_id) == (42, 7)
    assert created["runtype"] == "args"
    assert created["onstart_cmd"] == "bash" and created["args"] == ["-c", "echo hi"]
    assert created["cancel_unavail"] is True
    assert created["env"] == {"-p 8080:8080": "1", "-p 8081:8081": "1", "PROFILES": "qwen35-9b"}
    assert created["disk"] == api.DISK_GB and created["label"] == "benchmark-run-1"


def test_an_instance_record_becomes_typed(vast, monkeypatch):
    vast.record = RECORD
    monkeypatch.setattr(time, "time", lambda: 1000.0 + 1800)

    instance = api.show_instance(42)

    assert instance.status == "running"
    assert instance.status_message == "success, running ghcr.io/ggml-org/llama.cpp"
    assert instance.public_ip == "1.2.3.4"
    assert instance.host_port(8080) == "41000"
    assert instance.host_port(8081) == ""
    assert instance.hours() == 0.5
    assert instance.details is RECORD


def test_a_new_instance_is_pending_until_vast_reports_more(vast):
    vast.record = {"id": 42}

    instance = api.show_instance(42)

    assert (instance.status, instance.public_ip, instance.ports, instance.hours()) == (
        "pending", "", {}, 0.0
    )  # fmt: skip


def test_a_missing_instance_is_an_error(vast):
    vast.record = None

    with pytest.raises(LookupError, match="instance 42 not found"):
        api.show_instance(42)


def test_instances_are_found_again_by_label(vast):
    vast.instances = [{"id": 1, "label": "benchmark-run-1"}, {"id": 2, "label": "other"},
                      {"id": 3, "label": "benchmark-run-1"}, {"id": 4}]  # fmt: skip

    assert api.instance_ids("benchmark-run-1") == [1, 3]


def test_logs_and_destroy_go_to_the_instance(vast):
    assert api.instance_logs(42, 80) == "llama-server listening"
    api.destroy_instance(42)

    assert vast.calls == [("logs", 42, "80"), ("destroy_instance", 42)]
