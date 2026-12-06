import hashlib
import json


def plan_pending_folds(fold_index, variants, model_version):
    total = len(variants)
    completed = 0
    pending = []

    for variant in variants:
        cache_key = hashlib.sha256(
            json.dumps(
                {
                    'assembly': variant['assembly'],
                    'chromosome': variant['chromosome'],
                    'position': variant['position'],
                    'ref': variant['ref'],
                    'alt': variant['alt'],
                    'gene': variant['gene'],
                    'transcript_id': variant['transcript_id'],
                    'reference_protein': variant['reference_protein'],
                    'model_version': model_version
                },
                sort_keys=True,
                separators=(',', ':')
            ).encode('utf-8')
        ).hexdigest()

        if fold_index.get(cache_key) == 'completed':
            completed += 1
        else:
            pending_variant = variant.copy()
            pending_variant['cache_key'] = cache_key
            pending.append(pending_variant)

    return {
        'total': total,
        'completed': completed,
        'pending': pending
    }
