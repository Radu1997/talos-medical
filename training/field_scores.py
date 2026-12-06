"""Deterministic typed comparisons and evidence checks; no network calls during loss computation.

Terminology aliases and source snapshots are evaluator-owned, never model-authored.
Unknown concepts/units are not converted by a language model.
"""

from __future__ import annotations
import json
import math
import re
from collections import Counter
from scipy.optimize import linear_sum_assignment

VERSION = "careplan-semantic-v2"


def norm(value):
    return " ".join(str(value).casefold().split())


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def probabilities(result):
    if set(result) != {"entailment", "neutral", "contradiction"}:
        raise ValueError("NLI must return entailment, neutral and contradiction")
    values = [float(result[k]) for k in ("entailment", "neutral", "contradiction")]
    if any(not math.isfinite(v) or not 0 <= v <= 1 for v in values) or abs(sum(values) - 1) > 0.02:
        raise ValueError("Invalid NLI probabilities")
    return dict(zip(("entailment", "neutral", "contradiction"), values))


def atomic_claims(text):
    # Decimal points are preserved. Callers can supply already atomized claims.
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|[;\n]+", str(text)) if s.strip()]


def matched_score(left, right, score):
    if not left or not right:
        return 0.0, []
    matrix = [[float(score(a, b)) for b in right] for a in left]
    import numpy as np

    rows, cols = linear_sum_assignment(-np.asarray(matrix))
    matches = [(int(i), int(j), matrix[i][j]) for i, j in zip(rows, cols)]
    return 2 * sum(v for _, _, v in matches) / (len(left) + len(right)), matches


def concept(value, aliases=None):
    aliases = aliases or {}
    if isinstance(value, str):
        key = norm(value)
        return frozenset([aliases.get(key, "text:" + key)]) if key else frozenset()
    if not isinstance(value, dict):
        return frozenset()
    codes = []
    for c in value.get("coding", []):
        if c.get("system") and c.get("code"):
            key = str(c["system"]).rstrip("/") + "|" + str(c["code"])
            codes.append(aliases.get(key, key))
    # Do not accept a matching display label in place of conflicting codes.
    return frozenset(codes) if codes else concept(value.get("text", ""), aliases)


def concept_score(a, b, aliases=None):
    x, y = concept(a, aliases), concept(b, aliases)
    return float(bool(x and y and x & y))


MASS = {"g": 1000.0, "mg": 1.0, "ug": 0.001, "mcg": 0.001, "microgram": 0.001, "milligram": 1.0}
TIME = {"s": 1 / 3600, "min": 1 / 60, "h": 1, "d": 24, "wk": 168}
ROUTES = {
    "oral": "26643006",
    "orally": "26643006",
    "po": "26643006",
    "iv": "47625008",
    "intravenous": "47625008",
    "intravenous route": "47625008",
    "oral route": "26643006",
    "intramuscular": "78421000",
    "subcutaneous": "34206005",
}
ROUTE_ALIASES = {k: "route:" + v for k, v in ROUTES.items()} | {
    "http://snomed.info/sct|" + v: "route:" + v for v in ROUTES.values()
}


def quantity(q):
    if not isinstance(q, dict):
        return None
    try:
        value = float(q["value"])
    except (KeyError, TypeError, ValueError):
        return None
    if not math.isfinite(value) or value <= 0:
        return None
    unit = (
        norm(q.get("code") or q.get("unit", ""))
        .replace("²", "2")
        .replace("μ", "u")
        .replace("µ", "u")
        .replace(" ", "")
    )
    base, _, denominator = unit.partition("/")
    # UCUM mass conversions only; arbitrary units/systems remain distinct.
    if q.get("system") not in (None, "", "http://unitsofmeasure.org"):
        return (value, str(q["system"]) + "|" + base, denominator, q.get("comparator"))
    return (
        (value * MASS.get(base, 1), "mg" if base in MASS else base, denominator, q.get("comparator"))
        if base
        else None
    )


def schedule(timing):
    if not isinstance(timing, dict):
        return None
    r = dict(timing.get("repeat", {}))
    for key, unitkey in [("period", "periodUnit"), ("duration", "durationUnit")]:
        if r.get(unitkey) in TIME:
            for field in (key, key + "Max"):
                if field in r:
                    r[field] = float(r[field]) * TIME[r[unitkey]]
            r[unitkey] = "h"
    for key in ("dayOfWeek", "timeOfDay", "when"):
        if key in r:
            r[key] = sorted(r[key])
    if r or timing.get("event"):
        return canonical({"repeat": r, "event": sorted(timing.get("event", []))})
    return canonical(timing.get("code")) if timing.get("code") else None


def dose_parts(a, b):
    def q(d):
        return [quantity(x.get("doseQuantity")) for x in d.get("doseAndRate", [])]

    x, y = q(a), q(b)
    valid = bool(x and y and all(x) and all(y))
    amount = float(
        valid
        and len(x) == len(y)
        and all(math.isclose(u[0], v[0], rel_tol=1e-6, abs_tol=1e-9) for u, v in zip(x, y))
    )
    unit = float(valid and [u[1] for u in x] == [v[1] for v in y])
    denominator = float(valid and [(u[2], u[3]) for u in x] == [(v[2], v[3]) for v in y])
    route = concept_score(a.get("route"), b.get("route"), ROUTE_ALIASES)
    sa, sb = schedule(a.get("timing")), schedule(b.get("timing"))
    timing = float(sa is not None and sb is not None and sa == sb)
    # Conditions may be explicitly empty, but omitted conditions are unknown, not "none".
    keys = (
        "additionalInstruction",
        "asNeededBoolean",
        "asNeededCodeableConcept",
        "adjustment_conditions",
        "maxDosePerPeriod",
        "maxDosePerAdministration",
        "maxDosePerLifetime",
    )

    def condition(v):
        if isinstance(v, list):
            return sorted([condition(x) for x in v], key=canonical)
        if isinstance(v, dict):
            return {k: condition(x) for k, x in v.items()}
        return norm(v) if isinstance(v, str) else v

    ca = {k: condition(a[k]) for k in keys if k in a}
    cb = {k: condition(b[k]) for k in keys if k in b}
    conditions = float(bool(ca) and bool(cb) and canonical(ca) == canonical(cb))
    parts = dict(
        amount=amount,
        unit=unit,
        denominator=denominator,
        route=route,
        schedule=timing,
        adjustment_conditions=conditions,
    )
    # A wrong dose magnitude/unit/basis cannot be offset by route or prose similarity.
    # Rates, sites and methods must not be silently discarded from a dose comparison.
    extra_keys = ("site", "method")
    extras = float(all(canonical(a.get(k)) == canonical(b.get(k)) for k in extra_keys))
    ar = [{k: v for k, v in x.items() if k != 'doseQuantity'} for x in a.get('doseAndRate', [])]
    br = [{k: v for k, v in x.items() if k != 'doseQuantity'} for x in b.get('doseAndRate', [])]
    extras *= float(canonical(ar) == canonical(br))
    parts['other_constraints'] = extras
    parts["score"] = amount * unit * denominator * extras * (route + timing + conditions) / 3
    return parts


def dose_score(a, b):
    def rows(v):
        if isinstance(v, list):
            return [item for x in v for item in rows(x)]
        if isinstance(v, dict):
            if "doseQuantity" in v or "doseRange" in v:
                return [{"doseAndRate": [v]}]
            if v.get("valueString"):
                return rows(v["valueString"])
            return v.get("dosageInstruction", [v])
        if isinstance(v, str):
            from onkorag.research.regimen_dosage import dosage

            try:
                return [dosage(v)[0]]
            except ValueError:
                return []
        return []

    x, y = rows(a), rows(b)
    # Phase sequence is part of the match; reordered arrays alone do not change phase meaning.
    return matched_score(
        x, y, lambda u, v: dose_parts(u, v)["score"] * float(u.get("sequence") == v.get("sequence"))
    )[0]


EXPECTED = {
    "subject": {"Patient", "Group"},
    "patient": {"Patient"},
    "medicationReference": {"Medication"},
    "goal": {"Goal"},
    "reasonReference": {"Condition", "Observation", "DiagnosticReport", "DocumentReference"},
    "encounter": {"Encounter"},
    "basedOn": {"CarePlan", "ServiceRequest", "MedicationRequest", "RequestGroup"},
    "replaces": {"CarePlan"},
    "partOf": {"CarePlan"},
    "author": {
        "Patient",
        "Practitioner",
        "PractitionerRole",
        "Device",
        "Organization",
        "CareTeam",
        "RelatedPerson",
    },
    "supportingInfo": {"Resource"},
    "supportingInformation": {"Resource"},
    "performer": {
        "Practitioner",
        "PractitionerRole",
        "Organization",
        "Patient",
        "CareTeam",
        "RelatedPerson",
        "HealthcareService",
        "Device",
    },
}
ACTIVITY = {
    "Appointment",
    "CommunicationRequest",
    "DeviceRequest",
    "MedicationRequest",
    "NutritionOrder",
    "Task",
    "ServiceRequest",
    "VisionPrescription",
    "RequestGroup",
}


class Resources:
    def __init__(self, plan, bundle=None, external=None):
        self.local = {}
        self.global_ = dict(external or {})
        for r in plan.get("contained", []):
            key = "#" + str(r.get("id", ""))
            self.local[key] = None if key in self.local else r
        for entry in (bundle or {}).get("entry", []):
            r = entry.get("resource", {})
            key = r.get("resourceType", "") + "/" + r.get("id", "")
            for alias in filter(None, [key, entry.get("fullUrl")]):
                self.global_[alias] = None if alias in self.global_ and self.global_[alias] != r else r

    def resolve(self, ref):
        return (self.local if str(ref).startswith("#") else self.global_).get(ref)


def references(plan, index):
    rows = []

    def walk(v, path=()):
        if isinstance(v, dict):
            if isinstance(v.get("reference"), str):
                ref = v["reference"]
                target = index.resolve(ref)
                role = path[-1] if path else ""
                allowed = EXPECTED.get(role)
                if role == "reference" and "activity" in path:
                    allowed = ACTIVITY
                if role == "resource" and "action" in path:
                    allowed = ACTIVITY
                actual = target.get("resourceType") if target else None
                ok = bool(actual and allowed and ("Resource" in allowed or actual in allowed))
                if v.get("type") and str(v["type"]).rsplit("/", 1)[-1] != actual:
                    ok = False
                rows.append(
                    dict(
                        path="/".join(path),
                        reference=ref,
                        resolved=bool(target),
                        actual_type=actual,
                        expected_types=sorted(allowed or []),
                        valid=ok,
                        status="valid" if ok else "unresolved_or_wrong_type",
                    )
                )
            for k, x in v.items():
                walk(x, path + (k,))
        elif isinstance(v, list):
            for x in v:
                walk(x, path)

    walk(plan)
    return rows


def medications(plan, index, aliases=None):
    found = []
    seen = set()

    def visit(resource):
        if id(resource) in seen:
            return
        seen.add(id(resource))
        if resource.get("resourceType") == "MedicationRequest":
            med = resource.get("medicationCodeableConcept")
            if med is None:
                mr = index.resolve(resource.get("medicationReference", {}).get("reference"))
                if mr and mr.get("resourceType") == "Medication":
                    ingredients = [
                        i.get("itemCodeableConcept")
                        for i in mr.get("ingredient", [])
                        if i.get("itemCodeableConcept")
                    ]
                    med = mr.get("code")
                    if len(ingredients) == 1:
                        med = ingredients[0]
                    elif ingredients:
                        # Ingredient sets are kept as a whole, not rewarded by just one matching component.
                        tokens = sorted([sorted(concept(i, aliases)) for i in ingredients])
                        med = {"coding": [{"system": "urn:onkorag:ingredients", "code": canonical(tokens)}]}
            found.append(
                {"concept": med, "dosages": resource.get("dosageInstruction", []), "id": resource.get("id")}
            )
        for a in resource.get("activity", []):
            target = index.resolve(a.get("reference", {}).get("reference"))
            if target:
                visit(target)

        def actions(items):
            for a in items:
                target = index.resolve(a.get("resource", {}).get("reference"))
                if target:
                    visit(target)
                actions(a.get("action", []))

        actions(resource.get("action", []))

    visit(plan)
    return found


def regimen_signature(plan, index, aliases=None):
    visited = set()

    def visit(r):
        if id(r) in visited:
            return "cycle"
        visited.add(id(r))
        if r.get("resourceType") == "MedicationRequest":
            meds = medications(r, index, aliases)
            result = ("medication", sorted(concept(meds[0]["concept"], aliases))) if meds else ("missing",)
        else:

            def actions(items):
                ids = {a.get("id"): a for a in items if a.get("id")}

                def node(a, trail=frozenset()):
                    if id(a) in trail:
                        return "cycle"
                    target = index.resolve(a.get("resource", {}).get("reference"))
                    relations = []
                    for rel in a.get("relatedAction", []):
                        other = ids.get(rel.get("actionId"))
                        relations.append(
                            (
                                rel.get("relationship"),
                                node(other, trail | {id(a)}) if other else "unresolved",
                                rel.get("offsetDuration", rel.get("offsetRange")),
                            )
                        )
                    return {
                        "selection": a.get("selectionBehavior"),
                        "grouping": a.get("groupingBehavior"),
                        "resource": visit(target) if target else None,
                        "children": actions(a.get("action", [])),
                        "relations": sorted(relations, key=canonical),
                    }

                return sorted([node(a) for a in items], key=canonical)

            targets = [index.resolve(a.get("reference", {}).get("reference")) for a in r.get("activity", [])]
            result = {
                "actions": actions(r.get("action", [])),
                "activities": sorted([visit(t) for t in targets if t], key=canonical),
            }
        visited.remove(id(r))
        return result

    return canonical(visit(plan))


def citation_score(claims, citations, evidence, nli):
    sources = {str(e["id"]): e for e in evidence if e.get("id") is not None}
    details = []
    bad = 0

    def bound(c, claim):
        if c.get('claim') in (None, claim):
            return True
        if not isinstance(c.get('claim'), str):
            return False
        p = probabilities(nli(c['claim'], claim))
        return p['entailment'] >= 0.8 and p['contradiction'] <= 0.1

    citations = [c if isinstance(c, dict) else {} for c in citations]
    for c in citations:
        source = sources.get(str(c.get("id")))
        quote = c.get("exact_passage")
        exists = bool(source and isinstance(quote, str) and quote.strip() and quote in source.get("text", ""))
        claim = c.get("claim")
        if not exists or (claim is not None and not any(bound(c, x) for x in claims)):
            bad += 1
    for claim in claims:
        scores = []
        contradictions = []
        for c in citations:
            if not bound(c, claim):
                continue
            source = sources.get(str(c.get("id")))
            quote = c.get("exact_passage")
            if not (source and isinstance(quote, str) and quote.strip() and quote in source.get("text", "")):
                continue
            p = probabilities(nli(quote, claim))
            scores.append(p["entailment"])
            contradictions.append(p["contradiction"])
        entail = max(scores, default=0.0)
        contra = max(contradictions, default=0.0)
        details.append(
            dict(claim=claim, entailment=entail, contradiction=contra, score=entail * (1 - contra))
        )
    precision = (len(citations) - bad) / len(citations) if citations else 0.0
    return {
        "score": precision * sum(d["score"] for d in details) / max(1, len(details)),
        "claims": details,
        "invalid_citations": bad,
    }


def typed_similarity(path, value, target, aliases=None):
    key = path.lower()
    if "medication" in key or key.endswith("drug"):
        from onkorag.research.medication_candidates import medication_set

        a = medication_set(value)
        b = medication_set(target)
        return matched_score(a, b, lambda x, y: concept_score(x, y, aliases))[0]
    if "dose" in key or "dosage" in key:
        return dose_score(value, target)
    if "schedule" in key:
        a = value if isinstance(value, list) else [value]
        b = target if isinstance(target, list) else [target]
        return matched_score(
            a, b, lambda x, y: float(schedule(x) is not None and schedule(x) == schedule(y))
        )[0]
    if "regimen" in key:
        # RequestGroup structure: compare order-independent components and relationship semantics.
        def structure(v):
            if isinstance(v, list):
                return sorted([structure(x) for x in v], key=canonical)
            if isinstance(v, dict):
                return {
                    k: structure(x)
                    for k, x in v.items()
                    if k not in {'id', 'meta', 'title', 'description', 'documentation'}
                }
            return v

        if not isinstance(value, (dict, list)) or not isinstance(target, (dict, list)):
            return 0.0
        return float(bool(value and target) and structure(value) == structure(target))
    if isinstance(value, (dict, list)) or isinstance(target, (dict, list)):
        return float(type(value) is type(target) and canonical(value) == canonical(target))
    return None


def medication_claims(meds):
    """Derive claims from actual structured values, not a model-authored citation label."""
    rows = []
    for m in meds:
        c = m['concept'] or {}
        name = (
            c
            if isinstance(c, str)
            else c.get('text') or ' / '.join(str(x.get('code')) for x in c.get('coding', []))
        )
        name = str(name).strip()
        if not name:
            continue
        rows.append(f"The regimen includes {name}.")
        for d in m['dosages']:
            phase = f"{name}, phase {d.get('sequence', 'unspecified')}"
            for rate in d.get('doseAndRate', []):
                q = rate.get('doseQuantity')
                if q:
                    rows.append(
                        f"{phase}: administered dose {q.get('value')} {q.get('code') or q.get('unit', '')}."
                    )
                if rate.get('doseRange'):
                    rows.append(f"{phase}: dose range {canonical(rate['doseRange'])}.")
                for k in ('rateQuantity', 'rateRatio', 'rateRange'):
                    if rate.get(k):
                        rows.append(f"{phase}: {k} {canonical(rate[k])}.")
            for k in (
                'route',
                'timing',
                'additionalInstruction',
                'asNeededBoolean',
                'asNeededCodeableConcept',
                'adjustment_conditions',
                'maxDosePerPeriod',
                'maxDosePerAdministration',
            ):
                if k in d:
                    rows.append(f"{phase}: {k} {canonical(d[k])}.")
    return rows


def shape_errors(plan):
    """Minimal scoring preconditions, not a substitute for profile validation."""
    errors = []
    object_lists = {
        'contained',
        'activity',
        'action',
        'relatedAction',
        'coding',
        'dosageInstruction',
        'doseAndRate',
        'ingredient',
    }
    objects = {
        'medicationCodeableConcept',
        'medicationReference',
        'doseQuantity',
        'doseRange',
        'route',
        'timing',
        'repeat',
        'resource',
        'subject',
        'detail',
    }

    def visit(v, path=''):
        if isinstance(v, dict):
            for k, x in v.items():
                p = path + '/' + k
                if k in object_lists and (not isinstance(x, list) or any(not isinstance(i, dict) for i in x)):
                    errors.append(p + ': expected object array')
                    continue
                if k in objects and not isinstance(x, dict):
                    errors.append(p + ': expected object')
                    continue
                if k == 'reference' and not isinstance(x, (str, dict)):
                    errors.append(p + ': invalid reference')
                    continue
                visit(x, p)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                visit(x, path + '/' + str(i))

    visit(plan)
    return errors
