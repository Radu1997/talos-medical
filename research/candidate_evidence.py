"""Target-independent, claim-level evidence validation for provisional candidates."""

import json, re
from copy import deepcopy
from onkorag.training.field_scores import atomic_claims, probabilities

EXTRACTION = {
    'therapy.recommendation': 'Which treatment candidates are explicitly recorded in the supplied sources? Report them as recorded candidates, without claiming patient eligibility.',
    'therapy.medication': 'Which medication ingredient names are explicitly recorded? Return names only; missing eligibility must not erase recorded names.',
    'therapy.modality': 'Which treatment modality is explicitly named in the source? Do not infer it from a drug name.',
    'therapy.regimen': 'Which regimen components, alternatives and sequence are explicitly recorded? Keep each option separate.',
    'therapy.dose': 'What exact source dose instruction is recorded for one named medication, including its unit, denominator, cap, route and conditions? Keep all qualifications. Do not calculate a patient dose.',
    'therapy.schedule': 'What frequency, cycle, duration and stopping conditions are explicitly recorded for one named medication? Retain available components and list missing components separately.',
    'therapy.rationale': 'What rationale is explicitly stated in the sources or executed studies? Distinguish recorded treatment from eligibility and simulated outcomes from clinical efficacy.',
    'therapy.evidence': 'What supplied evidence or executed study describes the recorded candidates? Report source content, not an assertion of clinical eligibility.',
}


def study_sources(studies):
    return [
        {
            'id': 'study:' + s['sqlite_execution']['execution_id'],
            'text': s['sqlite_execution']['evidence_passage'],
            'source_type': 'synthetic_cohort_emulation',
            'source_date': s['sqlite_execution'].get('executed_at'),
            'source': 'Executed SQLite study',
            'scope': 'simulated_descriptive_outcome',
        }
        for s in studies
        if s.get('sqlite_execution', {}).get('executed_at') and s['sqlite_execution'].get('evidence_passage')
    ]


def passages(source):
    text = source.get('text', '')
    if not text:
        return []
    # Keep exact contiguous windows below the NLI model's token limit.
    if len(text) <= 900:
        return [text]
    return [text[i : i + 900] for i in range(0, len(text), 600)]


def validate_candidates(fields, sources, nli):
    result = deepcopy(fields)
    pool = [(s, p) for s in sources for p in passages(s)]
    for path, row in result.items():
        if path == 'therapy.dose' and 'components' in row:
            from .medication_candidates import aggregate_doses

            validated = []
            for component in row['components']:
                allowed = [s for s in sources if s['id'] == component['source_id']]
                validated.append(
                    validate_candidates({'therapy.dose': component}, allowed, nli)['therapy.dose']
                )
            result[path] = aggregate_doses(validated)
            continue
        if not path.startswith('therapy.') or not row.get('value') or not isinstance(row['value'], str):
            continue
        claims = atomic_claims(row['value'])
        kept = []
        rejected = []
        citations = []
        for claim in claims:
            words = set(re.findall(r'\w+', claim.lower()))
            by_id = {str(s['id']): s for s in sources}
            quoted = []
            for c in row.get('citations', []):
                src = by_id.get(str(c.get('id')))
                quote = c.get('exact_passage')
                if src and isinstance(quote, str) and quote in src.get('text', '') and len(quote) <= 1200:
                    quoted.append((src, quote))
            ranked = (
                quoted[:2]
                + sorted(
                    pool,
                    key=lambda sp: len(words & set(re.findall(r'\w+', sp[1].lower())))
                    / max(1, len(set(re.findall(r'\w+', sp[1].lower()))) ** 0.5),
                    reverse=True,
                )[:4]
            )
            matches = []
            for source, passage in ranked:
                # Peer records and simulated studies cannot establish patient-specific eligibility.
                limited = source.get('source_type') in {'synthetic_careplan', 'synthetic_cohort_emulation'}
                if limited and re.search(
                    r'\b(?:eligib\w*|appropriate|indicat\w*|contraindicat\w*|should receive|(?:drug|treatment) is recommended|benefit\w*|improv\w*|effective\w*|empfohlen|geeignet|wirksam\w*)\b',
                    claim,
                    re.I,
                ):
                    continue
                from .clinical_contracts import evidence_allows

                if not evidence_allows(path, claim, source):
                    continue
                score = nli._infer(passage, claim)
                if score is None:
                    continue
                score = probabilities(score)
                if score['entailment'] >= 0.8 and score['contradiction'] < 0.1:
                    matches.append((score['entailment'] * (1 - score['contradiction']), source, passage))
            if matches:
                _, source, passage = max(matches, key=lambda x: x[0])
                kept.append(claim)
                citations.append(
                    {
                        'id': source['id'],
                        'claim': claim,
                        'exact_passage': passage,
                        'source_type': source.get('source_type'),
                        'source_date': source.get('source_date', 'unknown'),
                        'population_match': source.get('population_match', {'status': 'not established'}),
                        'scope': source.get('scope', 'source_statement'),
                        'rationale': 'Exact source passage passed claim-level NLI.',
                    }
                )
            else:
                rejected.append({'claim': claim, 'reason': 'No eligible supporting passage passed NLI'})
        # Never drop dose conditions to manufacture a simpler, apparently supported dose.
        if rejected and path == 'therapy.dose':
            kept = []
            citations = []
        row.update(
            candidate_value=row['value'],
            rejected_claims=rejected,
            citations=citations,
            value='\n'.join(kept) if kept else None,
            verification='accepted_evidence' if kept else 'rejected_unsupported',
            evidence_scope='recorded_candidate_not_patient_eligibility',
            eligibility={
                'status': 'not_established',
                'missing_criteria': row.get('missing_eligibility_criteria', []),
            },
        )
        if kept:
            row['missing_reason'] = None
            if path == 'therapy.dose':
                from onkorag.research.regimen_dosage import component_dosage

                try:
                    row['structured_value'], row['structured_missing'] = component_dosage(row['value'])
                except ValueError as exc:
                    row.update(value=None, verification='rejected_dose_structure', missing_reason=str(exc))
                    row.pop('structured_value', None)
        else:
            row.pop('structured_value', None)
            row['missing_reason'] = 'No supported atomic claim retained; see rejected_claims.'
    return result


def available_recorded_fields(evidence):
    available = set()
    for source in evidence:
        if source.get('source_type') != 'synthetic_careplan':
            continue
        try:
            options = json.loads(source.get('text', '')).get('options', [])
        except (ValueError, AttributeError):
            continue
        for option in options:
            if option.get('medication'):
                available.update(['therapy.medication', 'therapy.recommendation'])
            for dose in option.get('dosage', []):
                if dose.get('doseAndRate') and dose.get('text'):
                    available.add('therapy.dose')
                if dose.get('timing', {}).get('repeat'):
                    available.add('therapy.schedule')
    return available
