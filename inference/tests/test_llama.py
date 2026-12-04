import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from inference import llama


@pytest.mark.parametrize("variant", ["cuda", "cpu", "vulkan"])
def test_each_image_is_the_pinned_llama_cpp_build_of_a_local_run(variant):
    image = llama.image(variant)

    assert image.startswith("ghcr.io/ggml-org/llama.cpp:server-")
    assert "@sha256:" in image


def test_the_cuda_and_cpu_images_are_the_same_llama_cpp_build():
    def build(image):
        return image.split(":")[1].split("@")[0].rsplit("-", 1)[1]

    assert build(llama.image("cuda")) == build(llama.image("cpu"))


def test_a_compose_file_without_an_image_is_refused(tmp_path, monkeypatch):
    (tmp_path / "inference").mkdir()
    (tmp_path / "inference/docker-compose.cuda.yaml").write_text("services: {}\n")
    monkeypatch.setattr(llama, "REPOSITORY_ROOT", tmp_path)

    with pytest.raises(ValueError, match="no image"):
        llama.image("cuda")


@pytest.fixture
def server():
    """A llama.cpp stand-in that answers only requests with the Bearer key."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get("Authorization") != "Bearer key":
                self.send_response(401)
                self.end_headers()
                return
            body = json.dumps({"build_info": "b10964-abc"}).encode()
            self.send_response(200 if self.path in ["/health", "/props"] else 404)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_a_server_is_healthy_only_with_the_right_key(server):
    assert llama.healthy(server, "key")
    assert not llama.healthy(server, "wrong")


def test_an_unreachable_server_is_not_healthy():
    assert not llama.healthy("http://127.0.0.1:9", "key")


def test_the_build_is_what_the_server_reports(server):
    assert llama.build(server, "key") == "b10964-abc"


def test_the_uv_version_is_the_running_release():
    version = llama.uv_version()

    assert version.count(".") == 2
    assert version[0].isdigit()


def test_log_lines_name_the_provider(capsys):
    llama.log("vast", "renting")

    assert capsys.readouterr().out.startswith("[vast ")
