"""Create an ephemeral Vultr GPU runtime for a bounded Boltz workload."""
from __future__ import annotations

import atexit
import base64
import contextlib
import hashlib
import json
import os
import re
import socket
import threading
import time
import tomllib
import uuid
from dataclasses import dataclass
from pathlib import Path

import requests

API_ROOT = "https://api.vultr.com/v2"
OWNER_TAG = "onkorag-boltz-ephemeral"
ROOT = Path(__file__).resolve().parents[3]


def _required_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"[vultr] {name} is required")
    return value.strip()


def load_config(path):
    path = Path(path)
    data = tomllib.loads(path.read_text(encoding="utf-8-sig")).get("vultr", {})
    if not isinstance(data, dict):
        raise ValueError("[vultr] must be a table")
    cfg = dict(data)
    cfg["api_key"] = _required_text(cfg.get("api_key"), "api_key")
    cfg["instance_password"] = _required_text(cfg.get("instance_password"), "instance_password")
    if any(ch in cfg["instance_password"] for ch in "\r\n:"):
        raise ValueError("[vultr] instance_password cannot contain a colon or newline")
    cfg["auto_provision"] = cfg.get("auto_provision", False)
    if type(cfg["auto_provision"]) is not bool:
        raise ValueError("[vultr] auto_provision must be boolean")
    cfg["provision_timeout"] = int(cfg.get("provision_timeout", 1800))
    if not 60 <= cfg["provision_timeout"] <= 7200:
        raise ValueError("[vultr] provision_timeout must be between 60 and 7200")
    return cfg


@dataclass(frozen=True)
class Runtime:
    host: str
    port: int
    user: str
    password: str
    host_key_pin: str
    instance_id: str | None = None


class VultrAPI:
    def __init__(self, api_key, session=None):
        self.session = session or requests.Session()
        self.headers = {"Authorization": "Bearer " + api_key, "Content-Type": "application/json"}

    def request(self, method, path, body=None, expected=(200,)):
        response = self.session.request(method, API_ROOT + path, headers=self.headers,
                                        json=body, timeout=(10, 60), allow_redirects=False)
        if response.status_code not in expected:
            raise RuntimeError(f"Vultr API {method} {path} failed with HTTP {response.status_code}: {response.text[:500]}")
        return response.json() if response.content else None

    def list_instances(self):
        return self.request("GET", "/instances?per_page=500")["instances"]

    def get_instance(self, instance_id):
        return self.request("GET", "/instances/" + instance_id)["instance"]

    def create_instance(self, body):
        return self.request("POST", "/instances", body, expected=(201, 202))["instance"]

    def delete_instance(self, instance_id):
        self.request("DELETE", "/instances/" + instance_id, expected=(204,))


def _state_path(cfg):
    raw = cfg.get("lifecycle_state", "data/vultr-boltz-lifecycle.json")
    path = (ROOT / raw).resolve() if not Path(raw).is_absolute() else Path(raw).resolve()
    root = ROOT.resolve()
    if root not in path.parents:
        raise ValueError("[vultr] lifecycle_state must stay inside the repository")
    return path


def _write_state(cfg, value):
    path = _state_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")
    temp.replace(path)


def _instance_spec(cfg, api):
    region = cfg.get("region")
    plan = cfg.get("plan")
    image = {}
    if cfg.get("snapshot_id"):
        image["snapshot_id"] = _required_text(cfg["snapshot_id"], "snapshot_id")
    elif cfg.get("os_id") is not None:
        if type(cfg["os_id"]) is not int or cfg["os_id"] <= 0:
            raise ValueError("[vultr] os_id must be a positive integer")
        image["os_id"] = cfg["os_id"]
    if not region or not plan or not image:
        template_ip = _required_text(cfg.get("template_instance_ip"), "template_instance_ip")
        matches = [item for item in api.list_instances() if item.get("main_ip") == template_ip]
        if len(matches) != 1:
            raise RuntimeError("Vultr template_instance_ip did not match exactly one instance")
        template = matches[0]
        region = region or template.get("region")
        plan = plan or template.get("plan")
        if not image:
            image["os_id"] = template.get("os_id")
    region = _required_text(region, "region")
    plan = _required_text(plan, "plan")
    return _region_for_plan(api, plan, region), plan, image


def _available_plans(api, region):
    try:
        data = api.request("GET", f"/regions/{region}/availability", expected=(200,))
    except Exception:  # noqa: BLE001 - availability is advisory; do not block on it
        return None
    return set(data.get("available_plans") or [])


def _region_for_plan(api, plan, preferred):
    plans = _available_plans(api, preferred)
    if plans is None or plan in plans:
        return preferred
    regions = [row["id"] for row in api.request("GET", "/regions?per_page=500", expected=(200,))["regions"]]
    for region in regions:
        plans = _available_plans(api, region)
        if plans and plan in plans:
            return region
    raise RuntimeError(f"Vultr plan {plan} is not available in {preferred} or any region")


def _fingerprint(key):
    return "SHA256:" + base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip("=")


def _ssh_client(host, password, expected_pin=None, timeout=20, port=22):
    import paramiko
    transport = paramiko.Transport(socket.create_connection((host, port), timeout=timeout))
    try:
        transport.start_client(timeout=timeout)
        pin = _fingerprint(transport.get_remote_server_key())
        if expected_pin is not None and pin != expected_pin:
            raise RuntimeError("Boltz SSH host key mismatch")
        transport.auth_password("root", password)
        transport.set_keepalive(30)
        client = paramiko.SSHClient()
        client._transport = transport
        return client, pin
    except Exception:
        transport.close()
        raise


def _exec(client, command, *, stdin_text=None, timeout=1800):
    stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
    if stdin_text is not None:
        stdin.write(stdin_text)
        stdin.flush()
        stdin.channel.shutdown_write()
    rc = stdout.channel.recv_exit_status()
    if rc:
        raise RuntimeError(f"Remote Boltz setup command failed with exit code {rc}")
    # Setup deliberately prints a bounded log tail. Keep the end of that tail so
    # completion markers are not lost behind long Docker progress lines.
    return stdout.read().decode("utf-8", errors="replace")[-4096:]


def _prepare_runtime(instance, cfg, deadline):
    host = instance.get("main_ip")
    default_password = instance.get("default_password")
    if not host or host == "0.0.0.0" or not default_password:
        raise RuntimeError("Vultr did not return a usable address and deployment password")
    port = int(cfg.get("ssh_port", 22))
    last_error = None
    while time.monotonic() < deadline:
        try:
            client, pin = _ssh_client(host, default_password, port=port)
            break
        except (OSError, RuntimeError) as exc:
            last_error = exc
            time.sleep(10)
    else:
        raise RuntimeError("Timed out waiting for SSH on the Vultr GPU instance") from last_error
    try:
        _exec(client, "/usr/sbin/chpasswd", stdin_text="root:" + cfg["instance_password"] + "\n", timeout=60)
    finally:
        client.close()
    client, verified_pin = _ssh_client(host, cfg["instance_password"], expected_pin=pin, port=port)
    try:
        setup_dir = ROOT / "deploy" / "vultr-boltz"
        with client.open_sftp() as sftp:
            _exec(client, "mkdir -p /opt/talos-boltz/setup", timeout=60)
            for name in ("Dockerfile", "setup.sh"):
                sftp.put(str(setup_dir / name), "/opt/talos-boltz/setup/" + name)
        # Run the build detached so a dropped SSH connection cannot kill it.
        _exec(client, "nohup bash /opt/talos-boltz/setup/setup.sh > /opt/talos-boltz/setup.log 2>&1 & echo started",
              timeout=60)
    finally:
        client.close()
    poll_command = ("if flock -n /opt/talos-boltz/setup.lock -c true 2>/dev/null; then "
                    "if grep -q SETUP_COMPLETE /opt/talos-boltz/setup.log 2>/dev/null; then echo OK; "
                    "else echo FAILED; fi; else echo RUNNING; fi")
    while time.monotonic() < deadline:
        try:
            poll, _ = _ssh_client(host, cfg["instance_password"], expected_pin=pin, port=port)
        except (OSError, RuntimeError):
            time.sleep(20)
            continue
        try:
            _, out, _ = poll.exec_command(poll_command, timeout=60)
            state = out.read().decode("utf-8", "replace").strip()
        finally:
            poll.close()
        if state == "OK":
            return Runtime(host, port, "root", cfg["instance_password"], verified_pin, instance["id"])
        if state == "FAILED":
            tail = ""
            try:
                probe, _ = _ssh_client(host, cfg["instance_password"], expected_pin=pin, port=port)
                _, out, _ = probe.exec_command("tail -n 120 /opt/talos-boltz/setup.log 2>/dev/null", timeout=60)
                tail = out.read().decode("utf-8", "replace")
                probe.close()
            except (OSError, RuntimeError):
                pass
            raise RuntimeError("Remote Boltz setup failed: " + tail[-1500:])
        time.sleep(30)
    raise RuntimeError("Remote Boltz setup did not report completion before the deadline")


def _owned(instance, identity):
    tags = set(instance.get("tags") or [])
    return (instance.get("id") == identity["instance_id"] and
            instance.get("label") == identity["label"] and
            OWNER_TAG in tags and identity["nonce_tag"] in tags)


class LifecycleManager:
    def __init__(self):
        self.condition = threading.Condition()
        self.runtime = None
        self.identity = None
        self.leases = 0
        self.transition = False

    def _provision(self, cfg):
        api = VultrAPI(cfg["api_key"])
        region, plan, image = _instance_spec(cfg, api)
        nonce_tag = "onkorag-boltz-run-" + uuid.uuid4().hex[:12]
        label = nonce_tag
        body = {"region": region, "plan": plan, **image, "label": label,
                "hostname": label, "tags": [OWNER_TAG, nonce_tag],
                "activation_email": False, "backups": "disabled", "user_scheme": "root"}
        instance = api.create_instance(body)
        identity = {"instance_id": instance["id"], "label": label, "nonce_tag": nonce_tag,
                    "phase": "provisioning", "created_at": time.time()}
        _write_state(cfg, identity)
        try:
            deadline = time.monotonic() + cfg["provision_timeout"]
            while time.monotonic() < deadline:
                current = api.get_instance(instance["id"])
                if current.get("status") == "active" and current.get("server_status") == "ok" and current.get("main_ip") not in (None, "0.0.0.0"):
                    current["default_password"] = instance.get("default_password") or current.get("default_password")
                    runtime = _prepare_runtime(current, cfg, deadline)
                    identity.update(phase="ready", host_key_pin=runtime.host_key_pin)
                    _write_state(cfg, identity)
                    return runtime, identity
                time.sleep(10)
            raise RuntimeError("Timed out provisioning the Vultr GPU instance")
        except Exception:
            self._destroy(cfg, api, identity, suppress=True)
            raise

    def _destroy(self, cfg, api, identity, suppress=False):
        try:
            instance = api.get_instance(identity["instance_id"])
            if not _owned(instance, identity):
                raise RuntimeError("Refusing to delete a Vultr instance not owned by this lifecycle run")
            api.delete_instance(identity["instance_id"])
            _write_state(cfg, {**identity, "phase": "destroyed", "destroyed_at": time.time()})
        except Exception:
            _write_state(cfg, {**identity, "phase": "cleanup_required", "updated_at": time.time()})
            if not suppress:
                raise

    @contextlib.contextmanager
    def lease(self, config_path, overrides=None):
        cfg = load_config(config_path)
        if overrides is not None:
            if not isinstance(overrides, dict):
                raise ValueError("lease overrides must be a dict")
            allowed = {"region", "plan", "os_id", "snapshot_id"}
            unknown = sorted(set(overrides) - allowed)
            if unknown:
                raise ValueError("unsupported lease override: " + ", ".join(unknown))
            cfg.update(overrides)
        if not cfg["auto_provision"]:
            host = _required_text(cfg.get("host", "95.179.203.66"), "host")
            pin = _required_text(cfg.get("host_key_pin", "SHA256:IS/V/4MxkVnZDWP3X211QZHzDzIexFi+gJtCUc4RTf8"), "host_key_pin")
            yield Runtime(host, 22, "root", cfg["instance_password"], pin)
            return
        creator = False
        with self.condition:
            while self.transition:
                self.condition.wait()
            if self.runtime is None:
                self.transition = True
                creator = True
            else:
                self.leases += 1
                runtime = self.runtime
        if creator:
            try:
                runtime, identity = self._provision(cfg)
                with self.condition:
                    self.runtime, self.identity, self.leases = runtime, identity, 1
                    self.transition = False
                    self.condition.notify_all()
            except Exception:
                with self.condition:
                    self.transition = False
                    self.condition.notify_all()
                raise
        try:
            yield runtime
        finally:
            destroy = None
            with self.condition:
                self.leases -= 1
                if self.leases == 0 and self.runtime is not None:
                    self.transition = True
                    destroy = self.identity
                    self.runtime = self.identity = None
            if destroy:
                try:
                    self._destroy(cfg, VultrAPI(cfg["api_key"]), destroy)
                finally:
                    with self.condition:
                        self.transition = False
                        self.condition.notify_all()

    def close(self):
        # Normal leases own cleanup. This hook intentionally never deletes while a
        # worker still holds a lease.
        return


MANAGER = LifecycleManager()
atexit.register(MANAGER.close)


def runtime_lease(config_path, overrides=None):
    return MANAGER.lease(config_path, overrides)
