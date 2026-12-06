"""Conservative source reconciliation, not a clinical correctness certificate."""

from copy import deepcopy
import json
import math
import re
from onkorag.fhir.profiles import LOINC


def name(r):
    c = r.get('code', {})
    return c.get('text') or ' '.join(x.get('code', '') for x in c.get('coding', []))


def value(r):
    if 'valueCodeableConcept' in r:
        c = r['valueCodeableConcept']
        return c.get('text') or next((x['code'] for x in c.get('coding', []) if 'code' in x), None)
    if 'valueQuantity' in r:
        return r['valueQuantity'].get('value')
    return next((v for k, v in r.items() if k.startswith('value')), None)


def semantic(r):
    n = name(r).lower()
    if re.search(r'^(ajcc|uicc).*stage|^stage$', n):
        return 'stage'
    for axis in 'tnm':
        if re.search(r'(?:pathologic|clinical|tnm)[ _-]*' + axis + r'$', n):
            return 'tnm_' + axis
    if re.search(r'her2|erbb2', n) and not re.search(r'score|copy|ratio|abundance', n):
        # IHC equivocal and FISH negative are compatible results from different assays.
        return 'HER2_ISH' if re.search(r'fish|ish', n) else 'HER2_IHC' if 'ihc' in n else 'HER2_unspecified'
    if re.search(r'er_status|ihc_er$|estrogen.receptor', n):
        return 'ER'
    if re.search(r'pr_status|ihc_pr$|progesterone.receptor', n):
        return 'PR'
    return None


def resampled(r):
    return any(t.get('code') == 'synthetic-cohort-resampled' for t in r.get('meta', {}).get('tag', []))


def normalized_tnm(bundle):
    buckets = {a: [] for a in 'tnm'}
    for e in bundle.get('entry', []):
        r = e.get('resource', {})
        if r.get('resourceType') != 'Observation' or r.get('status') == 'entered-in-error':
            continue
        for item in [r] + r.get('component', []):
            key = semantic(item)
            for a in 'tnm':
                codes = {c.get('code') for c in item.get('code', {}).get('coding', [])}
                if key == 'tnm_' + a or codes & {LOINC['p' + a.upper()], LOINC['c' + a.upper()]}:
                    raw = str(value(item) or '').strip()
                    match = re.fullmatch(
                        r'(?:[cpyra]{0,2})?(' + a + r'(?:[0-4Xx]|is)[A-Za-z0-9()+ -]*)', raw, re.I
                    )
                    if match:
                        buckets[a].append(match[1][0].upper() + match[1][1:])
    return {a: vs[0] if len(vs := list(dict.fromkeys(buckets[a]))) == 1 else None for a in 'tnm'}


def repair(bundle):
    out = deepcopy(bundle)
    removed = []
    issues = []
    entries = out.get('entry', [])
    discard = set()
    groups = {}
    for i, e in enumerate(entries):
        r = e['resource']
        if r.get('resourceType') != 'Observation':
            continue
        key = semantic(r)
        if key and value(r) is not None:
            groups.setdefault(key, []).append(i)
    for key, indexes in groups.items():
        primary = [i for i in indexes if not resampled(entries[i]['resource'])]
        primary_values = {str(value(entries[i]['resource'])).strip().casefold() for i in primary}
        if len(primary_values) == 1:
            for i in indexes:
                if (
                    i not in primary
                    and str(value(entries[i]['resource'])).strip().casefold() not in primary_values
                ):
                    discard.add(i)
                    issues.append(
                        {
                            'rule': 'resampled_conflict',
                            'field': key,
                            'resource': entries[i]['resource'].get('id'),
                            'resolution': 'prefer original case finding over resampled donor finding',
                        }
                    )
        elif len({str(value(entries[i]['resource'])).strip().casefold() for i in indexes}) > 1:
            # Distinct dated clinical stages can legitimately represent distinct assessments.
            if len({entries[i]['resource'].get('effectiveDateTime') for i in indexes}) == 1:
                discard.update(indexes)
                issues.append(
                    {'rule': 'ambiguous_conflict', 'field': key, 'resolution': 'quarantined; value unknown'}
                )

    # Replace untagged molecular baseline duplicates with the current measurement.
    def molecular_key(r):
        components = [
            c
            for c in r.get('component', [])
            if not any(x.get('code') == LOINC['vaf'] for x in c.get('code', {}).get('coding', []))
        ]
        return json.dumps([r.get('code'), components], sort_keys=True)

    def tagged(r):
        return any(e.get('url', '').endswith('synthetic-timepoint-percent') for e in r.get('extension', []))

    current = {
        molecular_key(e['resource'])
        for e in entries
        if e['resource'].get('resourceType') == 'Observation' and tagged(e['resource'])
    }
    for i, e in enumerate(entries):
        r = e['resource']
        if r.get('resourceType') != 'Observation':
            continue
        if not tagged(r) and molecular_key(r) in current:
            discard.add(i)
            issues.append({'rule': 'baseline_duplicate', 'resource': r.get('id')})
        n = name(r).lower()
        v = value(r)
        q = r.get('valueQuantity', {})
        unit = str(q.get('code') or q.get('unit') or '').lower()
        if (
            n == 'age_at_diagnosis'
            and 'Source GDC' in str(r.get('note', []))
            and unit not in {'a', 'years', 'year'}
        ):
            try:
                days = float(v)
                if math.isfinite(days) and 0 <= days / 365.25 <= 100:
                    for k in list(r):
                        if k.startswith('value'):
                            del r[k]
                    r['valueQuantity'] = {
                        'value': round(days / 365.25, 4),
                        'unit': 'years',
                        'system': 'http://unitsofmeasure.org',
                        'code': 'a',
                    }
                    issues.append(
                        {
                            'rule': 'gdc_age_days_to_years',
                            'resource': r.get('id'),
                            'original_days': days,
                            'resolution': 'converted using documented GDC age_at_diagnosis unit',
                        }
                    )
                    v = r['valueQuantity']['value']
            except (ValueError, TypeError):
                pass
        bounds = None
        scale = 1
        if re.search(r'(^|[_ ])age($|[_ ])', n):
            bounds = (0, 100)
        elif 'ecog' in n:
            bounds = (0, 5)
        elif 'height' in n or '8302-2' in n:
            if unit in {'cm', 'm'}:
                bounds = (30, 250)
                scale = 100 if unit == 'm' else 1
        elif 'weight' in n or '29463-7' in n:
            if unit in {'kg', 'g'}:
                bounds = (1, 350)
                scale = 0.001 if unit == 'g' else 1
        if bounds and v is not None:
            try:
                valid = math.isfinite(float(v)) and bounds[0] <= float(v) * scale <= bounds[1]
            except (ValueError, TypeError):
                valid = False
            if not valid:
                discard.add(i)
                issues.append(
                    {
                        'rule': 'numeric_bounds',
                        'resource': r.get('id'),
                        'bounds': bounds,
                        'resolution': 'quarantined, no invented replacement',
                    }
                )
        for c in r.get('component', []):
            if any(x.get('code') == LOINC['vaf'] for x in c.get('code', {}).get('coding', [])):
                try:
                    vaf = float(value(c))
                    valid = math.isfinite(vaf) and 0 <= vaf <= 1
                except (ValueError, TypeError):
                    valid = False
                    vaf = None
                if not valid:
                    discard.add(i)
                    issues.append({'rule': 'invalid_vaf', 'resource': r.get('id')})
                elif vaf > 0.8:
                    issues.append(
                        {
                            'rule': 'high_vaf_review',
                            'resource': r.get('id'),
                            'resolution': 'retained; purity/copy-number context missing',
                        }
                    )
    out['entry'] = [e for i, e in enumerate(entries) if i not in discard]
    removed = [entries[i]['resource'] for i in sorted(discard)]
    return out, {
        'issues': issues,
        'quarantined_resources': removed,
        'tnm': normalized_tnm(out),
        'scope': 'source reconciliation and bounded checks; not validation of natural history or treatment efficacy',
    }
