"""Import reviewed scalar errors without mixing study and structure outcomes."""

import math
from .calibration_store import import_reviews

SCORES = {
    'study': (
        'absolute_error_in_prespecified_study_effect',
        'Study effect units must match the frozen estimand.',
    ),
    'structure': (
        'absolute_error_in_prespecified_structure_metric',
        'Structure metric units and alignment must match the frozen protocol.',
    ),
}


def ingest_outcomes(path, domain, outcomes, *, calibration_ids, forbidden_ids):
    if domain not in SCORES:
        raise ValueError('Unknown domain')
    reviews = []
    for x in outcomes:
        required = ('id', 'patient_id', 'prediction', 'observed', 'source', 'protocol_id', 'reviewer_id')
        if any(x.get(k) is None or x.get(k) == '' for k in required):
            raise ValueError('Review missing provenance or values')
        if x.get('reviewed') is not True:
            raise ValueError('Independent review required')
        a, b = x['prediction'], x['observed']
        if any(
            isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in (a, b)
        ):
            raise ValueError('Prediction and observation must be finite numbers')
        reviews.append(
            {
                'id': x['id'],
                'patient_id': x['patient_id'],
                'score': abs(a - b),
                'source': x['source'],
                'score_definition': SCORES[domain][0] + ':' + str(x['protocol_id']),
                'independent_review': True,
                'label_source': 'independent_ground_truth',
                'prediction': a,
                'observed': b,
                'reviewer_id': x['reviewer_id'],
            }
        )
    return import_reviews(
        path, domain, reviews, allowed_calibration_ids=calibration_ids, forbidden_ids=forbidden_ids
    )
