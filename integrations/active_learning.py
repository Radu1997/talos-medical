'''Uncertainty- and diversity-aware batch selection for active learning.'''
import math


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _validate_candidate(candidate):
    if not isinstance(candidate, dict):
        raise ValueError('candidate must be a dict')
    candidate_id = candidate.get('id')
    if not isinstance(candidate_id, str):
        raise ValueError('id must be a string')
    if candidate_id == '' or candidate_id.strip() != candidate_id:
        raise ValueError('id must be a clean non-empty string')
    score = candidate.get('score')
    if not _is_number(score):
        raise ValueError('score must be a finite int or float')
    uncertainty = candidate.get('uncertainty')
    if not _is_number(uncertainty) or uncertainty < 0:
        raise ValueError('uncertainty must be a finite non-negative int or float')
    features = candidate.get('features')
    if not isinstance(features, list) or len(features) == 0:
        raise ValueError('features must be a non-empty list of finite numbers')
    for feature in features:
        if not _is_number(feature):
            raise ValueError('features must contain only finite numbers')


def _score_key(candidate):
    return candidate['score']


def _euclidean(features_a, features_b):
    total = 0.0
    limit = min(len(features_a), len(features_b))
    for index in range(limit):
        diff = features_a[index] - features_b[index]
        total += diff * diff
    return math.sqrt(total)


def _minimum_distance(candidate, selected_candidates):
    best = None
    features_a = candidate['features']
    for selected in selected_candidates:
        distance = _euclidean(features_a, selected['features'])
        if best is None or distance < best:
            best = distance
    return best


def select_batch(candidates, batch_size, explore_ratio=0.3):
    if not isinstance(candidates, list) or len(candidates) == 0:
        raise ValueError('candidates must be a non-empty list')
    for candidate in candidates:
        _validate_candidate(candidate)

    if (not isinstance(batch_size, int)) or isinstance(batch_size, bool) or batch_size <= 0 or batch_size > len(candidates):
        raise ValueError('batch_size must be a positive int and at most len(candidates)')

    if not _is_number(explore_ratio) or explore_ratio < 0 or explore_ratio > 1:
        raise ValueError('explore_ratio must be a finite number in [0, 1]')

    exploit_count = int(batch_size * (1.0 - explore_ratio))
    sorted_candidates = sorted(candidates, key=_score_key, reverse=True)
    selected_candidates = list(sorted_candidates[:exploit_count])
    selected = list(selected_candidates)
    selected_ids = [candidate['id'] for candidate in selected]
    remaining = list(sorted_candidates[exploit_count:])

    while len(selected) < batch_size:
        best_candidate = None
        best_rank = None
        for candidate in remaining:
            if len(selected) == 0:
                rank_value = candidate['uncertainty']
            else:
                min_distance = _minimum_distance(candidate, selected)
                rank_value = candidate['uncertainty'] + min_distance
            if best_candidate is None:
                best_candidate = candidate
                best_rank = rank_value
            elif rank_value > best_rank or (rank_value == best_rank and candidate['id'] < best_candidate['id']):
                best_candidate = candidate
                best_rank = rank_value

        selected.append(best_candidate)
        selected_ids.append(best_candidate['id'])
        remaining = [candidate for candidate in remaining if candidate is not best_candidate]

    return selected_ids
