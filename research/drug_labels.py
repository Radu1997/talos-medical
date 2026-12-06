"""Retrieve indication-matched SPL labels using coded sections, not result order."""

import re
import json
import hashlib
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

TERMS = {
    'breast': r'breast',
    'lung': r'lung|NSCLC|SCLC',
    'brain': r'glioblastoma|brain|central nervous system',
    'colon': r'colorectal|colon',
    'rectal': r'colorectal|rectal',
    'prostate': r'prostate',
    'melanoma': r'melanoma',
    'peritoneal': r'ovarian|peritoneal|fallopian tube',
}


def sections(xml):
    root = ET.fromstring(xml)
    ns = {'h': 'urn:hl7-org:v3'}
    found = {'indication': [], 'dose': []}
    for sec in root.findall('.//h:section', ns):
        title = (
            ' '.join(' '.join(sec.find('h:title', ns).itertext()).split())
            if sec.find('h:title', ns) is not None
            else ''
        )
        code = sec.find('h:code', ns)
        value = code.get('code') if code is not None else None
        kind = (
            'indication'
            if value == '34067-9' or re.search(r'INDICATIONS AND USAGE', title, re.I)
            else 'dose'
            if value == '34068-7' or re.search(r'DOSAGE AND ADMINISTRATION', title, re.I)
            else None
        )
        body = sec.find('h:text', ns)
        if kind and body is not None:
            text = ' '.join(' '.join(body.itertext()).split())
            if text and text not in found[kind]:
                found[kind].append(text)
    return ' '.join(found['indication']), ' '.join(found['dose'])


def fetch_label(session, family, drug):
    base = 'https://dailymed.nlm.nih.gov/dailymed/services/v2'
    response = session.get(base + '/spls.json', params={'drug_name': drug, 'pagesize': 20}, timeout=60)
    response.raise_for_status()
    for label in response.json().get('data', []):
        setid = label.get('setid')
        if not setid:
            continue
        response = session.get(f'{base}/spls/{setid}.xml', timeout=60)
        response.raise_for_status()
        indication, dose = sections(response.content)
        if not re.search(TERMS[family], indication, re.I) or not re.search(r'\d', dose):
            continue
        if not re.search(r'\b(?:mg|mcg|microgram|milligram|g)\b', dose, re.I):
            continue
        text = json.dumps(
            {
                'ingredient_query': drug,
                'label_title': label.get('title'),
                'indication_excerpt': indication,
                'dosage_excerpt': dose,
                'indication_matches_family': True,
                'label_setid': setid,
            },
            ensure_ascii=False,
        )
        return {
            'id': f'DailyMed-{family}-{setid}',
            'family': family,
            'source_type': 'drug_label',
            'drug': drug,
            'title': label.get('title', drug),
            'source': 'DailyMed Structured Product Label',
            'url': f'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={setid}',
            'source_date': label.get('published_date'),
            'retrieved_at': datetime.now(timezone.utc).isoformat(),
            'section': 'Indications and Usage; Dosage and Administration',
            'text': text,
            'sha256': hashlib.sha256(text.encode()).hexdigest(),
            'indication_match': True,
            'dosage_excerpt': dose,
            'clinical_use': 'published label reference; not an individualized dose',
        }
    raise ValueError(f'No indication-matched dose label among first 20 results: {family}/{drug}')


def sources_for_family(records, family):
    # Filter before indexing: a shared SPL ID must not erase another family.
    return {
        e['id']: e
        for e in records
        if e.get('family') == family
        and e.get('source_type') == 'drug_label'
        and e.get('dosage_excerpt')
        and e.get('indication_match') is True
    }


def dose_prompt_excerpt(text, minimum=500):
    """Extend the prompt excerpt to a sentence boundary instead of cutting a dose."""
    if len(text) <= minimum:
        return text
    end = re.search(r'[.!?](?:\s|$)', text[minimum:])
    return text[: minimum + end.start() + 1] if end else text
