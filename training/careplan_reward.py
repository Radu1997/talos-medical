"""Metric-based reward for research-only FHIR CarePlan adapter tuning.

Free text and structured FHIR fields are scored separately. These similarity metrics
measure agreement with the supplied reference; they do not establish clinical validity.
"""

from __future__ import annotations

import math

from onkorag.learning.similarity import rouge_l


def _strings(value):
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    if not isinstance(value, dict) or value.get('resourceType') == 'DocumentReference':
        return []
    result = []
    for key, item in value.items():
        if key in {'description', 'note', 'comment', 'narrative'}:
            result.extend(_strings(item))
        elif key == 'text' and isinstance(item, str):
            result.extend(_strings(item))
        elif key not in {
            'coding',
            'medicationCodeableConcept',
            'reasonCode',
            'route',
            'timing',
            'dosageInstruction',
        } and isinstance(item, (dict, list)):
            result.extend(_strings(item))
    return result


def text_segments(plan: dict) -> list[str]:
    """Extract free-text narrative fields, excluding codes and reference identifiers."""
    if not isinstance(plan, dict) or plan.get("resourceType") != "CarePlan":
        raise ValueError("Expected an FHIR CarePlan object")
    return _strings(plan)


class CarePlanReward:
    """Field-aware reference agreement for non-differentiable policy-gradient rewards.

    Evidence snapshots, aliases and resolved resources must come from the evaluator.
    A model-authored DocumentReference is NOT an authoritative source snapshot.
    """

    def __init__(
        self,
        bertscore,
        nli,
        *,
        text_weights=(0.25, 0.35, 0.40),
        structured_weights=(0.25, 0.30, 0.25, 0.20),
        field_weights=None,
        ingredient_aliases=None,
    ):
        from .field_scores import VERSION

        for weights, n in ((text_weights, 3), (structured_weights, 4)):
            if len(weights) != n or any(not math.isfinite(w) or w < 0 for w in weights):
                raise ValueError("Loss weights must be finite, non-negative and have the expected length")
            if abs(sum(weights) - 1) > 1e-8:
                raise ValueError("Each loss-weight group must sum to one")
        self.weights = field_weights or dict(
            medication=0.20, dose=0.25, regimen=0.15, references=0.10, citations=0.15, rationale=0.15
        )
        if (
            set(self.weights) != {"medication", "dose", "regimen", "references", "citations", "rationale"}
            or any(not math.isfinite(w) or w < 0 for w in self.weights.values())
            or abs(sum(self.weights.values()) - 1) > 1e-8
        ):
            raise ValueError("Field weights must be finite non-negative and sum to one")
        if structured_weights != (0.25, 0.30, 0.25, 0.20):
            raise ValueError("Legacy structured_weights are retired; configure field_weights instead")
        self.bertscore, self.nli = bertscore, nli
        self.text_weights = text_weights
        self.aliases = ingredient_aliases or {}
        self.version = VERSION

    def compare(
        self,
        generated,
        reference,
        *,
        bundle=None,
        reference_bundle=None,
        evidence=(),
        citations=(),
        resolved_resources=None,
    ):
        from .field_scores import (
            Resources,
            medications,
            matched_score,
            concept_score,
            dose_score,
            dose_parts,
            regimen_signature,
            references,
            atomic_claims,
            probabilities,
            citation_score,
            medication_claims,
            shape_errors,
        )

        errors = shape_errors(generated)
        if errors:
            return {
                'version': self.version,
                'total_loss': 1.0,
                'reward': 0.0,
                'text_loss': 1.0,
                'nontext_loss': 1.0,
                'field_scores': {k: 0.0 for k in self.weights},
                'field_losses': {k: 1.0 for k in self.weights},
                'field_weights': self.weights,
                'diagnostics': {'invalid_structure': errors},
            }
        if shape_errors(reference):
            raise ValueError('Reference CarePlan has malformed field structures')
        pred_text, ref_text = text_segments(generated), text_segments(reference)
        pred, ref = " ".join(pred_text), " ".join(ref_text)
        rouge = rouge_l(pred, ref) if pred and ref else 0.0
        raw = float(self.bertscore(pred, ref)) if pred and ref else 0.0
        if not math.isfinite(raw):
            raise ValueError("BERTScore F1 must be finite")
        bert = max(0.0, min(1.0, raw))
        claims = [c for text in pred_text for c in atomic_claims(text)]
        target_claims = [c for text in ref_text for c in atomic_claims(text)]
        nli_details = []
        for claim in claims:
            ps = [probabilities(self.nli(premise, claim)) for premise in target_claims]
            ent = max((p['entailment'] for p in ps), default=0.0)
            contra = max((p['contradiction'] for p in ps), default=0.0)
            nli_details.append(
                dict(claim=claim, entailment=ent, contradiction=contra, score=ent * (1 - contra))
            )
        nli_score = sum(p['score'] for p in nli_details) / max(1, len(nli_details))
        # Contradictory claims cannot be rescued by high lexical/embedding similarity.
        contradiction = max((p['contradiction'] for p in nli_details), default=0.0)
        rationale = (
            self.text_weights[0] * rouge + self.text_weights[1] * bert + self.text_weights[2] * nli_score
        ) * (1 - contradiction)
        pi = Resources(generated, bundle, resolved_resources)
        ri = Resources(
            reference, reference_bundle if reference_bundle is not None else bundle, resolved_resources
        )
        pm, rm = medications(generated, pi, self.aliases), medications(reference, ri, self.aliases)
        medication, _ = matched_score(
            pm, rm, lambda a, b: concept_score(a['concept'], b['concept'], self.aliases)
        )
        dose, _ = matched_score(
            pm,
            rm,
            lambda a, b: concept_score(a['concept'], b['concept'], self.aliases)
            * dose_score(a['dosages'], b['dosages']),
        )
        regimen = medication * float(
            bool(pm and rm)
            and regimen_signature(generated, pi, self.aliases)
            == regimen_signature(reference, ri, self.aliases)
        )
        refs = references(generated, pi)
        expected_refs = references(reference, ri)

        # Correct graph role/type, not arbitrary UUID/string agreement. Unresolved gold is flagged too.
        def reference_agreement(a, b):
            if (
                not a['valid']
                or not b['valid']
                or a['path'] != b['path']
                or a['actual_type'] != b['actual_type']
            ):
                return 0.0
            if a['actual_type'] in {'Patient', 'Group'}:
                return float(pi.resolve(a['reference']).get('id') == ri.resolve(b['reference']).get('id'))
            return 1.0

        refscore, _ = matched_score(refs, expected_refs, reference_agreement)
        citation_details = citation_score(
            claims + medication_claims(pm), list(citations), list(evidence), self.nli
        )
        scores = dict(
            medication=medication,
            dose=dose,
            regimen=regimen,
            references=refscore,
            citations=citation_details['score'],
            rationale=rationale,
        )
        losses = {k: 1 - v for k, v in scores.items()}
        total = sum(self.weights[k] * losses[k] for k in losses)
        nontext = (
            sum(self.weights[k] * losses[k] for k in losses if k != 'rationale')
            / (1 - self.weights['rationale'])
            if self.weights['rationale'] < 1
            else 0.0
        )
        return {
            'version': self.version,
            'total_loss': total,
            'reward': 1 - total,
            'field_scores': scores,
            'field_losses': losses,
            'field_weights': self.weights,
            'text_loss': 1 - rationale,
            'text': {
                'rouge_l_f1': rouge,
                'rouge_l_loss': 1 - rouge,
                'bertscore_f1': bert,
                'bertscore_f1_raw': raw,
                'bertscore_loss': 1 - bert,
                'nli_loss': 1 - nli_score,
                'sentences_scored': len(nli_details),
                'claims': nli_details,
            },
            'nontext_loss': nontext,
            'nontext': {
                'reference_loss': 1 - refscore,
                'reference_validity': refscore,
                'broken_fragment_references': sum(
                    r['reference'].startswith('#') and not r['resolved'] for r in refs
                ),
            },
            'diagnostics': {
                'references': refs,
                'reference_target_issues': [r for r in expected_refs if not r['valid']],
                'citations': citation_details,
                'medications_generated': len(pm),
                'medications_expected': len(rm),
                'dose_comparisons': [
                    {
                        'generated_medication': a['id'],
                        'reference_medication': b['id'],
                        'medication_agreement': concept_score(a['concept'], b['concept'], self.aliases),
                        'phases': [dose_parts(x, y) for x in a['dosages'] for y in b['dosages']],
                    }
                    for a in pm
                    for b in rm
                ],
            },
            'interpretation': 'Field agreement and evidence support; not evidence of clinical correctness.',
        }
