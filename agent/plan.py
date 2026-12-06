"""Treatment-plan draft produced by the agent, and its FHIR CarePlan rendering."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import base64
from copy import deepcopy
import json
import re

from onkorag.fhir.mtb_careplan_contract import PROFILE_URL

from onkorag.reporting.models import DISCLAIMER, KeptClaim


@dataclass
class PlanOption:
    therapy: str                 # oBDS combination label, e.g. "CH+OP"
    rank: int
    probability: float           # classifier probability (not calibrated; the SET is calibrated)
    claims: list[KeptClaim] = field(default_factory=list)
    note: str = ""
    clinician_review_required: bool = True


@dataclass
class TreatmentPlan:
    pseudonym: str
    entity: str
    status: str                              # "draft" | "defer"
    defer_reason: str | None
    options: list[PlanOption]
    alpha_treatment: float
    alpha_claims: float
    group_conditional: bool
    claim_threshold: float
    guarantee: str
    conformal_set: list[str] = field(default_factory=list)   # C(X) used for this plan (audit)
    dropped_options: list[str] = field(default_factory=list)   # LLM proposals outside the conformal set
    claims_dropped: int = 0
    open_questions: list[str] = field(default_factory=list)    # prompts cut by budget or failed
    research_hypotheses: list[str] = field(default_factory=list)
    unhandled_profiles: list[str] = field(default_factory=list)
    prompt_tree: list[dict] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    disclaimer: str = DISCLAIMER
    evidence: dict[str, dict] = field(default_factory=dict)
    claim_mode: str = "uncalibrated_abstain"
    claim_candidates: list[dict] = field(default_factory=list)
    claim_scorer: dict = field(default_factory=dict)
    radiotherapy: dict = field(default_factory=dict)
    chemotherapy: dict = field(default_factory=dict)
    field_results: dict[str, dict] = field(default_factory=dict)
    research_studies: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_fhir(self, therapy_system: str = "urn:onkorag:obds-therapieart") -> dict:
        acts = []
        contained_resources = []
        option_groups = []
        if self.status == "draft":
            for o in self.options:
                supported_claims = [claim for claim in o.claims if claim.citations]
                if not supported_claims:
                    continue
                citations = sorted({source_id for claim in supported_claims for source_id in claim.citations})
                group_id = f"mtb-therapy-recommendation-{o.rank}"
                publication_url = "https://www.medizininformatik-initiative.de/fhir/ext/modul-mtb/StructureDefinition/mii-ex-mtb-empfehlung-publikation"
                priority_url = "https://www.medizininformatik-initiative.de/fhir/ext/modul-mtb/StructureDefinition/mii-ex-mtb-empfehlung-prioritaet"
                extensions = [{"url": priority_url, "valuePositiveInt": o.rank}]
                for claim in supported_claims:
                    for evidence in claim.evidence:
                        url = evidence.get("url") or evidence.get("doi")
                        if url:
                            extensions.append({"url": publication_url,
                                "valueIdentifier": {"system": str(url), "value": str(evidence.get("id", url))}})
                option_groups.append({"id": group_id, "rank": o.rank, "therapy": o.therapy,
                    "extensions": extensions, "action": {"title": f"Conditional therapy option {o.rank}: {o.therapy}",
                        "documentation": [{"display": cid} for cid in citations]}})
            # Medication and dose are separate child fields in the prompt hierarchy.
            # Both must be present and independently supported by retained exact citations.
            med_row = self.field_results.get("therapy.medication", {})
            dose_row = self.field_results.get("therapy.dose", {})
            medication, dose = med_row.get("value"), dose_row.get("value")
            med_cites, dose_cites = med_row.get("citations", []), dose_row.get("citations", [])
            if len(option_groups) == 1 and medication is not None and dose is not None and med_cites and dose_cites:
                mid = "medication-1"
                if isinstance(medication, dict):
                    medication_concept = medication if ("coding" in medication or "text" in medication) else {"text": json.dumps(medication, ensure_ascii=False)}
                else:
                    medication_concept = {"text": str(medication)}
                dose_text = str(dose if isinstance(dose, str) else dose.get("text", json.dumps(dose, ensure_ascii=False)))
                contained_resources.append({"resourceType": "MedicationRequest", "id": mid,
                    "meta": {"profile": ["https://www.medizininformatik-initiative.de/fhir/ext/modul-mtb/StructureDefinition/mii-pr-mtb-therapieempfehlung|2026.0.1"]},
                    "status": "draft", "intent": "option",
                    "subject": {"identifier": {"system": "urn:onkorag:pseudonym", "value": self.pseudonym}},
                    "medicationCodeableConcept": medication_concept,
                    "dosageInstruction": [{"text": dose_text, "extension": [{"url": "urn:onkorag:exact-published-dose-text", "valueString": dose_text}]}],
                    "note": [{"text": "Conditional, source-linked proposal; not authorized for administration. Verify indication, eligibility, contraindications, organ function, interactions, and dose with the oncology team."}]})
                if option_groups:
                    option_groups[0]["action"]["resource"] = {"reference": f"#{mid}"}
            group_type_system = "https://www.medizininformatik-initiative.de/fhir/ext/modul-onko/CodeSystem/mii-cs-onko-therapie-typ"
            for item in option_groups:
                codes = [{"system": group_type_system, "code": code} for code in item["therapy"].split("+")]
                group = {"resourceType": "RequestGroup", "id": item["id"],
                    "meta": {"profile": ["https://www.medizininformatik-initiative.de/fhir/ext/modul-mtb/StructureDefinition/mii-pr-mtb-therapieempfehlung-kombination|2026.0.1"]},
                    "extension": item["extensions"], "status": "active", "intent": "proposal",
                    "authoredOn": __import__("datetime").date.today().isoformat(),
                    "subject": {"identifier": {"system": "urn:onkorag:pseudonym", "value": self.pseudonym}},
                    "code": {"coding": codes, "text": f"Conditional therapy option {item['rank']}: {item['therapy']}"},
                    "action": [item["action"]],
                    "note": [{"text": "Conditional evidence option only; not an approved regimen or treatment order. Clinician review required."}]}
                contained_resources.append(group)
                acts.append({"reference": {"reference": f"#{item['id']}"}})
        # Uncertainty is exported separately; the CarePlan is the narrative's sole input.
        notes = [{"text": DISCLAIMER}, {"text": f"Evidence handling: {self.claim_mode}"}]
        if self.status == "draft":
            notes.append({"text": "CLINICIAN REVIEW REQUIRED: treatment options, regimen, medication, dose and schedule are not approved for use."})
        if self.radiotherapy and self.radiotherapy.get("status") != "not_indicated":
            notes.append({"text": "Radiotherapy research workflow: " + self.radiotherapy["status"]
                          + ". No clinical release or guarantee of dose optimality."})
        if self.defer_reason:
            notes.append({"text": f"Deferred: {self.defer_reason}"})
        for study in self.research_studies.get("studies", []):
            notes.append({"text": (f"RESEARCH ONLY — synthetic cohort emulation [{study.get('study_id')}]: "
                f"{study.get('evidence_passage', '')} Estimate describes synthetic reference-plan patterns; "
                "it is not clinical evidence or an individualized recommendation.")})
        if self.chemotherapy and self.chemotherapy.get("status") != "not_indicated":
            notes.append({"text": "Chemotherapy discovery research: " + self.chemotherapy["status"]
                          + ". Computational candidates only; no drug synthesized or clinical efficacy established."})
        for option in self.options:
            for claim in option.claims:
                if claim.citations:
                    notes.append({"text": f"Recommendation rationale: [{', '.join(claim.citations)}] {claim.text}"})
                for item in claim.evidence:
                    notes.append({"text": (f"[{option.therapy}] {item.get('source_type','unknown')} "
                        f"({item.get('source_date','unknown')}; population match: "
                        f"{item.get('patient_population_match','unknown')}) — exact passage: "
                        f"{item.get('exact_passage','')} — rationale: {item.get('rationale','')}")})
        notes += [{"text": f"RESEARCH ONLY: {h}"} for h in self.research_hypotheses]
        notes += [{"text": f"Open question: {q}"} for q in self.open_questions]
        for path, result in self.field_results.items():
            if result.get("value") is not None:
                value = json.dumps(result["value"], ensure_ascii=False, sort_keys=True)
                cites = ", ".join(c.get("id", "") for c in result.get("citations", []) if c.get("id"))
                rationale = result.get("rationale") or ""
                notes.append({"text": f"Field completion — {path}: {value}; evidence: {cites or 'structural FHIR value'}; rationale: {rationale}"})
            else:
                notes.append({"text": f"Field not populated — {path}: {result.get('missing_reason') or 'insufficient supported data.'}"})
        cited = sorted({cid for o in self.options for c in o.claims for cid in c.citations})
        documents = [{"resourceType": "DocumentReference", "id": f"source-{i}", "status": "current",
                      "description": f"[{cid}] {self.evidence.get(cid, {}).get('source', cid)}",
                      "content": [{"attachment": {"contentType": "text/plain",
                          "title": self.evidence.get(cid, {}).get("source", cid),
                          "data": base64.b64encode(
                              self.evidence.get(cid, {}).get("text", "").encode()).decode()}}]}
                     for i, cid in enumerate(cited)]
        if self.radiotherapy.get("plan"):
            documents.append({"resourceType": "DocumentReference", "id": "rt-research-plan", "status": "current",
                "description": "Research radiotherapy plan asset; dose uncertainty is reported separately.",
                "content": [{"attachment": {"contentType": "application/json",
                    "data": base64.b64encode(json.dumps(self.radiotherapy["plan"]).encode()).decode()}}]})
        careplan = {"resourceType": "CarePlan", "meta": {"profile": [PROFILE_URL]},
                "status": "draft", "intent": "proposal", "created": __import__("datetime").date.today().isoformat(),
                "title": "Molecular tumour board treatment proposal",
                "category": [{"coding": [{"system": "urn:onkorag:careplan-category", "code": "MTB"}]}],
                "contained": contained_resources + documents,
                "supportingInfo": [{"reference": f"#{d['id']}"} for d in documents],
                "subject": {"identifier": {"system": "urn:onkorag:pseudonym", "value": self.pseudonym}},
                "activity": acts, "note": notes}
        # Apply validated fieldwise root values to the FHIR resource. Python retains
        # ownership of contained resources and the MII activity/reference structure.
        scalar_fields = {"id", "implicitRules", "language", "title", "description", "created"}
        object_fields = {"meta", "subject", "encounter", "period", "author", "contributor",
                         "careTeam", "basedOn", "replaces", "partOf"}
        array_fields = {"extension", "modifierExtension", "identifier", "instantiatesCanonical",
                         "instantiatesUri", "category", "addresses", "supportingInfo", "goal"}
        for path, result in self.field_results.items():
            if not path.startswith("CarePlan.") or result.get("value") is None:
                continue
            name = path.removeprefix("CarePlan.")
            value = result["value"]
            if name == "meta" and isinstance(value, dict):
                careplan["meta"] = {**deepcopy(value), "profile": [PROFILE_URL]}
            elif name in scalar_fields and isinstance(value, str):
                careplan[name] = value
            elif name in object_fields and isinstance(value, dict):
                careplan[name] = deepcopy(value)
            elif name in array_fields and isinstance(value, list):
                careplan[name] = deepcopy(value)
        careplan["resourceType"] = "CarePlan"
        careplan.setdefault("meta", {})["profile"] = [PROFILE_URL]
        careplan["activity"] = acts
        careplan["note"] = notes
        return careplan


def careplan_to_text(careplan: dict) -> str:
    """Deterministic conversion AFTER CarePlan construction; adds no new medical claims."""
    if careplan.get("resourceType") != "CarePlan":
        raise ValueError("Expected a CarePlan")
    lines = [careplan.get("title", "MTB treatment proposal"), ""]
    contained = {r.get("id"): r for r in careplan.get("contained", []) if isinstance(r, dict) and r.get("id")}
    for activity in careplan.get("activity", []):
        if isinstance(activity.get("detail"), dict):
            detail = activity["detail"]
            lines += [detail.get("code", {}).get("text", "Treatment option"),
                      "Evidence and rationale: " + detail.get("description", "No retained evidence."), ""]
        ref = activity.get("reference", {}).get("reference", "")
        group = contained.get(ref.removeprefix("#"))
        if group:
            for action in group.get("action", []):
                medication_ref = action.get("resource", {}).get("reference", "").removeprefix("#")
                medication = contained.get(medication_ref)
                lines.append(action.get("title", "Conditional therapy evidence option"))
                if medication:
                    lines.append("Medication label context: " + medication.get("medicationCodeableConcept", {}).get("text", ""))
                    for dose in medication.get("dosageInstruction", []):
                        lines.append("Published dose excerpt: " + dose.get("text", ""))
                lines.append("")
    if not careplan.get("activity"):
        lines.append("No treatment proposal issued; review the deferral reason below.")
    lines += [note["text"] for note in careplan.get("note", [])]
    documents = [d for d in careplan.get("contained", []) if d.get("resourceType") == "DocumentReference"]
    if documents:
        lines += ["", "Sources:"] + [d["description"] for d in documents]
    return "\n".join(lines) + "\n"
