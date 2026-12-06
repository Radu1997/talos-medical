"""Conservative biomarker matching at an index date; no outcomes or future data."""

from datetime import date


def _date(value):
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def _latest(rows, cutoff):
    result = {}
    codes = set()
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('code'), str) or not row['code']:
            continue
        code = row['code']
        codes.add(code)
        d = _date(row.get('date'))
        if d is None or d > cutoff:
            continue
        old = result.get(code)
        if old is None or d > old[0]:
            result[code] = (d, row.get('value'), False)
        elif d == old[0] and row.get('value') != old[1]:
            result[code] = (d, old[1], True)
    return result, codes


def match_longitudinal(target, peer, cutoff):
    end = _date(cutoff)
    if end is None:
        raise ValueError('cutoff must be an ISO date')
    left, lc = _latest(target, end)
    right, rc = _latest(peer, end)
    out = {'matches': [], 'mismatches': [], 'unknown': []}
    for code in sorted(lc | rc):
        a = left.get(code)
        b = right.get(code)
        if a is None or b is None or a[1] is None or b[1] is None or a[2] or b[2]:
            out['unknown'].append(code)
        elif a[1] == b[1]:
            out['matches'].append(code)
        else:
            out['mismatches'].append(code)
    return out
