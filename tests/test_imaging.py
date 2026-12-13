"""Obrazy i metadane."""

import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import encode, make_image, make_skin
from PIL import Image, PngImagePlugin

from norundria_skins import imaging, metadata


@pytest.mark.parametrize("fmt,options", [("PNG", {}), ("WEBP", {"lossless": True, "exact": True}), ("BMP", {})])
def test_same_pixels_same_hash(fmt, options):
    original = make_image(seed=3).convert("RGB")
    decoded, source_format = imaging.decode(encode(original, fmt, **options))
    assert source_format == fmt.lower()
    assert imaging.pixel_hash(decoded) == imaging.pixel_hash(original.convert("RGBA"))


def test_hash_depends_on_pixels_and_size():
    a = imaging.pixel_hash(make_image(seed=1))
    assert a != imaging.pixel_hash(make_image(seed=2))
    assert a != imaging.pixel_hash(make_image(seed=1, height=32))


@pytest.mark.parametrize("raw,fragment", [
    (b"<!DOCTYPE html><html></html>", "stronę internetową"),
    (b"cokolwiek", "obsługiwanym formacie"),
    (b"\x89PNG\r\n\x1a\n uciete", "Nie udało się odczytać"),
])
def test_decode_errors(raw, fragment):
    with pytest.raises(imaging.ImageError, match=fragment):
        imaging.decode(raw)


def test_animated_and_huge_are_rejected():
    frames = [make_image(seed=i).convert("P") for i in range(2)]
    animated = encode(frames[0], "GIF", save_all=True, append_images=frames[1:])
    with pytest.raises(imaging.ImageError, match="Animowane"):
        imaging.decode(animated)
    with pytest.raises(imaging.ImageError, match="za duży"):
        imaging.decode(encode(Image.new("RGBA", (4096, 64))))


@pytest.mark.parametrize("size,standard", [
    ((64, 64), True), ((64, 32), True), ((128, 128), True), ((1024, 512), True),
    ((161, 81), False), ((32, 64), False), ((2048, 2048), False),
])
def test_standard_size(size, standard):
    assert imaging.is_standard_size(*size) is standard


def test_detect_model():
    assert imaging.detect_model(make_image()) == "classic"
    assert imaging.detect_model(make_image(slim=True)) == "slim"
    assert imaging.detect_model(make_image(128, 128, slim=True)) == "slim"
    assert imaging.detect_model(make_image(64, 32)) == "classic"
    assert imaging.detect_model(make_image(100, 100)) == "unknown"


class Handler(BaseHTTPRequestHandler):
    routes = {
        "/skin.png": (200, {}, make_skin(seed=5)),
        "/przekierowanie": (302, {"Location": "/skin.png"}, b""),
        "/brak": (404, {}, b""),
        "/do-sieci-lokalnej": (302, {"Location": "http://192.168.0.1/x.png"}, b""),
    }

    def do_GET(self):
        status, headers, body = self.routes[self.path]
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_fetch_follows_redirects(server):
    assert imaging.fetch_url(server + "/przekierowanie", allow_private=True) == make_skin(seed=5)


def test_fetch_reports_missing_file(server):
    with pytest.raises(imaging.ImageError, match="404"):
        imaging.fetch_url(server + "/brak", allow_private=True)


@pytest.mark.parametrize("url", ["http://127.0.0.1:1/a.png", "http://localhost/a.png", "http://[::1]/a.png",
                                 "http://192.168.1.1/a.png", "ftp://example.com/a.png", "plik.png"])
def test_fetch_blocks_local_and_bad_addresses(url):
    with pytest.raises(imaging.ImageError):
        imaging.fetch_url(url)


def test_metadata_roundtrip_keeps_pixels():
    image = make_image(seed=7)
    png = metadata.encode_png(image, {"name": "Kowal Józek", "model": "slim", "sha256": "ab",
                                      "source": {"type": "url", "url": "https://example.com/a.png"}})
    read = metadata.read_metadata(png)
    assert read["name"] == "Kowal Józek" and read["model"] == "slim"
    assert read["source"]["url"] == "https://example.com/a.png"
    decoded, _ = imaging.decode(png)
    assert decoded.tobytes() == image.tobytes()
    assert metadata.png_size(png) == (64, 64)


def test_untrusted_metadata_is_cleaned():
    info = PngImagePlugin.PngInfo()
    info.add_itxt("norundria", json.dumps({"name": ["x"], "model": "<b>", "uploaded_by": "a" * 500,
                                          "source": {"url": "javascript:alert(1)"}}))
    buffer = io.BytesIO()
    make_image().save(buffer, "PNG", pnginfo=info)
    read = metadata.read_metadata(buffer.getvalue())
    assert read["name"] == "" and read["model"] == "unknown" and len(read["uploaded_by"]) == 40
    assert read["source"]["url"] is None
    assert metadata.read_metadata(make_skin()) == {}
    assert metadata.read_metadata(b"nie png") == {}
