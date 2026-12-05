"""What every provider needs from the llama.cpp servers: the pinned images and
the checks that a server answers, both behind the LLAMA_API_KEY Bearer key."""

import json
import os
import re
import subprocess
import time
import urllib.request
from pathlib import Path

# A Modal container has the package without the repository around it, and
# gets the repository's path in this variable.
REPOSITORY_ROOT = Path(os.environ.get("INFERENCE_REPOSITORY_ROOT") or Path(__file__).parents[3])


def log(provider: str, message: str) -> None:
    print(f"[{provider} {time.strftime('%H:%M:%S', time.gmtime())}] {message}", flush=True)


def image(variant: str) -> str:
    """The llama.cpp image of a local run (inference/docker-compose.VARIANT.yaml,
    cuda or cpu), so rented servers run the same pinned build."""
    compose = REPOSITORY_ROOT / f"inference/docker-compose.{variant}.yaml"
    match = re.search(r"^\s*image:\s*(\S+)", compose.read_text(), re.MULTILINE)
    if not match:
        raise ValueError(f"no image in {compose}")
    return match.group(1)


def _get(url: str, api_key: str, timeout: float):
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    return urllib.request.urlopen(request, timeout=timeout)


def healthy(base_url: str, api_key: str) -> bool:
    try:
        with _get(f"{base_url}/health", api_key, timeout=30) as response:
            return response.status == 200
    except OSError:
        return False


def build(base_url: str, api_key: str) -> str:
    """The llama.cpp build the server reports, recorded with a run."""
    with _get(f"{base_url}/props", api_key, timeout=60) as response:
        return json.load(response).get("build_info", "")


def uv_version() -> str:
    """The uv running this process (pinned in CI), for a remote machine to run
    the locked project with the same release."""
    return subprocess.check_output(["uv", "--version"], text=True).split()[1]
