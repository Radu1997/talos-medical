"""Evidence-linked, conditional local-therapy discussions for synthetic plans."""

import hashlib

BRANCHES = {
    'breast': [
        (
            'OP',
            'Surgical assessment',
            'If localized and operable, assess breast-conserving surgery or mastectomy; confirm extent, operative fitness and patient preference.',
            'https://www.cancer.gov/types/breast/hp/breast-treatment-pdq',
            'Breast-conserving surgery.',
        ),
        (
            'ST',
            'Radiotherapy assessment',
            'If breast-conserving surgery is undertaken, assess adjuvant radiotherapy; confirm prior radiation, pathology and suitability.',
            'https://www.cancer.gov/types/breast/hp/breast-treatment-pdq',
            'Radiation therapy is standard after breast-conserving surgery as part of breast-conserving therapy.',
        ),
    ],
    'prostate': [
        (
            'OP',
            'Surgical assessment',
            'If localized disease and operative fitness are established, discuss radical prostatectomy and patient preferences.',
            'https://www.cancer.gov/types/prostate/hp/prostate-treatment-pdq',
            'Radical prostatectomy',
        ),
        (
            'ST',
            'Radiotherapy assessment',
            'If appropriate localized or locally advanced disease is established, discuss external-beam radiotherapy and its alternatives.',
            'https://www.cancer.gov/types/prostate/hp/prostate-treatment-pdq',
            'External-beam radiation therapy (EBRT)',
        ),
    ],
    'peritoneal': [
        (
            'OP',
            'Cytoreductive surgery assessment',
            'If epithelial ovarian, fallopian tube or primary peritoneal cancer is confirmed, assess surgery, extent and fitness with the specialist team.',
            'https://www.cancer.gov/types/ovarian/hp/ovarian-epithelial-treatment-pdq',
            'Surgery with or without chemotherapy',
        )
    ],
}


def add_local_options(plan, family, patient_id, case_id):
    plan.setdefault('contained', [])
    plan.setdefault('activity', [])
    for code, title, description, url, excerpt in BRANCHES.get(str(family).lower(), []):
        suffix = hashlib.sha256((str(case_id) + ':local:' + code).encode()).hexdigest()[:16]
        rid = 'local-' + suffix
        eid = 'source-' + suffix
        if any(r.get('id') == rid for r in plan['contained']):
            continue
        evidence = {
            'resourceType': 'DocumentReference',
            'id': eid,
            'status': 'current',
            'description': excerpt,
            'content': [
                {
                    'attachment': {
                        'contentType': 'text/html',
                        'url': url,
                        'title': 'NCI PDQ treatment overview',
                    }
                }
            ],
        }
        request = {
            'resourceType': 'ServiceRequest',
            'id': rid,
            'status': 'draft',
            'intent': 'proposal',
            'subject': {'reference': 'Patient/' + patient_id},
            'code': {'coding': [{'system': 'urn:onkorag:obds-therapieart', 'code': code}], 'text': title},
            'supportingInfo': [{'reference': '#' + eid}],
            'note': [
                {
                    'text': description
                    + ' Conditional discussion only; patient eligibility and clinical review remain unresolved.'
                }
            ],
        }
        plan['contained'].extend([evidence, request])
        plan['activity'].append({'reference': {'reference': '#' + rid}})
    return plan
