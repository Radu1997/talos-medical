"""Extract dose instructions rather than laboratory concentrations or tablet strengths."""

import re

AMOUNT = re.compile(
    r'(?<![\w.])(?P<value>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>mcg|micrograms?|mg|milligrams?|g|IU|international units?)(?P<basis>\s*/\s*(?:m\s*(?:2|Â²)|kg))?(?![a-zA-Z]|\s*/\s*(?:dL|L|mL))',
    re.I,
)


def quantity(text):
    found = AMOUNT.search(text)
    if not found:
        return None
    unit = found['unit'].lower()
    unit = {
        'microgram': 'ug',
        'micrograms': 'ug',
        'mcg': 'ug',
        'iu': '[IU]',
        'international unit': '[IU]',
        'international units': '[IU]',
        'milligram': 'mg',
        'milligrams': 'mg',
    }.get(unit, unit)
    basis = (found['basis'] or '').replace(' ', '').replace('Â²', '2')
    value = float(found['value'].replace(',', ''))
    if value <= 0:
        return None
    return {'value': value, 'unit': unit + basis, 'system': 'http://unitsofmeasure.org', 'code': unit + basis}


def dose_passages(text, profile=None, budget=2200):
    parts = re.split(r'(?<=[.!?])\s+|\n+', text)
    ranked = []
    for i, part in enumerate(parts):
        if not quantity(part):
            continue
        if re.search(r'fasting glucose|blood glucose|animal|pregnant rats|rabbits', part, re.I):
            continue
        schedule = bool(re.search(r'daily|weekly|every\s+\d+|once|twice|days?\s+\d|per day', part, re.I))
        admin = bool(
            re.search(
                r'oral|intraven|intramuscular|subcutaneous|infusion|administer|recommended dose|starting dose|give\b|take\b',
                part,
                re.I,
            )
        )
        if not (schedule and admin):
            continue
        score = 4 * bool(re.search(r'recommended dose|starting dose', part, re.I)) + 2 * bool(
            re.search(r'oral|intraven|intramuscular|subcutaneous', part, re.I)
        )
        score -= 4 * bool(re.search(r'reduce|interrupt|discontinue|impairment', part, re.I))
        ranked.append((-score, i, part))
    out = {}
    size = 0
    for _, i, part in sorted(ranked):
        if size + len(part) > budget:
            continue
        out['p' + str(i)] = part
        size += len(part)
    return out


ROUTES = [
    (r'\boral(?:ly)?\b', '26643006', 'Oral route'),
    (r'intravenous(?:ly)?|\bIV\b', '47625008', 'Intravenous route'),
    (r'intramuscular(?:ly)?', '78421000', 'Intramuscular route'),
    (r'subcutaneous(?:ly)?', '34206005', 'Subcutaneous route'),
]


def dosage(text):
    q = quantity(text)
    if not q:
        raise ValueError('Instruction lacks a drug dose quantity')
    result = {'text': text, 'doseAndRate': [{'doseQuantity': q}]}
    missing = {}
    for pattern, code, label in ROUTES:
        if re.search(pattern, text, re.I):
            result['route'] = {
                'coding': [{'system': 'http://snomed.info/sct', 'code': code, 'display': label}]
            }
            break
    if 'route' not in result:
        missing['route'] = 'No explicit route in the supporting instruction'
    repeat = {}
    interval = re.search(r'every\s+(\d+)\s*(hours?|days?|weeks?)', text, re.I)
    if interval:
        repeat = {
            'frequency': 1,
            'period': int(interval[1]),
            'periodUnit': {'h': 'h', 'd': 'd', 'w': 'wk'}[interval[2][0].lower()],
        }
    elif re.search(r'twice daily|twice (?:a|per) day', text, re.I):
        repeat = {'frequency': 2, 'period': 1, 'periodUnit': 'd'}
    elif re.search(r'three times daily', text, re.I):
        repeat = {'frequency': 3, 'period': 1, 'periodUnit': 'd'}
    elif re.search(r'once daily|once (?:a|per) day|\bdaily\b', text, re.I):
        repeat = {'frequency': 1, 'period': 1, 'periodUnit': 'd'}
    elif re.search(r'once weekly|\bweekly\b', text, re.I):
        repeat = {'frequency': 1, 'period': 1, 'periodUnit': 'wk'}
    # Keep cycle-day schedules verbatim; do not turn them into daily dosing.
    if re.search(r'\bdays?\s+\d', text, re.I):
        repeat = {}
    result['timing'] = {'code': {'text': text}}
    if repeat:
        result['timing']['repeat'] = repeat
    else:
        missing['timing.repeat'] = (
            'Complex or unspecified schedule; exact instruction retained in timing.code.text'
        )
    infusion = re.search(r'(?:over|for)\s+(\d+)\s*(minutes?|hours?)', text, re.I)
    if not infusion and re.search(r'infusion', text, re.I):
        infusion = re.search(r'(\d+)\s*[- ]?\s*(minutes?|hours?)', text, re.I)
    if infusion:
        result['timing'].setdefault('repeat', {}).update(
            duration=int(infusion[1]), durationUnit='min' if infusion[2].lower().startswith('min') else 'h'
        )
    for phrase in [
        'with food',
        'on an empty stomach',
        'until disease progression',
        'until unacceptable toxicity',
    ]:
        if phrase in text.lower():
            result.setdefault('additionalInstruction', []).append({'text': phrase})
    missing['course_end'] = 'No fixed patient-specific course end established by the source instruction'
    if '/m2' in q['code'] or '/kg' in q['code']:
        missing['absolute_dose'] = 'Source gives a normalized dose; no patient-specific conversion performed'
    return result, missing


def attributed_instruction(text, drug, primary_drug, drug_names=()):
    """Return an exact clause whose administered amount belongs to this drug.

    A companion mention after 'in combination with' is not a dosing subject.
    Missing/ambiguous attribution raises instead of borrowing another drug's dose.
    """
    # Split combination/list clauses before parsing any quantity.
    clauses = re.split(r'\s+(?:in combination with|with|plus|and|then|followed by)\s+', text, flags=re.I)
    name = re.compile(r'(?<!\w)' + re.escape(drug) + r'(?!\w)', re.I)
    for clause in clauses:
        match = name.search(clause)
        if not match:
            continue
        quantities = list(AMOUNT.finditer(clause))
        if not quantities:
            continue
        # Multiple named ingredients in a clause require independent source instructions.
        if any(
            other.lower() != drug.lower()
            and re.search(r'(?<!\w)' + re.escape(other) + r'(?!\w)', clause, re.I)
            for other in drug_names
        ):
            continue
        if len(quantities) != 1:
            continue
        return clause
    if drug.casefold() == primary_drug.casefold():
        first = clauses[0]
        if len(list(AMOUNT.finditer(first))) == 1 and not any(
            other.lower() != drug.lower()
            and re.search(r'(?<!\w)' + re.escape(other) + r'(?!\w)', first, re.I)
            for other in drug_names
        ):
            return first
    raise ValueError('Dose amount is not independently attributed to this medication')


def component_dosage(text):
    """One base dose with an explicit cap; never combine unrelated doses."""
    amounts = list(AMOUNT.finditer(text))
    base = []
    caps = []
    for m in amounts:
        before = text[max(0, m.start() - 35) : m.start()]
        if re.search(r'(?:maximum(?: dose)?(?: of)?|max(?:imum)?\.?|up to|capped at)\s*$', before, re.I):
            caps.append(m)
        else:
            base.append(m)
    unique = {m.group(0).lower().replace(' ', ''): m for m in base}
    if len(unique) != 1:
        raise ValueError('Multiple independent or missing base doses; keep separate medication instructions')
    primary = next(iter(unique.values()))
    result, missing = dosage(primary.group(0) + ' ' + text)
    result['text'] = text
    result['timing']['code']['text'] = text
    if caps:
        quantities = [quantity(m.group(0)) for m in caps]
        if len({str(q) for q in quantities}) != 1:
            raise ValueError('Conflicting maximum doses')
        result['maxDosePerAdministration'] = quantities[0]
    conditions = [
        part.strip()
        for part in re.split(r'(?<=[.!?])\s+|[;\n]+', text)
        if re.search(r'\bif\b|patients?\s*[≥><=]|maximum|reduce|adjust|until', part, re.I)
    ]
    result['adjustment_conditions'] = conditions
    return result, missing
