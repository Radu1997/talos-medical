"""Build schema-complete *synthetic* MTB CarePlans with auditable API lookups.

Public APIs provide literature, trial-registry and cohort context. They do not
make patient-specific recommendations. Synthetic action and dosage placeholders
are tagged as such; the field report distinguishes these from API observations.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import shutil
import xml.etree.ElementTree as ET
from typing import Any

import requests

from onkorag.fhir.mtb_careplan_contract import (
    FIELD_PATHS, PROFILE_URL, SCHEMA, field_value, make_envelope, validate_envelope,
)
from onkorag.public.cbioportal import fetch_sample_attributes


EPMC_SEARCH = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
CTG_SEARCH = "https://clinicaltrials.gov/api/v2/studies"
CBIO_STUDY = "coadread_tcga_pan_can_atlas_2018"
PUBMED_ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
PUBMED_EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
GDC_CASES = "https://api.gdc.cancer.gov/cases"
SYNTHETIC_TAG = {
    "system": "urn:onkorag:data-provenance",
    "code": "synthetic-api-enriched-prototype",
    "display": "Synthetic prototype; not a clinical recommendation",
}


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
                    encoding="utf-8")


def _flatten_strings(value: Any):
    if isinstance(value, dict):
        for v in value.values():
            yield from _flatten_strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _flatten_strings(v)
    elif isinstance(value, str):
        yield value


def patient_facts(bundle: dict) -> dict:
    resources = [e.get("resource", {}) for e in bundle.get("entry", [])]
    patient = next((r for r in resources if r.get("resourceType") == "Patient"), {})
    patient_entry = next((e for e in bundle.get("entry", [])
                          if e.get("resource", {}).get("resourceType") == "Patient"), {})
    condition = next((r for r in resources if r.get("resourceType") == "Condition"), {})
    code = next(iter(condition.get("code", {}).get("coding", [])), {}).get("code", "unknown")
    stage = next((c.get("code") for r in resources if r.get("resourceType") == "Observation"
                  for c in r.get("valueCodeableConcept", {}).get("coding", [])
                  if c.get("system") == "urn:uicc"), "unknown")
    all_text = " ".join(_flatten_strings(resources))
    gene = re.search(r"\b(KRAS|BRAF|NRAS|APC|TP53)\b", all_text)
    variant = re.search(r"\bp\.(?:[A-Z][a-z]{2}\d+[A-Z][a-z]{2}|[A-Z]\d+[A-Z])\b", all_text)
    msi = re.search(r"\b(MSS|MSI-H|MSI-L)\b", all_text, re.I)
    return {
        "patient_id": patient.get("id", "synthetic-case"),
        # Relative Resource/id references make the paired CarePlan address the
        # Patient in its matching Bundle even when that Bundle uses a URN fullUrl.
        "patient_reference": f"Patient/{patient.get('id', 'synthetic-case')}",
        "condition_code": code,
        "condition_label": "colorectal cancer" if str(code).startswith("C18") else "oncology condition",
        "stage": stage,
        "gene": gene.group(1) if gene else None,
        "variant": variant.group(0) if variant else None,
        "msi": msi.group(1).upper() if msi else None,
        "condition_reference": next((e.get("fullUrl") or f"Condition/{r.get('id')}"
                                      for e in bundle.get("entry", [])
                                      for r in [e.get("resource", {})]
                                      if r.get("resourceType") == "Condition"), None),
        "all_resources": resources,
    }


class PublicApiAdapters:
    """Small, public-only adapters. All query terms are synthetic cohort features."""
    def __init__(self, session: requests.Session | None = None, timeout: int = 25):
        self.session = session or requests.Session()
        self.timeout = timeout

    def query_europe_pmc(self, facts: dict) -> dict:
        # Use the case's actual diagnosis when supplied. The old colorectal
        # default caused prostate and other oncology cases to retrieve
        # irrelevant literature while still returning HTTP 200.
        disease = facts.get("condition_label") or "colorectal cancer OR colon cancer"
        query_parts = [f'TITLE_ABS:({disease})']
        if facts.get("gene"):
            query_parts.append(f'TITLE_ABS:{facts["gene"]}')
        if facts.get("variant"):
            query_parts.append(f'TITLE_ABS:"{facts["variant"].replace("p.", "")}"')
        if facts.get("stage"):
            query_parts.append(f'TITLE_ABS:"stage {facts["stage"]}"')
        query = " AND ".join(query_parts)
        try:
            response = self.session.get(EPMC_SEARCH, params={
                "query": query, "format": "json", "resultType": "core", "pageSize": 5,
                "sort": "RELEVANCE"}, timeout=self.timeout)
            response.raise_for_status()
            results = []
            for item in response.json().get("resultList", {}).get("result", []):
                pmid, pmcid = item.get("pmid"), item.get("pmcid")
                source_id = f"europepmc:{pmid or pmcid or item.get('id')}"
                url = (f"https://europepmc.org/article/MED/{pmid}" if pmid else
                       f"https://europepmc.org/article/PMC/{pmcid}" if pmcid else
                       "https://europepmc.org/")
                abstract = re.sub(r"\s+", " ", item.get("abstractText", "")).strip()
                results.append({"id": source_id, "source": "Europe PMC / PubMed",
                                "url": url, "title": item.get("title", ""),
                                "date": item.get("firstPublicationDate"),
                                "passage": abstract[:1800],
                                "query": query,
                                "use_limit": "Search result context only; not a patient-specific recommendation."})
            return {"adapter": "europe_pmc", "query": query, "ok": True, "results": results}
        except Exception as exc:
            return {"adapter": "europe_pmc", "query": query, "ok": False,
                    "error": f"{type(exc).__name__}: {exc}", "results": []}

    def query_pubmed(self, facts: dict) -> dict:
        """NCBI E-utilities fallback for literature search and abstracts."""
        stage = f"stage {facts['stage']}" if facts.get("stage") else None
        disease = facts.get("condition_label") or "colorectal cancer"
        terms = [disease, facts.get("gene"), facts.get("variant"), stage,
                 facts.get("treatment_topic")]
        term = " AND ".join(f'"{x}"' for x in terms if x)
        try:
            search = self.session.get(PUBMED_ESEARCH, params={
                "db": "pubmed", "term": term, "retmode": "json", "retmax": 5}, timeout=self.timeout)
            search.raise_for_status()
            ids = search.json().get("esearchresult", {}).get("idlist", [])
            if not ids:
                return {"adapter": "pubmed_eutils", "query": term, "ok": True, "results": []}
            fetch = self.session.get(PUBMED_EFETCH, params={
                "db": "pubmed", "id": ",".join(ids), "rettype": "abstract", "retmode": "xml"},
                timeout=self.timeout)
            fetch.raise_for_status()
            root = ET.fromstring(fetch.content)
            results = []
            for article in root.findall(".//PubmedArticle"):
                pmid = (article.findtext(".//PMID") or "").strip()
                title_node = article.find(".//ArticleTitle")
                title = " ".join("".join(title_node.itertext()).split()) if title_node is not None else ""
                abstract_nodes = article.findall(".//Abstract/AbstractText")
                passage = " ".join(" ".join("".join(node.itertext()).split()) for node in abstract_nodes)
                year = article.findtext(".//PubDate/Year")
                if pmid:
                    results.append({"id": f"pubmed:{pmid}", "source": "PubMed via NCBI E-utilities",
                                    "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "title": title,
                                    "date": year, "passage": passage[:1800], "query": term,
                                    "use_limit": "Abstract context only; not a patient-specific recommendation."})
            return {"adapter": "pubmed_eutils", "query": term, "ok": True, "results": results}
        except Exception as exc:
            return {"adapter": "pubmed_eutils", "query": term, "ok": False,
                    "error": f"{type(exc).__name__}: {exc}", "results": []}

    def query_trials(self, facts: dict) -> dict:
        condition = facts.get("condition_label", "cancer")
        stage_term = f"stage {facts['stage']}" if facts.get("stage") else None
        term = " ".join(x for x in (facts.get("gene"), facts.get("variant"), stage_term) if x)
        try:
            response = self.session.get(CTG_SEARCH, params={
                "query.cond": condition, "query.term": term,
                "pageSize": 5, "format": "json"}, timeout=self.timeout)
            response.raise_for_status()
            results = []
            for study in response.json().get("studies", []):
                protocol = study.get("protocolSection", {})
                ident = protocol.get("identificationModule", {})
                status = protocol.get("statusModule", {})
                nct = ident.get("nctId")
                if nct:
                    results.append({"id": f"clinicaltrials:{nct}", "source": "ClinicalTrials.gov",
                                    "url": f"https://clinicaltrials.gov/study/{nct}",
                                    "title": ident.get("briefTitle", ""),
                                    "date": status.get("studyFirstSubmitDate"),
                                    "passage": (f"Registry record {nct}; status: "
                                                f"{status.get('overallStatus', 'not reported')}."),
                                    "query": {"condition": condition, "term": term},
                                    "use_limit": "Registry record only; eligibility and treatment suitability not assessed."})
            return {"adapter": "clinicaltrials_gov", "query": {"condition": condition, "term": term},
                    "ok": True, "results": results}
        except Exception as exc:
            return {"adapter": "clinicaltrials_gov", "query": {"condition": condition, "term": term},
                    "ok": False, "error": f"{type(exc).__name__}: {exc}", "results": []}

    def query_gdc_cohort(self, facts: dict) -> dict:
        """Query open TCGA phenotype fields and retain cohort aggregates only."""
        filters = [{"op": "in", "content": {"field": "project.project_id",
                   "value": ["TCGA-COAD", "TCGA-READ"]}}]
        if facts.get("stage"):
            filters.append({"op": "in", "content": {"field": "diagnoses.ajcc_pathologic_stage",
                            "value": [f"Stage {facts['stage']}"]}})
        query_filter = filters[0] if len(filters) == 1 else {"op": "and", "content": filters}
        body = {"filters": query_filter,
                "fields": ",".join(["project.project_id", "primary_site", "diagnoses.primary_diagnosis",
                    "diagnoses.morphology", "diagnoses.ajcc_pathologic_stage", "diagnoses.ajcc_pathologic_t",
                    "diagnoses.ajcc_pathologic_n", "diagnoses.ajcc_pathologic_m"]),
                "format": "JSON", "size": 100}
        try:
            response = self.session.post(GDC_CASES, json=body, timeout=self.timeout)
            response.raise_for_status()
            data = response.json().get("data", {})
            hits = data.get("hits", [])
            stages, morphologies = Counter(), Counter()
            for case in hits:
                for diagnosis in case.get("diagnoses", []) or []:
                    stage = diagnosis.get("ajcc_pathologic_stage")
                    morphology = diagnosis.get("morphology")
                    if stage and stage.lower() not in {"not reported", "unknown"}:
                        stages[stage] += 1
                    if morphology and morphology.lower() not in {"not reported", "unknown"}:
                        morphologies[morphology] += 1
            return {"adapter": "gdc", "query": {"projects": ["TCGA-COAD", "TCGA-READ"],
                    "tumor_profile": {k: facts.get(k) for k in ("gene", "variant", "stage")}},
                    "ok": True, "sampled_cases": len(hits),
                    "cohort_total": data.get("pagination", {}).get("total", len(hits)),
                    "stage_counts_in_sample": dict(stages), "morphology_counts_in_sample": dict(morphologies),
                    "source": "NCI Genomic Data Commons public TCGA-COAD/READ cohort",
                    "url": "https://portal.gdc.cancer.gov/",
                    "use_limit": "Cohort context only; no GDC case is assigned to a synthetic patient."}
        except Exception as exc:
            return {"adapter": "gdc", "query": body["filters"], "ok": False,
                    "error": f"{type(exc).__name__}: {exc}"}

    def query_cbioportal_cohort(self) -> dict:
        try:
            sample_attributes = fetch_sample_attributes(CBIO_STUDY, session=self.session, timeout=self.timeout)
            counts = Counter()
            for attrs in sample_attributes.values():
                for key in ("MSI_SCORE_MANTIS", "TMB_NONSYNONYMOUS"):
                    if attrs.get(key) not in (None, ""):
                        counts[key] += 1
            return {"adapter": "cbioportal", "study": CBIO_STUDY, "ok": True,
                    "n_public_samples_with_attributes": len(sample_attributes),
                    "n_with_msi": counts["MSI_SCORE_MANTIS"],
                    "n_with_tmb": counts["TMB_NONSYNONYMOUS"],
                    "source": "cBioPortal public cohort metadata",
                    "url": f"https://www.cbioportal.org/study/summary?id={CBIO_STUDY}",
                    "use_limit": "Cohort coverage metadata only; sample-level records are not joined to synthetic cases."}
        except Exception as exc:
            return {"adapter": "cbioportal", "study": CBIO_STUDY, "ok": False,
                    "error": f"{type(exc).__name__}: {exc}"}


def _source_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def _mk_contained_refs(evidence: list[dict], facts: dict, action_code: str, now: str) -> tuple[list[dict], dict]:
    pid = facts["patient_id"]
    suffix = _source_id(pid)
    cid = lambda name: f"{name}-{suffix}"
    docs = []
    refs = []
    for i, item in enumerate(evidence[:6]):
        doc_id = cid(f"evidence-{i}")
        docs.append({"resourceType": "DocumentReference", "id": doc_id, "status": "current",
                     "type": {"text": item.get("source", "Public API result")},
                     "description": item.get("title") or item.get("passage") or item["id"],
                     "date": item.get("date") or now,
                     "content": [{"attachment": {"url": item.get("url"),
                                                    "title": item.get("title") or item["id"],
                                                    "creation": item.get("date") or now}}],
                     "extension": [{"url": "urn:onkorag:synthetic-context-only",
                                    "valueBoolean": True}]})
        refs.append({"reference": f"#{doc_id}", "display": item.get("title") or item["id"]})

    device_id, org_id, team_id = cid("generator"), cid("adapter-org"), cid("synthetic-team")
    encounter_id, goal_id = cid("encounter"), cid("goal")
    request_id, med_id, prior_id, parent_id, trial_id = (
        cid("request-group"), cid("medication"), cid("prior-plan"), cid("parent-plan"), cid("trial-request"))
    contained = [
        {"resourceType": "Device", "id": device_id, "status": "active",
         "deviceName": [{"name": "OnkoRAG synthetic prototype generator", "type": "user-friendly-name"}]},
        {"resourceType": "Organization", "id": org_id, "active": True,
         "name": "Synthetic API adapter context"},
        {"resourceType": "CareTeam", "id": team_id, "status": "active", "name": "Synthetic demonstration team",
         "subject": {"reference": facts["patient_reference"]},
         "participant": [{"member": {"reference": f"#{org_id}"}}]},
        {"resourceType": "Encounter", "id": encounter_id, "status": "finished",
         "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": "AMB"},
         "subject": {"reference": facts["patient_reference"]},
         "period": {"start": now[:10], "end": now[:10]}},
        {"resourceType": "Goal", "id": goal_id, "lifecycleStatus": "proposed",
         "description": {"text": "Synthetic goal: complete a field-by-field MTB CarePlan prototype for schema testing."},
         "subject": {"reference": facts["patient_reference"]}, "statusDate": now[:10]},
        {"resourceType": "ServiceRequest", "id": trial_id, "status": "draft", "intent": "proposal",
         "subject": {"reference": facts["patient_reference"]},
         "code": {"text": "Synthetic request placeholder; no real service ordered."},
         "note": [{"text": "Test-only placeholder. Not an order."}]},
        {"resourceType": "MedicationRequest", "id": med_id, "status": "draft", "intent": "proposal",
         "subject": {"reference": facts["patient_reference"]},
         "medicationCodeableConcept": {"coding": [{"system": "urn:onkorag:synthetic-medication",
                                                      "code": "TEST-ONLY"}],
                                        "text": "Synthetic medication placeholder; no real drug selected."},
         "dosageInstruction": [{"text": "Synthetic dose placeholder; no amount or instructions for clinical use.",
                                 "timing": {"code": {"text": "Synthetic schedule placeholder; no real schedule."}}}],
         "extension": [
             {"url": "urn:onkorag:mii-pr-mtb-empfehlung-prioritaet",
              "valueCodeableConcept": {"coding": [{"system": "urn:onkorag:synthetic-priority",
                                                     "code": "test-only"}]}},
             {"url": "urn:onkorag:mii-pr-mtb-empfehlung-evidenz",
              "valueCodeableConcept": {"coding": [{"system": "urn:onkorag:synthetic-evidence-grade",
                                                     "code": "not-clinically-graded"}]}},
         ],
         "note": [{"text": "Synthetic placeholder copied from a software test target; API results are context only."}]},
        {"resourceType": "RequestGroup", "id": request_id, "status": "draft", "intent": "proposal",
         "subject": {"reference": facts["patient_reference"]},
         "action": [{"title": "Synthetic test-only therapy placeholder",
                     "description": "No clinical regimen is being recommended.",
                     "resource": {"reference": f"#{med_id}"}}]},
        {"resourceType": "CarePlan", "id": prior_id, "status": "completed", "intent": "proposal",
         "subject": {"reference": facts["patient_reference"]}, "description": "Synthetic prior-plan placeholder."},
        {"resourceType": "CarePlan", "id": parent_id, "status": "draft", "intent": "proposal",
         "subject": {"reference": facts["patient_reference"]}, "description": "Synthetic parent-plan placeholder."},
    ] + docs

    def activity(marker: str, text: str, code: str, *, ref: str | None = None, system: str | None = None) -> dict:
        detail = {"status": "not-started", "description": text,
                  "code": {"coding": [{"system": system or f"urn:onkorag:mii-pr-mtb-{marker.lower()}",
                                         "code": code, "display": marker}]}}
        item = {"detail": detail}
        if ref:
            item["reference"] = {"reference": f"#{ref}"}
        return item

    activities = [
        activity("oBDS", f"Synthetic reference action {action_code}; test target only, not a recommendation.",
                 action_code, system="urn:onkorag:obds-therapieart"),
        activity("mii-pr-mtb-therapieempfehlung", "Synthetic extended therapy-plan slice for schema coverage.",
                 "synthetic-therapy", system="urn:onkorag:mii-pr-mtb-therapieempfehlung"),
        activity("Therapieempfehlung", "Synthetic therapy placeholder; requires clinician review.",
                 "synthetic-recommendation", ref=request_id,
                 system="urn:onkorag:mii-pr-mtb-therapieempfehlung"),
        activity("MedicationRequest", "Synthetic medication placeholder; not a real drug or prescription.",
                 "synthetic-medication-placeholder", ref=med_id,
                 system="urn:onkorag:mii-pr-mtb-therapieempfehlung-medication"),
        activity("humangenetische-beratung", "Synthetic genetics-counseling workflow placeholder.",
                 "synthetic-genetics-counseling"),
        activity("histologie-evaluation", "Synthetic histology-evaluation workflow placeholder.",
                 "synthetic-histology-evaluation"),
        activity("biopsie", "Synthetic biopsy workflow placeholder; no procedure ordered.", "synthetic-biopsy",
                 ref=trial_id),
        activity("studieneinschluss", "Synthetic study-inclusion workflow placeholder; trial eligibility not assessed.",
                 "synthetic-trial-screening", ref=trial_id),
    ]
    return contained, {"refs": refs, "ids": {"device": device_id, "org": org_id, "team": team_id,
        "encounter": encounter_id, "goal": goal_id, "request": request_id, "medication": med_id,
        "prior": prior_id, "parent": parent_id, "trial": trial_id}, "activities": activities}


def build_careplan(bundle: dict, evidence: list[dict], action_code: str) -> dict:
    facts = patient_facts(bundle)
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    contained, detail = _mk_contained_refs(evidence, facts, action_code, now)
    pid = facts["patient_id"]
    cited = [e["id"] for e in evidence[:6]]
    evidence_text = "\n".join(
        f"[{e['id']}] {e.get('title') or e.get('passage') or 'Public API record'} "
        f"({e.get('source')}; {e.get('url')}). Context only; not patient-specific treatment evidence."
        for e in evidence[:6])
    if not evidence_text:
        evidence_text = "No public API result was returned for this synthetic case query."
    rationale = ("Rationale: Synthetic prototype field-population demonstration only. "
                 "The test action is not clinically supported by the API query and is not a recommendation. "
                 f"Retrieved source IDs: {', '.join('[' + x + ']' for x in cited) if cited else '[no-api-result]'}. "
                 "Clinician review is absent.")
    refs = detail["refs"]
    careplan = {
        "resourceType": "CarePlan", "id": f"{pid}-api-plan",
        "meta": {"profile": [PROFILE_URL], "tag": [SYNTHETIC_TAG]},
        "implicitRules": "urn:onkorag:synthetic-careplan-constraints:v1",
        "language": "en",
        "text": {"status": "generated", "div": (
            f"<div xmlns=\"http://www.w3.org/1999/xhtml\"><p>Synthetic prototype for {pid}. "
            "No clinical recommendation or clinician approval is represented.</p></div>")},
        "contained": contained,
        "extension": [{"url": "urn:onkorag:synthetic-only", "valueBoolean": True}],
        "identifier": [{"system": "urn:onkorag:synthetic-careplan-id", "value": f"{pid}-api-plan"}],
        "instantiatesCanonical": ["https://onkorag.example/fhir/PlanDefinition/synthetic-mtb-careplan-v1|1.0.0"],
        "instantiatesUri": "urn:onkorag:synthetic-prototype:mtb-careplan-schema-v1",
        "basedOn": [{"reference": f"#{detail['ids']['trial']}", "display": "Synthetic request placeholder"}],
        "replaces": [{"reference": f"#{detail['ids']['prior']}", "display": "Synthetic prior-plan placeholder"}],
        "partOf": [{"reference": f"#{detail['ids']['parent']}", "display": "Synthetic parent-plan placeholder"}],
        "status": "draft", "intent": "proposal",
        "category": [{"coding": [{"system": "urn:onkorag:synthetic-careplan-category",
                                    "code": "test-only-oncology-plan"}],
                       "text": "Synthetic oncology care-plan prototype"}],
        "title": f"Synthetic MTB CarePlan field-coverage case {pid}",
        "description": (f"Synthetic schema test only. Source fixture action: {action_code}. "
                        "API results are contextual literature, registry or cohort metadata, not an individualized recommendation."),
        "subject": {"reference": facts["patient_reference"]},
        "encounter": {"reference": f"#{detail['ids']['encounter']}"},
        "period": {"start": now[:10], "end": now[:10]}, "created": now,
        "author": {"reference": f"#{detail['ids']['device']}", "display": "Synthetic prototype generator"},
        "contributor": [{"reference": f"#{detail['ids']['org']}", "display": "Public API adapter context"}],
        "careTeam": [{"reference": f"#{detail['ids']['team']}", "display": "Synthetic demonstration team"}],
        "addresses": ([{"reference": facts["condition_reference"]}] if facts.get("condition_reference") else []),
        "supportingInfo": refs,
        "goal": [{"reference": f"#{detail['ids']['goal']}", "display": "Synthetic schema-coverage goal"}],
        "activity": detail["activities"],
        "note": [{"text": rationale + "\n" + evidence_text}],
    }
    return careplan


def _field_details(careplan: dict, bundle: dict, evidence: list[dict], api_audit: dict) -> dict:
    envelope = make_envelope(careplan, bundle, target=True)
    details = {}
    api_ids = [e["id"] for e in evidence]
    for path in FIELD_PATHS:
        value = field_value(careplan, bundle, path)
        assessed = envelope["field_report"][path]
        if assessed == "filled":
            # Generated test placeholders are filled, but are not mislabeled as API-derived facts.
            api_backed = path in {"CarePlan.supportingInfo", "CarePlan.note"}
            clinical_path = (path.startswith("therapy.") or path.startswith("CarePlan.activity[") or
                             path in {"CarePlan.description", "CarePlan.supportingInfo", "CarePlan.note",
                                      "CarePlan.goal", "CarePlan.addresses"})
            details[path] = {
                "status": "filled_synthetic" if not api_backed else "filled_with_api_context",
                "value": value,
                "source_type": "public_api_context" if api_backed else "synthetic_generator",
                "source_ids": api_ids if api_backed else [],
                "api_queries": api_audit,
                "field_query": ("Public tumor-profile evidence lookup; results are contextual and do not determine an individual treatment."
                                if clinical_path else
                                "No public biomedical API maps to this administrative FHIR field; filled from the synthetic schema adapter."),
                "api_lookup": ("queried_synthetic_tumor_profile_apis" if clinical_path else
                               "not_applicable_to_administrative_field"),
                "rationale": ("Synthetic placeholder; not a clinical value." if not api_backed else
                              "The public API result is attached as context; it does not validate the synthetic value."),
            }
        else:
            details[path] = {
                "status": "not_filled", "value": None,
                "reason": assessed.get("not_assessable") if isinstance(assessed, dict) else "Not available",
                "source_type": "not_applicable_or_requires_review",
                "api_queries": api_audit,
                "field_query": "No valid source can populate this field for a synthetic case without inventing rules or implying human review.",
                "api_lookup": "not_available_or_not_applicable",
            }
    envelope["field_details"] = details
    return envelope


def regenerate(dataset: str | Path, out: str | Path, *, adapters: PublicApiAdapters | None = None,
               offline: bool = False) -> Path:
    """Regenerate all synthetic CarePlans into a new, non-overwriting folder."""
    dataset, out = Path(dataset), Path(out)
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {out}")
    pairs = json.loads((dataset / "pairs.json").read_text(encoding="utf-8"))
    adapter = adapters or PublicApiAdapters()
    out.mkdir(parents=True)
    (out / "bundles").mkdir()
    (out / "careplans").mkdir()
    (out / "field_reports").mkdir()
    api_log, profile_data, outputs = [], {}, []
    # Cache by synthetic tumor profile (cancer, stage and biomarkers), never by
    # case ID. Cases with the same features share public API results.
    cbio_result = ({"adapter": "cbioportal", "study": CBIO_STUDY, "ok": False, "error": "offline mode"}
                   if offline else adapter.query_cbioportal_cohort())
    api_log.append({"scope": "shared_cohort_metadata", **cbio_result})
    for pair in pairs["pairs"]:
        bundle = json.loads((dataset / pair["bundle"]).read_text(encoding="utf-8"))
        facts = patient_facts(bundle)
        profile = {k: facts.get(k) for k in ("condition_code", "stage", "gene", "variant", "msi")}
        profile_key = json.dumps(profile, sort_keys=True)
        if profile_key in profile_data:
            continue
        if offline:
            results = [
                {"adapter": "europe_pmc", "query": "offline", "ok": False, "error": "offline mode", "results": []},
                {"adapter": "pubmed_eutils", "query": "offline", "ok": False, "error": "offline mode", "results": []},
                {"adapter": "clinicaltrials_gov", "query": "offline", "ok": False, "error": "offline mode", "results": []},
                {"adapter": "gdc", "query": "offline", "ok": False, "error": "offline mode"},
            ]
        else:
            epmc = adapter.query_europe_pmc(facts)
            results = [epmc]
            if not epmc.get("ok") or not epmc.get("results"):
                pubmed = adapter.query_pubmed(facts)
                results.append(pubmed)
                if pubmed.get("ok") and not pubmed.get("results") and facts.get("stage"):
                    pubmed = adapter.query_pubmed({**facts, "stage": None})
                    results.append(pubmed)
                if pubmed.get("ok") and not pubmed.get("results") and facts.get("variant"):
                    results.append(adapter.query_pubmed({**facts, "variant": None, "stage": None}))
            trials = adapter.query_trials(facts)
            results.append(trials)
            if not trials.get("ok") or not trials.get("results"):
                # Bounded condition-only retry when the combined query times out or is too narrow.
                results.append(adapter.query_trials({**facts, "gene": None, "variant": None}))
            results.append(adapter.query_gdc_cohort(facts))
        evidence = [item for result in results for item in result.get("results", [])]
        if cbio_result.get("ok") and (cbio_result.get("n_public_samples_with_attributes", 0) or
                                      cbio_result.get("n_with_msi", 0) or cbio_result.get("n_with_tmb", 0)):
            evidence.append({"id": f"cbioportal:{CBIO_STUDY}", "source": "cBioPortal public cohort metadata",
                             "url": cbio_result["url"], "title": f"{CBIO_STUDY} cohort coverage summary",
                             "date": None,
                             "passage": (f"The public cohort API returned {cbio_result['n_public_samples_with_attributes']} "
                                         f"sample records; {cbio_result['n_with_msi']} with MSI and "
                                         f"{cbio_result['n_with_tmb']} with TMB attributes."),
                             "query": {"study": CBIO_STUDY}, "use_limit": cbio_result["use_limit"]})
        gdc = next((result for result in results if result.get("adapter") == "gdc" and result.get("ok")), {})
        if gdc and gdc.get("sampled_cases", 0):
            evidence.append({"id": f"gdc:tcga-coad-read-stage-{facts.get('stage', 'unknown')}",
                             "source": gdc["source"], "url": gdc["url"],
                             "title": "GDC public colorectal cohort metadata sample", "date": None,
                             "passage": (f"The GDC query sampled {gdc['sampled_cases']} de-identified cases "
                                         f"from a public cohort with {gdc['cohort_total']} records; "
                                         f"stage counts in this matched sample: "
                                         f"{json.dumps(gdc['stage_counts_in_sample'], sort_keys=True)}."),
                             "query": gdc["query"], "use_limit": gdc["use_limit"]})
        audit = [{k: v for k, v in result.items() if k != "results"} for result in results]
        profile_data[profile_key] = {"profile": profile, "evidence": evidence, "api_audit": audit}
        api_log.append({"profile": profile, "queries": results})
    all_evidence = [e for data in profile_data.values() for e in data["evidence"]]
    _write(out / "api_queries.json", {"shared_queries": [cbio_result], "profile_queries": api_log,
             "evidence": all_evidence, "sent_patient_identifiers": False,
             "scope": "Public API requests are cached per shared synthetic tumor profile; no case IDs are sent."})
    _write(out / "definitions" / "synthetic-mtb-careplan-v1.json", {
        "resourceType": "PlanDefinition", "id": "synthetic-mtb-careplan-v1",
        "url": "https://onkorag.example/fhir/PlanDefinition/synthetic-mtb-careplan-v1",
        "version": "1.0.0", "status": "active", "experimental": True,
        "name": "SyntheticMtbCarePlanSchemaFixture",
        "title": "Synthetic MTB CarePlan schema fixture",
        "description": "A prototype-only generation template. It does not specify or endorse clinical treatment.",
        "purpose": "Populate FHIR schema fields for software testing with explicitly synthetic values.",
        "type": {"text": "Synthetic schema test template"},
    })

    for pair in pairs["pairs"]:
        bundle = json.loads((dataset / pair["bundle"]).read_text(encoding="utf-8"))
        original = json.loads((dataset / pair["reference_careplan"]).read_text(encoding="utf-8"))
        # Preserve the source synthetic action code as a test label, while marking
        # it as an invented fixture label in every output and provenance record.
        code = "SYNTHETIC"
        for coding in (original.get("activity", [{}])[0].get("detail", {}).get("code", {}).get("coding", [])):
            if coding.get("system") == "urn:onkorag:obds-therapieart":
                code = coding.get("code", "SYNTHETIC")
        facts = patient_facts(bundle)
        profile_key = json.dumps({k: facts.get(k) for k in ("condition_code", "stage", "gene", "variant", "msi")},
                                  sort_keys=True)
        profile = profile_data[profile_key]
        careplan = build_careplan(bundle, profile["evidence"], code)
        report = _field_details(careplan, bundle, profile["evidence"], profile["api_audit"])
        validity = validate_envelope(report, bundle)
        if not validity["valid"]:
            raise ValueError(f"Generated contract report invalid for {pair['id']}: {validity['errors']}")
        out_bundle = f"bundles/{pair['id']}.json"
        out_plan = f"careplans/{pair['id']}.json"
        out_report = f"field_reports/{pair['id']}.json"
        shutil.copyfile(dataset / pair["bundle"], out / out_bundle)
        _write(out / out_plan, careplan)
        _write(out / out_report, report)
        outputs.append({**pair, "bundle": out_bundle, "reference_careplan": out_plan,
                        "field_report": out_report, "reference_kind": "synthetic_careplan",
                        "clinical_ground_truth": False})
    _write(out / "pairs.json", {"schema": pairs["schema"], "dataset_kind": "synthetic_test_only",
         "n_cases": len(outputs), "clinical_ground_truth": False,
         "description": "Synthetic schema-completion outputs. API results are contextual and do not validate synthetic therapy placeholders.",
         "source_dataset": str(dataset), "pairs": outputs})
    (out / "README.md").write_text(
        "# Synthetic API-enriched CarePlan prototypes\n\n"
        "Every output is synthetic and is not a clinical recommendation, real treatment plan, or ground truth. "
        "Public API results are linked as contextual sources only; they do not validate any synthetic therapy, "
        "drug, dose, schedule, or trial-eligibility placeholder. No clinician review is represented.\n\n"
        "Each per-case `field_reports/*.json` accounts for every path in the pinned MII MTB CarePlan contract. "
        "Fields that could be meaningfully represented in a synthetic FHIR object are populated and explicitly "
        "tagged `filled_synthetic`; API-context fields retain source IDs and queries. Any field requiring a real "
        "clinical record or clinician sign-off remains unfilled with a reason. `api_queries.json` records the "
        "Europe PMC, ClinicalTrials.gov, and cBioPortal requests and any errors. Synthetic patient identifiers "
        "were not sent to those APIs.\n", encoding="utf-8")
    manifest = {"created_at": datetime.now(timezone.utc).isoformat(), "n_cases": len(outputs),
                "contract_schema": SCHEMA, "field_count": len(FIELD_PATHS),
                "api_results": {r["adapter"]: bool(r.get("ok")) for r in [cbio_result] +
                                [q for profile in api_log for q in profile.get("queries", [])]},
                "filled_field_counts": {}, "clinical_ground_truth": False}
    counts = Counter()
    for pair in outputs:
        report = json.loads((out / pair["field_report"]).read_text(encoding="utf-8"))
        counts.update(row["status"] for row in report["field_details"].values())
    manifest["filled_field_counts"] = dict(counts)
    _write(out / "manifest.json", manifest)
    return out


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default="data/paired-careplans")
    parser.add_argument("--out", required=True)
    parser.add_argument("--offline", action="store_true", help="Build placeholders without external API calls")
    args = parser.parse_args(argv)
    print(regenerate(args.dataset, args.out, offline=args.offline))


if __name__ == "__main__":
    main()
