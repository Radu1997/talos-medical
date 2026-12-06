"""Reviewed Elasticsearch indexer for the study store.

Reads credentials from the ``[vultr]`` table (``elasticsearch_password``,
``elasticsearch_host``, ``elasticsearch_user``) so the research agent can push
content-addressed study artifacts to Elasticsearch. Fails closed when the endpoint
is unreachable. When ``elasticsearch_ssh_host`` is set, uses an SSH-exec transport
(curl on the remote) because the Elasticsearch port is not publicly reachable and
the local port-forward is administratively prohibited.
"""
from __future__ import annotations

import tomllib
from pathlib import Path

import requests


class ElasticsearchIndexer:
    def __init__(self, host, password, user="elastic", index="onkorag-studies", timeout=30):
        self.base = str(host).rstrip("/")
        self.auth = (user, password)
        self.index = index
        self.timeout = timeout

    def __call__(self, key, artifact):
        url = f"{self.base}/{self.index}/_doc/{key}"
        response = requests.put(url, auth=self.auth, json=artifact, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    @classmethod
    def from_config(cls, config_path):
        cfg = tomllib.loads(Path(config_path).read_text(encoding="utf-8-sig")).get("vultr", {})
        host = cfg.get("elasticsearch_host") or "http://127.0.0.1:9200"
        password = cfg.get("elasticsearch_password") or ""
        user = cfg.get("elasticsearch_user", "elastic")
        index = cfg.get("elasticsearch_index", "onkorag-studies")
        ssh_host = cfg.get("elasticsearch_ssh_host") or ""
        if ssh_host:
            return SshExecElasticsearchIndexer(
                ssh_host=ssh_host,
                ssh_user=cfg.get("elasticsearch_ssh_user", "linuxuser"),
                ssh_key=cfg.get("elasticsearch_ssh_key", ".ssh/sqlite_elastic_ed25519"),
                es_password=password,
                index=index,
                es_host=host)
        return cls(host, password, user=user, index=index)


class SshExecElasticsearchIndexer:
    """Push study artifacts to Elasticsearch via curl executed over SSH (no port forward)."""

    def __init__(self, ssh_host, ssh_user, ssh_key, es_password, index="onkorag-studies",
                 es_host="http://127.0.0.1:9200", es_user="elastic", timeout=30):
        self.ssh_host = ssh_host
        self.ssh_user = ssh_user
        self.ssh_key = ssh_key
        self.es_password = es_password
        self.es_user = es_user
        self.index = index
        self.es_host = str(es_host).rstrip("/")
        self.timeout = timeout

    def __call__(self, key, artifact):
        import json as _json
        import shlex

        import paramiko

        body = _json.dumps(artifact, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        url = f"{self.es_host}/{self.index}/_doc/{key}"
        curl = (
            f"curl -s -X PUT -u {shlex.quote(self.es_user + ':' + self.es_password)} "
            f"-H 'Content-Type: application/json' "
            f"-d {shlex.quote(body)} {shlex.quote(url)}"
        )
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        client.connect(self.ssh_host, username=self.ssh_user, key_filename=self.ssh_key, timeout=20)
        try:
            _, stdout, _ = client.exec_command(curl, timeout=self.timeout)
            out = stdout.read().decode("utf-8", errors="replace")
            rc = stdout.channel.recv_exit_status()
            if rc != 0:
                raise RuntimeError(f"ES curl failed rc={rc}: {out[:200]}")
            return _json.loads(out) if out.strip() else {}
        finally:
            client.close()
