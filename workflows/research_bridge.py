"""Publish scope-filtered, cited evidence from independent research workflow receipts."""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path

from onkorag.core.artifacts import file_sha256
from onkorag.rag.corpus import Chunk
from onkorag.rag.retriever import BM25Retriever
from onkorag.rag.retriever import tok
from onkorag.research.elastic_bulk import BulkWriter, compact, mapping
from onkorag.workflows.experiment_queue import build_experiment_queue


ENDPOINTS = ('rna_response', 'interaction', 'toxicity')
STOPWORDS = set('a an are as at by did do does for from has how in is it of on or that the these this to was were what which with'.split())


def _digest(obj):
    return hashlib.sha256(compact(obj).encode()).hexdigest()


def _save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf8')


def _scope(record):
    return tuple(record[k] for k in ('study', 'patient', 'sample'))


def _doc(scope, topic, text, evidence_class, reference, details, region=None):
    study, patient, sample = scope
    return dict(study=study, patient=patient, sample=sample, region=region, topic=topic,
                intervention=details.get('intervention'),
                text=text, evidence_class=evidence_class, reference=reference, details=details)


def _bulk_records(path):
    with gzip.open(path, 'rt', encoding='utf8') as stream:
        for action in stream:
            data = stream.readline()
            if not data:
                raise ValueError(f'Truncated Elasticsearch document in {path.name}')
            yield json.loads(action)['index'], json.loads(data)


def _study_evidence(study_dir, scopes, crosswalk=None):
    if study_dir is None:
        return []
    root = Path(study_dir)
    checksums = json.loads((root / 'checksums.json').read_bytes())

    def verified(name):
        if Path(name).name != name or name in ('.', '..'):
            raise ValueError('Unexpected evidence artifact path')
        path = root / name
        if file_sha256(path) != checksums[name]:
            raise ValueError(f'Study checksum mismatch for {name}')
        return path

    report = json.loads(verified('report.json').read_bytes())
    docs = []
    for study, metrics in sorted(report['test_by_study'].items()):
        n = metrics['patients_or_cases']
        text = (f"Recorded CarePlan activity prediction in {study}: held-out micro-F1 "
                f"{metrics['micro_f1']:.3f}, exact set agreement {metrics['exact_match']:.1%} across {n} cases.")
        docs.append(_doc((study, None, None), 'careplan_benchmark', text, 'heldout_evaluation',
                         f"sha256:{checksums['report.json']}#/test_by_study/{study}", metrics))
    # Obtain original study IDs from checked source provenance, then match every
    # patient and specimen exactly. The evidence document retains both study IDs.
    expected = {scope: scope for scope in scopes if scope[0] in report['studies']}
    if crosswalk:
        original = crosswalk['study']
        if crosswalk['method'] != 'exact_patient_and_specimen':
            raise ValueError('Unsupported study crosswalk identity method')
        if original in report['studies']:
            if report['studies'][original]['sha256'] != crosswalk['fhir_sha256']:
                raise ValueError('Original FHIR source digest differs from the renderer crosswalk')
            expected.update({(original, patient, sample): (study, patient, sample) for study, patient, sample in scopes})
    if not expected:
        return docs
    seen = 0
    for name in sorted(checksums):
        if not (name.startswith('onkorag-research-fhir-v1-') and name.endswith('.ndjson.gz')):
            continue
        for header, body in _bulk_records(verified(name)):
            seen += 1
            if body['type'] != 'Specimen':
                continue
            scope = (body['study'], body['patient'], body['id'])
            if scope in expected:
                resource = body['resource']
                if (resource['resourceType'] != 'Specimen' or resource['id'] != body['id'] or
                        resource['subject']['reference'] != 'Patient/' + body['patient']):
                    raise ValueError('FHIR specimen identity disagrees with Elasticsearch source')
                docs.append(_doc(expected[scope], 'specimen_identity', f'Observed FHIR Specimen {scope[2]} in {scope[0]} links to patient {scope[1]}.',
                                 'observed_record', f"sha256:{checksums[name]}#{header['_id']}",
                                 {'index': header['_index'], 'resource_id': body['id'], 'source_study':scope[0],
                                  'source_metadata_sha256': crosswalk['study_metadata_sha256'] if crosswalk else None}))
    if seen != report['fhir_documents']:
        raise ValueError('FHIR export count differs from the study receipt')
    return docs


def retrieve(documents, question, *, study, patient=None, sample=None, topic, region=None,
             evidence_class=None, intervention=None, limit=3):
    """Extract evidence sentences with IDs after an exact scope and endpoint filter."""
    if bool(patient) != bool(sample):
        raise ValueError('Supply patient and sample together')
    if not question.strip() or not study or not topic or not 1 <= limit <= 20:
        raise ValueError('A question, study, topic and limit in [1,20] are required')
    scoped = {key: doc for key, doc in documents.items()
              if _scope(doc) == (study, patient, sample) and doc['topic'] == topic
              and (region is None or doc['region'] == region)
              and (evidence_class is None or evidence_class == doc['evidence_class'])
              and (intervention is None or intervention == doc.get('intervention', doc['details'].get('intervention')))}
    chunks = [Chunk(id=key, source=doc['topic'].replace('_', ' '), text=doc['text']) for key, doc in scoped.items()]
    terms = ' '.join(word for word in tok(question) if word not in STOPWORDS)
    hits = BM25Retriever(chunks).search(terms, k=limit)
    return {'question': question, 'scope': {'study': study, 'patient': patient, 'sample': sample, 'region': region},
            'topic': topic, 'evidence_class': evidence_class, 'intervention': intervention,
            'status': 'supported' if hits else 'abstained',
            'claims': [{'text': chunk.text, 'document_id': chunk.id, 'reference': scoped[chunk.id]['reference'],
                        'evidence_class': scoped[chunk.id]['evidence_class']} for chunk, _ in hits],
            'reason': None if hits else ('no_matching_terms' if scoped else 'missing_scoped_evidence')}


def load_evidence(directory):
    root = Path(directory)
    report = json.loads((root / 'research.json').read_bytes())
    documents = {}
    for name in report['bulk_parts']:
        if Path(name).name != name or file_sha256(root / name) != report['checksums'][name]:
            raise ValueError('Evidence bulk part failed verification')
        for header, doc in _bulk_records(root / name):
            key = header['_id']
            if header['_index'] != report['index'] or key != _digest([_digest(doc)]) or key in documents:
                raise ValueError('Invalid or duplicate evidence identity')
            documents[key] = doc
    if len(documents) != report['document_count']:
        raise ValueError('Incomplete evidence publication')
    return documents


def _eligibility(treatment, volumes, supplied):
    """Keep gaps for each intervention distinct and verify them against its accepted records."""
    for scope in volumes:
        if not supplied[scope]:
            supplied[scope][None] = set()
    expected = {(scope, name): set(ENDPOINTS) - present
                for scope, groups in supplied.items() for name, present in groups.items()}
    if 'run_eligibility' not in treatment:
        return expected
    missing = {}
    for row in treatment['run_eligibility']:
        scope, name = _scope(row), row['intervention']
        key = (scope, name)
        if (key in missing or key not in expected or
                row['volume_sha256'] != volumes[scope]['sha256'] or
                set(row['present']) != supplied[scope][name] or
                set(row['missing']) != expected[key]):
            raise ValueError('Treatment eligibility disagrees with its specimen, volume or intervention records')
        missing[key] = set(row['missing'])
    if missing.keys() != expected.keys():
        raise ValueError('Treatment eligibility omits a specimen or intervention')
    return missing


def _treatment_text(item):
    kind, result = item['kind'], item['result']
    target = f"the {item['region']} scenario compartment" if item['region'] else 'the specimen'
    subject = f"{item['evidence_class'].capitalize()} {kind.replace('_', ' ')} evidence for {item['intervention']} in {target}"
    if kind == 'rna_response' and {'gene', 'value', 'unit'} <= result.keys():
        return f"{subject} gives {result['gene']} expression change {result['value']} ({result['unit']})."
    if kind == 'interaction' and 'R' in result:
        context = f" for {result['enzyme']} with {result['partner']}" if {'enzyme', 'partner'} <= result.keys() else ''
        return f"{subject} gives a reversible inhibition R of {result['R']} (dimensionless){context}."
    if kind == 'toxicity' and 'ratio' in result:
        return (f"{subject} gives an in vitro selectivity ratio of {result['ratio']} "
                "(off-target IC50 divided by target IC50).")
    return f"{subject} is available."


def publish_research(renderer, treatment, study_dir, output_dir):
    """Write an offline Elasticsearch release and replay its scoped research questions."""
    if renderer['schema'] != 'renderer.v1' or treatment['schema'] != 'treatment.v1':
        raise ValueError('Unrecognized workflow receipt version')
    if renderer['study'] != treatment['study']:
        raise ValueError('The renderer and treatment receipts belong to different studies')
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    volumes = {}
    docs = []
    supplied = {}
    for volume in renderer['volumes']:
        scope = _scope(volume)
        if not all(scope) or scope[0] != renderer['study'] or scope in volumes:
            raise ValueError('Ambiguous renderer specimen identity')
        volumes[scope] = volume
        supplied[scope] = {}
        for region, fraction in volume['compartment_fractions'].items():
            docs.append(_doc(scope, 'geometry', f'Simulated geometry assigns {fraction:.1%} of voxels to {region}.',
                             'simulated', 'sha256:' + volume['sha256'], {'voxel_fraction': fraction}, region))
    for item in treatment['associations']:
        scope = _scope(item)
        volume = volumes.get(scope)
        region = item['region']
        if (volume is None or volume['sha256'] != item['volume_sha256'] or
                (region is not None and volume['compartment_fractions'].get(region, 0) <= 0)):
            raise ValueError('Treatment record has a stale or unmatched renderer link')
        kind = item['kind']
        if kind not in ENDPOINTS or item['evidence_class'] not in ('measured', 'modeled'):
            raise ValueError('Unknown treatment endpoint or evidence class')
        supplied[scope].setdefault(item['intervention'], set()).add(kind)
        docs.append(_doc(scope, kind, _treatment_text(item), item['evidence_class'], 'sha256:' + item['payload_sha256'],
                         {k: item[k] for k in ('volume_sha256', 'intervention', 'result', 'source_ref', 'source_sha256',
                                               'spatial_scope')}, region))
    eligibility = _eligibility(treatment, volumes, supplied)
    docs.extend(_study_evidence(study_dir, volumes, renderer.get('source_study')))
    documents = {_digest([_digest(d)]): d for d in docs}
    index = 'onkorag-workflow-evidence-' + _digest(sorted(documents))[:24]
    writer = BulkWriter(root, index)
    try:
        for _, doc in sorted(documents.items()):
            writer.add([_digest(doc)], doc)
    finally:
        writer.close()
    spec = mapping(('study', 'patient', 'sample', 'region', 'topic', 'evidence_class', 'reference', 'intervention'),
                   ('details',))
    spec['mappings']['properties']['text'] = {'type': 'text'}
    _save(root / (index + '.mapping.json'), spec)
    requests, answers = [], []
    if not volumes:
        request = {'study': renderer['study'], 'topic': 'rendered_specimen', 'status': 'open',
                   'owner': 'renderer', 'action': 'provide_verified_held_out_volume'}
        requests.append({'id': _digest(request), **request})
    for study, patient, sample in sorted(volumes):
        for topic in ('geometry', 'specimen_identity'):
            answers.append(retrieve(documents, topic.replace('_', ' '), study=study, patient=patient,
                                    sample=sample, topic=topic))
    for (scope, intervention), gaps in sorted(eligibility.items()):
        study, patient, sample = scope
        for kind in ENDPOINTS:
            answers.append(retrieve(documents, kind.replace('_', ' '), study=study, patient=patient,
                                    sample=sample, topic=kind, intervention=intervention))
            if kind in gaps:
                request = {'study': study, 'patient': patient, 'sample': sample, 'topic': kind,
                           'volume_sha256': volumes[scope]['sha256'], 'status': 'open',
                           'owner': 'treatment', 'action': 'provide_assay_or_verified_model_receipt'}
                if intervention is not None:
                    request['intervention'] = intervention
                requests.append({'id': _digest(request), **request})
    benchmarks = [doc for doc in docs if doc['topic'] == 'careplan_benchmark']
    for doc in benchmarks:
        answers.append(retrieve(documents, 'recorded CarePlan held-out evaluation', study=doc['study'],
                                topic=doc['topic']))
    _save(root / 'answers.json', answers)
    _save(root / 'evidence-requests.json', requests)
    _save(root / 'experiment-queue.json',
          build_experiment_queue(renderer, treatment, requests, careplan_benchmarks=benchmarks))
    hypotheses = [
        {'study': renderer['study'], 'endpoint': 'rna_response', 'owner': 'study',
         'question': 'Does compartment weighting improve prediction of held-out measured RNA changes?',
         'comparator': 'Assay-specific mean shift and specimen-level prediction on identical groups',
         'unit': 'Independent donor or biological replicate within perturbation group',
         'required': ['paired measured control and treated RNA', 'frozen decoder and mean-shift prior',
                      'independently measured composition', 'held-out evaluation manifest'],
         'status': 'proposed'},
        {'study': renderer['study'], 'endpoint': 'toxicity', 'owner': 'cohort_selection',
         'question': 'Do data support evaluation of an exposure model against an observed toxicity endpoint?',
         'comparator': 'Recorded baseline risk conditional on pre-exposure measurements',
         'unit': 'Patient or independent experimental replicate within one endpoint and assay',
         'required': ['verified exposure identity and timing', 'prespecified endpoint and units',
                      'observed outcome and ascertainment window', 'independent cohort'],
         'status': 'proposed'}]
    _save(root / 'hypotheses.json', hypotheses)
    parts = sorted(p.name for p in root.glob(index + '-*.ndjson.gz'))
    report = {'schema': 'research.v1', 'status': 'completed', 'index': index, 'document_count': len(documents),
              'topics': dict(Counter(d['topic'] for d in documents.values())), 'answer_count': len(answers),
              'abstentions': sum(a['status'] == 'abstained' for a in answers), 'open_requests': len(requests),
              'bulk_parts': parts, 'answers': 'answers.json', 'evidence_requests': 'evidence-requests.json',
              'hypotheses': 'hypotheses.json', 'experiment_queue': 'experiment-queue.json',
              'checksums': {n: file_sha256(root / n) for n in
                            [*parts, index+'.mapping.json', 'answers.json', 'evidence-requests.json',
                             'hypotheses.json', 'experiment-queue.json']}}
    _save(root / 'research.json', report)
    load_evidence(root)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description='Ask a scoped evidence question against a published research directory')
    parser.add_argument('directory', type=Path)
    parser.add_argument('--study', required=True)
    parser.add_argument('--topic', required=True)
    parser.add_argument('--question', required=True)
    parser.add_argument('--patient')
    parser.add_argument('--sample')
    parser.add_argument('--region')
    parser.add_argument('--evidence-class')
    parser.add_argument('--intervention')
    options = vars(parser.parse_args(argv))
    documents = load_evidence(options.pop('directory'))
    print(json.dumps(retrieve(documents, **options), indent=2))


if __name__ == '__main__':
    main()
