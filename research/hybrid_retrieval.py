"""Deterministic SQLite/FTS5 retrieval and Elasticsearch artifacts.

The store indexes only explicitly supplied derivative timestamp bundles.  It never
loads a source cohort, contacts an analogue service, or promotes public analogue
text to a patient fact.  Full-text and exact-filter semantics are shared by the
SQLite query and the generated Elasticsearch query.

Elasticsearch is artifact-only by default.  ``index_elasticsearch`` performs real
REST I/O only when the caller explicitly supplies both a base URL and an
Authorization header; neither credentials nor configuration are read from disk or
the environment, and authentication values are never persisted or returned.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
import hashlib
import json
from pathlib import Path
import re
import sqlite3
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from onkorag.fhir.profiles import LOINC, role_of


ALLOWED_FILTERS = ("case_id", "gene", "resource_type", "synthetic")
DEFAULT_INDEX_NAME = "onkorag-derivative-timestamps"
_INDEX_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    source_case_id TEXT NOT NULL,
    derivative_id TEXT NOT NULL,
    timestamp TEXT,
    synthetic INTEGER NOT NULL CHECK (synthetic IN (0, 1)),
    source_sha256 TEXT,
    timeline_json TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    record_json TEXT NOT NULL,
    PRIMARY KEY (source_case_id, derivative_id)
);

CREATE TABLE IF NOT EXISTS resources (
    resource_key TEXT PRIMARY KEY,
    source_case_id TEXT NOT NULL,
    derivative_id TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    gene TEXT,
    timestamp TEXT,
    synthetic INTEGER NOT NULL CHECK (synthetic IN (0, 1)),
    search_text TEXT NOT NULL,
    content_sha256 TEXT NOT NULL,
    resource_json TEXT NOT NULL,
    FOREIGN KEY (source_case_id, derivative_id)
        REFERENCES cases(source_case_id, derivative_id) ON DELETE CASCADE,
    UNIQUE (source_case_id, derivative_id, resource_type, resource_id)
);

CREATE TABLE IF NOT EXISTS variants (
    resource_key TEXT PRIMARY KEY REFERENCES resources(resource_key) ON DELETE CASCADE,
    source_case_id TEXT NOT NULL,
    derivative_id TEXT NOT NULL,
    gene TEXT,
    content_sha256 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proteins (
    resource_key TEXT PRIMARY KEY REFERENCES resources(resource_key) ON DELETE CASCADE,
    source_case_id TEXT NOT NULL,
    derivative_id TEXT NOT NULL,
    protein_id TEXT,
    gene TEXT,
    content_sha256 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS specimens (
    resource_key TEXT PRIMARY KEY REFERENCES resources(resource_key) ON DELETE CASCADE,
    source_case_id TEXT NOT NULL,
    derivative_id TEXT NOT NULL,
    specimen_type TEXT,
    content_sha256 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS careplans (
    resource_key TEXT PRIMARY KEY REFERENCES resources(resource_key) ON DELETE CASCADE,
    source_case_id TEXT NOT NULL,
    derivative_id TEXT NOT NULL,
    status TEXT,
    intent TEXT,
    content_sha256 TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence (
    resource_key TEXT PRIMARY KEY REFERENCES resources(resource_key) ON DELETE CASCADE,
    source_case_id TEXT NOT NULL,
    derivative_id TEXT NOT NULL,
    title TEXT,
    content_sha256 TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS resources_case_idx ON resources(source_case_id);
CREATE INDEX IF NOT EXISTS resources_derivative_idx ON resources(derivative_id);
CREATE INDEX IF NOT EXISTS resources_gene_idx ON resources(gene);
CREATE INDEX IF NOT EXISTS resources_type_idx ON resources(resource_type);
CREATE INDEX IF NOT EXISTS resources_synthetic_idx ON resources(synthetic);

CREATE VIRTUAL TABLE IF NOT EXISTS resources_fts USING fts5(
    resource_key UNINDEXED,
    search_text,
    tokenize = 'unicode61'
);
"""

_DOCUMENT_SELECT = """
SELECT
    r.resource_key,
    r.source_case_id,
    r.derivative_id,
    r.resource_type,
    r.resource_id,
    r.gene,
    r.timestamp,
    r.synthetic,
    r.search_text,
    r.content_sha256,
    r.resource_json
FROM resources AS r
JOIN cases AS c
  ON c.source_case_id = r.source_case_id AND c.derivative_id = r.derivative_id
"""


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def canonical_sha256(value: Any) -> str:
    """Hash canonical JSON without depending on mapping or input ordering."""

    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _required_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a nonempty string")
    return value.strip()


def _optional_text(value: Any, label: str) -> str | None:
    if value is None:
        return None
    return _required_text(value, label)


def _explicit_bool(value: Any, label: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{label} must be an explicit boolean")
    return value


def _bundle_resources(bundle: Any) -> list[Mapping[str, Any]]:
    if not isinstance(bundle, Mapping) or bundle.get("resourceType") != "Bundle":
        raise ValueError("a FHIR Bundle is required")
    entries = bundle.get("entry", [])
    if not isinstance(entries, list):
        raise ValueError("Bundle.entry must be a list")
    resources = []
    for entry in entries:
        resource = entry.get("resource") if isinstance(entry, Mapping) else None
        if not isinstance(resource, Mapping):
            raise ValueError("every Bundle.entry must contain a resource")
        _required_text(resource.get("resourceType"), "resource.resourceType")
        _required_text(resource.get("id"), "resource.id")
        _canonical_json(resource)
        resources.append(resource)
    return resources


def _text_values(value: Any) -> Iterable[str]:
    """Flatten explicit values only; keys are not interpreted as clinical facts."""

    if isinstance(value, Mapping):
        for key in sorted(value):
            yield from _text_values(value[key])
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _text_values(item)
    elif isinstance(value, str):
        if value.strip():
            yield value.strip()
    elif type(value) is bool:
        yield "true" if value else "false"
    elif isinstance(value, (int, float)):
        yield str(value)


def _component_gene(resource: Mapping[str, Any]) -> str | None:
    components = resource.get("component", [])
    if not isinstance(components, list):
        return None
    genes = set()
    for component in components:
        if not isinstance(component, Mapping):
            continue
        code = component.get("code", {})
        codings = code.get("coding", []) if isinstance(code, Mapping) else []
        codes = {
            str(coding.get("code", ""))
            for coding in codings
            if isinstance(coding, Mapping)
        }
        labels = {
            str(code.get("text", "")).strip().casefold(),
            *(str(coding.get("display", "")).strip().casefold()
              for coding in codings if isinstance(coding, Mapping)),
        }
        if "48018-6" not in codes and not labels.intersection({"gene", "gene symbol"}):
            continue
        value = component.get("valueString")
        concept = component.get("valueCodeableConcept", {})
        if value is None and isinstance(concept, Mapping):
            value = concept.get("text")
            value_codings = concept.get("coding", [])
            if value is None and value_codings and isinstance(value_codings[0], Mapping):
                value = value_codings[0].get("code") or value_codings[0].get("display")
        if isinstance(value, str) and value.strip():
            genes.add(value.strip())
    if len(genes) > 1:
        raise ValueError("a single resource cannot declare multiple exact genes")
    return next(iter(genes), None)


def _resource_gene(resource: Mapping[str, Any]) -> str | None:
    genes = set()
    for key in ("gene", "gene_symbol"):
        value = resource.get(key)
        if isinstance(value, str) and value.strip():
            genes.add(value.strip())
    provenance = resource.get("provenance")
    if isinstance(provenance, Mapping):
        value = provenance.get("gene")
        if isinstance(value, str) and value.strip():
            genes.add(value.strip())
    component_gene = _component_gene(resource)
    if component_gene is not None:
        genes.add(component_gene)
    if len(genes) > 1:
        raise ValueError("conflicting explicit gene values in one resource")
    return next(iter(genes), None)


def _is_variant_observation(observation: Mapping[str, Any]) -> bool:
    """Classify variants only by MII profile role or the explicit variant LOINC."""

    role = role_of(observation)
    if role == "protein":
        return False
    if role == "variant":
        return True
    code = observation.get("code", {})
    codings = code.get("coding", []) if isinstance(code, Mapping) else []
    return any(
        isinstance(coding, Mapping)
        and coding.get("system") == "http://loinc.org"
        and coding.get("code") == LOINC["variant"]
        for coding in codings
    )


def _resource_timestamp(resource: Mapping[str, Any], case_timestamp: str | None) -> str | None:
    for key in ("timestamp", "effectiveDateTime", "effectiveInstant", "date", "issued"):
        if resource.get(key) is not None:
            return _required_text(resource[key], f"resource.{key}")
    return case_timestamp


def _resource_key(
    source_case_id: str,
    derivative_id: str,
    resource_type: str,
    resource_id: str,
) -> str:
    """Identify a resource at one derivative timestamp, not just its source case."""

    return _canonical_json([source_case_id, derivative_id, resource_type, resource_id])


def _normalize_record(record: Any) -> dict[str, Any]:
    if not isinstance(record, Mapping):
        raise ValueError("each derivative timestamp record must be a mapping")
    source_case_id = record.get("source_case_id", record.get("case_id"))
    if "source_case_id" in record and "case_id" in record:
        if _required_text(record["source_case_id"], "source_case_id") != _required_text(
            record["case_id"], "case_id"
        ):
            raise ValueError("source_case_id and case_id must match when both are supplied")
    source_case_id = _required_text(source_case_id, "case_id")
    derivative_id = _required_text(record.get("derivative_id"), "derivative_id")
    synthetic = _explicit_bool(record.get("synthetic"), "synthetic")
    bundle = record.get("bundle")
    if bundle is None and record.get("resourceType") == "Bundle":
        bundle = record
    resources = _bundle_resources(bundle)
    timestamp = record.get("timestamp")
    if timestamp is None:
        timestamp = bundle.get("timestamp")
    timestamp = _optional_text(timestamp, "timestamp")
    source_sha256 = record.get("source_sha256")
    if source_sha256 is not None:
        source_sha256 = _required_text(source_sha256, "source_sha256")
        if not _SHA256.fullmatch(source_sha256):
            raise ValueError("source_sha256 must be a lowercase SHA-256 digest")
    timeline = record.get("timeline", record.get("timestamps", []))
    if not isinstance(timeline, list):
        raise ValueError("timeline must be a list")

    identities = set()
    normalized_resources = []
    for resource in resources:
        resource_type = _required_text(resource["resourceType"], "resource.resourceType")
        resource_id = _required_text(resource["id"], "resource.id")
        identity = (resource_type, resource_id)
        if identity in identities:
            raise ValueError(f"duplicate resource identity: {resource_type}/{resource_id}")
        identities.add(identity)
        marker = resource.get("synthetic", synthetic)
        marker = _explicit_bool(marker, f"resource {resource_type}/{resource_id} synthetic")
        normalized_resources.append({
            "resource_key": _resource_key(
                source_case_id, derivative_id, resource_type, resource_id
            ),
            "source_case_id": source_case_id,
            "derivative_id": derivative_id,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "gene": _resource_gene(resource),
            "timestamp": _resource_timestamp(resource, timestamp),
            "synthetic": marker,
            "search_text": " ".join(_text_values(resource)),
            "content_sha256": canonical_sha256(resource),
            "resource": resource,
        })
    normalized_resources.sort(key=lambda row: row["resource_key"])
    return {
        "source_case_id": source_case_id,
        "derivative_id": derivative_id,
        "timestamp": timestamp,
        "synthetic": synthetic,
        "source_sha256": source_sha256,
        "timeline": timeline,
        "content_sha256": canonical_sha256(record),
        "record": record,
        "resources": normalized_resources,
    }


def _normalize_filters(filters: Mapping[str, Any] | None) -> dict[str, Any]:
    if filters is None:
        return {}
    if not isinstance(filters, Mapping):
        raise ValueError("filters must be a mapping")
    unknown = set(filters) - set(ALLOWED_FILTERS)
    if unknown:
        raise ValueError("unsupported cohort filters: " + ", ".join(sorted(map(str, unknown))))
    normalized = {}
    for name in ALLOWED_FILTERS:
        if name not in filters:
            continue
        value = filters[name]
        if name == "synthetic":
            normalized[name] = _explicit_bool(value, "synthetic filter")
        else:
            normalized[name] = _required_text(value, f"{name} filter")
    return normalized


def _normalize_query(
    text: str | None,
    filters: Mapping[str, Any] | None,
    size: int,
) -> tuple[str | None, dict[str, Any], int]:
    if text is not None:
        if not isinstance(text, str):
            raise ValueError("full-text query must be a string or None")
        text = text.strip() or None
    if isinstance(size, bool) or not isinstance(size, int) or not 1 <= size <= 10000:
        raise ValueError("size/limit must be an integer between 1 and 10000")
    return text, _normalize_filters(filters), size


def elasticsearch_mapping() -> dict[str, Any]:
    """Return the strict mapping shared by generated and optional REST requests."""

    return {
        "dynamic": "strict",
        "properties": {
            "resource_key": {"type": "keyword"},
            "case_id": {"type": "keyword"},
            "derivative_id": {"type": "keyword"},
            "resource_type": {"type": "keyword"},
            "resource_id": {"type": "keyword"},
            "gene": {"type": "keyword"},
            "timestamp": {"type": "keyword"},
            "synthetic": {"type": "boolean"},
            "search_text": {"type": "text", "analyzer": "standard"},
            "content_sha256": {"type": "keyword"},
            "resource": {"type": "object", "enabled": False},
        },
    }


def build_elasticsearch_query(
    text: str | None = None,
    *,
    filters: Mapping[str, Any] | None = None,
    size: int = 100,
) -> dict[str, Any]:
    """Build the exact phrase/filter counterpart of ``HybridRetrievalStore.search``.

    Phrase matching is in filter context and results sort by ``resource_key``;
    therefore SQLite and Elasticsearch have the same deterministic membership and
    ordering contract rather than relying on backend-specific relevance scores.
    """

    text, filters, size = _normalize_query(text, filters, size)
    clauses = []
    if text is not None:
        clauses.append({"match_phrase": {"search_text": {"query": text}}})
    for name in ALLOWED_FILTERS:
        if name in filters:
            clauses.append({"term": {name: filters[name]}})
    return {
        "size": size,
        "query": {"bool": {"filter": clauses}},
        "sort": [{"resource_key": {"order": "asc"}}],
    }


def elasticsearch_document_id(document: Mapping[str, Any]) -> str:
    """Content-address an Elasticsearch document for idempotent bulk retries."""

    return canonical_sha256(document)


def inspect_bulk_response(
    response: Mapping[str, Any],
    *,
    expected_count: int | None = None,
) -> dict[str, Any]:
    """Inspect every bulk item, even if the top-level ``errors`` flag is wrong."""

    if not isinstance(response, Mapping) or type(response.get("errors")) is not bool:
        raise ValueError("bulk response requires a boolean errors field")
    items = response.get("items")
    if not isinstance(items, list):
        raise ValueError("bulk response requires an items list")
    if expected_count is not None:
        if (isinstance(expected_count, bool) or not isinstance(expected_count, int)
                or expected_count < 0):
            raise ValueError("expected_count must be a nonnegative integer")
        if len(items) != expected_count:
            raise ValueError(
                f"bulk item count mismatch: expected {expected_count}, got {len(items)}"
            )
    errors = []
    successful_ids = []
    for position, item in enumerate(items):
        if not isinstance(item, Mapping) or len(item) != 1:
            raise ValueError(f"bulk item {position} must contain exactly one action")
        action, result = next(iter(item.items()))
        if not isinstance(result, Mapping):
            raise ValueError(f"bulk item {position} result must be a mapping")
        status = result.get("status")
        if isinstance(status, bool) or not isinstance(status, int):
            raise ValueError(f"bulk item {position} requires an integer status")
        item_error = result.get("error")
        if item_error is not None or not 200 <= status < 300:
            errors.append({
                "position": position,
                "action": action,
                "id": result.get("_id"),
                "status": status,
                "error": item_error,
            })
        else:
            successful_ids.append(result.get("_id"))
    return {
        "item_count": len(items),
        "successful_count": len(successful_ids),
        "error_count": len(errors),
        "successful_ids": successful_ids,
        "errors": errors,
    }


class BulkIndexError(RuntimeError):
    """Raised after one or more Elasticsearch bulk items fail."""

    def __init__(self, report: Mapping[str, Any]):
        self.report = dict(report)
        failed = ", ".join(
            f"{row['id']} (HTTP {row['status']})" for row in report["errors"]
        )
        super().__init__(f"Elasticsearch bulk items failed: {failed}")


class HybridRetrievalStore:
    """Canonical derivative store with an FTS5 projection and ES export support."""

    def __init__(self, path: str | Path = ":memory:"):
        self.connection = sqlite3.connect(str(path))
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(_SCHEMA)
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "HybridRetrievalStore":
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        self.close()

    @staticmethod
    def _normalize_records(records: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
        if isinstance(records, (str, bytes, Mapping)) or not isinstance(records, Iterable):
            raise ValueError("records must be an iterable of derivative timestamp records")
        normalized = [_normalize_record(record) for record in records]
        normalized.sort(key=lambda row: (row["source_case_id"], row["derivative_id"]))
        identities = [(row["source_case_id"], row["derivative_id"]) for row in normalized]
        if len(identities) != len(set(identities)):
            raise ValueError(
                "(source_case_id, derivative_id) identities must be unique within an ingestion batch"
            )
        return normalized

    def _insert_record(self, row: Mapping[str, Any]) -> None:
        self.connection.execute(
            """INSERT INTO cases(
                   source_case_id, derivative_id, timestamp, synthetic, source_sha256,
                   timeline_json, content_sha256, record_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                row["source_case_id"], row["derivative_id"], row["timestamp"],
                int(row["synthetic"]), row["source_sha256"],
                _canonical_json(row["timeline"]), row["content_sha256"],
                _canonical_json(row["record"]),
            ),
        )
        for resource in row["resources"]:
            self.connection.execute(
                """INSERT INTO resources(
                       resource_key, source_case_id, derivative_id, resource_type,
                       resource_id, gene, timestamp, synthetic, search_text,
                       content_sha256, resource_json
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    resource["resource_key"], resource["source_case_id"],
                    resource["derivative_id"], resource["resource_type"],
                    resource["resource_id"], resource["gene"], resource["timestamp"],
                    int(resource["synthetic"]), resource["search_text"],
                    resource["content_sha256"], _canonical_json(resource["resource"]),
                ),
            )
            self._insert_typed_resource(resource)

    def _insert_typed_resource(self, resource: Mapping[str, Any]) -> None:
        resource_type = resource["resource_type"]
        key = resource["resource_key"]
        source_case_id = resource["source_case_id"]
        derivative_id = resource["derivative_id"]
        digest = resource["content_sha256"]
        payload = resource["resource"]
        gene = resource["gene"]
        if resource_type in {"Variant", "GenomicVariant"} or (
            resource_type == "Observation" and _is_variant_observation(payload)
        ):
            self.connection.execute(
                "INSERT INTO variants VALUES (?, ?, ?, ?, ?)",
                (key, source_case_id, derivative_id, gene, digest),
            )
        if resource_type == "Protein" or (
            resource_type == "Observation" and role_of(payload) == "protein"
        ):
            protein_id = _optional_text(
                payload.get("protein_id", payload.get("accession", payload.get("id"))),
                "protein_id",
            )
            self.connection.execute(
                "INSERT INTO proteins VALUES (?, ?, ?, ?, ?, ?)",
                (key, source_case_id, derivative_id, protein_id, gene, digest),
            )
        if resource_type == "Specimen":
            specimen_type = payload.get("type")
            if isinstance(specimen_type, Mapping):
                specimen_type = specimen_type.get("text")
            specimen_type = _optional_text(specimen_type, "specimen.type")
            self.connection.execute(
                "INSERT INTO specimens VALUES (?, ?, ?, ?, ?)",
                (key, source_case_id, derivative_id, specimen_type, digest),
            )
        if resource_type == "CarePlan":
            status = _optional_text(payload.get("status"), "CarePlan.status")
            intent = _optional_text(payload.get("intent"), "CarePlan.intent")
            self.connection.execute(
                "INSERT INTO careplans VALUES (?, ?, ?, ?, ?, ?)",
                (key, source_case_id, derivative_id, status, intent, digest),
            )
        if resource_type in {"Evidence", "Citation", "DocumentReference"}:
            title = _optional_text(payload.get("title"), f"{resource_type}.title")
            self.connection.execute(
                "INSERT INTO evidence VALUES (?, ?, ?, ?, ?)",
                (key, source_case_id, derivative_id, title, digest),
            )

    def _rebuild_fts(self) -> None:
        self.connection.execute("DELETE FROM resources_fts")
        self.connection.execute(
            """INSERT INTO resources_fts(resource_key, search_text)
               SELECT resource_key, search_text FROM resources ORDER BY resource_key"""
        )

    def replace(self, records: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
        """Atomically replace the derivative index, never the source cohort."""

        normalized = self._normalize_records(records)
        with self.connection:
            self.connection.execute("DELETE FROM resources_fts")
            self.connection.execute("DELETE FROM cases")
            for row in normalized:
                self._insert_record(row)
            self._rebuild_fts()
        return self.stats(changed_case_count=len(normalized))

    def ingest(
        self,
        records: Iterable[Mapping[str, Any]],
        *,
        rebuild_fts: bool = True,
    ) -> dict[str, Any]:
        """Idempotently replace derivative timestamps, optionally deferring FTS.

        Batch construction uses ``rebuild_fts=False`` and must end with the public
        ``rebuild_fts()`` method before full-text search.  Exact canonical-table
        filters remain available while the FTS projection is intentionally stale.
        """

        rebuild_fts = _explicit_bool(rebuild_fts, "rebuild_fts")
        normalized = self._normalize_records(records)
        changed = 0
        with self.connection:
            for row in normalized:
                identity = (row["source_case_id"], row["derivative_id"])
                existing = self.connection.execute(
                    """SELECT content_sha256 FROM cases
                       WHERE source_case_id = ? AND derivative_id = ?""",
                    identity,
                ).fetchone()
                if existing is not None and existing["content_sha256"] == row["content_sha256"]:
                    continue
                self.connection.execute(
                    "DELETE FROM cases WHERE source_case_id = ? AND derivative_id = ?",
                    identity,
                )
                self._insert_record(row)
                changed += 1
            if rebuild_fts:
                self._rebuild_fts()
        return self.stats(changed_case_count=changed)

    def verify_fts(self) -> bool:
        counts = self.connection.execute(
            """SELECT
                   (SELECT COUNT(*) FROM resources) AS resource_count,
                   (SELECT COUNT(*) FROM resources_fts) AS fts_count"""
        ).fetchone()
        if counts["resource_count"] != counts["fts_count"]:
            return False
        differences = self.connection.execute(
            """SELECT
                   (SELECT COUNT(*) FROM (
                       SELECT resource_key, search_text FROM resources
                       EXCEPT
                       SELECT resource_key, search_text FROM resources_fts
                   )) AS missing_count,
                   (SELECT COUNT(*) FROM (
                       SELECT resource_key, search_text FROM resources_fts
                       EXCEPT
                       SELECT resource_key, search_text FROM resources
                   )) AS extra_count"""
        ).fetchone()
        return differences["missing_count"] + differences["extra_count"] == 0

    def rebuild_fts(self) -> dict[str, Any]:
        with self.connection:
            self._rebuild_fts()
        return self.stats()

    def stats(self, *, changed_case_count: int | None = None) -> dict[str, Any]:
        names = ("cases", "resources", "variants", "proteins", "specimens", "careplans", "evidence")
        report = {
            f"{name}_count": self.connection.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            for name in names
        }
        report["fts_count"] = self.connection.execute(
            "SELECT COUNT(*) FROM resources_fts"
        ).fetchone()[0]
        report["fts_consistent"] = self.verify_fts()
        if changed_case_count is not None:
            report["changed_case_count"] = changed_case_count
        return report

    @staticmethod
    def _document(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "resource_key": row["resource_key"],
            # Public case_id remains the source case identifier.
            "case_id": row["source_case_id"],
            "derivative_id": row["derivative_id"],
            "resource_type": row["resource_type"],
            "resource_id": row["resource_id"],
            "gene": row["gene"],
            "timestamp": row["timestamp"],
            "synthetic": bool(row["synthetic"]),
            "search_text": row["search_text"],
            "content_sha256": row["content_sha256"],
            "resource": json.loads(row["resource_json"]),
        }

    def iter_documents(self) -> Iterator[dict[str, Any]]:
        """Stream canonical documents in deterministic key order from SQLite."""

        cursor = self.connection.execute(_DOCUMENT_SELECT + " ORDER BY r.resource_key")
        try:
            for row in cursor:
                yield self._document(row)
        finally:
            cursor.close()

    def documents(self) -> list[dict[str, Any]]:
        """Retain the list-based compatibility API for small result sets/tests."""

        return list(self.iter_documents())

    def search(
        self,
        text: str | None = None,
        *,
        filters: Mapping[str, Any] | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Search with bound values; external case_id means source_case_id."""

        text, filters, limit = _normalize_query(text, filters, limit)
        join = ""
        clauses = []
        parameters: list[Any] = []
        if text is not None:
            join = "JOIN resources_fts AS f ON f.resource_key = r.resource_key"
            clauses.append("f.search_text MATCH ?")
            parameters.append('"' + text.replace('"', '""') + '"')
        sql_filters = {
            "case_id": "r.source_case_id = ?",
            "gene": "r.gene = ?",
            "resource_type": "r.resource_type = ?",
            "synthetic": "r.synthetic = ?",
        }
        for name in ALLOWED_FILTERS:
            if name in filters:
                clauses.append(sql_filters[name])
                value = filters[name]
                parameters.append(int(value) if name == "synthetic" else value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        sql = _DOCUMENT_SELECT + join + where + " ORDER BY r.resource_key LIMIT ?"
        parameters.append(limit)
        rows = self.connection.execute(sql, parameters).fetchall()
        return [self._document(row) for row in rows]

    def _iter_bulk_pairs(self, *, index_name: str) -> Iterator[tuple[str, str]]:
        _validate_index_name(index_name)
        for document in self.iter_documents():
            action = {
                "index": {
                    "_index": index_name,
                    "_id": elasticsearch_document_id(document),
                }
            }
            yield _canonical_json(action), _canonical_json(document)

    def bulk_ndjson(self, *, index_name: str = DEFAULT_INDEX_NAME) -> str:
        """Retain the string API while sourcing documents from the streaming cursor."""

        return "".join(
            f"{action}\n{document}\n"
            for action, document in self._iter_bulk_pairs(index_name=index_name)
        )

    def elasticsearch_artifacts(
        self, *, index_name: str = DEFAULT_INDEX_NAME
    ) -> dict[str, Any]:
        """Generate mapping/request artifacts without contacting Elasticsearch."""

        _validate_index_name(index_name)
        body = self.bulk_ndjson(index_name=index_name)
        document_count = self.connection.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        return {
            "status": "not_executed",
            "index_name": index_name,
            "document_count": document_count,
            "mapping": elasticsearch_mapping(),
            "mapping_request": {
                "method": "PUT",
                "path": f"/{index_name}",
                "content_type": "application/json",
                "body": {"mappings": elasticsearch_mapping()},
            },
            "bulk_request": {
                "method": "POST",
                "path": "/_bulk",
                "content_type": "application/x-ndjson",
                "body": body,
            },
            "bulk_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        }

    def export_elasticsearch(
        self, directory: str | Path, *, index_name: str = DEFAULT_INDEX_NAME
    ) -> dict[str, Any]:
        """Stream deterministic NDJSON to disk without materializing document lists."""

        _validate_index_name(index_name)
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        mapping_path = directory / "elasticsearch-mapping.json"
        bulk_path = directory / "elasticsearch-bulk.ndjson"
        mapping_path.write_text(
            _canonical_json(elasticsearch_mapping()) + "\n", encoding="utf-8", newline="\n"
        )
        digest = hashlib.sha256()
        document_count = 0
        with bulk_path.open("w", encoding="utf-8", newline="\n") as output:
            for action, document in self._iter_bulk_pairs(index_name=index_name):
                payload = f"{action}\n{document}\n"
                output.write(payload)
                digest.update(payload.encode("utf-8"))
                document_count += 1
        return {
            "status": "not_executed",
            "index_name": index_name,
            "document_count": document_count,
            "mapping_path": str(mapping_path),
            "bulk_path": str(bulk_path),
            "bulk_sha256": digest.hexdigest(),
        }

    def index_elasticsearch(
        self,
        *,
        base_url: str,
        auth_header: Mapping[str, str],
        index_name: str = DEFAULT_INDEX_NAME,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        """Index through real REST only with explicit caller-supplied connection/auth.

        The mapping is created or updated idempotently, every bulk item is checked,
        the index is refreshed, and a dedicated index count must equal the export
        count before an ``executed`` result is returned.
        """

        base_url = _validate_base_url(base_url)
        headers = _validate_auth_header(auth_header)
        _validate_index_name(index_name)
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("timeout must be positive")

        create_body = {"mappings": elasticsearch_mapping()}
        status, response = _rest_request(
            base_url, "PUT", f"/{index_name}", headers, create_body, timeout,
            content_type="application/json",
        )
        already_exists = (
            status == 400
            and isinstance(response, Mapping)
            and isinstance(response.get("error"), Mapping)
            and response["error"].get("type") == "resource_already_exists_exception"
        )
        if already_exists:
            status, response = _rest_request(
                base_url, "PUT", f"/{index_name}/_mapping", headers,
                elasticsearch_mapping(), timeout, content_type="application/json",
            )
        _expect_http(status, {200, 201}, "mapping")

        body = self.bulk_ndjson(index_name=index_name)
        document_count = self.connection.execute("SELECT COUNT(*) FROM resources").fetchone()[0]
        if document_count:
            status, response = _rest_request(
                base_url, "POST", "/_bulk", headers, body, timeout,
                content_type="application/x-ndjson", raw=True,
            )
            _expect_http(status, {200}, "bulk")
            report = inspect_bulk_response(response, expected_count=document_count)
            if report["errors"]:
                raise BulkIndexError(report)

        status, response = _rest_request(
            base_url, "POST", f"/{index_name}/_refresh", headers, None, timeout
        )
        _expect_http(status, {200}, "refresh")
        if not isinstance(response, Mapping) or response.get("_shards", {}).get("failed") != 0:
            raise RuntimeError("Elasticsearch refresh did not complete cleanly")

        status, response = _rest_request(
            base_url, "GET", f"/{index_name}/_count", headers, None, timeout
        )
        _expect_http(status, {200}, "count")
        verified_count = response.get("count") if isinstance(response, Mapping) else None
        if verified_count != document_count:
            raise RuntimeError(
                f"Elasticsearch count mismatch: expected {document_count}, got {verified_count}"
            )
        return {
            "status": "executed",
            "index_name": index_name,
            "document_count": document_count,
            "verified_count": verified_count,
        }


def _validate_index_name(index_name: Any) -> None:
    if not isinstance(index_name, str) or not _INDEX_NAME.fullmatch(index_name):
        raise ValueError("index_name must contain only lowercase letters, digits, '_' or '-'")


def _validate_base_url(base_url: Any) -> str:
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError("an explicit Elasticsearch base_url is required")
    base_url = base_url.strip().rstrip("/")
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Elasticsearch base_url must be an absolute HTTP(S) URL")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("credentials must not be embedded in Elasticsearch base_url")
    if parsed.query or parsed.fragment:
        raise ValueError("Elasticsearch base_url cannot contain a query or fragment")
    return base_url


def _validate_auth_header(auth_header: Any) -> dict[str, str]:
    if not isinstance(auth_header, Mapping) or not auth_header:
        raise ValueError("an explicit caller-supplied Authorization header is required")
    if not any(isinstance(name, str) and name.casefold() == "authorization" for name in auth_header):
        raise ValueError("auth_header must contain Authorization")
    headers = {}
    for name, value in auth_header.items():
        name = _required_text(name, "auth header name")
        value = _required_text(value, "auth header value")
        if "\r" in name or "\n" in name or "\r" in value or "\n" in value:
            raise ValueError("auth headers cannot contain newlines")
        headers[name] = value
    return headers


def _rest_request(
    base_url: str,
    method: str,
    path: str,
    auth_headers: Mapping[str, str],
    body: Any,
    timeout: float,
    *,
    content_type: str | None = None,
    raw: bool = False,
) -> tuple[int, Any]:
    headers = dict(auth_headers)
    headers["Accept"] = "application/json"
    data = None
    if body is not None:
        data = body.encode("utf-8") if raw else _canonical_json(body).encode("utf-8")
        headers["Content-Type"] = content_type or "application/json"
    request = Request(base_url + path, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            status = response.status
            payload = response.read()
    except HTTPError as error:
        status = error.code
        payload = error.read()
    except URLError as error:
        raise RuntimeError("Elasticsearch REST connection failed") from error
    if not payload:
        return status, {}
    try:
        return status, json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("Elasticsearch returned a non-JSON response") from error


def _expect_http(status: int, expected: set[int], operation: str) -> None:
    if status not in expected:
        raise RuntimeError(f"Elasticsearch {operation} failed with HTTP {status}")


__all__ = [
    "ALLOWED_FILTERS",
    "DEFAULT_INDEX_NAME",
    "BulkIndexError",
    "HybridRetrievalStore",
    "build_elasticsearch_query",
    "canonical_sha256",
    "elasticsearch_document_id",
    "elasticsearch_mapping",
    "inspect_bulk_response",
]
