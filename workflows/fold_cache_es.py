"""Query the Elasticsearch fold cache."""
from __future__ import annotations

import os

import requests

INDEX = "onkorag-fold-cache-v1"


def base_url():
    return os.environ.get("ELASTICSEARCH_URL", "http://127.0.0.1:9201").rstrip("/")


def health():
    return requests.get(base_url() + "/_cluster/health", timeout=10).json()


def exact(sequence_sha256):
    body = {"size": 5, "query": {"term": {"sequence_sha256": sequence_sha256}}}
    response = requests.post(f"{base_url()}/{INDEX}/_search", json=body, timeout=20)
    response.raise_for_status()
    return [hit["_source"] for hit in response.json()["hits"]["hits"]]


def by_gene(gene, size=20):
    body = {"size": size, "query": {"term": {"gene": gene}}}
    response = requests.post(f"{base_url()}/{INDEX}/_search", json=body, timeout=20)
    response.raise_for_status()
    return [hit["_source"] for hit in response.json()["hits"]["hits"]]


def main():
    import json
    print(json.dumps({"health": health()["status"], "erbb2": len(by_gene("ERBB2"))}, indent=2))


if __name__ == "__main__":
    main()
