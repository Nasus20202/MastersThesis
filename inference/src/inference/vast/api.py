"""The Vast.ai calls the benchmark makes, through Vast's SDK (vastai), returned
as typed records. Authenticated with VAST_API_KEY."""

import os
import time
from dataclasses import dataclass

from vastai import VastAI

# Disk to rent with the instance, in GB: every model profile and the embedding model fit.
DISK_GB = 80
# Cap download billing ($/GB) so low hourly offers with $0.04-$0.05/GB egress
# do not inflate model-download costs.
MAX_DOWNLOAD_COST_PER_GB = 0.02


@dataclass(frozen=True)
class Offer:
    id: int
    gpu_name: str
    price_per_hour: float  # with the storage of DISK_GB
    location: str
    reliability: float
    ram_gb: int
    download_mbps: int
    download_cost_per_gb: float = 0.0

    def describe(self) -> str:
        return (
            f"{self.gpu_name}, ${self.price_per_hour:.3f}/h, {self.location}, "
            f"reliability {self.reliability:.1%}, {self.ram_gb} GB RAM, "
            f"{self.download_mbps} Mbps down (${self.download_cost_per_gb:.3f}/GB)"
        )


@dataclass(frozen=True)
class Instance:
    id: int
    label: str
    status: str  # Vast's actual_status: loading, running, exited, ...
    status_message: str
    public_ip: str
    ports: dict  # "8080/tcp" -> [{"HostPort": "41234", ...}], as Vast reports them
    price_per_hour: float
    start_time: float  # Unix seconds
    details: dict  # the full record, for provenance
    intended_status: str = ""  # Vast's intended_status / cur_state: running, stopped, ...

    def host_port(self, port: int) -> str:
        mappings = self.ports.get(f"{port}/tcp") or []
        return mappings[0]["HostPort"] if mappings else ""

    def hours(self) -> float:
        return (time.time() - self.start_time) / 3600 if self.start_time else 0.0


def client() -> VastAI:
    return VastAI(api_key=os.environ["VAST_API_KEY"], quiet=True)


def search_offers(gpu_name: str, max_price: float) -> list[Offer]:
    """On-demand single-GPU offers under max_price $/h, cheapest first, on
    verified hosts (the SDK's default) with a CUDA 12.8 driver (the llama.cpp
    image's), the disk for the models, 64 GB host RAM for llama.cpp's prompt
    caches, a fast reasonably priced download outside mainland China (where
    Hugging Face and GitHub downloads stall or fail) and two open ports."""
    query = " ".join(
        [
            f"gpu_name={gpu_name.replace(' ', '_')}",
            "num_gpus=1",
            f"dph_total<={max_price}",
            "rented=False",
            "reliability>0.98",
            "cuda_max_good>=12.8",
            f"disk_space>={DISK_GB}",
            "cpu_ram>=64",  # GB
            "inet_down>=500",  # Mbps
            f"inet_down_cost<={MAX_DOWNLOAD_COST_PER_GB}",  # $/GB
            "geolocation!=CN",
            "direct_port_count>=2",
        ]
    )
    offers = client().search_offers(
        query=query, type="on-demand", order="dph_total", limit=20, storage=DISK_GB
    )
    return [
        Offer(
            id=offer["id"],
            gpu_name=offer["gpu_name"],
            price_per_hour=offer["dph_total"],
            location=offer.get("geolocation") or "unknown location",
            reliability=offer.get("reliability2") or offer.get("reliability") or 0.0,
            ram_gb=round(offer["cpu_ram"] / 1000),
            download_mbps=round(offer["inet_down"]),
            download_cost_per_gb=float(offer.get("inet_down_cost") or 0.0),
        )
        for offer in offers
    ]


def create_instance(
    offer_id: int, image: str, label: str, env: dict[str, str], command: str
) -> int:
    """Rents the offer and starts image with `bash -c command` as its
    entrypoint. Billing starts now and runs until destroy_instance."""
    response = client().create_instance(
        offer_id,
        image=image,
        disk=DISK_GB,
        label=label,
        # "args" runs the image as is, with onstart as its entrypoint and args as
        # its arguments; Vast's ssh and jupyter modes would replace it.
        runtype="args",
        onstart_cmd="bash",
        args=["-c", command],
        # Fail fast if scheduling fails rather than creating a stopped instance.
        cancel_unavail=True,
        # A "-p HOST:CONTAINER" key opens a port; Vast maps it to a random public port.
        env={"-p 8080:8080": "1", "-p 8081:8081": "1", **env},
    )
    return response["new_contract"]


def show_instance(instance_id: int) -> Instance:
    record = client().show_instance(instance_id)
    if not record:
        raise LookupError(f"instance {instance_id} not found")
    return Instance(
        id=record["id"],
        label=record.get("label") or "",
        status=record.get("actual_status") or "pending",
        status_message=(record.get("status_msg") or "").strip(),
        public_ip=record.get("public_ipaddr") or "",
        ports=record.get("ports") or {},
        price_per_hour=record.get("dph_total") or 0.0,
        start_time=record.get("start_date") or 0.0,
        details=record,
        intended_status=record.get("intended_status") or record.get("cur_state") or "",
    )


def instance_ids(label: str) -> list[int]:
    """The account's instances with this label."""
    return [i["id"] for i in client().show_instances() if i.get("label") == label]


def instance_logs(instance_id: int, lines: int) -> str:
    """The last lines of the instance's stdout and stderr."""
    return client().logs(instance_id, tail=str(lines))


def destroy_instance(instance_id: int) -> None:
    """Stops the billing: the instance and its disk are deleted."""
    client().destroy_instance(instance_id)
