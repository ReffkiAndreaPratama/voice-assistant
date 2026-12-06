import http.client
import json
import threading

import pytest

import voice_server


@pytest.fixture()
def server(monkeypatch):
    monkeypatch.setattr(voice_server, "ollama_models", lambda: ["fake-model"])
    monkeypatch.setattr(voice_server, "ollama_chat", lambda text: ("fake-model", "jawaban untuk " + text))
    monkeypatch.setattr(voice_server, "speak", lambda text: {"ok": True, "spoken": False, "wav": "fake.wav"})

    httpd = voice_server.ThreadingHTTPServer(("127.0.0.1", 0), voice_server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


def request(port, method, path, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {}
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, body=data, headers=headers)
    resp = conn.getresponse()
    payload = resp.read()
    conn.close()
    return resp.status, payload


def test_info(server):
    status, body = request(server, "GET", "/api/info")
    data = json.loads(body)
    assert status == 200
    assert data["ok"] is True
    assert data["models"] == ["fake-model"]
    assert data["tts"] == "windows"
    assert data["stt"] == "browser"


def test_index_page_served(server):
    status, body = request(server, "GET", "/")
    assert status == 200
    assert b"<!DOCTYPE html>" in body


def test_static_file_served(server):
    status, body = request(server, "GET", "/style.css")
    assert status == 200
    assert body


def test_missing_file_404(server):
    status, _ = request(server, "GET", "/tidak-ada.txt")
    assert status == 404


def test_path_traversal_blocked(server):
    status, _ = request(server, "GET", "/../voice_server.py")
    assert status == 404


def test_ask(server):
    status, body = request(server, "POST", "/api/ask", {"text": "halo"})
    data = json.loads(body)
    assert status == 200
    assert data["ok"] is True
    assert data["model"] == "fake-model"
    assert data["answer"] == "jawaban untuk halo"


def test_ask_empty_text(server):
    status, body = request(server, "POST", "/api/ask", {"text": "   "})
    assert status == 400
    assert json.loads(body)["ok"] is False


def test_invalid_json(server):
    status, body = request(server, "POST", "/api/ask", b"{bukan json")
    assert status == 400
    assert json.loads(body)["ok"] is False


def test_speak(server):
    status, body = request(server, "POST", "/api/speak", {"text": "halo"})
    data = json.loads(body)
    assert status == 200
    assert data["ok"] is True
    assert data["wav"] == "fake.wav"


def test_unknown_post_404(server):
    status, _ = request(server, "POST", "/api/nope", {})
    assert status == 404
