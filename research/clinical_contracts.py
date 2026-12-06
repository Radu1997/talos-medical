"""Deterministic fact identity, evidence scope and candidate-selection contracts."""

import re
from copy import deepcopy

ALIASES = {
    'er': ('er', 'er status', 'er status by ihc', 'estrogen receptor', 'oestrogen receptor'),
    'pr': ('pr', 'pr status', 'pr status by ihc', 'progesterone receptor'),
    'her2_ihc': ('her2', 'her2 status', 'ihc her2', 'her2 ihc score', 'her2 ihc'),
    'her2_fish': ('her2 fish', 'her2 fish status'),
    'ki67': ('ki67', 'ki 67', 'ki 67 index'),
    't': ('t', 'pathologic t stage', 'ajcc pathologic t'),
    'n': ('n', 'pathologic n stage', 'ajcc pathologic n'),
    'm': ('m', 'metastatic stage', 'ajcc pathologic m'),
    'stage': ('uicc stage', 'ajcc pathologic stage', 'ajcc pathologic tumor stage'),
    'age': ('age at dx', 'age at diagnosis', 'age'),
    'gleason_score': ('gleason score',),
}


def norm(value):
    return ' '.join(re.findall(r'[a-z0-9]+', str(value).casefold()))


def canonical(key):
    key = norm(key)
    return next((c for c, aliases in ALIASES.items() if key in aliases), key)


def facts_index(facts):
    rows = {}

    def walk(v, path=''):
        if isinstance(v, dict):
            for k, x in v.items():
                walk(x, path + '.' + k if path else k)
        elif v not in (None, [], ''):
            rows.setdefault(canonical(path.rsplit('.', 1)[-1]), []).append({'path': path, 'value': v})

    walk(facts)
    report = facts.get('receptor_assessment')
    if isinstance(report, dict) and report.get('version') == 'breast-receptors-v2':
        for name, key in [('ER', 'er'), ('PR', 'pr'), ('HER2', 'her2_ihc')]:
            rows[key] = [
                {
                    'path': 'receptor_assessment.' + name,
                    'value': report[name],
                    'provenance': report['observations'],
                }
            ]
    return rows


def mentioned_concepts(text):
    text = ' ' + norm(text) + ' '
    return {
        key for key, aliases in ALIASES.items() if any(len(a) > 1 and ' ' + a + ' ' in text for a in aliases)
    }


def audit_missingness(answer, facts):
    index = facts_index(facts)
    rejected = []
    unknown = []
    for line in re.split(r'[\n;]+', answer):
        line = line.strip(' -*•')
        if not line or line.endswith(':'):
            continue
        concepts = mentioned_concepts(line)
        matches = [
            r
            for key, rows in index.items()
            if key in concepts or (' ' + key + ' ' in ' ' + norm(line) + ' ' and len(key) > 2)
            for r in rows
        ]
        if matches:
            rejected.append({'claim': line, 'recorded_facts': matches})
        absent = concepts - set(index)
        if absent:
            unknown.extend(
                {'claim': key, 'status': 'unknown', 'original_claim': line} for key in sorted(absent)
            )
        elif not matches:
            unknown.append({'claim': line, 'status': 'unverified_criterion'})
    return {
        'status': 'not_established',
        'candidate_unknowns': unknown,
        'rejected_missingness_claims': rejected,
        'recorded_facts': index,
    }


def criterion_state(criterion, facts, sources):
    source = next((s for s in sources if s.get('id') == criterion.get('source_id')), None)
    passage = criterion.get('exact_passage', '')
    if (
        not source
        or source.get('source_type') not in {'guideline', 'drug_label', 'trial_eligibility'}
        or not passage
        or passage not in source.get('text', '')
    ):
        return {'status': 'unknown', 'reason': 'No permitted exact criterion source'}
    # Criteria are curated/extracted structured rules with an explicit review marker; never inferred from peer characteristics.
    if criterion.get('rule_verified') is not True:
        return {'status': 'unknown', 'reason': 'Criterion rule not verified'}
    found = facts_index(facts).get(canonical(criterion.get('fact', '')), [])
    if not found:
        return {'status': 'unknown', 'reason': 'Required fact unavailable'}
    values = {norm(r['value']) for r in found}
    if len(values) > 1:
        return {'status': 'conflicting', 'facts': found}
    op = criterion.get('operator', 'eq')
    actual = next(iter(values))
    expected = criterion.get('value')
    if op == 'eq':
        met = actual == norm(expected)
    elif op == 'in':
        met = actual in {norm(v) for v in expected}
    else:
        return {'status': 'unknown', 'reason': 'Unsupported criterion operator'}
    return {
        'status': 'met' if met else 'unmet',
        'facts': found,
        'source_id': source['id'],
        'exact_passage': passage,
    }


def candidate_selection(candidates, facts, sources):
    result = []
    for original in candidates:
        c = deepcopy(original)
        criteria = c.get('criteria', [])
        evaluated = [criterion_state(x, facts, sources) for x in criteria]
        eligible = (
            bool(evaluated)
            and all(x['status'] == 'met' for x in evaluated)
            and c.get('criteria_complete') is True
        )
        c['selection'] = {
            'status': 'eligible_for_review'
            if eligible
            else 'excluded'
            if any(x['status'] == 'unmet' for x in evaluated)
            else 'needs_information',
            'criteria': evaluated,
            'reason': None if eligible else 'Patient eligibility is not fully established.',
        }
        result.append(c)
    return result


def evidence_allows(path, claim, source):
    limited = source.get('source_type') in {
        'synthetic_careplan',
        'synthetic_cohort_emulation',
        'patient_record',
        'observed_treatment',
    }
    normative = re.search(
        r'\b(eligib\w*|appropriate|indicat\w*|contraindicat\w*|should|must|benefit\w*|improv\w*|effective\w*|empfohlen|geeignet|wirksam\w*|eignung)\b',
        claim,
        re.I,
    )
    if limited and normative:
        return False
    if re.search(
        r'\b(?:patient (?:is eligible|should|must)|appropriate for (?:this|the) patient|eligible for)\b',
        claim,
        re.I,
    ):
        return False
    # Rationale cannot be established by a peer fact table, even when NLI confuses co-occurrence with causation.
    if limited and path == 'therapy.rationale':
        return False
    return True
