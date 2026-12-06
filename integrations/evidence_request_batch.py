def batch_requests(rows):
    if not isinstance(rows, list):
        raise ValueError('input must be a list')
    required = ['request_hash', 'stage', 'assembly', 'occurrences', 'evidence_available', 'identity_verified', 'release_verified', 'sequence_verified']
    stages = ['variant_annotation', 'protein_sequence', 'cds_release', 'indel_consequence']
    assemblies = ['GRCh37', 'GRCh38']
    hexdigits = '0123456789abcdef'
    order = []
    merged = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('row must be a dict')
        keys = list(row.keys())
        if len(keys) != len(required):
            raise ValueError('row has wrong number of fields')
        for field in required:
            if field not in row:
                raise ValueError('row missing field')
        for field in keys:
            if field not in required:
                raise ValueError('row has extra field')
        request_hash = row['request_hash']
        if not isinstance(request_hash, str):
            raise ValueError('request_hash must be a string')
        if len(request_hash) != 64:
            raise ValueError('request_hash must be 64 characters')
        for ch in request_hash:
            if ch not in hexdigits:
                raise ValueError('request_hash must be lowercase hex')
        stage = row['stage']
        if not isinstance(stage, str) or stage not in stages:
            raise ValueError('invalid stage')
        assembly = row['assembly']
        if not isinstance(assembly, str) or assembly not in assemblies:
            raise ValueError('invalid assembly')
        occurrences = row['occurrences']
        if isinstance(occurrences, bool) or not isinstance(occurrences, int):
            raise ValueError('occurrences must be a positive integer')
        if occurrences <= 0:
            raise ValueError('occurrences must be positive')
        flags = []
        for field in ['evidence_available', 'identity_verified', 'release_verified', 'sequence_verified']:
            value = row[field]
            if not isinstance(value, bool):
                raise ValueError('evidence flags must be booleans')
            flags.append(value)
        identity = (stage, assembly, flags[0], flags[1], flags[2], flags[3])
        if request_hash in merged:
            existing = merged[request_hash]
            if existing['identity'] != identity:
                raise ValueError('conflicting request identity for hash')
            existing['occurrences'] = existing['occurrences'] + occurrences
        else:
            merged[request_hash] = {'identity': identity, 'occurrences': occurrences}
            order.append(request_hash)
    batches = []
    total_occurrences = 0
    complete_requests = 0
    missing_requests = 0
    for request_hash in order:
        entry = merged[request_hash]
        identity = entry['identity']
        occurrences = entry['occurrences']
        all_true = identity[2] and identity[3] and identity[4] and identity[5]
        if all_true:
            status = 'evidence_complete'
            complete_requests = complete_requests + 1
        else:
            status = 'missing_evidence'
            missing_requests = missing_requests + 1
        total_occurrences = total_occurrences + occurrences
        batches.append({
            'request_hash': request_hash,
            'stage': identity[0],
            'assembly': identity[1],
            'occurrences': occurrences,
            'status': status
        })
    return {
        'batches': batches,
        'unique_requests': len(order),
        'occurrences': total_occurrences,
        'complete_requests': complete_requests,
        'missing_requests': missing_requests,
        'external_requests': 0,
        'folds_submitted': 0,
        'patient_facts_modified': False
    }
