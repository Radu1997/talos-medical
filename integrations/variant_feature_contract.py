def encode_variant_features(rows):
    if not isinstance(rows, list) or len(rows) == 0:
        raise ValueError('rows must be a nonempty list')
    feature_ids = []
    feature_columns = {}
    seen_keys = set()
    sparse_values = []
    evidence_counts = {
        'verified': 0,
        'unresolved': 0,
        'synthetic': 0,
        'unknown': 0,
    }
    allowed_evidence = ('verified', 'unresolved', 'synthetic', 'unknown')
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('each row must be a dict')
        feature_id = row.get('feature_id')
        if not isinstance(feature_id, str) or len(feature_id) == 0:
            raise ValueError('feature_id must be a nonempty string')
        patient_index = row.get('patient_index')
        if isinstance(patient_index, bool) or not isinstance(patient_index, int) or patient_index < 0:
            raise ValueError('patient_index must be a nonnegative integer')
        timestamp_index = row.get('timestamp_index')
        if isinstance(timestamp_index, bool) or not isinstance(timestamp_index, int) or timestamp_index < 0:
            raise ValueError('timestamp_index must be a nonnegative integer')
        present = row.get('present')
        if not isinstance(present, bool):
            raise ValueError('present must be a bool')
        evidence = row.get('evidence')
        if not isinstance(evidence, str) or evidence not in allowed_evidence:
            raise ValueError('evidence must be one of verified, unresolved, synthetic, unknown')
        key = (feature_id, patient_index, timestamp_index)
        if key in seen_keys:
            raise ValueError('duplicate (feature_id, patient_index, timestamp_index)')
        seen_keys.add(key)
        if feature_id not in feature_columns:
            feature_columns[feature_id] = len(feature_ids)
            feature_ids.append(feature_id)
        column = feature_columns[feature_id]
        sparse_values.append([patient_index, timestamp_index, column, 1 if present else 0])
        evidence_counts[evidence] = evidence_counts[evidence] + 1
    unknown_evidence_retained = evidence_counts['unresolved'] > 0 or evidence_counts['unknown'] > 0
    return {
        'feature_ids': feature_ids,
        'occurrence_count': len(sparse_values),
        'sparse_values': sparse_values,
        'evidence_counts': evidence_counts,
        'unknown_evidence_retained': unknown_evidence_retained,
        'clinical_significance_inferred': False,
    }
