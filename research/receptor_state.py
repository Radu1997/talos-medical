"""Auditable breast receptor normalization; no imputation from treatment or outcomes."""

import re
from datetime import datetime, timezone

VERSION = 'breast-receptors-v2'
SOURCES = [
    'https://documents.cap.org/documents/her2_breast_update_sor_2023.pdf',
    'https://ascopubs.org/doi/10.1200/JCO.19.02309',
]


def _date(value):
    try:
        d = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d
    except (TypeError, ValueError):
        return None


def _texts(concept):
    return [str(concept.get('text', ''))] + [
        str(c.get(k, '')) for c in concept.get('coding', []) for k in ('code', 'display')
    ]


def marker_kind(code):
    text = ' '.join(_texts(code)).upper()
    text = re.sub(r'[^A-Z0-9]+', '_', text).strip('_')
    if re.search(r'HER_?2|ERBB2', text):
        if re.search(r'RATIO|COPY|MUTATION|VARIANT|MRNA|RNA', text):
            return None
        if re.search(r'FISH|(?:^|_)ISH(?:_|$)|AMPLIFICATION_STATUS', text):
            return 'HER2_ISH'
        # Do not interpret gene expression, copy-number, variants or ratios as IHC.
        if re.search(r'RATIO|COPY|MUTATION|VARIANT|MRNA|RNA|EXPRESSION', text):
            return None
        if 'SCORE' in text or 'IHC' in text or text in {'HER2', 'HER_2', 'HER2_STATUS'}:
            return 'HER2_IHC'
    if re.search(r'(?:^|_)(?:ER|ER_STATUS|IHC_ER)(?:_|$)|ESTROGEN_RECEPTOR|OESTROGEN_RECEPTOR', text):
        return 'ER_PERCENT' if re.search(r'PERCENT|PCT|PERCENTAGE', text) else 'ER'
    if re.search(r'(?:^|_)(?:PR|PR_STATUS|IHC_PR)(?:_|$)|PROGESTERONE_RECEPTOR', text):
        return 'PR_PERCENT' if re.search(r'PERCENT|PCT|PERCENTAGE', text) else 'PR'
    return None


def _value(obj):
    if 'valueCodeableConcept' in obj:
        values = [v.strip() for v in _texts(obj['valueCodeableConcept']) if v.strip()]
        unique = list(dict.fromkeys(v.casefold() for v in values))
        return ' '.join(unique), ''
    if 'valueQuantity' in obj:
        q = obj['valueQuantity']
        return str(q.get('value', '')), q.get('code', q.get('unit', ''))
    return str(
        next((obj[k] for k in ('valueString', 'valueCode', 'valueInteger', 'valueDecimal') if k in obj), '')
    ), ''


def _interpret(kind, value, unit):
    text = value.strip().lower()
    if re.search(r'not (?:tested|available|performed)|unknown|indeterminate|pending', text):
        return 'unknown'
    if re.search(r'not (?:positive|negative)', text):
        return 'unknown'
    pos = bool(re.search(r'(?<![a-z])positive(?![a-z])|(?<![a-z])amplified(?![a-z])', text))
    neg = bool(re.search(r'(?<![a-z])negative(?![a-z])|non[- ]?amplified|not amplified', text))
    if re.search(r'non[- ]?amplified|not amplified', text):
        pos = False
    # Only an IHC assay can interpret 0/1+/2+/3+; percentages are not scores.
    score = re.fullmatch(r'([0-3])(?:[.]0)?[+]?', text) if kind == 'HER2_IHC' and unit != '%' else None
    if score:
        n = int(score[1])
        return {0: 'negative', 1: 'negative', 2: 'equivocal', 3: 'positive'}[n]
    if kind.endswith('_PERCENT') or (kind in {'ER', 'PR'} and unit == '%'):
        try:
            n = float(text.rstrip('%').strip())
        except ValueError:
            return 'unknown'
        return ('positive' if n >= 1 else 'negative') if 0 <= n <= 100 else 'invalid'
    if pos and neg:
        return 'conflicting'
    if pos:
        return 'positive'
    if neg:
        return 'negative'
    if 'equivocal' in text or 'borderline' in text:
        return 'equivocal'
    return 'unknown'


def assess(bundle):
    asof = _date(bundle.get('timestamp'))
    observations = []
    excluded = []
    for i, entry in enumerate(bundle.get('entry', [])):
        o = entry.get('resource', {})
        if o.get('resourceType') != 'Observation':
            continue
        for component, obj in [(None, o)] + list(enumerate(o.get('component', []))):
            kind = marker_kind(obj.get('code', {}))
            if not kind:
                continue
            source = entry.get('fullUrl') or 'Observation/' + str(o.get('id', i))
            if component is not None:
                source += '#component-' + str(component)
            effective = (
                o.get('effectiveDateTime')
                or o.get('effectivePeriod', {}).get('end')
                or o.get('effectivePeriod', {}).get('start')
            )
            issued = o.get('issued')
            date = _date(effective)
            reason = None
            if o.get('status') in {'entered-in-error', 'cancelled', 'preliminary', 'registered'}:
                reason = 'unfinalized_or_invalid'
            elif asof and any(d and d > asof for d in (date, _date(issued))):
                reason = 'future_observation'
            elif obj.get('dataAbsentReason'):
                reason = 'explicitly_absent'
            value, unit = _value(obj)
            specimen = o.get('specimen', {}).get('reference')
            public_source = next(
                (
                    e.get('valueUri') or e.get('valueUrl')
                    for e in o.get('extension', [])
                    if e.get('url', '').endswith('/public-source')
                ),
                None,
            )
            record = {
                'kind': kind,
                'value': value,
                'unit': unit,
                'status': _interpret(kind, value, unit),
                'source': source,
                'date': effective,
                'issued': issued,
                'specimen': specimen,
                'public_source': public_source,
                'timing_known': bool(date),
                'specimen_known': bool(specimen),
                'code': obj.get('code', {}),
                'low_positive': bool(
                    kind == 'ER_PERCENT'
                    and re.fullmatch(r'\d+(?:[.]\d+)?', value)
                    and 1 <= float(value) <= 10
                ),
            }
            if reason:
                excluded.append({**record, 'reason': reason})
            else:
                observations.append(record)
    # A newer result only supersedes an older result of the same assay on the same explicit specimen.
    retained = []
    for r in observations:
        newer = [
            s
            for s in observations
            if r['specimen']
            and s['specimen'] == r['specimen']
            and s['kind'] == r['kind']
            and _date(s['date'])
            and _date(r['date'])
            and _date(s['date']) > _date(r['date'])
        ]
        if newer:
            excluded.append({**r, 'reason': 'superseded_same_specimen_assay'})
        else:
            retained.append(r)

    def combine(rows):
        states = {r['status'] for r in rows}
        definite = states & {'positive', 'negative'}
        if 'conflicting' in states or len(definite) > 1:
            return 'conflicting'
        if 'invalid' in states:
            return 'unknown'
        if definite:
            return next(iter(definite))
        return 'equivocal' if 'equivocal' in states else 'unknown'

    er = combine([r for r in retained if r['kind'].startswith('ER')])
    pr = combine([r for r in retained if r['kind'].startswith('PR')])
    her_rows = [r for r in retained if r['kind'].startswith('HER2')]
    her2 = combine(her_rows)
    equivocal = [r for r in her_rows if r['status'] == 'equivocal']
    # An equivocal IHC requires a linked final ISH interpretation. No raw ISH ratio threshold.
    if equivocal and her2 in {'positive', 'negative'}:
        for e in equivocal:
            linked = [
                r
                for r in her_rows
                if r['kind'] == 'HER2_ISH'
                and r['status'] in {'positive', 'negative'}
                and (
                    (e['specimen'] and r['specimen'] == e['specimen'])
                    or (e['public_source'] and r['public_source'] == e['public_source'])
                )
            ]
            if not linked:
                her2 = 'unknown'
                break
    stratum = (
        'S3'
        if her2 == 'positive'
        else 'S1'
        if her2 == 'negative' and er == 'positive'
        else 'S2'
        if her2 == 'negative' and er == 'negative'
        else 'unclassified'
    )
    gaps = []
    if her2 not in {'positive', 'negative'}:
        gaps.append(
            {
                'marker': 'HER2',
                'status': her2,
                'question': 'What is the final HER2 IHC result and, if equivocal, the linked ISH interpretation, specimen and result date?',
            }
        )
    if her2 != 'positive' and er not in {'positive', 'negative'}:
        gaps.append(
            {
                'marker': 'ER',
                'status': er,
                'question': 'What is the ER IHC status or percentage of positive tumor nuclei, specimen and result date?',
            }
        )
    return {
        'version': VERSION,
        'stratum': stratum,
        'ER': er,
        'PR': pr,
        'HER2': her2,
        'gaps': gaps,
        'observations': retained,
        'excluded': excluded,
        'sources': SOURCES,
        'limitations': sorted(
            {
                x
                for r in retained
                for x in (['undated_result'] if not r['timing_known'] else [])
                + (['unlinked_specimen'] if not r['specimen_known'] else [])
            }
        ),
        'scope': 'Recorded receptor interpretation; undated observations are snapshot facts, not verified pre-treatment eligibility.',
    }


def normalized_facts(facts, report):
    result = dict(facts)
    result['receptor_assessment'] = report
    biomarkers = {k: v for k, v in facts.get('biomarkers', {}).items() if not marker_kind({'text': k})}
    biomarkers.update({k: report[k] for k in ('ER', 'PR', 'HER2')})
    result['biomarkers'] = biomarkers
    return result
