from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from lokaleai.config import Settings
from lokaleai.main import create_app
from lokaleai.security import totp_now
from tests.fake_ollama import make_app

FIX = Path(__file__).parent / "fixtures"


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture(scope="session")
def fake_ollama():
    port = free_port()
    app = make_app()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}", app
    server.should_exit = True


@pytest.fixture
def settings(tmp_path, fake_ollama):
    s = Settings()
    s.data_dir = tmp_path
    s.ollama_url = fake_ollama[0]
    s.nvidia_smi = str(FIX / "nvidia-smi")
    s.ollama_log_cmd = str(FIX / "ollama-log")
    s.ollama_models_dir = str(tmp_path)
    s.admin_user = ""
    s.admin_password = ""
    s.update_repo = ""
    s.managed_by = ""
    s.oidc_issuer = ""
    s.allow_external_plugins = False
    s.proxy_enabled = False
    return s


@pytest.fixture
def client(settings):
    app = create_app(settings, start_background=False)
    with TestClient(app, headers={"X-LAI": "1"}) as c:
        c.ctx = app.state.ctx
        yield c


@pytest.fixture
def admin(client):
    r = client.post("/api/auth/setup", json={"username": "admin", "password": "correct horse battery"})
    assert r.status_code == 200
    secret = client.post("/api/auth/totp/begin").json()["secret"]
    assert client.post("/api/auth/totp/confirm", json={"code": totp_now(secret)}).status_code == 200
    client.totp_secret = secret
    return client
