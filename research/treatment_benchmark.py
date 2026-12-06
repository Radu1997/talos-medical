"""Registered synthetic treatment experiments; assumptions are evaluator-only."""

import hashlib, json, math, random
from collections import defaultdict, Counter
from datetime import datetime, timedelta
from pathlib import Path
from statistics import NormalDist

VERSION = 'registered-treatment-demo-v1'
# Simulation assumptions, not empirical estimates or agent inputs.
PARAMETERS = {'S1': (0.70, 0.40, 0.65), 'S2': (0.50, 0.50, 1.0), 'S3': (0.25, 0.55, 1.5)}


def seed(text):
    return int(hashlib.sha256(text.encode()).hexdigest()[:16], 16)


def stratum_for(row):
    from .receptor_state import assess

    return assess(row['bundle'])['stratum']


def simulate(rows, registry):
    groups = defaultdict(list)
    for row in rows:
        groups[row['donor_id']].append(row)
    for donor, records in groups.items():
        rng = random.Random(seed(VERSION + donor))
        scenario = stratum_for(min(records, key=lambda r: str(r['bundle'].get('timestamp', ''))))
        arm = int(rng.random() < 0.5)
        pa, pb, hr = PARAMETERS.get(scenario, (0.5, 0.5, 1.0))
        response = int(rng.random() < (pa if arm else pb))
        toxicity = int(rng.random() < (0.25 if arm else 0.15))
        event = rng.expovariate(math.log(2) / 24 * (hr if arm else 1.0))
        censor = rng.uniform(18, 48)
        start = min(str(r['bundle'].get('timestamp', '2020-01-01')) for r in records)
        date = datetime.fromisoformat(start.replace('Z', '+00:00'))
        end = (date + timedelta(days=180)).isoformat()
        for row in records:
            row['study_observations'] = {
                'treatment_exposed': arm,
                'response_observed': response,
                'toxicity_observed': toxicity,
                'index_date': date.isoformat(),
                'endpoint_date': end,
                'followup_days': 180,
                'endpoint_source': 'urn:onkorag:' + VERSION + ':' + donor,
                'observation_provenance': 'synthetic_observation',
            }
            row['benchmark_assignment'] = {
                'version': VERSION,
                'stratum': scenario,
                'protocol_id': scenario,
                'treatment': registry['arms'][str(arm)],
                'assignment': 'simulated_random_allocation',
            }
            row['survival_outcome'] = {
                'kind': 'simulated',
                'source': 'urn:onkorag:' + VERSION,
                'followup_months': min(event, censor),
                'death_event': event <= censor,
                'time_origin': date.isoformat(),
                'causal_drug_effect': False,
            }
    return rows


INTERVAL_METHOD = 'newcombe-hybrid-score-v1'
LEGACY_INTERVAL_METHOD = 'wilson-bound-subtraction-v1'


def interval(a, na, b, nb, alpha=0.05, method=INTERVAL_METHOD):
    """Independent-binomial risk difference; retain the registered legacy method."""
    if any(type(x) is not int for x in (a, na, b, nb)) or not (0 <= a <= na and 0 <= b <= nb):
        raise ValueError('Invalid binary counts')
    if not 0 < alpha < 1:
        raise ValueError('Invalid alpha')
    if method not in {INTERVAL_METHOD, LEGACY_INTERVAL_METHOD}:
        raise ValueError('Unknown interval method')
    if min(na, nb) < 3:
        return None
    z = NormalDist().inv_cdf(1 - alpha / (4 if method == LEGACY_INTERVAL_METHOD else 2))

    def wilson(k, n):
        p = k / n
        den = 1 + z * z / n
        c = (p + z * z / (2 * n)) / den
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
        return max(0, c - h), min(1, c + h)

    wa, wb = wilson(a, na), wilson(b, nb)
    if method == LEGACY_INTERVAL_METHOD:
        return [wa[0] - wb[1], wa[1] - wb[0]]
    pa, pb = a / na, b / nb
    diff = pa - pb
    return [
        max(-1, diff - math.hypot(pa - wa[0], wb[1] - pb)),
        min(1, diff + math.hypot(wa[1] - pa, pb - wb[0])),
    ]


def power_report(replicates=500):
    """Evaluator-only planning, never used to select hypotheses after seeing outcomes."""
    from .study_reward import equivalence_test

    if replicates < 1:
        raise ValueError('Need positive replicates')
    rng = random.Random(20261030)
    report = []
    for scenario, (pa, pb, _) in PARAMETERS.items():
        for n in (10, 20, 50, 100, 200, 500, 1000):
            detected = equivalent = 0
            for _ in range(replicates):
                a = sum(rng.random() < pa for _ in range(n))
                b = sum(rng.random() < pb for _ in range(n))
                ci = interval(a, n, b, n, 0.05 / 9)
                detected += ci[0] > 0 or ci[1] < 0
                equivalent += (
                    equivalence_test(a, n, b, n, 0.15, 0.05 / 9)['verdict'] == 'equivalent_within_margin'
                )
            report.append(
                {
                    'scenario': scenario,
                    'patients_per_arm': n,
                    'replicates': replicates,
                    'interval_method': INTERVAL_METHOD,
                    'alpha': 0.05 / 9,
                    'equivalence_margin': 0.15,
                    'nonzero_difference_rate': detected / replicates,
                    'equivalence_rate': equivalent / replicates,
                    'meaning': 'false_positive_rate' if scenario == 'S2' else 'power',
                    'scope': 'Simulation planning under declared assumptions; not clinical power or observed effectiveness',
                }
            )
    return report


def precision_diagnostic(execution, registry):
    """Explain a null result without relaxing a threshold or counting repeated visits."""
    ci = execution.get('rate_difference_interval')
    eq = execution.get('equivalence', {}).get('verdict')
    directional = bool(ci and (ci[0] > 0 or ci[1] < 0))
    return {
        'independent_patients_per_arm': [execution.get('matched_n', 0), execution.get('comparator_n', 0)],
        'alpha': registry['alpha_per_test'],
        'equivalence_margin': registry['equivalence_margin'],
        'status': 'difference_detected'
        if directional
        else 'equivalence_established'
        if eq == 'equivalent_within_margin'
        else 'insufficient_precision'
        if ci
        else 'insufficient_data',
        'explanation': 'An interval containing zero is not evidence of equivalence. Additional epochs reuse the same patients and cannot increase study sample size.',
    }


def cohort_preflight(rows, registry, planning=None):
    """Count donors, not visits, before model loading. Never inspects response labels."""
    if registry.get('version') == 'regimen-treatment-demo-v2':
        from .regimen_benchmark import preflight

        return preflight(rows, registry)
    donors = {}
    for row in sorted(rows, key=lambda r: (str(r['bundle'].get('timestamp', '')), r['case_id'])):
        if row.get('partition') == 'train':
            donors.setdefault(row['donor_id'], row)
    counts = Counter(
        (
            r.get('benchmark_assignment', {}).get('stratum', 'unclassified'),
            r.get('study_observations', {}).get('treatment_exposed'),
        )
        for r in donors.values()
    )
    groups = []
    for group in registry['strata']:
        n = [counts[group, 1], counts[group, 0]]
        # Leave the index donor out in case-level studies.
        available = max(0, min(n) - 1)
        endpoint = 'equivalence_rate' if group == 'S2' else 'nonzero_difference_rate'
        eligible = [
            r['patients_per_arm']
            for r in (planning or [])
            if r['scenario'] == group
            and r.get(endpoint, 0) >= 0.8
            and r.get('interval_method', LEGACY_INTERVAL_METHOD)
            == registry.get('interval_method', LEGACY_INTERVAL_METHOD)
        ]
        target = min(eligible) if eligible else None
        groups.append(
            {
                'stratum': group,
                'arm_sizes': n,
                'conservative_minimum_after_index_exclusion': available,
                'planning_target_per_arm': target,
                'status': 'below_planning_target'
                if target and available < target
                else 'below_execution_minimum'
                if available < 3
                else 'sample_size_available_power_not_guaranteed',
            }
        )
    return {
        'scope': 'Training-only evaluator preflight; no response labels or held-out patients used',
        'independent_patients': len(donors),
        'unclassified_patients': sum(n for (g, _), n in counts.items() if g not in registry['strata']),
        'unclassified_training_task': registry.get(
            'missingness_policy', 'excluded from registered treatment studies'
        ),
        'groups': groups,
        'warning': 'More epochs cannot add independent study patients. Do not reward significance or alter thresholds after viewing outcomes.',
    }


def execute(
    rows, registry, database, *, exclude_donor=None, stratum=None, partition='train', decision_policy=None
):
    if registry.get('version') == 'regimen-treatment-demo-v2':
        from .regimen_benchmark import execute as regimen_execute

        return regimen_execute(
            rows,
            registry,
            database,
            exclude_donor=exclude_donor,
            stratum=stratum,
            partition=partition,
            decision_policy=decision_policy,
        )
    from .study_api import SQLiteStudyAPI, RECORD_FIELDS
    from .studies import StudyHypothesis, build_study_protocol
    from .study_design_contract import association_verdict
    from .study_reward import equivalence_test

    selected = {}
    for row in sorted(rows, key=lambda r: (str(r['bundle'].get('timestamp', '')), r['case_id'])):
        if row['donor_id'] == exclude_donor:
            continue
        if row.get('partition') != partition:
            continue
        selected.setdefault(row['donor_id'], row)
    api = SQLiteStudyAPI(database)
    results = []
    for group in (
        [stratum] if stratum in registry['strata'] else registry['strata'] if stratum is None else []
    ):
        records = []
        survival = []
        for donor, row in selected.items():
            if row['benchmark_assignment']['stratum'] != group:
                continue
            key = hashlib.sha256(donor.encode()).hexdigest()[:20]
            records.append(
                {'record_id': key, 'synthetic_case_key': key, 'patient_key': key, **row['study_observations']}
            )
            survival.append((row['study_observations']['treatment_exposed'], row['survival_outcome']))
        endpoint = registry.get('endpoint_label', '180-day response')
        question = f"In registered synthetic stratum {group}, is {endpoint} higher for {registry['arms']['1']} than {registry['arms']['0']}?"
        h = StudyHypothesis(
            group,
            question,
            'Prespecified synthetic randomized benchmark; not clinical evidence',
            {},
            registry['arms']['1'],
            registry['arms']['0'],
            ['response_observed'],
            'descriptive_binary',
        )
        protocol = build_study_protocol(
            title=question,
            hypotheses=[h],
            dataset=records,
            cohort_definition={'stratum': group, 'partition': partition},
            inclusion_criteria=['One baseline per donor'],
            exclusion_criteria=['Index donor', 'Other partitions'],
        ).to_dict()
        protocol['execution'] = {
            'exposure': 'treatment_exposed',
            'outcome': 'response_observed',
            'analysis': 'descriptive_binary',
            'followup_days': 180,
        }
        protocol['benchmark_registration'] = registry
        sid = api.create_study(protocol)
        if records:
            api.add_records(sid, [{k: v for k, v in r.items() if k in RECORD_FIELDS} for r in records])
        x = api.execute_field_study(sid, 3)
        # Retain raw execution and separately report multiplicity-adjusted decisions.
        if x.get('citable'):
            a = x['matched_successes']
            b = x['comparator_successes']
            x['rate_difference_interval'] = interval(
                a,
                x['matched_n'],
                b,
                x['comparator_n'],
                registry['alpha_per_test'],
                registry.get('interval_method', LEGACY_INTERVAL_METHOD),
            )
            x['equivalence'] = equivalence_test(
                a,
                x['matched_n'],
                b,
                x['comparator_n'],
                registry['equivalence_margin'],
                registry['alpha_per_test'],
            )
        x['population_kind'] = (
            'synthetic'
            if records and all(r.get('observation_provenance') == 'synthetic_observation' for r in records)
            else 'unknown'
        )
        x['interval_method'] = registry.get('interval_method', LEGACY_INTERVAL_METHOD)
        x['precision_diagnostic'] = precision_diagnostic(x, registry)
        x['multiple_testing'] = (
            f"Bonferroni: {registry.get('family_size', 9)} prespecified tests across all registered comparisons"
        )
        if registry.get('classification_scope'):
            x['classification_scope'] = registry['classification_scope']
            question += ' ' + registry['classification_scope']
        x['evidence_passage'] = (
            question
            + ' '
            + x.get('evidence_passage', '')
            + ' Adjusted interval: '
            + str(x.get('rate_difference_interval'))
            + '. Synthetic benchmark only; no dose or eligibility conclusion.'
        )
        if x.get('equivalence'):
            x['evidence_passage'] += (
                ' Prespecified equivalence: '
                + x['equivalence']['verdict']
                + '; absolute response-rate margin '
                + str(registry['equivalence_margin'])
                + '.'
            )
        if decision_policy is not None:
            from .exploratory_decision import attach

            attach(x, registry, decision_policy)
        x['execution_id'] = api._save_result(x)['execution_id']
        results.append(
            {
                'field': 'therapy.evidence',
                'question': question,
                'tested_direction': 'higher',
                'association_verdict': association_verdict(x, 'higher'),
                'sqlite_execution': x,
                'status': x['hypothesis_verdict'],
                'evidence_passage': x['evidence_passage'],
                'protocol': protocol,
                'origin': VERSION,
                'survival': survival_analysis(survival, registry['alpha_per_test']),
            }
        )
    api.close()
    return results


def survival_analysis(rows, alpha):
    # Two-group log-rank test with right censoring; no individual survival claim.
    from scipy.stats import chi2

    events = sorted({r['followup_months'] for _, r in rows if r['death_event']})
    observed = expected = variance = 0.0
    km = {0: 1.0, 1: 1.0}
    curves = {0: [], 1: []}
    for t in events:
        n = [sum(a == g and r['followup_months'] >= t for a, r in rows) for g in (0, 1)]
        d = [sum(a == g and r['followup_months'] == t and r['death_event'] for a, r in rows) for g in (0, 1)]
        nt = sum(n)
        dt = sum(d)
        if nt > 1:
            observed += d[1]
            expected += dt * n[1] / nt
            variance += n[0] * n[1] * dt * (nt - dt) / (nt * nt * (nt - 1))
        for g in (0, 1):
            if n[g]:
                km[g] *= 1 - d[g] / n[g]
            curves[g].append({'month': t, 'survival': km[g], 'at_risk': n[g], 'deaths': d[g]})
    p = float(chi2.sf((observed - expected) ** 2 / variance, 1)) if variance > 0 else None
    return {
        'method': 'two-sided log-rank; Kaplan-Meier',
        'pvalue': p,
        'alpha': alpha,
        'verdict': 'different_survival_distributions' if p is not None and p < alpha else 'inconclusive',
        'curves': curves,
        'scope': 'synthetic group comparison, not patient prognosis',
    }
