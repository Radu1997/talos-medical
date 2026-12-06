"""Patient-specific public API retrieval. Retrieval relevance is not eligibility."""

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import time
import os
import requests
from onkorag.fhir.parser import parse_bundle
from onkorag.research.toy_targets import clinical_input

VERSION = 'patient-drug-lookup/v2-longitudinal'
DISEASES = {
    'breast': 'breast cancer',
    'prostate': 'prostate cancer',
    'peritoneal': 'peritoneal cancer',
    'lung': 'lung cancer',
    'colon': 'colon cancer',
    'rectal': 'rectal cancer',
    'brain': 'glioma',
    'melanoma': 'melanoma',
}
MARKERS = re.compile(
    r'biomarker|HER2|ERBB2|estrogen|progesterone|hormone receptor|BRCA|HRD|EGFR|ALK|ROS1|BRAF|KRAS|NRAS|NTRK|RET|MET|PD.?L1|MSI|MSS|TMB|PIK3CA|ESR1|PTEN|PSA|TP53|ARID|ATM|CHEK|PALB|ER status|PR status|IHC_ER|IHC_PR|ER_STATUS|PR_STATUS',
    re.I,
)


def safe_term(value):
    # Search terms only: never identifiers, dates, full narrative or raw sequences.
    return re.sub(r'[^A-Za-z0-9 ._+/-]', ' ', str(value)).strip()[:100]


def patient_profile(bundle, family):
    if family not in DISEASES:
        raise ValueError('Unsupported disease mapping: ' + family)
    case = asdict(parse_bundle(bundle, 'lookup'))
    raw = clinical_input(bundle)
    markers = []
    stages = []
    histology = []
    for name, observations in raw['longitudinal_observations'].items():
        # Keep every recorded finding, including negatives and discordant results.
        for date, value, components in observations:
            findings = [(name, value)] + [(x['name'], x['value']) for x in components]
            for label, val in findings:
                if val is None:
                    continue
                fact = {'name': safe_term(label), 'value': safe_term(val), 'date': date}
                if MARKERS.search(label) or label in case['biomarkers']:
                    if fact not in markers:
                        markers.append(fact)
                if re.search(r'stage|ajcc|uicc|pathologic_[tnm]|clinical_[tnm]', label, re.I):
                    if fact not in stages:
                        stages.append(fact)
                if re.search(r'histology|morphology', label, re.I):
                    if fact not in histology:
                        histology.append(fact)
    for gene, value in case['biomarkers'].items():
        fact = {'name': safe_term(gene), 'value': safe_term(value), 'date': None}
        if not any(x['name'] == fact['name'] and x['value'] == fact['value'] for x in markers):
            markers.append(fact)
    for variant in case['variants']:
        fact = {
            'name': safe_term(variant['gene']),
            'value': safe_term(variant.get('hgvs_p') or variant.get('hgvs_c') or 'variant unspecified'),
            'date': None,
        }
        if fact not in markers:
            markers.append(fact)
    stage = case.get('uicc_stage')
    if stage:
        stages.append({'name': 'UICC stage', 'value': safe_term(stage), 'date': None})
    from onkorag.research.peritoneal_safety import safety_facts

    return {
        'bevacizumab_exclusion_findings': safety_facts(bundle) if family == 'peritoneal' else [],
        'disease': DISEASES[family],
        'family': family,
        'markers': markers,
        'stages': stages,
        'histology': histology,
        'tnm': {k: case.get(k) for k in ('t', 'n', 'm')},
        'treatment_history': case['prior_therapies'],
        'genomic_findings': [
            {k: v.get(k) for k in ('gene', 'hgvs_c', 'hgvs_p', 'chrom', 'pos', 'ref', 'alt', 'vaf')}
            for v in case['variants']
        ],
        'missing_inputs': [
            k
            for k, v in [
                ('biomarkers', markers),
                ('stage', stages),
                ('histology', histology),
                ('treatment_history', case['prior_therapies']),
            ]
            if not v
        ],
        'interpretation': 'Recorded findings; discordance and absent eligibility information remain unresolved.',
    }


def marker_term(name):
    for pattern, term in [
        (r'HER2|ERBB2', 'HER2'),
        (r'estrogen|IHC_ER|ER_STATUS', 'estrogen receptor'),
        (r'progesterone|IHC_PR|PR_STATUS', 'progesterone receptor'),
        (r'PD.?L1', 'PD-L1'),
    ]:
        if re.search(pattern, name, re.I):
            return term
    return safe_term(name).replace('_', ' ')


def query_specs(profile):
    result = [{'dimension': 'tumor', 'term': '', 'value': ''}]
    for kind, key in [('biomarker', 'markers'), ('stage', 'stages'), ('histology', 'histology')]:
        for f in profile[key]:
            spec = {
                'dimension': kind,
                'term': marker_term(f['name']) if kind == 'biomarker' else f['value'],
                'value': f['value'],
            }
            if spec not in result:
                result.append(spec)
    return result


class PublicDrugLookup:
    def __init__(self, cache, *, session=None, pages=2, limit=25):
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.session = session or requests.Session()
        self.pages = pages
        self.limit = limit
        self.audit = []
        self.last_request = 0.0

    def get(self, url, params):
        key = hashlib.sha256(json.dumps([VERSION, url, params], sort_keys=True).encode()).hexdigest()
        path = self.cache / (key + '.json')
        if path.exists():
            cached = json.loads(path.read_text(encoding='utf-8'))
            if time.time() - cached['saved_at'] < 7 * 86400:
                self.audit.append({'url': url, 'params': params, 'status': 'cached'})
                return cached['data']
        for attempt in range(3):
            time.sleep(max(0, 1.6 - (time.monotonic() - self.last_request)))
            self.last_request = time.monotonic()
            shared_rate_file = os.environ.get('ONKORAG_SHARED_API_RATE_FILE')
            if shared_rate_file:
                from onkorag.research.global_api_pacing import wait_turn

                wait_turn(shared_rate_file)
            response = self.session.get(url, params=params, timeout=(10, 40), allow_redirects=False)
            if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2**attempt)
                continue
            # openFDA uses 404 for a valid search with no matching records.
            if response.status_code == 404 and url == 'https://api.fda.gov/drug/label.json':
                data = {}
            else:
                response.raise_for_status()
                data = response.json()
            from onkorag.research.atomic_io import write_json

            write_json(path, {'saved_at': time.time(), 'data': data})
            self.audit.append({'url': url, 'params': params, 'status': response.status_code})
            return data

    def lookup(self, profile):
        self.audit = []
        labels = {}
        literature = {}
        trials = {}
        errors = []
        disease = profile['disease']
        specs = query_specs(profile)
        for spec in specs:
            # Label discovery uses biomarker name, not a guessed positive/negative interpretation.
            search = 'indications_and_usage:"' + disease.replace(' cancer', '') + '"'
            if spec['term']:
                search += ' AND indications_and_usage:"' + safe_term(spec['term']) + '"'
            try:
                for page in range(self.pages):
                    data = self.get(
                        'https://api.fda.gov/drug/label.json',
                        {'search': search, 'limit': self.limit, 'skip': page * self.limit},
                    )
                    rows = data.get('results', [])
                    for r in rows:
                        # Homeopathic listings are not evidence-backed oncology regimens.
                        if (
                            'homeopathic' in json.dumps(r.get('openfda', {})).lower()
                            or 'homeopathic' in ' '.join(r.get('purpose', [])).lower()
                        ):
                            continue
                        names = r.get('openfda', {}).get('generic_name', [])
                        indication = ' '.join(r.get('indications_and_usage', []))
                        dose = ' '.join(r.get('dosage_and_administration', []))
                        if not names or not indication or not dose:
                            continue
                        sid = r.get('set_id') or r.get('id')
                        if not sid:
                            continue
                        k = 'openFDA-' + profile['family'] + '-' + str(sid)
                        labels[k] = {
                            'id': k,
                            'drug': ' / '.join(names),
                            'family': profile['family'],
                            'source_type': 'drug_label',
                            'source_date': r.get('effective_time'),
                            'retrieved_at': datetime.now(timezone.utc).isoformat(),
                            'url': 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + str(sid),
                            'indication': indication,
                            'dosage_excerpt': dose,
                            'contraindications': ' '.join(r.get('contraindications', [])),
                            'warnings': ' '.join(r.get('warnings_and_cautions', r.get('warnings', []))),
                            'text': json.dumps({'indication_excerpt': indication, 'dosage_excerpt': dose}),
                            'matched_query': spec,
                            'eligibility': 'not_established',
                        }
                    if len(rows) < self.limit:
                        break
                    if page == self.pages - 1:
                        self.audit.append(
                            {
                                'source': 'openFDA',
                                'query': search,
                                'status': 'page_budget_reached',
                                'total': data.get('meta', {}).get('results', {}).get('total'),
                            }
                        )
            except (requests.RequestException, ValueError) as e:
                errors.append({'source': 'openFDA', 'query': spec, 'error': type(e).__name__})
            terms = ' '.join(filter(None, [disease, spec['term'], spec['value'], 'treatment']))
            try:
                data = self.get(
                    'https://www.ebi.ac.uk/europepmc/webservices/rest/search',
                    {'query': terms, 'format': 'json', 'resultType': 'core', 'pageSize': 5},
                )
                for r in data.get('resultList', {}).get('result', []):
                    pmid = r.get('pmid')
                    rid = r.get('id')
                    if not rid:
                        continue
                    k = 'EuropePMC-' + r.get('source', 'MED') + '-' + rid
                    literature[k] = {
                        'id': k,
                        'source_type': 'research_article',
                        'title': r.get('title'),
                        'source_date': r.get('firstPublicationDate'),
                        'text': r.get('abstractText', ''),
                        'url': f'https://pubmed.ncbi.nlm.nih.gov/{pmid}/'
                        if pmid
                        else 'https://europepmc.org/article/' + r.get('source', 'MED') + '/' + rid,
                        'matched_query': spec,
                    }
            except (requests.RequestException, ValueError) as e:
                errors.append({'source': 'EuropePMC', 'query': spec, 'error': type(e).__name__})
            try:
                data = self.get(
                    'https://clinicaltrials.gov/api/v2/studies',
                    {
                        'query.cond': disease,
                        'query.term': ' '.join(filter(None, [spec['term'], spec['value']])),
                        'pageSize': 5,
                        'format': 'json',
                    },
                )
                for r in data.get('studies', []):
                    p = r.get('protocolSection', {})
                    nct = p.get('identificationModule', {}).get('nctId')
                    if nct:
                        trials[nct] = {
                            'id': nct,
                            'source_type': 'trial_protocol',
                            'url': 'https://clinicaltrials.gov/study/' + nct,
                            'text': json.dumps(
                                {
                                    'interventions': p.get('armsInterventionsModule', {}),
                                    'eligibility': p.get('eligibilityModule', {}),
                                    'outcomes': p.get('outcomesModule', {}),
                                }
                            ),
                            'matched_query': spec,
                            'interpretation': 'Trial design is not evidence of efficacy or an approved dose.',
                        }
            except (requests.RequestException, ValueError) as e:
                errors.append({'source': 'ClinicalTrials.gov', 'query': spec, 'error': type(e).__name__})
        # De-duplicate brand/manufacturer labels, retain the latest version per ingredient.
        unique = {}
        for label in labels.values():
            key = label['drug'].casefold()
            if key not in unique or str(label['source_date'] or '') > str(unique[key]['source_date'] or ''):
                unique[key] = label
        return {
            'version': VERSION,
            'profile': profile,
            'queries': specs,
            'candidates': list(unique.values()),
            'literature': list(literature.values()),
            'trials': list(trials.values()),
            'audit': self.audit,
            'errors': errors,
            'coverage': 'Bounded public APIs; not exhaustive. Search matches do not establish eligibility.',
        }
