"""Reconstruct the recorded activity set from a single patient bundle and frozen model."""
import argparse
import json
from pathlib import Path

from onkorag.research.careplan_experiments import input_features, predict_bundle, sha


def reconstruct(bundle, model, model_sha):
    if bundle.get('resourceType') != 'Bundle':
        raise ValueError('Expected a FHIR Bundle')
    resources = [entry['resource'] for entry in bundle['entry']]
    patients = [r['id'] for r in resources if r['resourceType'] == 'Patient']
    if len(patients) != 1:
        raise ValueError('The bundle must identify exactly one Patient')
    subject = 'Patient/' + patients[0]
    for r in resources:
        if input_features(r) and r.get('subject', {}).get('reference') != subject:
            raise ValueError('A diagnostic resource belongs to another or unspecified subject')
    labels = predict_bundle(model, bundle)
    return {'resourceType': 'CarePlan', 'status': 'draft', 'intent': 'plan',
            'subject': {'reference': subject},
            'meta': {'tag': [{'system':'urn:onkorag:research','code':'retrospective-model-estimate'}]},
            'identifier': [{'system':'urn:onkorag:research:model-and-patient',
                            'value':model_sha + '/' + patients[0]}],
            'title': 'Research estimate of recorded treatment activities',
            'description': 'Retrospective estimate of the documented activity set.',
            'activity': [{'detail':{'status':'unknown','description':label}} for label in labels]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('bundle', type=Path)
    args = parser.parse_args()
    result = reconstruct(json.loads(args.bundle.read_bytes()), json.loads(args.model.read_bytes()), sha(args.model))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
