"""Conservative provisional ranking of complete regimens from verified comparisons.

Input comparisons must come from verified_decision, never model-authored scores.
Unknown comparisons are not ties or evidence of equivalence. No efficacy claim.
"""

from copy import deepcopy

VERSION = 'provisional-regimen-ranking-v1'


def rank_regimens(options, comparisons):
    ids = sorted(o['id'] for o in options)
    records = {}
    for c in comparisons:
        a, b = c['pair']
        if a not in ids or b not in ids or a == b:
            continue
        records.setdefault(tuple(sorted((a, b))), []).append(c)
    edges = set()
    conflicts = []
    for key, items in records.items():
        directions = set()
        for c in items:
            a, b = c['pair']
            d = c['decision']
            choice = d.get('decision')
            if d.get('prior_sensitive'):
                directions.add(None)
            elif choice == 'provisional_prefer_exposed':
                directions.add((a, b))
            elif choice == 'provisional_prefer_comparator':
                directions.add((b, a))
            else:
                directions.add(None)
        if len(directions) == 1 and None not in directions:
            edges.update(directions)
        elif len(directions) > 1:
            conflicts.append(list(key))
    # Only assign an ordinal position when it dominates EVERY remaining option
    # directly. Do not infer missing comparisons through a transitive chain.
    remaining = set(ids)
    ranks = {}
    position = 1
    while len(remaining) > 1:
        winners = [a for a in remaining if all((a, b) in edges for b in remaining if b != a)]
        if len(winners) != 1:
            break
        winner = winners[0]
        ranks[winner] = position
        position += 1
        remaining.remove(winner)
    if len(remaining) == 1 and ranks:
        ranks[next(iter(remaining))] = position
        remaining.clear()
    rows = []
    for rid in ids:
        rows.append(
            {
                'regimen_id': rid,
                'provisional_rank': ranks.get(rid),
                'eligibility': 'subtype_setting_compatible_full_review_pending',
                'toxicity': {
                    'status': 'not_evaluated',
                    'reason': 'Verified comparisons measure response only; no comparable toxicity estimate supplied.',
                },
                'status': 'provisional_response_rank' if rid in ranks else 'insufficient_evidence_to_rank',
                'favored_over': sorted(b for a, b in edges if a == rid),
                'disfavored_against': sorted(a for a, b in edges if b == rid),
                'comparisons': [deepcopy(c) for c in comparisons if rid in c['pair']],
            }
        )
    priority = review_priority(ids, comparisons, conflicts)
    for row in rows:
        row.update(priority['options'][row['regimen_id']])
    rows.sort(key=lambda r: (r['provisional_rank'] is None, r['provisional_rank'] or 0, r['regimen_id']))
    return {
        'version': VERSION,
        'status': 'provisional_response_ranking' if ranks else 'insufficient_evidence_to_rank',
        'review_priority': priority,
        'scope': 'Response-only exploratory ordering, not an overall benefit-risk or prescribing ranking.',
        'overall_benefit_risk_status': 'withheld_pending_eligibility_and_toxicity',
        'statistically_conclusive': False,
        'conformal_coverage': None,
        'unranked_are_not_equivalent': True,
        'conflicting_comparisons': conflicts,
        'unranked_regimens': sorted(remaining),
        'options': rows,
    }


def summary(ranking):
    ranked = [
        f"{r['provisional_rank']}. {r['regimen_id']}"
        for r in ranking['options']
        if r['provisional_rank'] is not None
    ]
    text = (
        'Provisional response ranking: ' + '; '.join(ranked) + '.'
        if ranked
        else 'Insufficient evidence to rank these regimens; no unique winner is asserted.'
    )
    if ranked and ranking['unranked_regimens']:
        text += (
            ' Unranked: '
            + ', '.join(ranking['unranked_regimens'])
            + '; evidence does not establish a tie or equivalence.'
        )
    return (
        text
        + ' Overall benefit-risk ranking withheld: full eligibility review and comparative toxicity evidence are missing. This ordering is exploratory, not statistically conclusive or conformally calibrated.'
    )


def review_priority(ids, comparisons, conflicts=()):
    """Descriptive posterior ordering; never turn an inconclusive study conclusive.

    Require the same complete comparison graph for all options. Deduplicate study
    IDs; ignore prior-sensitive or non-demo inputs. Ties within 0.01 share a tier.
    """
    import math

    pairs = {}
    for c in comparisons:
        a, b = c['pair']
        d = c['decision']
        p = d.get('posterior', {}).get('p_exposed_higher')
        if a == b or a not in ids or b not in ids or d.get('prior_sensitive'):
            continue
        if d.get('policy', {}).get('scope') != 'synthetic_demo_only':
            continue
        if not isinstance(p, (int, float)) or not math.isfinite(p) or not 0 <= p <= 1:
            continue
        key = tuple(sorted((a, b)))
        v = p if a == key[0] else 1 - p
        pairs.setdefault(key, {})[c.get('study_id') or str((a, b, v))] = v
    full = not conflicts and len(ids) > 1 and len(pairs) == len(ids) * (len(ids) - 1) // 2
    scores = {i: [] for i in ids}
    if full:
        for (a, b), values in pairs.items():
            v = sum(values.values()) / len(values)
            scores[a].append(v)
            scores[b].append(1 - v)
    means = {i: sum(v) / len(v) if v else None for i, v in scores.items()}
    ordered = sorted(ids, key=lambda i: (-(means[i] or 0), i))
    rows = {}
    tier = 0
    anchor = None
    for i in ordered:
        score = means[i]
        if score is not None:
            if anchor is None or anchor - score > 0.01:
                tier += 1
                anchor = score
        rank = tier if full else None
        rows[i] = {
            'choice_rank': rank,
            'choice_role': ('provisional_first_choice' if rank == 1 else 'fallback') if rank else 'unranked',
            'review_score': score,
            'choice_reason': 'Mean posterior pairwise response score across all alternatives; synthetic exploratory priority, not a clinical superiority conclusion.'
            if full
            else 'Complete, consistent, prior-stable synthetic comparisons are unavailable; no first choice assigned.',
            'study_ids': sorted(
                {c.get('study_id', '') for c in comparisons if i in c['pair'] and c.get('study_id')}
            ),
        }
    return {
        'version': 'demo-review-priority-v1',
        'status': 'ranked_for_review' if full else 'unranked',
        'scope': 'Synthetic demo review order only. Full eligibility and comparative toxicity remain unassessed.',
        'tie_tolerance': 0.01,
        'options': rows,
    }
