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
            status = 200 if self.path.split("?")[0] in ["/health", "/props"] else 404
            if "too-big" in self.path:  # the router's answer to a failed load
                status, body = 500, b'{"error":{"message":"model name=too-big failed to load"}}'
            self.send_response(status)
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


def test_each_profile_model_is_loaded_and_a_failed_load_is_an_error(server, tmp_path, monkeypatch):
    profiles = tmp_path / "benchmark/model-profiles"
    profiles.mkdir(parents=True)
    (profiles / "fits.env").write_text("LLAMA_MODEL_NAME=fits\n")
    (profiles / "big.env").write_text("# a model\nLLAMA_MODEL_NAME=too-big\n")
    monkeypatch.setattr(llama, "REPOSITORY_ROOT", tmp_path)

    llama.load_models(server, "key", "fits")
    with pytest.raises(RuntimeError, match="too-big did not load: .*failed to load"):
        llama.load_models(server, "key", "fits,big")


def test_the_uv_version_is_the_running_release():
    version = llama.uv_version()

    assert version.count(".") == 2
    assert version[0].isdigit()


def test_log_lines_name_the_provider(capsys):
    llama.log("vast", "renting")

    assert capsys.readouterr().out.startswith("[vast ")


def test_https_server_is_trusted_only_with_its_ca_file(tmp_path):
    import ssl
    import subprocess

    key = tmp_path / "key.pem"
    cert = tmp_path / "cert.pem"
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "ec",
            "-pkeyopt",
            "ec_paramgen_curve:prime256v1",
            "-nodes",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-days",
            "1",
            "-subj",
            "/CN=127.0.0.1",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
        ],
        check=True,
        capture_output=True,
    )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({"build_info": "b10964-tls"}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        url = f"https://127.0.0.1:{httpd.server_port}"
        assert not llama.healthy(url, "key")  # untrusted without ca_file
        assert llama.healthy(url, "key", ca_file=cert)
        assert llama.build(url, "key", ca_file=cert) == "b10964-tls"
    finally:
        httpd.shutdown()
