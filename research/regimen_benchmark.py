"""Versioned, patient-compatible regimen experiments (synthetic, not efficacy evidence).

Selection uses baseline covariates and exposure counts, never outcome values. The
compiler presents source-backed alternatives; a null study is never a winner.
"""

from copy import deepcopy
from collections import Counter
import hashlib, itertools, json, re

VERSION = 'regimen-treatment-demo-v2'
GROUPS = {
    'early_hr_post': ['TAMOXIFEN', 'LETROZOLE', 'ANASTROZOLE'],
    'early_hr_pre': ['TAMOXIFEN'],
    'early_tnbc_highrisk': ['TC', 'AC'],
    'early_her2_highrisk': ['TCH', 'AC_TH'],
}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def component(name, amount, unit, route, schedule, phase, period=None):
    dose = {
        'text': f'{name}: {amount} {unit}; {route}; {schedule}',
        'route': {'text': route},
        'timing': {'code': {'text': schedule}},
    }
    if period:
        dose['timing']['repeat'] = {'frequency': 1, 'period': period, 'periodUnit': 'd'}
    if unit == 'AUC':
        dose['text'] = (
            f'{name}: target AUC {amount} mg.min/mL; {route}; {schedule}. Absolute mg dose requires renal-function calculation.'
        )
        dose['extension'] = [
            {
                'url': 'urn:onkorag:target-auc',
                'valueQuantity': {
                    'value': amount,
                    'unit': 'mg.min/mL',
                    'system': 'http://unitsofmeasure.org',
                    'code': 'mg.min/mL',
                },
            }
        ]
    else:
        dose['doseAndRate'] = [
            {
                'doseQuantity': {
                    'value': amount,
                    'unit': unit,
                    'system': 'http://unitsofmeasure.org',
                    'code': unit,
                }
            }
        ]
    return {'name': name, 'phase': phase, 'dosage': dose}


def make_catalog(sources):
    """Hand-curated protocol tables; keep full exact source context with every row."""
    c = component
    ac = [
        c('doxorubicin', 60, 'mg/m2', 'IV', 'day 1 every 21 days, 4 cycles', 1, 21),
        c('cyclophosphamide', 600, 'mg/m2', 'IV', 'day 1 every 21 days, 4 cycles', 1, 21),
    ]
    rows = {
        'TAMOXIFEN': [c('tamoxifen', 20, 'mg', 'oral', 'once daily; duration determined by clinician', 1, 1)],
        'LETROZOLE': [
            c('letrozole', 2.5, 'mg', 'oral', 'once daily; duration determined by clinician', 1, 1)
        ],
        'ANASTROZOLE': [
            c('anastrozole', 1, 'mg', 'oral', 'once daily; duration determined by clinician', 1, 1)
        ],
        'TC': [
            c('docetaxel', 75, 'mg/m2', 'IV', 'day 1 every 21 days, 4-6 cycles', 1, 21),
            c('cyclophosphamide', 600, 'mg/m2', 'IV', 'day 1 every 21 days, 4-6 cycles', 1, 21),
        ],
        'AC': ac,
        'TCH': [
            c('trastuzumab', 8, 'mg/kg', 'IV', 'cycle 1 day 1 loading dose', 1),
            c('docetaxel', 75, 'mg/m2', 'IV', 'cycle 1 day 1', 1),
            c('carboplatin', 6, 'AUC', 'IV', 'cycle 1 day 1', 1),
            c('trastuzumab', 6, 'mg/kg', 'IV', 'day 1 every 21 days, cycles 2-6', 2, 21),
            c('docetaxel', 75, 'mg/m2', 'IV', 'day 1 every 21 days, cycles 2-6', 2, 21),
            c('carboplatin', 6, 'AUC', 'IV', 'day 1 every 21 days, cycles 2-6', 2, 21),
            c('trastuzumab', 6, 'mg/kg', 'IV', 'day 1 every 21 days, cycles 7-18; total one year', 3, 21),
        ],
        'AC_TH': ac
        + [
            c('paclitaxel', 80, 'mg/m2', 'IV', 'after AC: weekly for 12 weeks (cycles 5-8)', 2, 7),
            c('trastuzumab', 4, 'mg/kg', 'IV', 'after AC: cycle 5 day 1 loading dose', 2),
            c(
                'trastuzumab',
                2,
                'mg/kg',
                'IV',
                'after loading: weekly for the remainder of the 12 weeks',
                2,
                7,
            ),
            c(
                'trastuzumab',
                6,
                'mg/kg',
                'IV',
                'after paclitaxel: every 21 days to complete one year of trastuzumab',
                3,
                21,
            ),
        ],
    }
    catalog = {}
    for key, components in rows.items():
        source = next(s for s in sources if s['id'] == 'regimen:' + key)
        text = source['text']
        start = text.index('TREATMENT:')
        end = text.find('ELIGIBILITY:', start)
        if end < 0:
            end = text.find('ELIGIBILITY', start)
        # Some protocols have inclusion rather than eligibility headings.
        passage = text[start : end if end > start else len(text)]
        if len(passage) < 40:
            raise ValueError('Missing original protocol table')
        catalog[key] = {
            'id': key,
            'components': components,
            'source_id': source['id'],
            'source_url': source['url'],
            'source_hash': digest(text),
            'exact_passage': passage,
            'setting': 'adjuvant early breast cancer',
            'scope': 'Reference protocol; not an individualized prescription or complete multimodal care plan',
            'required_review': [
                'Confirm indication and prior treatment',
                'Organ function, interactions and contraindications',
                'Supportive medication and dose adjustments',
                'Local therapy and other systemic treatment requirements',
            ],
        }
    return catalog


def group_for(context, receptors):
    if not context or context.get('setting') != 'adjuvant' or context.get('extent') != 'early':
        return 'unclassified'
    er, pr, her2 = (receptors.get(x, 'unknown') for x in ('ER', 'PR', 'HER2'))
    if her2 == 'positive' and context.get('high_risk') is True:
        return 'early_her2_highrisk'
    if her2 == 'negative' and er == 'positive':
        return {'post': 'early_hr_post', 'pre': 'early_hr_pre'}.get(context.get('menopause'), 'unclassified')
    if er == pr == her2 == 'negative' and context.get('high_risk') is True:
        return 'early_tnbc_highrisk'
    return 'unclassified'


def compatible_ids(context, receptors):
    return list(GROUPS.get(group_for(context, receptors), []))


def context_from_bundle(bundle):
    values = [
        e.get('valueString')
        for e in bundle.get('meta', {}).get('extension', [])
        if e.get('url') == 'urn:onkorag:synthetic-regimen-context-v2'
    ]
    if len(values) != 1:
        return {}
    try:
        context = json.loads(values[0])
    except (ValueError, TypeError):
        return {}
    # Baseline assumptions cannot hide progression at the current timestamp.
    from onkorag.fhir.parser import parse_bundle

    m = str(parse_bundle(bundle, 'regimen-context').m or '')
    stage_values = []
    for entry in bundle.get('entry', []):
        r = entry.get('resource', {})
        if r.get('resourceType') == 'Observation' and re.search(
            r'stage|stadium', json.dumps(r.get('code', {})), re.I
        ):
            stage_values.append(str(r.get('valueString', r.get('valueCodeableConcept', {}).get('text', ''))))
    if re.search(r'\b[cpyr]?M1\b', m, re.I) or re.search(
        r'\b(?:stage\s*)?IV\b', ' '.join(stage_values), re.I
    ):
        context = {**context, 'extent': 'advanced', 'setting': 'unknown'}
    return context


def preflight(rows, registry):
    donors = {}
    for r in sorted(rows, key=lambda x: (x['bundle'].get('timestamp', ''), x['case_id'])):
        if r.get('partition') == 'train':
            donors.setdefault(r['donor_id'], r)
    groups = []
    for group, options in GROUPS.items():
        counts = Counter(
            r['benchmark_assignment']['treatment']
            for r in donors.values()
            if r['benchmark_assignment']['stratum'] == group
        )
        groups.append(
            {
                'stratum': group,
                'regimen_counts': dict(counts),
                'comparisons': [
                    {
                        'regimens': list(pair),
                        'arm_sizes': [counts[x] for x in pair],
                        'minimum_after_index_exclusion': max(0, min(counts[x] for x in pair) - 1),
                    }
                    for pair in itertools.combinations(options, 2)
                ],
            }
        )
    return {
        'independent_patients': len(donors),
        'groups': groups,
        'unclassified_patients': sum(
            r['benchmark_assignment']['stratum'] == 'unclassified' for r in donors.values()
        ),
        'scope': 'Exposure-count feasibility only; no outcomes read; missing biology is not imputed.',
    }


def execute(
    rows, registry, database, *, exclude_donor=None, stratum=None, partition='train', decision_policy=None
):
    from .treatment_benchmark import execute as binary_execute

    results = []
    for group in [stratum] if stratum else list(GROUPS):
        options = GROUPS.get(group, [])
        # All prespecified eligible pairs are examined: no significance-based search or winner selection.
        for a, b in itertools.combinations(options, 2):
            pair_rows = []
            for row in rows:
                if row.get('benchmark_assignment', {}).get('stratum') != group:
                    continue
                treatment = row['benchmark_assignment']['treatment']
                if treatment not in (a, b):
                    continue
                r = {
                    **row,
                    'study_observations': {
                        **row['study_observations'],
                        'treatment_exposed': int(treatment == a),
                    },
                }
                pair_rows.append(r)
            pair_registry = {
                **registry,
                'version': 'registered-treatment-demo-v1',
                'parent_version': VERSION,
                'arms': {'1': a, '0': b},
                'strata': [group],
                'catalog': {a: registry['catalog'][a], b: registry['catalog'][b]},
                'endpoint_label': '180-day recurrence-free status',
                'regimen_pair': [a, b],
            }
            pair_registry['comparison_hash'] = digest(
                {'catalog': pair_registry['catalog'], 'pair': [a, b], 'group': group}
            )
            studies = binary_execute(
                pair_rows,
                pair_registry,
                database,
                exclude_donor=exclude_donor,
                stratum=group,
                partition=partition,
                decision_policy=decision_policy,
            )
            for study in studies:
                study['origin'] = VERSION
                study['selection_policy'] = (
                    'All prespecified compatible pairs; no outcome-guided comparison selection'
                )
            results.extend(studies)
    return results


def compile_regimens(studies, sources, facts):
    from .exploratory_decision import verified_decision

    options, evidence, decisions, comparisons = {}, [], [], []
    context = facts.get('regimen_context', {})
    allowed = set(compatible_ids(context, facts.get('receptor_assessment', {})))
    audit = {
        'version': VERSION,
        'status': 'blocked',
        'allowed_regimens': sorted(allowed),
        'reason': 'No verified executed compatible comparison with source-bound regimens',
    }
    source_map = {s['id']: s for s in sources if s.get('id')}
    for study in studies:
        reg = study.get('protocol', {}).get('benchmark_registration', {})
        if reg.get('parent_version') != VERSION:
            continue
        decision = verified_decision(study)
        if not decision or not decision['policy'].get('populate_treatment_candidates'):
            continue
        group = group_for(context, facts.get('receptor_assessment', {}))
        if reg.get('strata') != [group]:
            continue
        pair = reg.get('regimen_pair', [])
        if set(pair) - allowed or len(pair) != 2:
            continue
        if reg.get('comparison_hash') != digest({'catalog': reg['catalog'], 'pair': pair, 'group': group}):
            continue
        citation = {
            'id': 'study:' + study['sqlite_execution']['execution_id'],
            'exact_passage': decision['evidence_passage'],
            'role': 'comparative_uncertainty_not_individual_efficacy',
        }
        for rid in pair:
            item = reg['catalog'][rid]
            source = source_map.get(item['source_id'], {})
            if digest(source.get('text', '')) != item['source_hash'] or item[
                'exact_passage'
            ] not in source.get('text', ''):
                continue
            options[rid] = deepcopy(item)
        evidence.append(citation)
        decisions.append(decision)
        comparisons.append(
            {
                'pair': list(pair),
                'decision': deepcopy(decision),
                'study_id': citation['id'],
                'exact_passage': citation['exact_passage'],
            }
        )
    if not options:
        return {}, audit
    # Never silently choose the arm with the smallest p value across multiple studies.
    from .regimen_ranking import rank_regimens, summary

    ranking = rank_regimens(list(options.values()), comparisons)
    ordered = [options[r['regimen_id']] for r in ranking['options']]
    fields = fields_for_options(ordered, evidence, decisions)
    fields['_regimen_ranking'] = {'value': ranking, 'citations': evidence}
    for path in ('therapy.recommendation', 'therapy.rationale'):
        fields[path]['value'] += ' ' + summary(ranking)
        fields[path]['provisional_ranking'] = ranking
    if any(r['provisional_rank'] is not None for r in ranking['options']):
        fields['therapy.rationale']['value'] = fields['therapy.rationale']['value'].replace(
            'No unique winner is asserted. ', ''
        )
    audit.update(
        status='conditional_regimen_alternatives',
        reason=None,
        regimens=sorted(options),
        ranking=ranking,
        eligibility='Subtype/setting compatible; full contraindication and dose review outstanding',
    )
    return fields, audit


def fields_for_options(options, evidence=(), decisions=()):
    """Single shared decision representation drives labels, text and structured FHIR."""
    citations = list(deepcopy(evidence)) + [
        {
            'id': o['source_id'],
            'url': o['source_url'],
            'source_type': 'regimen_protocol',
            'exact_passage': o['exact_passage'],
            'role': 'protocol_components_and_reference_doses',
        }
        for o in options
    ]
    base = {
        'verification': 'accepted_evidence',
        'compiled_treatment': VERSION,
        'review_status': 'requires_clinician_review',
        'dose_scope': 'protocol_reference_not_individualized',
        'evidence_level': 'conditional_alternatives_not_efficacy_proof',
        'citations': citations,
        'uncertainty': deepcopy(list(decisions)),
    }

    def field(value):
        return {**deepcopy(base), 'value': value}

    names = sorted({c['name'] for o in options for c in o['components']})
    fields = {
        'therapy.medication': field(', '.join(names)),
        'therapy.recommendation': field(
            'Discuss these alternative protocols after clinical eligibility review: '
            + ', '.join(o['id'] for o in options)
            + '. Alternatives are not to be co-administered.'
        ),
        'therapy.regimen': field(
            '\n'.join(
                o['id']
                + ': '
                + '; '.join(f"phase {c['phase']} {c['dosage']['text']}" for c in o['components'])
                for o in options
            )
        ),
        'therapy.dose': field(
            '\n'.join(o['id'] + ': ' + c['dosage']['text'] for o in options for c in o['components'])
        ),
        'therapy.schedule': field(
            '\n'.join(
                o['id'] + ': ' + c['dosage']['timing']['code']['text']
                for o in options
                for c in o['components']
            )
        ),
        'therapy.rationale': field(
            'Subtype and treatment-setting matching identify conditional protocol alternatives. Executed synthetic comparisons describe uncertainty, not proof of benefit or patient-specific dosing. No unique winner is asserted. '
            + ' '.join(c['exact_passage'] for c in evidence)
        ),
        '_regimen_options': {'value': deepcopy(options), 'citations': citations},
    }
    fields['therapy.medication']['medication_candidates'] = [
        {
            'id': 'ingredient-' + digest(n)[:12],
            'name': n,
            'concept': {'text': n},
            'citations': citations,
            'dose_scope': 'protocol_reference_not_individualized',
            'eligibility': {'status': 'review_required'},
            'unresolved': ['Full indication, contraindication and dose review'],
        }
        for n in names
    ]
    fields['therapy.dose']['protocol_components'] = [
        {
            'regimen_id': o['id'],
            'component_index': i,
            'source_id': o['source_id'],
            'source_hash': o['source_hash'],
            **deepcopy(c),
        }
        for o in options
        for i, c in enumerate(o['components'])
    ]
    return fields


def assemble(fields, bundle):
    result = deepcopy(fields)
    from .regimen_ranking import rank_regimens

    options = result.get('_regimen_options', {}).get('value', [])
    old = result.get('_regimen_ranking', {}).get('value', {})
    comparisons = {}
    for row in old.get('options', []):
        for c in row.get('comparisons', []):
            comparisons[(tuple(c['pair']), c.get('study_id'))] = c
    ranking = rank_regimens(options, list(comparisons.values()))
    result['_regimen_ranking'] = {'value': ranking}
    priorities = ranking['review_priority']['options']
    options = sorted(options, key=lambda o: (priorities[o['id']]['choice_rank'] or 999, o['id']))
    result['_regimen_options']['value'] = options
    patient = next(
        (
            e['resource']['id']
            for e in bundle.get('entry', [])
            if e.get('resource', {}).get('resourceType') == 'Patient'
        ),
        None,
    )
    if not patient:
        return result
    options = result['_regimen_options']['value']
    resources = []
    actions = []
    subject = {'reference': 'Patient/' + patient}
    for o in options:
        evidence_id = 'protocol-' + o['id'].lower().replace('_', '-')
        resources.append(
            {
                'resourceType': 'DocumentReference',
                'id': evidence_id,
                'status': 'current',
                'description': o['exact_passage'],
                'content': [
                    {
                        'attachment': {
                            'contentType': 'application/pdf',
                            'url': o['source_url'],
                            'title': o['id'] + ' source protocol',
                        }
                    }
                ],
            }
        )
        phases = {}
        for i, c in enumerate(o['components']):
            mid = 'med-' + o['id'].lower().replace('_', '-') + '-' + str(i)
            rid = 'request-' + mid
            resources.append({'resourceType': 'Medication', 'id': mid, 'code': {'text': c['name']}})
            resources.append(
                {
                    'resourceType': 'MedicationRequest',
                    'id': rid,
                    'status': 'draft',
                    'intent': 'proposal',
                    'subject': subject,
                    'medicationReference': {'reference': '#' + mid},
                    'dosageInstruction': [deepcopy(c['dosage'])],
                    'supportingInformation': [{'reference': '#' + evidence_id}],
                    'extension': [
                        {
                            'url': 'urn:onkorag:empfehlung-publikation',
                            'valueReference': {'reference': '#' + evidence_id},
                        }
                    ],
                    'note': [{'text': o['scope']}, {'text': o['source_url']}],
                    'reasonCode': [{'text': o['setting']}],
                }
            )
            phases.setdefault(c['phase'], []).append(
                {'title': c['name'], 'resource': {'reference': '#' + rid}}
            )
        steps = []
        for phase, children in sorted(phases.items()):
            item = {
                'id': o['id'] + '-phase-' + str(phase),
                'title': 'Phase ' + str(phase),
                'selectionBehavior': 'all',
                'action': children,
            }
            if steps:
                item['relatedAction'] = [{'actionId': steps[-1]['id'], 'relationship': 'after-end'}]
            steps.append(item)
        rankings = {
            r['regimen_id']: r for r in result.get('_regimen_ranking', {}).get('value', {}).get('options', [])
        }
        ranking_row = rankings.get(o['id'], {})
        rank = ranking_row.get('choice_rank')
        rank_label = (
            ('Provisional first choice for review (rank 1)' if rank == 1 else 'Fallback option ' + str(rank))
            if rank
            else 'Unranked alternative'
        )
        extensions = (
            [{'url': 'urn:onkorag:provisional-choice-rank', 'valuePositiveInt': rank}] if rank else []
        ) + [
            {
                'url': 'urn:onkorag:ranking-scope',
                'valueString': 'Synthetic exploratory review order; clinical eligibility review pending',
            }
        ]
        actions.append(
            {
                'title': o['id'] + ' — ' + rank_label,
                'extension': extensions,
                'description': o['scope'] + ' ' + ranking_row.get('choice_reason', ''),
                'selectionBehavior': 'all',
                'action': steps,
            }
        )
    gid = 'regimen-alternatives'
    resources.append(
        {
            'resourceType': 'RequestGroup',
            'id': gid,
            'status': 'draft',
            'intent': 'proposal',
            'subject': subject,
            'action': [
                {
                    'title': 'Alternative regimens; select at most one after review',
                    'selectionBehavior': 'at-most-one',
                    'action': actions,
                }
            ],
        }
    )
    priorities_text = '; '.join(a['title'] for a in actions)
    result['therapy.recommendation']['value'] = (
        priorities_text
        + '. Alternatives are not to be co-administered. Provisional synthetic review priority; eligibility and toxicity review pending.'
    )
    citations = result['_regimen_options']['citations']
    result['CarePlan.contained'] = {
        'value': resources,
        'citations': citations,
        'verification': 'pending_clinical_review',
    }
    result['CarePlan.note'] = {
        'value': [
            {
                'text': 'Recommendation rationale: '
                + result['therapy.rationale']['value']
                + ' '
                + ' '.join('[' + o['source_url'] + ']' for o in options)
            }
        ],
        'citations': citations,
    }
    for path in (
        'CarePlan.activity',
        'CarePlan.activity[extended]',
        'CarePlan.activity[extended/Therapieempfehlung]',
    ):
        result[path] = {'value': [{'reference': {'reference': '#' + gid}}], 'citations': citations}
    # Keep regimen identities and relationships intact in the shared decision display.
    result['_decision_objects'] = {
        'value': [
            {
                'id': o['id'],
                'ingredient': o['id'],
                'regimen_components': [c['name'] for c in o['components']],
                'relationship': 'alternative_regimen_with_sequential_phases',
                'provisional_ranking': next(
                    (
                        r
                        for r in result.get('_regimen_ranking', {}).get('value', {}).get('options', [])
                        if r['regimen_id'] == o['id']
                    ),
                    None,
                ),
                'dose_components': o['components'],
                'eligibility': 'requires_clinician_review',
                'evidence': citations,
            }
            for o in options
        ]
    }
    return result
