"""Local open-source research study API backed by SQLite; no account or API key.

The optional HTTP facade binds to loopback by default. It accepts protocols and
synthetic, schema-limited cohort rows only; it is not intended for PHI or public exposure.
"""

from __future__ import annotations

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import hashlib
from contextlib import contextmanager
from pathlib import Path
import re
import sqlite3
from typing import Any
from urllib.parse import urlparse
import uuid


RECORD_FIELDS = {
    "record_id",
    "study_id",
    "synthetic_case_key",
    "entity",
    "stage",
    "histology",
    "biomarker_match",
    "target_field",
    "hypothesis_text",
    "research_question",
    "study_exposure",
    "study_comparator",
    "study_outcome",
    "study_analysis",
    "citation_ids",
    "field_populated",
    "careplan_treatment_present",
    "patient_key",
    "treatment_exposed",
    "response_observed",
    "toxicity_observed",
    "index_date",
    "endpoint_date",
    "endpoint_source",
    "observation_provenance",
}


def validate_record(row: dict[str, Any]) -> None:
    if not isinstance(row, dict) or not set(row).issubset(RECORD_FIELDS):
        raise ValueError("Study record contains fields outside the fixed synthetic study schema")
    if not row.get("record_id") or not row.get("synthetic_case_key"):
        raise ValueError("Study record requires record_id and a hashed synthetic_case_key")
    key = str(row["synthetic_case_key"])
    if not re.fullmatch(r"[a-f0-9]{20}", key):
        raise ValueError("synthetic_case_key must be a 20-character lowercase SHA-256 prefix")
    if row.get("biomarker_match") not in (None, 0, 1, "0", "1"):
        raise ValueError("biomarker_match must be binary")
    for field in (
        'field_populated',
        'careplan_treatment_present',
        'treatment_exposed',
        'response_observed',
        'toxicity_observed',
    ):
        if row.get(field) not in (None, 0, 1, '0', '1'):
            raise ValueError(field + ' must be binary or missing')
    if row.get('patient_key') and not re.fullmatch(r'[a-f0-9]{20}', str(row['patient_key'])):
        raise ValueError('patient_key must be a 20-character hash')


class SQLiteStudyAPI:
    """Minimal durable study/protocol/cohort API used by the research agent."""

    def __init__(self, database: str | Path):
        self.database = str(database)
        if self.database != ":memory:":
            Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        self._memory_uri = 'file:onkorag-' + uuid.uuid4().hex + '?mode=memory&cache=shared'
        self._anchor = sqlite3.connect(self._memory_uri, uri=True) if self.database == ':memory:' else None
        with self._connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS studies (study_id TEXT PRIMARY KEY, protocol TEXT NOT NULL, created_at TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS study_records (study_id TEXT NOT NULL, record_id TEXT NOT NULL, data TEXT NOT NULL, PRIMARY KEY(study_id, record_id), FOREIGN KEY(study_id) REFERENCES studies(study_id))"
            )

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(
            self._memory_uri if self._anchor is not None else self.database,
            uri=self._anchor is not None,
            timeout=30,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def close(self):
        if self._anchor is not None:
            self._anchor.close()
            self._anchor = None

    def create_study(self, protocol: dict) -> str:
        if (
            not isinstance(protocol, dict)
            or not protocol.get("protocol_id")
            or not protocol.get("dataset_hash")
        ):
            raise ValueError("Protocol requires protocol_id and dataset_hash")
        study_id = "S-" + uuid.uuid4().hex[:16]
        created = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO studies(study_id, protocol, created_at) VALUES(?,?,?)",
                (study_id, json.dumps(protocol, ensure_ascii=False), created),
            )
        return study_id

    def add_records(self, study_id: str, rows: list[dict]) -> int:
        if not isinstance(rows, list) or not rows:
            raise ValueError("At least one synthetic study record is required")
        for row in rows:
            validate_record(row)
        with self._connect() as conn:
            if conn.execute("SELECT 1 FROM studies WHERE study_id=?", (study_id,)).fetchone() is None:
                raise KeyError("Unknown study")
            conn.execute(
                'CREATE TABLE IF NOT EXISTS study_results (study_id TEXT PRIMARY KEY, result TEXT NOT NULL)'
            )
            conn.execute('DELETE FROM study_results WHERE study_id=?', (study_id,))
            conn.executemany(
                "INSERT OR REPLACE INTO study_records(study_id, record_id, data) VALUES(?,?,?)",
                [(study_id, str(row["record_id"]), json.dumps(row, ensure_ascii=False)) for row in rows],
            )
        return len(rows)

    def get_study(self, study_id: str) -> dict:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT study_id, protocol, created_at FROM studies WHERE study_id=?", (study_id,)
            ).fetchone()
            if row is None:
                raise KeyError("Unknown study")
            count = conn.execute(
                "SELECT COUNT(*) FROM study_records WHERE study_id=?", (study_id,)
            ).fetchone()[0]
        return {
            "study_id": row["study_id"],
            "protocol": json.loads(row["protocol"]),
            "created_at": row["created_at"],
            "record_count": count,
        }

    def get_records(self, study_id: str) -> list[dict]:
        with self._connect() as conn:
            if conn.execute("SELECT 1 FROM studies WHERE study_id=?", (study_id,)).fetchone() is None:
                raise KeyError("Unknown study")
            rows = conn.execute(
                "SELECT data FROM study_records WHERE study_id=? ORDER BY record_id", (study_id,)
            ).fetchall()
        return [json.loads(row["data"]) for row in rows]

    def _save_result(self, result):
        result['execution_id'] = 'E-' + uuid.uuid4().hex
        with self._connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            if result.get('record_hash'):
                rows = [
                    json.loads(r['data'])
                    for r in conn.execute(
                        'SELECT data FROM study_records WHERE study_id=? ORDER BY record_id',
                        (result['study_id'],),
                    ).fetchall()
                ]
                if (
                    hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
                    != result['record_hash']
                ):
                    raise RuntimeError('Study data changed during execution; rerun on a stable snapshot')
            conn.execute(
                'CREATE TABLE IF NOT EXISTS study_results (study_id TEXT PRIMARY KEY, result TEXT NOT NULL)'
            )
            conn.execute(
                'CREATE TABLE IF NOT EXISTS study_execution_history (execution_id TEXT PRIMARY KEY, study_id TEXT NOT NULL, result TEXT NOT NULL)'
            )
            conn.execute(
                'INSERT OR REPLACE INTO study_results VALUES (?,?)', (result['study_id'], json.dumps(result))
            )
            conn.execute(
                'INSERT INTO study_execution_history VALUES (?,?,?)',
                (result['execution_id'], result['study_id'], json.dumps(result)),
            )
        return result

    def execute_field_study(self, study_id: str, min_cell_size: int = 5) -> dict:
        """Execute a whitelisted, registered descriptive contrast; never model-written SQL."""
        from onkorag.research.scientific_method import _wilson

        if not isinstance(min_cell_size, int) or min_cell_size < 1:
            raise ValueError('min_cell_size must be positive')
        study = self.get_study(study_id)
        spec = study['protocol'].get('execution')
        legacy = spec is None
        spec = spec or {
            'exposure': 'biomarker_match',
            'outcome': 'field_populated',
            'analysis': 'descriptive_binary',
        }
        allowed_exposures = {'biomarker_match', 'treatment_exposed'}
        allowed_outcomes = {'field_populated', 'response_observed', 'toxicity_observed'}
        result = {
            'study_id': study_id,
            'protocol_id': study['protocol']['protocol_id'],
            'source_type': 'executed_sqlite_study',
            'execution_spec': spec,
            'legacy_field_audit': legacy,
            'hypothesis_verdict': 'not_testable',
            'clinical_hypothesis_verdict': 'not_established_by_descriptive_association',
            'endpoint': spec.get('outcome'),
            'executed_at': None,
            'citable': False,
        }
        if (
            not isinstance(spec.get('exposure'), str)
            or not isinstance(spec.get('outcome'), str)
            or spec.get('exposure') not in allowed_exposures
            or spec.get('outcome') not in allowed_outcomes
            or spec.get('analysis') != 'descriptive_binary'
        ):
            result['missing_requirements'] = [
                'A supported, prespecified binary exposure and measured binary endpoint; survival requires a separate censoring-aware analysis'
            ]
            return self._save_result(result)
        clinical = spec['outcome'] != 'field_populated'
        if not clinical:
            result['clinical_hypothesis_verdict'] = 'not_testable_with_field_completion_data'
        horizon = spec.get('followup_days')
        if clinical and (not isinstance(horizon, int) or isinstance(horizon, bool) or horizon <= 0):
            result['missing_requirements'] = [
                'A prespecified positive followup_days horizon for comparable binary endpoint observations'
            ]
            return self._save_result(result)
        rows = self.get_records(study_id)
        accepted = []
        excluded = {}
        seen = set()

        def reject(reason):
            excluded[reason] = excluded.get(reason, 0) + 1

        # Reject duplicate patients wholesale: no outcome-dependent choice of timestamp.
        from collections import Counter

        counts = Counter(r.get('patient_key', r['synthetic_case_key']) for r in rows)
        for row in rows:
            key = row.get('patient_key', row['synthetic_case_key'])
            if counts[key] > 1:
                reject('repeated_patient_requires_prespecified_timepoint')
                continue
            if row.get(spec['exposure']) is None or row.get(spec['outcome']) is None:
                reject('missing_exposure_or_endpoint')
                continue
            if clinical:
                if not all(
                    row.get(k)
                    for k in (
                        'patient_key',
                        'index_date',
                        'endpoint_date',
                        'endpoint_source',
                        'observation_provenance',
                    )
                ):
                    reject('missing_endpoint_provenance_or_dates')
                    continue
                if row['observation_provenance'] not in {'observed', 'synthetic_observation'}:
                    reject('endpoint_derived_from_plan_or_prediction')
                    continue
                try:
                    start = datetime.fromisoformat(row['index_date'].replace('Z', '+00:00'))
                    end = datetime.fromisoformat(row['endpoint_date'].replace('Z', '+00:00'))
                    if end <= start:
                        raise ValueError()
                    if (end - start).days != horizon:
                        reject('endpoint_outside_prespecified_horizon')
                        continue
                except (ValueError, TypeError):
                    reject('invalid_temporal_order')
                    continue
            accepted.append(str(row['record_id']))
        # Only identifiers are interpolated from strict allowlists; values are SQL parameters.
        sql = """SELECT CAST(json_extract(data, ?) AS INTEGER) AS arm,
            COUNT(*) AS n, SUM(CAST(json_extract(data, ?) AS INTEGER)) AS successes
            FROM study_records WHERE study_id=? AND record_id IN (SELECT value FROM json_each(?))
            GROUP BY arm"""
        with self._connect() as conn:
            groups = conn.execute(
                sql,
                (
                    '$.{0}'.format(spec['exposure']),
                    '$.{0}'.format(spec['outcome']),
                    study_id,
                    json.dumps(accepted),
                ),
            ).fetchall()
        counts = {r['arm']: (r['successes'], r['n']) for r in groups}
        a, na = counts.get(1, (0, 0))
        b, nb = counts.get(0, (0, 0))
        adequate = min(na, nb) >= min_cell_size
        # Conservative difference interval from the two Wilson bounds, not a causal CI.
        wa, wb = (_wilson(a, na), _wilson(b, nb)) if adequate else (None, None)
        passage = (
            (
                f"SQLite descriptive study of {spec['outcome']}: {a}/{na} exposed and {b}/{nb} comparator patients; "
                f"rate difference {a / na - b / nb:.4f}. Descriptive only; not clinical evidence."
            )
            if adequate
            else 'Insufficient independent patients with valid observations in both arms; no effect estimate is available.'
        )
        result.update(
            hypothesis_verdict='descriptive_only' if adequate else 'insufficient_data',
            matched_n=na,
            comparator_n=nb,
            matched_successes=int(a),
            comparator_successes=int(b),
            excluded_missing_endpoint_or_group=len(rows) - len(accepted),
            exclusions=excluded,
            matched_rate=a / na if adequate else None,
            comparator_rate=b / nb if adequate else None,
            matched_wilson_95=wa,
            comparator_wilson_95=wb,
            rate_difference=a / na - b / nb if adequate else None,
            rate_difference_interval=[wa[0] - wb[1], wa[1] - wb[0]] if adequate else None,
            executed_at=datetime.now(timezone.utc).isoformat(),
            citable=adequate,
            evidence_passage=passage,
            analysis_unit='patient',
            record_hash=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
            protocol_hash=hashlib.sha256(json.dumps(study['protocol'], sort_keys=True).encode()).hexdigest(),
            required_for_drug_hypothesis=[
                'dated exposure and comparator',
                'measured response/toxicity or survival with censoring',
                'prespecified estimand',
                'confounding and selection-bias controls',
                'independent validation',
            ],
            interpretation='Descriptive association only; field presence is a documentation endpoint, never drug efficacy or survival.',
            selection_bias='Selected cohort; not a randomized treatment comparison',
            multiple_testing='Exploratory; no confirmatory significance claim',
        )
        eq = study['protocol'].get('equivalence')
        if eq:
            from .study_reward import equivalence_test

            result['equivalence'] = equivalence_test(
                int(a), na, int(b), nb, eq['margin'], eq.get('alpha', 0.05)
            )
            result['evidence_passage'] += (
                ' Prespecified equivalence: '
                + result['equivalence']['verdict']
                + '; margin '
                + str(eq['margin'])
                + '.'
            )
        return self._save_result(result)


class StudyAPIHandler(BaseHTTPRequestHandler):
    """Loopback REST facade: POST /v1/studies, POST records, GET studies/records."""

    store: SQLiteStudyAPI | None = None

    def _respond(self, status: int, payload: dict):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 2_000_000:
            raise ValueError("Request body size must be between 1 byte and 2 MB")
        return json.loads(self.rfile.read(length))

    def do_POST(self):
        if self.store is None:
            return self._respond(503, {"error": "study store unavailable"})
        try:
            path = urlparse(self.path).path.rstrip("/").split("/")
            body = self._body()
            if path == ["", "v1", "studies"]:
                study_id = self.store.create_study(body.get("protocol"))
                return self._respond(201, {"study_id": study_id})
            if len(path) == 5 and path[:3] == ["", "v1", "studies"] and path[4] == "records":
                count = self.store.add_records(path[3], body.get("records"))
                return self._respond(201, {"study_id": path[3], "record_count": count})
            return self._respond(404, {"error": "not found"})
        except KeyError:
            return self._respond(404, {"error": "study not found"})
        except (ValueError, json.JSONDecodeError) as exc:
            return self._respond(400, {"error": str(exc)})

    def do_GET(self):
        if self.store is None:
            return self._respond(503, {"error": "study store unavailable"})
        path = urlparse(self.path).path.rstrip("/").split("/")
        try:
            if len(path) == 4 and path[:3] == ["", "v1", "studies"]:
                return self._respond(200, self.store.get_study(path[3]))
            if len(path) == 5 and path[:3] == ["", "v1", "studies"] and path[4] == "records":
                return self._respond(200, {"records": self.store.get_records(path[3])})
            return self._respond(404, {"error": "not found"})
        except KeyError:
            return self._respond(404, {"error": "study not found"})

    def log_message(self, fmt, *args):  # never log request bodies or query strings
        return


def serve(database: str | Path, host: str = "127.0.0.1", port: int = 8787) -> None:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("The unauthenticated study API may only bind to loopback")
    handler = type("BoundStudyAPIHandler", (StudyAPIHandler,), {"store": SQLiteStudyAPI(database)})
    with ThreadingHTTPServer((host, port), handler) as server:
        server.serve_forever()


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run OnkoRAG's local no-key study API")
    parser.add_argument("--database", default="data/research/studies.sqlite3")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    serve(args.database, args.host, args.port)


if __name__ == "__main__":
    main()
