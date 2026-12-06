"""Parent-first field prompt tree for MII MTB CarePlan completion.

The model fills field values and evidence records; Python owns the FHIR resource
and its serialization. This module deliberately contains no full-resource prompt.
"""

from __future__ import annotations

from dataclasses import dataclass

from onkorag.fhir.mtb_careplan_contract import CAREPLAN_FIELDS, ACTIVITY_SLICES, THERAPY_FIELDS


@dataclass(frozen=True)
class FieldPrompt:
    key: str
    path: str
    prompt: str
    parent: str | None = None


def _prompt(path: str) -> str:
    questions = {
        "therapy.recommendation": "Which treatment options fit this patient's tumour subtype, stage, biomarkers, treatment history and goals, and which eligibility questions remain unanswered?",
        "therapy.modality": "Which treatment modality is supported for this decision, and what evidence distinguishes it from the alternatives?",
        "therapy.regimen": "Which regimen components belong together, which are alternatives, and what patient eligibility evidence supports each option?",
        "therapy.medication": "Which active ingredients have evidence applicable to this patient's disease and treatment line, and what contraindications or unknown findings could exclude them?",
        "therapy.dose": "What administered dose, unit, normalization basis, route and adjustment conditions does the applicable source specify, and which patient measurements are needed before interpreting it?",
        "therapy.schedule": "What sequence, frequency, cycle length and duration does the cited regimen specify, and what changes or stopping criteria apply?",
        "therapy.priority": "Has a tumour board or applicable guidance explicitly ranked these options, and on what basis?",
        "therapy.evidence": "Which exact passages support each claim, what kind of evidence are they, and how closely does their population match this patient?",
        "therapy.rationale": "Why does the evidence support or rule out each option for this patient, and what contrary evidence or missing information remains?",
        "therapy.clinical_review": "Is clinician sign-off recorded, by whom and when, and what questions still require their review?",
    }
    roots = {
        'id': 'What identifier belongs to this plan?',
        'meta': 'Which profile, version and provenance apply to this plan?',
        'implicitRules': 'Which implementation rules, if any, are explicitly declared?',
        'language': 'What language is specified for the plan?',
        'text': 'What concise narrative explains the supported decisions and unresolved questions?',
        'contained': 'Which resources must be included to represent the supported recommendations and their evidence?',
        'extension': 'Which profile-defined additional facts are documented?',
        'modifierExtension': 'Which documented qualifications change how this plan must be interpreted?',
        'identifier': 'Which business identifiers are documented for this plan?',
        'instantiatesCanonical': 'Which canonical protocol does this plan instantiate?',
        'instantiatesUri': 'Which externally identified protocol does this plan instantiate?',
        'basedOn': 'Which earlier request or plan is this plan based on?',
        'replaces': 'Which earlier plan, if any, does this one replace?',
        'partOf': 'Which broader plan is this part of?',
        'status': 'What is the documented lifecycle status of the plan?',
        'intent': 'Is this a proposal, plan or authorised order according to the record?',
        'category': 'Which care-plan category applies to the supported activities?',
        'title': 'What title accurately describes this decision?',
        'description': 'What clinical problem and intended course of care does this plan address?',
        'subject': 'Which patient is the subject of this plan?',
        'encounter': 'Which encounter is linked to this decision?',
        'period': 'Over what documented period is this plan intended to apply?',
        'created': 'When was this plan created?',
        'author': 'Who is recorded as the author?',
        'contributor': 'Who contributed to the decision?',
        'careTeam': 'Which care team is responsible?',
        'addresses': 'Which documented diagnoses or problems does this plan address?',
        'supportingInfo': 'Which patient findings and source resources support the decision?',
        'goal': 'What patient goals are documented?',
        'activity': 'Which clinical decisions or investigations are supported, and what information does each require?',
        'note': 'Which additional rationale, limitations or outstanding questions should accompany the plan?',
    }
    activities = {
        'obds': 'Which documented oncology activities should be represented under oBDS?',
        'extended': 'Which additional tumour-board decisions are supported by the available findings?',
        'extended/Therapieempfehlung': 'What treatment decision must the tumour board resolve for this patient?',
        'extended/HumangenetischeBeratung': 'Do the findings support a question for human-genetics counselling, and why?',
        'extended/HistologieEvaluation': 'What histological uncertainty requires review or additional measurement?',
        'extended/Biopsie': 'Is another tissue sample needed to answer the clinical question, and what supports that need?',
        'extended/Studieneinschlussempfehlung': 'Which trial eligibility questions can be answered from the available data, and which remain unknown?',
    }
    if path in questions:
        question = questions[path]
    elif path.startswith('CarePlan.activity['):
        question = activities[path[len('CarePlan.activity[') : -1]]
    else:
        question = roots[path.removeprefix('CarePlan.')]
    return (
        question + " Use the parent answers as context, not as independent evidence. "
        "Answer with a supported typed value, source IDs, exact passages and rationale. "
        "If unresolved, return null, identify the missing observation and state the next focused question. "
        "Distinguish patient facts, descriptive cohort findings and treatment-effect evidence; never invent clinical approval or missing measurements."
    )


def build_field_tree() -> tuple[FieldPrompt, ...]:
    """Build a complete, ordered hierarchy from the pinned CarePlan contract.

    Direct CarePlan properties are roots. Activity slices are children of
    CarePlan.activity. The therapy detail fields are children of the
    Therapieempfehlung activity slice.
    """
    result: list[FieldPrompt] = []
    for name in CAREPLAN_FIELDS:
        result.append(FieldPrompt(f"root:{name}", f"CarePlan.{name}", _prompt(f"CarePlan.{name}")))
    for name in ACTIVITY_SLICES:
        path = f"CarePlan.activity[{name}]"
        result.append(FieldPrompt(f"activity:{name}", path, _prompt(path), "root:activity"))
    for name in THERAPY_FIELDS:
        result.append(
            FieldPrompt(f"therapy:{name}", name, _prompt(name), "activity:extended/Therapieempfehlung")
        )
    paths = [node.path for node in result]
    expected = (
        [f"CarePlan.{name}" for name in CAREPLAN_FIELDS]
        + [f"CarePlan.activity[{name}]" for name in ACTIVITY_SLICES]
        + list(THERAPY_FIELDS)
    )
    if len(paths) != len(set(paths)) or set(paths) != set(expected):
        raise RuntimeError("CarePlan field tree must cover every contract path exactly once")
    return tuple(result)


FIELD_TREE = build_field_tree()
FIELD_TREE_BY_KEY = {node.key: node for node in FIELD_TREE}


def field_levels() -> tuple[tuple[FieldPrompt, ...], ...]:
    """Root, activity, then therapy detail prompts in dependency order."""
    return (
        tuple(node for node in FIELD_TREE if node.parent is None),
        tuple(node for node in FIELD_TREE if node.parent == "root:activity"),
        tuple(node for node in FIELD_TREE if node.parent == "activity:extended/Therapieempfehlung"),
    )


def validate_field_results(
    results: object, allowed_paths: set[str], evidence_ids: set[str]
) -> dict[str, dict]:
    """Keep only requested fields with explicit value/missing reason and valid citations."""
    if not isinstance(results, list):
        return {}
    kept: dict[str, dict] = {}
    for item in results:
        if not isinstance(item, dict):
            continue
        path = item.get("path")
        if not isinstance(path, str) or path not in allowed_paths or path in kept:
            continue
        value = item.get("value")
        reason = item.get("missing_reason")
        if value is None and not (isinstance(reason, str) and reason.strip()):
            continue
        citations = item.get("citations", [])
        if not isinstance(citations, list):
            citations = []
        citations = [
            c
            for c in citations
            if isinstance(c, dict)
            and c.get("id") in evidence_ids
            and isinstance(c.get("exact_passage"), str)
            and c.get("exact_passage", "").strip()
            and isinstance(c.get("rationale"), str)
            and c.get("rationale", "").strip()
        ]
        if (
            value is not None
            and not citations
            and not path.startswith(
                (
                    "CarePlan.id",
                    "CarePlan.meta",
                    "CarePlan.language",
                    "CarePlan.status",
                    "CarePlan.intent",
                    "CarePlan.category",
                    "CarePlan.title",
                    "CarePlan.subject",
                    "CarePlan.created",
                    "CarePlan.activity",
                )
            )
        ):
            value = None
            reason = "No exact supporting passage with rationale was retained."
        kept[path] = {
            "missing_eligibility_criteria": [
                x for x in item.get("missing_eligibility_criteria", []) if isinstance(x, str) and x.strip()
            ]
            if isinstance(item.get("missing_eligibility_criteria"), list)
            else [],
            "value": value,
            "citations": citations,
            "rationale": item.get("rationale") if isinstance(item.get("rationale"), str) else "",
            "missing_reason": reason if value is None else None,
            "next_question": item.get("next_question")
            if value is None and isinstance(item.get("next_question"), str)
            else None,
        }
    return kept
