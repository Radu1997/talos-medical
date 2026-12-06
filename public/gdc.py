"""Genomic Data Commons (https://api.gdc.cancer.gov) crawler with an on-disk JSONL cache.

Endpoints used: /cases (clinical), /ssm_occurrences (somatic mutations, gene panel only),
/files (diagnostic slide pointers). Open-access data only; no token needed.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Iterator

import requests

API = "https://api.gdc.cancer.gov"

CASE_FIELDS = [
    "case_id", "submitter_id", "project.project_id", "primary_site", "disease_type",
    "demographic.gender", "demographic.vital_status", "demographic.days_to_death",
    "diagnoses.diagnosis_id", "diagnoses.primary_diagnosis", "diagnoses.icd_10_code",
    "diagnoses.morphology", "diagnoses.tissue_or_organ_of_origin", "diagnoses.age_at_diagnosis",
    "diagnoses.year_of_diagnosis", "diagnoses.tumor_grade", "diagnoses.classification_of_tumor",
    "diagnoses.ajcc_pathologic_stage", "diagnoses.ajcc_pathologic_t", "diagnoses.ajcc_pathologic_n",
    "diagnoses.ajcc_pathologic_m", "diagnoses.ajcc_clinical_stage", "diagnoses.ajcc_clinical_t",
    "diagnoses.ajcc_clinical_n", "diagnoses.ajcc_clinical_m", "diagnoses.prior_treatment",
    "diagnoses.treatments.treatment_type", "diagnoses.treatments.treatment_or_therapy",
    "diagnoses.treatments.therapeutic_agents", "diagnoses.treatments.days_to_treatment_start",
    "diagnoses.treatments.treatment_intent_type", "diagnoses.treatments.initial_disease_status",
    "follow_ups.molecular_tests.gene_symbol", "follow_ups.molecular_tests.laboratory_test",
    "follow_ups.molecular_tests.test_result", "follow_ups.molecular_tests.molecular_analysis_method",
]

CLINICAL_CONTEXT_FIELDS = [
    "case_id", "submitter_id", "project.project_id", "demographic.vital_status",
    "demographic.days_to_death", "diagnoses.diagnosis_id",
    "diagnoses.primary_diagnosis", "diagnoses.classification_of_tumor",
    "diagnoses.morphology", "diagnoses.ajcc_pathologic_stage",
    "diagnoses.ajcc_pathologic_t", "diagnoses.ajcc_pathologic_n",
    "diagnoses.ajcc_pathologic_m", "diagnoses.ajcc_clinical_stage",
    "diagnoses.ajcc_clinical_t", "diagnoses.ajcc_clinical_n",
    "diagnoses.ajcc_clinical_m", "diagnoses.prior_treatment",
    "diagnoses.treatments.treatment_type", "diagnoses.treatments.treatment_or_therapy",
    "diagnoses.treatments.therapeutic_agents", "diagnoses.treatments.treatment_intent_type",
    "diagnoses.treatments.days_to_treatment_start", "follow_ups.days_to_follow_up",
]

SSM_FIELDS = [
    "case.case_id", "ssm.ssm_id", "ssm.chromosome", "ssm.start_position", "ssm.reference_allele",
    "ssm.tumor_allele", "ssm.genomic_dna_change",
    "ssm.consequence.transcript.gene.symbol", "ssm.consequence.transcript.aa_change",
    "ssm.consequence.transcript.is_canonical", "ssm.consequence.transcript.consequence_type",
]

FILE_FIELDS = ["file_id", "file_name", "data_format", "cases.case_id", "experimental_strategy"]

# Minimal actionable / driver panel. Extend freely; only these genes are crawled.
GENE_PANEL = [
    "AKT1", "ALK", "APC", "ATM", "BRAF", "BRCA1", "BRCA2", "CDKN2A", "CTNNB1", "EGFR", "ERBB2",
    "ESR1", "FGFR1", "FGFR2", "FGFR3", "IDH1", "IDH2", "KEAP1", "KIT", "KRAS", "MET", "MLH1",
    "MSH2", "MSH6", "NF1", "NRAS", "NTRK1", "NTRK2", "NTRK3", "PDGFRA", "PIK3CA", "PMS2", "POLE",
    "PTEN", "RET", "ROS1", "SMAD4", "STK11", "TP53",
]

DEFAULT_PROJECTS = ["TCGA-COAD", "TCGA-READ", "TCGA-LUAD", "TCGA-LUSC", "TCGA-BRCA", "TCGA-GBM",
                    "CPTAC-3", "CPTAC-2"]


def _in(field: str, values: list[str]) -> dict:
    return {"op": "in", "content": {"field": field, "value": values}}


def _and(*ops: dict) -> dict:
    return {"op": "and", "content": list(ops)}


class GDCClient:
    def __init__(self, session: requests.Session | None = None, page_size: int = 500,
                 pause: float = 0.2, retries: int = 4, timeout: float = 120.0, api: str = API):
        self.s, self.size, self.pause = session or requests.Session(), page_size, pause
        self.retries, self.timeout, self.api = retries, timeout, api.rstrip("/")

    def _post(self, endpoint: str, body: dict) -> dict:
        for attempt in range(self.retries):
            try:
                r = self.s.post(f"{self.api}/{endpoint}", json=body, timeout=self.timeout)
                if r.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"{r.status_code}")
                r.raise_for_status()
                return r.json()
            except (requests.HTTPError, requests.ConnectionError, requests.Timeout):
                if attempt == self.retries - 1:
                    raise
                time.sleep(2 ** attempt)
        raise RuntimeError("unreachable")

    def paginate(self, endpoint: str, filters: dict, fields: list[str]) -> Iterator[dict]:
        start = 0
        while True:
            body = {"filters": filters, "fields": ",".join(fields), "format": "JSON",
                    "size": self.size, "from": start}
            data = self._post(endpoint, body)["data"]
            hits = data.get("hits", [])
            yield from hits
            total = data.get("pagination", {}).get("total", 0)
            start += len(hits)
            if not hits or start >= total:
                return
            time.sleep(self.pause)

    def cases(self, projects: list[str]) -> Iterator[dict]:
        return self.paginate("cases", _in("project.project_id", projects), CASE_FIELDS)

    def cases_by_submitter_ids(self, project: str, submitter_ids: list[str]) -> Iterator[dict]:
        """Fetch only the requested public TCGA cases and treatment/staging fields."""
        if not submitter_ids:
            return iter(())
        filters = _and(_in("project.project_id", [project]),
                       _in("submitter_id", sorted(set(submitter_ids))))
        return self.paginate("cases", filters, CLINICAL_CONTEXT_FIELDS)

    def mutations(self, projects: list[str], genes: list[str] = GENE_PANEL) -> Iterator[dict]:
        f = _and(_in("case.project.project_id", projects),
                 _in("ssm.consequence.transcript.gene.symbol", genes))
        return self.paginate("ssm_occurrences", f, SSM_FIELDS)

    def diagnostic_slides(self, projects: list[str]) -> Iterator[dict]:
        f = _and(_in("cases.project.project_id", projects), _in("data_type", ["Slide Image"]),
                 _in("experimental_strategy", ["Diagnostic Slide"]), _in("access", ["open"]))
        return self.paginate("files", f, FILE_FIELDS)


def crawl(client: GDCClient, projects: list[str], raw_dir: str | Path, refresh: bool = False) -> dict:
    """Write raw/{cases,mutations,slides}.jsonl. Re-uses the cache unless refresh=True."""
    raw = Path(raw_dir)
    raw.mkdir(parents=True, exist_ok=True)
    jobs = {"cases": lambda: client.cases(projects),
            "mutations": lambda: client.mutations(projects),
            "slides": lambda: client.diagnostic_slides(projects)}
    counts = {}
    for name, fn in jobs.items():
        path = raw / f"{name}.jsonl"
        if path.exists() and not refresh:
            counts[name] = sum(1 for _ in path.open())
            continue
        tmp = path.with_suffix(".part")
        n = 0
        with tmp.open("w") as f:
            for hit in fn():
                f.write(json.dumps(hit) + "\n")
                n += 1
        tmp.rename(path)  # atomic: a crashed crawl never leaves a half-valid cache
        counts[name] = n
    (raw / "manifest.json").write_text(json.dumps(
        {"projects": projects, "counts": counts, "api": client.api,
         "crawled_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, indent=1))
    return counts


def read_jsonl(path: str | Path) -> list[dict]:
    p = Path(path)
    return [json.loads(l) for l in p.open()] if p.exists() else []
