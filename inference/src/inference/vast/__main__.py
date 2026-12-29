"""Rents a Vast.ai GPU that serves the benchmark's models.
Run it from inference/ as `uv run python -m inference.vast COMMAND`.

  plan --gpu "RTX 5090" --max-price 0.65     the cheapest matching offers
  up --gpu G --max-price P --profiles P[,P]  rent the cheapest and wait until it serves
  use ID                                     the URLs of an instance started earlier
  status ID / logs ID                        the instance as Vast reports it / its output
  down ID / down-label LABEL                 destroy one instance / all with LABEL

up and use print LLAMA_BASE_URL, EMBEDDING_BASE_URL and VAST_INSTANCE as
KEY=VALUE lines and write the server's provenance to --server-json. In GitHub
Actions they are also step outputs, and each command adds to the run summary.

Environment: VAST_API_KEY; for up and use also LLAMA_API_KEY (the server's
Bearer key), and HF_TOKEN against Hugging Face rate limits (optional).
"""

import argparse
import json
import os
import signal
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from inference import github, llama
from inference.vast import api, server


def main() -> None:
    # A cancelled workflow sends SIGTERM: exit through the cleanup of server.start.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    args = parse_args()
    if args.command == "plan":
        for offer in api.search_offers(args.gpu, args.max_price)[:5]:
            print(f"{offer.id}\t{offer.describe()}")
    elif args.command == "up":
        up(args)
    elif args.command == "use":
        use(args)
    elif args.command == "status":
        print(json.dumps(api.show_instance(args.id).details, indent=2))
    elif args.command == "logs":
        print(api.instance_logs(args.id, args.lines))
    elif args.command == "down":
        github.add_summary(f"## Vast.ai server stopped\n\n{server.stop(args.id)}")
    elif args.command == "down-label":
        stopped = [server.stop(instance_id) for instance_id in api.instance_ids(args.label)]
        if not stopped:
            server.log(f"no instance with label {args.label}")
        lines = "\n".join(f"- {line}" for line in stopped) or "No instance was running."
        github.add_summary(f"## Vast.ai server stopped\n\n{lines}")


# Try at most two offers if the cheapest host fails to schedule or boot.
MAX_START_ATTEMPTS = 2


def up(args: argparse.Namespace) -> None:
    offers = api.search_offers(args.gpu, args.max_price)
    server.log(f"{len(offers)} {args.gpu} offers at most ${args.max_price}/h")
    if not offers:
        message = f"No {args.gpu} offer at most ${args.max_price}/h; raise max_price or try later."
        github.add_summary(f"## Vast.ai server\n\n{message}")
        sys.exit(message)
    commit = args.commit or subprocess.check_output(["git", "rev-parse", "HEAD"], text=True)
    settings = server.Settings(
        profiles=args.profiles,
        slots=args.slots,
        models_max=args.models_max,
        commit=commit.strip(),
        label=args.label,
        uv_version=llama.uv_version(),
        tls=args.tls,
        tls_cert=args.tls_cert if args.tls else "",
    )
    llama_api_key = os.environ["LLAMA_API_KEY"]
    hf_token = os.environ.get("HF_TOKEN", "")
    candidates = offers[:MAX_START_ATTEMPTS]
    for index, offer in enumerate(candidates, start=1):
        try:
            started = server.start(offer, settings, llama_api_key, hf_token)
            break
        except Exception as error:
            if index < len(candidates):
                server.log(f"offer {offer.id} failed ({error}); trying next offer")
                continue
            github.add_summary(
                "## Vast.ai server\n\n"
                "The server did not start and the instance was destroyed; the job log shows why."
            )
            raise
        except BaseException:
            github.add_summary(
                "## Vast.ai server\n\n"
                "The server did not start and the instance was destroyed; the job log shows why."
            )
            raise
    publish(started, server.provenance(started, settings, llama_api_key), args.server_json)


def use(args: argparse.Namespace) -> None:
    llama_api_key = os.environ["LLAMA_API_KEY"]
    started = (
        server.wait_for_ports(args.id, tls=True) if args.tls else server.wait_for_ports(args.id)
    )
    if args.tls:
        cert_path = Path(args.tls_cert)
        if not cert_path.exists():
            server.fetch_peer_certificate(started.llama_base_url, cert_path)
        started = replace(started, tls_cert=str(cert_path))
    ca = started.tls_cert
    healthy = (
        llama.healthy(started.llama_base_url, llama_api_key, ca_file=ca)
        and llama.healthy(started.embedding_base_url, llama_api_key, ca_file=ca)
        if ca
        else llama.healthy(started.llama_base_url, llama_api_key)
        and llama.healthy(started.embedding_base_url, llama_api_key)
    )
    if not healthy:
        sys.exit(f"instance {args.id} does not serve")
    if args.profiles:
        server.log(f"verifying profiles on instance {args.id}: {args.profiles}")
        if ca:
            llama.load_models(started.llama_base_url, llama_api_key, args.profiles, ca_file=ca)
        else:
            llama.load_models(started.llama_base_url, llama_api_key, args.profiles)
    publish(started, server.provenance(started, None, llama_api_key), args.server_json)


def publish(started: server.Server, record: dict, path: str) -> None:
    with open(path, "w") as file:
        json.dump(record, file, indent=2)
    github.set_outputs(started.outputs())
    github.add_summary(server.summary(record))
    for key, value in started.outputs().items():
        print(f"{key}={value}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m inference.vast",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    commands = parser.add_subparsers(dest="command", required=True)

    plan = commands.add_parser("plan", help="the cheapest matching offers")
    plan.add_argument("--gpu", required=True, help='Vast GPU name, e.g. "RTX 5090"')
    plan.add_argument("--max-price", type=float, required=True, help="$/h with storage")

    up = commands.add_parser("up", help="rent the cheapest offer and wait until it serves")
    up.add_argument("--gpu", required=True, help='Vast GPU name, e.g. "RTX 5090"')
    up.add_argument("--max-price", type=float, required=True, help="$/h with storage")
    up.add_argument("--profiles", required=True, help="model profiles, comma-separated")
    up.add_argument("--slots", type=int, default=8, help="agents served at once per model")
    up.add_argument("--models-max", type=int, default=1, help="models loaded at once")
    up.add_argument("--commit", help="pushed commit the instance fetches its files from (HEAD)")
    up.add_argument("--label", default="benchmark", help="Vast label, for down-label")
    up.add_argument("--server-json", default="vast-server.json", help="provenance file")
    up.add_argument(
        "--tls",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="serve llama-server over self-signed HTTPS (--ssl-cert-file)",
    )
    up.add_argument("--tls-cert", default="vast-server.crt", help="path for fetched TLS PEM cert")

    use = commands.add_parser("use", help="the URLs of an instance started earlier")
    use.add_argument("id", type=int)
    use.add_argument(
        "--profiles", default="", help="model profiles the instance must serve, comma-separated"
    )
    use.add_argument("--server-json", default="vast-server.json", help="provenance file")
    use.add_argument(
        "--tls",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="connect over HTTPS using --tls-cert (fetching it if absent)",
    )
    use.add_argument("--tls-cert", default="vast-server.crt", help="path for TLS PEM cert")

    commands.add_parser("status", help="the instance as Vast reports it").add_argument(
        "id", type=int
    )
    commands.add_parser("down", help="destroy the instance").add_argument("id", type=int)
    logs = commands.add_parser("logs", help="the instance's last output")
    logs.add_argument("id", type=int)
    logs.add_argument("--lines", type=int, default=100)
    commands.add_parser("down-label", help="destroy every instance with LABEL").add_argument(
        "label"
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
