"""Preflight requirements for patient-first treatment/outcome training."""
import math
import re


def check_pair(row):
    resources = [e.get('resource', {}) for e in row['bundle'].get('entry', [])]
    dna = any(r.get('resourceType') == 'MolecularSequence' and
              re.fullmatch('[ACGTN]+', r.get('observedSeq', '').upper() or '-')
              for r in resources)
    medications = [r for r in row['careplan'].get('contained', [])
                   if r.get('resourceType') == 'MedicationRequest']
    treatment = any(r.get('medicationCodeableConcept', {}).get('text') or
                    r.get('medicationCodeableConcept', {}).get('coding') for r in medications)
    # Versioned outcome contract, not a number mined from prose or an article title.
    outcome = row.get('survival_outcome', {})
    months, event = outcome.get('followup_months'), outcome.get('death_event')
    survival = (isinstance(months, (int,float)) and not isinstance(months,bool) and
                math.isfinite(months) and months >= 0 and type(event) is bool and
                bool(outcome.get('time_origin')) and bool(outcome.get('source')) and
                outcome.get('kind') in {'observed', 'simulated'})
    return {'dna_sequence': bool(dna), 'named_treatment_target': bool(treatment),
            'survival_outcome': bool(survival), 'ready': bool(dna and treatment and survival)}


def require_ready(rows):
    missing = [r.get('case_id', r.get('provenance', {}).get('case_id', '?'))
               for r in rows if not check_pair(r)['ready']]
    if missing:
        raise ValueError(f'Training prerequisite failed: {len(missing)} cases lack DNA, named treatment target, or sourced survival outcome. Run scripts.prepare_patient_first_cohort for the per-case report.')
