"""Starts the benchmark's model server on a rented Vast.ai GPU and stops it.

The instance runs inference/src/inference/vast/instance.sh at the given commit:
it downloads the models with the locked inference.models and serves both with
inference/serve.sh. Every failure or
cancellation after renting destroys the instance, so nothing is billed after
this process ends without a working server.
"""

import re
import ssl
import time
import urllib.parse
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from inference import github, llama
from inference.vast import api

REPOSITORY = "Nasus20202/MastersThesis"
# Model downloads take most of the start; a host at 500 Mbps needs ~10 minutes.
# The repository, uv and its Python add about a minute.
START_TIMEOUT_SECONDS = 30 * 60
# Waiting for Vast to pull the image and map ports should not hang forever.
PORTS_TIMEOUT_SECONDS = 10 * 60
POLL_SECONDS = 15
FAILED_STATUSES = {"exited", "error", "offline"}
CERT_PATTERN = re.compile(r"-----BEGIN CERTIFICATE-----\s+.*?-----END CERTIFICATE-----", re.DOTALL)


@dataclass(frozen=True)
class Settings:
    profiles: str  # comma-separated model profiles of benchmark/model-profiles
    slots: int  # agents served at once per model (llama.cpp --parallel)
    models_max: int  # models loaded at once (llama.cpp --models-max)
    commit: str  # the pushed commit the instance fetches its files from
    label: str  # Vast label, to find the instance again
    uv_version: str  # the uv the instance runs the locked downloader with
    tls: bool = False  # enable self-signed HTTPS on llama-server
    tls_cert: str = ""  # local path where the fetched server certificate PEM is written


@dataclass(frozen=True)
class Server:
    instance_id: int
    llama_base_url: str
    embedding_base_url: str
    tls_cert: str | None = None

    def outputs(self) -> dict[str, str]:
        result = {
            "LLAMA_BASE_URL": self.llama_base_url,
            "EMBEDDING_BASE_URL": self.embedding_base_url,
            "VAST_INSTANCE": str(self.instance_id),
        }
        if self.tls_cert:
            result["LLAMA_TLS_CERT"] = self.tls_cert
        return result


def log(message: str) -> None:
    llama.log("vast", message)


def extract_certificate(logs: str) -> str | None:
    """Returns the last PEM certificate block printed by instance.sh, if any."""
    matches = CERT_PATTERN.findall(logs)
    return f"{matches[-1].strip()}\n" if matches else None


def fetch_peer_certificate(base_url: str, destination: str | Path) -> str:
    """Fetches the server's leaf PEM certificate for an existing HTTPS instance."""
    parsed = urllib.parse.urlparse(base_url)
    if not parsed.hostname or not parsed.port:
        raise ValueError(f"cannot extract host and port from {base_url}")
    pem = ssl.get_server_certificate((parsed.hostname, parsed.port))
    path = Path(destination)
    path.write_text(pem)
    return str(path)


def wait_for_certificate(instance_id: int, destination: str | Path, started: float) -> str:
    """Waits until instance.sh logs its ephemeral self-signed certificate PEM
    over Vast's authenticated HTTPS API and saves it to destination."""
    log(f"waiting for instance {instance_id} TLS certificate")
    while True:
        pem = extract_certificate(api.instance_logs(instance_id, 400))
        if pem:
            path = Path(destination)
            path.write_text(pem)
            log(f"saved TLS certificate to {path}")
            return str(path)
        if time.monotonic() - started > START_TIMEOUT_SECONDS:
            minutes = START_TIMEOUT_SECONDS // 60
            raise TimeoutError(
                f"instance {instance_id} did not publish a TLS certificate within {minutes} min"
            )
        time.sleep(POLL_SECONDS)


def start(offer: api.Offer, settings: Settings, llama_api_key: str, hf_token: str) -> Server:
    image = llama.image("cuda")
    log(f"renting offer {offer.id}: {offer.describe()}")
    log(f"image {image}, commit {settings.commit}")
    log(f"profiles {settings.profiles}, {settings.slots} slots per model")
    script = (
        f"https://raw.githubusercontent.com/{REPOSITORY}/{settings.commit}"
        "/inference/src/inference/vast/instance.sh"
    )
    env = {
        "REPO_SHA": settings.commit,
        "UV_VERSION": settings.uv_version,
        "PROFILES": settings.profiles,
        "LLAMA_PARALLEL": str(settings.slots),
        "LLAMA_MODELS_MAX": str(settings.models_max),
        "LLAMA_API_KEY": llama_api_key,
        "HF_TOKEN": hf_token,
    }
    if settings.tls:
        env["LLAMA_TLS"] = "1"
    instance_id = api.create_instance(
        offer.id,
        image=image,
        label=settings.label,
        command=f"curl -fsSL {script} | bash",
        env=env,
    )
    log(f"rented instance {instance_id} ({settings.label}); billed until destroyed")
    started = time.monotonic()
    try:
        server = wait_for_ports(instance_id, started=started, tls=settings.tls)
        if settings.tls:
            cert_path = wait_for_certificate(
                instance_id, settings.tls_cert or "vast-server.crt", started
            )
            server = replace(server, tls_cert=cert_path)
        wait_until_serving(server, llama_api_key, started)
        log("loading each model once")
        if server.tls_cert:
            llama.load_models(
                server.llama_base_url, llama_api_key, settings.profiles, ca_file=server.tls_cert
            )
        else:
            llama.load_models(server.llama_base_url, llama_api_key, settings.profiles)
    except BaseException:
        # Also on Ctrl-C and on a cancelled workflow (SIGTERM, see __main__).
        log(f"start failed after {(time.monotonic() - started) / 60:.0f} min")
        try:
            output = api.instance_logs(instance_id, 80)
        except Exception as error:  # the logs only explain; destroying matters
            output = f"(no output: {error})"
        github.log_group(f"Last output of instance {instance_id}", output)
        stop(instance_id)
        raise
    log(f"serving after {(time.monotonic() - started) / 60:.0f} min")
    return server


def wait_for_ports(instance_id: int, started: float | None = None, *, tls: bool = False) -> Server:
    """Waits until Vast has started the container and mapped both ports,
    logging every status the instance passes through."""
    started = time.monotonic() if started is None else started
    scheme = "https" if tls else "http"
    last_status = ""
    while True:
        instance = api.show_instance(instance_id)
        status = f"{instance.status}: {instance.status_message[:160]}"
        if status != last_status:
            log(f"instance {instance_id} {status}")
            last_status = status
        if instance.status in FAILED_STATUSES or instance.intended_status == "stopped":
            raise RuntimeError(
                f"instance {instance_id} failed to start "
                f"(status={instance.status}, intended={instance.intended_status or 'unknown'})"
            )
        chat, embedding = instance.host_port(8080), instance.host_port(8081)
        if instance.public_ip and chat and embedding:
            return Server(
                instance_id=instance_id,
                llama_base_url=f"{scheme}://{instance.public_ip}:{chat}",
                embedding_base_url=f"{scheme}://{instance.public_ip}:{embedding}",
            )
        if time.monotonic() - started > PORTS_TIMEOUT_SECONDS:
            minutes = PORTS_TIMEOUT_SECONDS // 60
            raise TimeoutError(
                f"instance {instance_id} did not map ports within {minutes} min "
                f"(last status: {instance.status})"
            )
        time.sleep(POLL_SECONDS)


def wait_until_serving(server: Server, llama_api_key: str, started: float) -> None:
    """Waits until both servers answer /health, logging the instance's latest
    output line every two minutes."""
    log(f"ports mapped: chat {server.llama_base_url}, embedding {server.embedding_base_url}")
    log("waiting for the model downloads and the servers")
    next_report = time.monotonic() + 120

    def is_healthy(url: str) -> bool:
        if server.tls_cert:
            return llama.healthy(url, llama_api_key, ca_file=server.tls_cert)
        return llama.healthy(url, llama_api_key)

    while not (is_healthy(server.llama_base_url) and is_healthy(server.embedding_base_url)):
        elapsed = time.monotonic() - started
        if elapsed > START_TIMEOUT_SECONDS:
            minutes = START_TIMEOUT_SECONDS // 60
            raise TimeoutError(f"instance {server.instance_id} did not serve within {minutes} min")
        if time.monotonic() >= next_report:
            lines = api.instance_logs(server.instance_id, 1).strip().splitlines()
            log(f"still starting after {elapsed / 60:.0f} min; last output: {lines[-1:]}")
            next_report = time.monotonic() + 120
        time.sleep(POLL_SECONDS)


def provenance(server: Server, settings: Settings | None, llama_api_key: str) -> dict:
    """What a run records about its server: the hardware, price and llama.cpp
    build, with settings None for an instance started by an earlier run."""
    details = api.show_instance(server.instance_id).details
    hardware = [
        "id", "label", "machine_id", "host_id", "gpu_name", "gpu_ram", "cpu_name", "cpu_ram",
        "cuda_max_good", "driver_version", "geolocation", "dph_total", "reliability2", "inet_down",
        "inet_down_cost",
    ]  # fmt: skip
    build_info = (
        llama.build(server.llama_base_url, llama_api_key, ca_file=server.tls_cert)
        if server.tls_cert
        else llama.build(server.llama_base_url, llama_api_key)
    )
    return {
        "provider": "vast",
        "image": llama.image("cuda"),
        "build": build_info,
        "settings": asdict(settings) if settings else None,
        "instance": {key: details.get(key) for key in hardware},
    }


def summary(record: dict) -> str:
    instance, settings = record["instance"], record["settings"]
    rows = [
        ("Instance", f"{instance['id']} ({instance['label']})"),
        ("GPU", f"{instance['gpu_name']}, {instance['gpu_ram'] / 1024:.0f} GB"),
        ("Price", f"${instance['dph_total']:.3f}/h with storage"),
        (
            "Host",
            f"{instance['geolocation']}, {instance['cpu_ram'] / 1000:.0f} GB RAM, "
            f"driver {instance['driver_version']}",
        ),
        ("Image", f"`{record['image']}`"),
        ("llama.cpp", record["build"]),
    ]
    if settings:
        rows.append(("Profiles", f"{settings['profiles']}, {settings['slots']} slots each"))
    else:
        rows.append(("Started", "by an earlier run; it keeps running after this one"))
    return github.table("Vast.ai server", rows)


def stop(instance_id: int) -> str:
    """Destroys the instance; returns what it ran for and about what it cost."""
    try:
        instance = api.show_instance(instance_id)
        hours, price = instance.hours(), instance.price_per_hour
        cost = f" after {hours:.2f} h, about ${hours * price:.2f} at ${price:.3f}/h"
    except Exception:  # the cost only informs; destroying matters
        cost = ""
    api.destroy_instance(instance_id)
    message = f"destroyed instance {instance_id}{cost}"
    log(message)
    return message
