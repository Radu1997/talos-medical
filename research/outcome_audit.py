"""Registered single-arm toy outcome studies, separate from model-proposed contrasts."""

import hashlib, json
from datetime import datetime, timezone


def execute_outcome_audits(agent, cohort, case, bundle, index_id):
    from .scientific_method import _select, _study_rows, _wilson

    if agent.api is None:
        raise RuntimeError('Required outcome study needs SQLite')
    peers = _select(
        cohort,
        case,
        max_records=agent.config.max_cohort_records,
        exclude_patient_id=index_id,
        patient_bundle=bundle,
    )
    if any(r.get('study_observations', {}).get('treatment_protocol') for r in peers):
        return execute_comparative_audits(agent, peers, case)
    studies = []
    for endpoint, threshold, direction in [
        ('response_observed', 0.5, 'higher'),
        ('toxicity_observed', 0.3, 'lower'),
    ]:
        question = f'Among independent same-tumour training peers, is the simulated 90-day {endpoint} rate {direction} than {threshold}?'
        hypothesis = {'id': 'baseline-' + endpoint, 'field': 'therapy.rationale', 'question': question}
        rows, _ = _study_rows(peers, hypothesis, case)
        valid = []
        for r in rows:
            if r.get(endpoint) not in (0, 1) or r.get('observation_provenance') != 'synthetic_observation':
                continue
            try:
                days = (
                    datetime.fromisoformat(r['endpoint_date'].replace('Z', '+00:00'))
                    - datetime.fromisoformat(r['index_date'].replace('Z', '+00:00'))
                ).days
            except (KeyError, ValueError):
                continue
            if days == 90 and r.get('endpoint_source'):
                valid.append(r)
        protocol = {
            'protocol_id': 'registered-toy-' + endpoint,
            'dataset_hash': hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
            'question': question,
            'endpoint': endpoint,
            'threshold': threshold,
            'direction': direction,
            'followup_days': 90,
            'analysis': 'single_arm_binomial',
            'origin': 'prespecified_baseline_not_llm',
            'clinical_validity': False,
        }
        sid = agent.api.create_study(protocol)
        if valid:
            agent.api.add_records(sid, valid)
        # Endpoint is an internal allow-listed constant, not model-written SQL.
        with agent.api._connect() as db:
            result = db.execute(
                "SELECT COUNT(DISTINCT json_extract(data,'$.patient_key')), SUM(json_extract(data,'$."
                + endpoint
                + "')) FROM study_records WHERE study_id=?",
                (sid,),
            ).fetchone()
        n = int(result[0])
        events = int(result[1] or 0)
        interval = _wilson(events, n)
        verdict = 'insufficient_data'
        adequate = n >= agent.config.min_cell_size
        if adequate:
            lo, hi = interval
            verdict = (
                'supports_rate_hypothesis'
                if (lo > threshold if direction == 'higher' else hi < threshold)
                else 'contradicts_rate_hypothesis'
                if (hi < threshold if direction == 'higher' else lo > threshold)
                else 'inconclusive'
            )
        passage = f'Executed SQLite study: {events}/{n} independent training patients had simulated {endpoint} at 90 days; 95% Wilson interval {interval}. Invented outcomes; no drug-specific efficacy or causal conclusion.'
        execution = {
            'study_id': sid,
            'protocol_id': protocol['protocol_id'],
            'source_type': 'executed_sqlite_study',
            'executed_at': datetime.now(timezone.utc).isoformat(),
            'analysis_unit': 'patient',
            'cohort_n': n,
            'event_count': events,
            'rate': events / n if n else None,
            'wilson_95': interval,
            'hypothesis_verdict': verdict,
            'citable': adequate,
            'evidence_passage': passage,
            'clinical_validity': False,
            'protocol': protocol,
        }
        execution = agent.api._save_result(execution)
        studies.append(
            {
                'question': question,
                'field': 'therapy.rationale',
                'status': 'executed',
                'origin': 'prespecified_baseline_not_llm',
                'association_verdict': verdict,
                'evidence_passage': passage,
                'sqlite_execution': execution,
            }
        )
    return studies


def execute_comparative_audits(agent, peers, case):
    """Two frozen endpoints; randomized benchmark exposures, patient-level SQL analysis."""
    from .scientific_method import _study_rows
    from .study_design_contract import association_verdict

    protocols = {
        json.dumps(r['study_observations']['treatment_protocol'], sort_keys=True)
        for r in peers
        if r.get('study_observations', {}).get('treatment_protocol')
    }
    if len(protocols) != 1:
        return []
    treatment_protocol = json.loads(next(iter(protocols)))
    studies = []
    for endpoint, direction in [('response_observed', 'higher'), ('toxicity_observed', 'lower')]:
        question = f"At day 90, is {endpoint} {direction} for simulated {treatment_protocol['arm_A']} versus {treatment_protocol['arm_B']}?"
        hypothesis = {'id': 'randomized-' + endpoint, 'field': 'therapy.rationale', 'question': question}
        rows, _ = _study_rows(peers, hypothesis, case)
        protocol = {
            'protocol_id': treatment_protocol['id'] + '-' + endpoint,
            'dataset_hash': hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
            'question': question,
            'treatment_protocol': treatment_protocol,
            'execution': {
                'exposure': 'treatment_exposed',
                'outcome': endpoint,
                'analysis': 'descriptive_binary',
                'followup_days': 90,
            },
            'equivalence': {'margin': 0.10, 'alpha': 0.05},
            'origin': 'prespecified_synthetic_benchmark',
            'multiple_testing': 'Two exploratory endpoints; no confirmatory claim',
        }
        sid = agent.api.create_study(protocol)
        agent.api.add_records(sid, rows)
        execution = agent.api.execute_field_study(sid, agent.config.min_cell_size)
        studies.append(
            {
                'question': question,
                'field': 'therapy.rationale',
                'status': 'executed' if execution.get('executed_at') else 'blocked',
                'origin': 'prespecified_synthetic_benchmark',
                'treatment_protocol': treatment_protocol,
                'association_verdict': association_verdict(execution, direction),
                'evidence_passage': execution.get('evidence_passage'),
                'sqlite_execution': execution,
            }
        )
    return studies
