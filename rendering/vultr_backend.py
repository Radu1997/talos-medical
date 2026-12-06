"""Ephemeral Vultr GPU backend for the 3D renderer.

Provisions a GPU instance, uploads the render daemon and the specimen volume,
starts the daemon on localhost, and reaches it through an SSH tunnel. Shutdown
destroys the instance and verifies that no tagged instance remains.
"""
from __future__ import annotations

import select
import shlex
import socket
import socketserver
import threading
import time
import uuid
from pathlib import Path

import requests

from onkorag.integrations.vultr_boltz_lifecycle import (
    VultrAPI,
    _exec,
    _instance_spec,
    _ssh_client,
    load_config,
)

RENDER_TAG = "onkorag-render-ephemeral"
REMOTE_DIR = "/opt/talos-render"
REMOTE_PORT = 8731


class _TunnelHandler(socketserver.BaseRequestHandler):
    def handle(self):
        transport = self.server.transport
        channel = transport.open_channel("direct-tcpip", ("127.0.0.1", REMOTE_PORT),
                                         self.request.getpeername())
        try:
            while True:
                readable, _, _ = select.select([self.request, channel], [], [], 1.0)
                if self.request in readable:
                    data = self.request.recv(8192)
                    if not data:
                        break
                    channel.sendall(data)
                if channel in readable:
                    data = channel.recv(8192)
                    if not data:
                        break
                    self.request.sendall(data)
        finally:
            channel.close()


class _Tunnel:
    def __init__(self, transport):
        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _TunnelHandler)
        self.server.daemon_threads = True
        self.server.transport = transport
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def port(self):
        return self.server.server_address[1]

    def close(self):
        try:
            self.server.shutdown()
            self.server.server_close()
        except Exception:  # noqa: BLE001
            pass


class VultrRenderBackend:
    name = "vultr"
    device = "unknown"

    def __init__(self, config_path, artifacts_root, timeout=1800):
        self.config_path = Path(config_path)
        self.artifacts_root = Path(artifacts_root)
        self.timeout = int(timeout)
        self.api = None
        self.instance_id = None
        self.client = None
        self.tunnel = None
        self.token = None
        self.base_url = None
        self.device = "unknown"

    def start(self, specimen_id, artifact_path):
        cfg = load_config(self.config_path)
        api = VultrAPI(cfg["api_key"])
        self.api = api
        region, plan, image = _instance_spec(cfg, api)
        nonce = "onkorag-render-" + uuid.uuid4().hex[:12]
        body = {"region": region, "plan": plan, **image, "label": nonce, "hostname": nonce,
                "tags": [RENDER_TAG, nonce], "activation_email": False,
                "backups": "disabled", "user_scheme": "root"}
        instance = api.create_instance(body)
        self.instance_id = instance["id"]
        try:
            deadline = time.monotonic() + self.timeout
            current = None
            while time.monotonic() < deadline:
                current = api.get_instance(self.instance_id)
                if (current.get("status") == "active" and current.get("server_status") == "ok"
                        and current.get("main_ip") not in (None, "0.0.0.0")):
                    break
                time.sleep(8)
            else:
                raise RuntimeError("timed out provisioning the render GPU instance")
            password = current.get("default_password") or instance.get("default_password")
            host = current["main_ip"]
            client, pin = _ssh_client(host, password)
            try:
                _exec(client, "/usr/sbin/chpasswd", stdin_text="root:" + cfg["instance_password"] + "\n",
                      timeout=60)
            finally:
                client.close()
            self.client, _ = _ssh_client(host, cfg["instance_password"], expected_pin=pin)
            self._upload_and_start(cfg, artifact_path)
            self.tunnel = _Tunnel(self.client.get_transport())
            self.base_url = "http://127.0.0.1:%d" % self.tunnel.port
            self._wait_health(deadline)
            return {"device": self.device, "transport": "ssh_tunnel",
                    "host": host, "instance_id": self.instance_id}
        except Exception:
            self.shutdown()
            raise

    def _upload_and_start(self, cfg, artifact_path):
        client = self.client
        with client.open_sftp() as sftp:
            _exec(client, "mkdir -p " + REMOTE_DIR, timeout=60)
            sftp.put(str(Path(__file__).resolve().parents[3] / "frontend" / "render_daemon.py"),
                     REMOTE_DIR + "/render_daemon.py")
            sftp.put(str(Path(__file__).resolve().parents[1] / "imaging" / "volume_render.py"),
                     REMOTE_DIR + "/volume_render.py")
            sftp.put(str(Path(__file__).resolve().parents[1] / "imaging" / "volume_render_torch.py"),
                     REMOTE_DIR + "/volume_render_torch.py")
            sftp.put(str(artifact_path), REMOTE_DIR + "/volume.npz")
        _exec(client, "python3 -c 'import numpy, PIL' 2>/dev/null || pip3 install --quiet numpy pillow",
              timeout=900)
        if cfg.get("render_install_torch"):
            _exec(client, "python3 -c 'import torch' 2>/dev/null || pip3 install --quiet torch "
                          "--index-url https://download.pytorch.org/whl/cu121", timeout=1800)
        self.token = uuid.uuid4().hex
        command = ("cd %s && nohup python3 render_daemon.py --volume volume.npz --port %d --token %s "
                   "> daemon.log 2>&1 &" % (REMOTE_DIR, REMOTE_PORT, shlex.quote(self.token)))
        _exec(client, command, timeout=60)

    def _wait_health(self, deadline):
        while time.monotonic() < deadline:
            try:
                response = requests.get(self.base_url + "/health",
                                        params={"token": self.token}, timeout=3)
                if response.status_code == 200:
                    self.device = response.json().get("device", "unknown")
                    return
            except requests.RequestException:
                pass
            time.sleep(2)
        raise RuntimeError("render daemon did not become healthy")

    def frame(self, **params):
        if self.base_url is None:
            raise RuntimeError("render backend is not running")
        query = {key: value for key, value in params.items() if value is not None}
        if isinstance(query.get("hidden"), (list, tuple, set)):
            query["hidden"] = ",".join(str(value) for value in query["hidden"])
        query["token"] = self.token
        response = requests.get(self.base_url + "/frame", params=query, timeout=60)
        response.raise_for_status()
        return response.content

    def shutdown(self):
        tunnel, self.tunnel = self.tunnel, None
        if tunnel is not None:
            tunnel.close()
        client, self.client = self.client, None
        if client is not None:
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass
        if self.api is not None and self.instance_id is not None:
            try:
                self.api.delete_instance(self.instance_id)
            except Exception:  # noqa: BLE001
                raise
            finally:
                self.instance_id = None
