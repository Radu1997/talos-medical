"""Run Boltz on an owned Vultr GPU runtime, caching by exact model input."""
import base64, hashlib, os, shlex, socket, time
from pathlib import Path

import paramiko

from .vultr_boltz_lifecycle import runtime_lease


def _connect(runtime):
    transport = paramiko.Transport(socket.create_connection((runtime.host, runtime.port), timeout=15))
    try:
        transport.start_client(timeout=20)
        pin = "SHA256:" + base64.b64encode(
            hashlib.sha256(transport.get_remote_server_key().asbytes()).digest()
        ).decode().rstrip("=")
        if pin != runtime.host_key_pin:
            raise RuntimeError("Boltz SSH host key mismatch")
        transport.auth_password(runtime.user, runtime.password)
        transport.set_keepalive(30)
        client = paramiko.SSHClient()
        client._transport = transport
        return client
    except Exception:
        transport.close()
        raise


def _predict(runtime, input_path, output_dir, timeout, use_msa_server=False, override=False):
    client = _connect(runtime)
    data = Path(input_path).read_bytes()
    key = hashlib.sha256(data).hexdigest()
    root = "/opt/talos-boltz/predictions/" + key
    sftp = client.open_sftp()
    try:
        for path in ("/opt/talos-boltz/predictions", root):
            try:
                sftp.mkdir(path)
            except IOError:
                sftp.stat(path)
        with sftp.open(root + "/input.yaml", "wb") as stream:
            stream.write(data)
        body = (
            "exec 9>/opt/talos-boltz/gpu0.lock; flock 9; "
            "docker run --rm --shm-size 16g --gpus device=0 "
            + "-v " + shlex.quote(root + ":/work") + " "
            + "-v /opt/talos-boltz/cache:/root/.boltz "
            + "talos-boltz:2.2.1 predict /work/input.yaml --out_dir /work/output "
            + "--accelerator gpu --devices 1 --no_kernels --write_full_pae "
            + ("--use_msa_server " if use_msa_server else "")
            + ("--override " if override else "")
            + "> " + shlex.quote(root + "/prediction.log") + " 2>&1"
        )
        _, stdout, _ = client.exec_command("bash -lc " + shlex.quote(body), timeout=timeout)
        deadline = time.monotonic() + timeout
        while not stdout.channel.exit_status_ready():
            if time.monotonic() > deadline:
                raise TimeoutError("Remote Boltz prediction exceeded time budget")
            time.sleep(2)
        rc = stdout.channel.recv_exit_status()
        destination = Path(output_dir)
        destination.mkdir(parents=True, exist_ok=True)

        def download(remote, local):
            import stat
            local.mkdir(parents=True, exist_ok=True)
            for item in sftp.listdir_attr(remote):
                if item.filename in {".", ".."}:
                    continue
                child = local / item.filename
                if stat.S_ISDIR(item.st_mode):
                    download(remote + "/" + item.filename, child)
                else:
                    sftp.get(remote + "/" + item.filename, str(child))

        if rc == 0:
            download(root + "/output", destination / "remote-output")
        with sftp.open(root + "/prediction.log") as stream:
            tail = stream.read().decode("utf-8", errors="replace")[-2000:]
        return {"status": "completed" if rc == 0 else "failed", "returncode": rc,
                "log_tail": tail, "input_sha256": key,
                "execution_host": "Vultr lifecycle GPU"}
    finally:
        sftp.close()
        client.close()


def predict_on(runtime, input_path, output_dir, timeout=7200, use_msa_server=False, override=False):
    """Run one prediction on an already leased runtime (caller owns cleanup)."""
    return _predict(runtime, input_path, output_dir, timeout, use_msa_server=use_msa_server,
                    override=override)


def predict(input_path, output_dir, timeout=7200):
    config_path = os.environ.get("ONKORAG_REMOTE_BOLTZ_CONFIG")
    if not config_path:
        raise RuntimeError("ONKORAG_REMOTE_BOLTZ_CONFIG is required")
    with runtime_lease(config_path) as runtime:
        return _predict(runtime, input_path, output_dir, timeout)
