"""Cohort selection, held-out CarePlan activity experiments and Elasticsearch export."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import tempfile

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from scipy.special import expit

from onkorag.research import cohort_selection, elastic_bulk
from onkorag.research.cohort_selection import select_cohorts, patient_split
from onkorag.research.elastic_bulk import BulkWriter, compact, mapping
from onkorag.core.artifacts import file_sha256 as sha


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf8')


def code(resource):
    coding = resource.get('code', {}).get('coding') or [{}]
    return coding[0].get('code', '')


def input_features(resource):
    """Allowlist diagnostic fields; no free text, timeline events, therapies or outcomes."""
    kind, c = resource['resourceType'], code(resource)
    if kind == 'Condition' and c:
        return {'diagnosis=' + c: 1}
    if kind != 'Observation':
        return {}
    if c == 'AGE':
        age = resource.get('valueQuantity', {}).get('value')
        return (
            {'age_decade=' + str(int(age // 10)): 1}
            if isinstance(age, (int, float)) and 0 <= age < 130
            else {}
        )
    if c == '21908-9':
        values = {
            code(v): v.get('valueCodeableConcept', {}).get('text') for v in resource.get('component', [])
        }
        return {
            'tnm/' + k + '=' + v: 1 for k, v in values.items() if k in ('21899-0', '21900-6', '21901-4') and v
        }
    if c == '69548-6':
        return {
            'variant/' + v['valueString']: 1
            for v in resource.get('component', [])
            if code(v) == '48018-6' and v.get('valueString')
        }
    return {}


def collect(selected, writer):
    cases = {}
    sources = {}
    for info, path in selected:
        study = info['study']
        digest, counts = hashlib.sha256(), Counter()
        with path.open('rb') as f:
            for line in f:
                digest.update(line)
                r = json.loads(line)
                kind, rid = r['resourceType'], r['id']
                patient = (
                    rid
                    if kind == 'Patient'
                    else r.get('subject', {}).get('reference', '').removeprefix('Patient/')
                )
                if not patient:
                    raise ValueError(f'Missing patient for {kind}/{rid}')
                counts[kind] += 1
                case = cases.setdefault((study, patient), {'features': {}, 'labels': set(), 'careplans': []})
                case['features'].update(input_features(r))
                if kind == 'CarePlan':
                    case['careplans'].append(rid)
                    for activity in r.get('activity', []):
                        label = ' '.join(activity.get('detail', {}).get('description', '').split())
                        if label:
                            case['labels'].add(label)
                writer.add(
                    [study, kind, rid],
                    {
                        'study': study,
                        'patient': patient,
                        'type': kind,
                        'id': rid,
                        'code': code(r),
                        'resource': r,
                    },
                )
        if dict(counts) != info['resources']:
            raise ValueError(f'{study} resource counts differ from the crawl manifest')
        sources[study] = {
            'sha256': digest.hexdigest(),
            'counts': counts,
            'cancer_type': info['cancer_type_id'],
        }
    return cases, sources


def fit(train, classes, hypothesis):
    clinical = hypothesis == 'diagnostic'
    inputs = [
        {k: v for k, v in row['features'].items() if not (clinical and k.startswith('variant/'))}
        for row in train
    ]
    vec = DictVectorizer()
    x = vec.fit_transform(inputs)
    model = {'hypothesis': hypothesis, 'classes': classes, 'vocabulary': vec.vocabulary_, 'heads': []}
    for label in classes:
        y = np.array([label in s['labels'] for s in train])
        if y.all() or hypothesis == 'prevalence' or x.shape[1] == 0:
            model['heads'].append({'constant': float(y.mean())})
        else:
            head = LogisticRegression(solver='lbfgs', max_iter=500).fit(x, y)
            model['heads'].append({'intercept': float(head.intercept_[0]), 'weights': head.coef_[0].tolist()})
    return model


def predict(model, features):
    inds = [model['vocabulary'][k] for k in features if k in model['vocabulary']]
    return [
        h['constant']
        if 'constant' in h
        else float(expit(h['intercept'] + sum(h['weights'][i] for i in inds)))
        for h in model['heads']
    ]


def predict_bundle(model, bundle):
    features = {}
    for entry in bundle['entry']:
        features.update(input_features(entry['resource']))
    scores = predict(model, features)
    return [label for label, score in zip(model['classes'], scores) if score >= model['threshold']]


def metrics(rows, scores, classes, threshold):
    tp = fp = fn = exact = 0
    for row, probs in zip(rows, scores, strict=True):
        observed = row['labels']
        guess = {label for label, prob in zip(classes, probs) if prob >= threshold}
        tp += len(guess & observed)
        fp += len(guess - observed)
        fn += len(observed - guess)
        exact += guess == observed
    return {
        'micro_f1': 2 * tp / max(1, 2 * tp + fp + fn),
        'precision': tp / max(1, tp + fp),
        'recall': tp / max(1, tp + fn),
        'exact_match': exact / len(rows),
        'patients_or_cases': len(rows),
    }


def experiment(cases, writer):
    partitions = defaultdict(list)
    for (study, patient), row in sorted(cases.items()):
        if row['labels']:
            partitions[patient_split(patient)].append({**row, 'study': study, 'patient': patient})
    train, val, test = (partitions[k] for k in ('train', 'validation', 'test'))
    if not all((train, val, test)):
        raise ValueError('Insufficient labeled cases for a patient-held-out comparison')
    counts = Counter(label for row in train for label in row['labels'])
    classes = sorted(label for label, n in counts.items() if n >= 3)
    if not classes:
        raise ValueError('No activity labels supported by three training cases')
    candidates = []
    for hypothesis in ('prevalence', 'diagnostic', 'diagnostic_plus_variant_genes'):
        model = fit(train, classes, hypothesis)
        probs = [predict(model, row['features']) for row in val]
        alternatives = []
        for threshold in (0.2, 0.3, 0.4, 0.5, 0.6):
            alternatives.append((metrics(val, probs, classes, threshold), threshold))
        best, threshold = max(alternatives, key=lambda pair: pair[0]['micro_f1'])
        model['threshold'] = threshold
        candidates.append((best, model))
    candidates.sort(key=lambda c: -c[0]['micro_f1'])
    winner = candidates[0][1]
    test_probs = [predict(winner, row['features']) for row in test]
    baseline = next(m for s, m in candidates if m['hypothesis'] == 'prevalence')
    for row, probs in zip(test, test_probs):
        writer.add(
            [row['study'], row['patient']],
            {
                'study': row['study'],
                'patient': row['patient'],
                'observed': sorted(row['labels']),
                'careplans': row['careplans'],
                'predicted': [c for c, p in zip(classes, probs) if p >= winner['threshold']],
                'hypothesis': winner['hypothesis'],
                'scores': dict(zip(classes, probs)),
            },
        )
    report = {
        'target': 'Set of distinct recorded CarePlan.activity.detail.description labels per patient and study',
        'selection': 'Rank GDC studies by observed CarePlan count, taking one per cancer type.',
        'cohort': {k: len(v) for k, v in partitions.items()},
        'excluded_unlabeled_cases': len(cases) - sum(map(len, partitions.values())),
        'training_label_minimum': 3,
        'trainable_labels': classes,
        'holdout_unmodeled_activities': sum(len(s['labels'] - set(classes)) for s in test),
        'validation_ranking': [
            {'hypothesis': m['hypothesis'], 'threshold': m['threshold'], **s} for s, m in candidates
        ],
        'selected': winner['hypothesis'],
        'test': metrics(test, test_probs, classes, winner['threshold']),
        'prevalence_test': metrics(
            test, [predict(baseline, s['features']) for s in test], classes, baseline['threshold']
        ),
        'test_by_study': {},
    }
    for study in sorted({s['study'] for s in test}):
        group = [(s, p) for s, p in zip(test, test_probs) if s['study'] == study]
        group_rows, group_scores = zip(*group)
        report['test_by_study'][study] = metrics(group_rows, group_scores, classes, winner['threshold'])
    return report, winner


def run(root, out, limit):
    if limit < 1:
        raise ValueError('Study limit must be positive')
    selected = select_cohorts(root, limit)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp) / 'outputs'
        stage.mkdir()
        raw = BulkWriter(stage, 'onkorag-research-fhir-v1')
        predictions = BulkWriter(stage, 'onkorag-careplan-heldout-v1')
        try:
            cases, sources = collect(selected, raw)
            report, model = experiment(cases, predictions)
        finally:
            raw.close()
            predictions.close()
        report.update(studies=sources, fhir_documents=raw.count, prediction_documents=predictions.count)
        save(
            stage / (raw.index + '.mapping.json'),
            mapping(('study', 'patient', 'type', 'id', 'code'), ('resource',)),
        )
        save(
            stage / (predictions.index + '.mapping.json'),
            mapping(('study', 'patient', 'observed', 'predicted', 'hypothesis', 'careplans'), ('scores',)),
        )
        save(stage / 'report.json', report)
        save(stage / 'model.json', model)
        version = hashlib.sha256(
            compact(
                [
                    sources,
                    sha(Path(__file__)),
                    sha(Path(cohort_selection.__file__)),
                    sha(Path(elastic_bulk.__file__)),
                ]
            ).encode()
        ).hexdigest()[:24]
        dest = out / version
        if not dest.exists():
            save(stage / 'checksums.json', {p.name: sha(p) for p in stage.iterdir()})
            try:
                stage.rename(dest)
            except OSError:
                if not dest.is_dir():
                    raise
        hashes = json.loads((dest / 'checksums.json').read_bytes())
        if any(sha(dest / name) != value for name, value in hashes.items()):
            raise ValueError(f'Artifact integrity check failed for {dest}')
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('crawler_root', type=Path)
    parser.add_argument('--studies', type=int, default=3)
    parser.add_argument('--out', type=Path, default=Path('artifacts/careplan-experiments'))
    args = parser.parse_args()
    print(run(args.crawler_root, args.out, args.studies))


if __name__ == '__main__':
    main()
