"""Run the paired care-plan learning workflow: python -m onkorag.app.careplan_learning."""
import argparse
import json
from pathlib import Path
import tomllib

from onkorag.core.config import Config
from onkorag.rag.corpus import load_jsonl
from onkorag.rag.pubmed import load_pubmed_xml
from onkorag.learning.workflow import CarePlanWorkflow, load_pairs
from onkorag.learning.similarity import BertSimilarity, PlanSimilarity
from onkorag.learning.metrics import review_template, hallucination_report


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')


def save_result(out, result):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    write(out / 'result.json', result)
    write(out / 'careplan.fhir.json', result['careplan_fhir'])
    write(out / 'uncertainty.json', result['uncertainty'])
    write(out / 'review.json', review_template(result))
    (out / 'careplan.txt').write_text(result['careplan_text'], encoding='utf-8')
    (out / 'report.txt').write_text(result['careplan_text'] + '\n\nUNCERTAINTY\n' +
        json.dumps(result['uncertainty'], indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['train', 'prepare-review', 'calibrate-claims', 'predict', 'evaluate-review'])
    parser.add_argument('--pairs', required=True, help='Explicit paired FHIR/MTB CarePlan manifest')
    parser.add_argument('--config', default='config/local.toml')
    literature = parser.add_mutually_exclusive_group(required=True)
    literature.add_argument('--pubmed')
    literature.add_argument('--literature-jsonl', help='Separate RAG Chunk JSONL: id, source, text')
    parser.add_argument('--weights')
    parser.add_argument('--claims', help='Frozen claim-calibration artifact')
    parser.add_argument('--out', required=True)
    parser.add_argument('--bundle')
    parser.add_argument('--source-donor-id')
    parser.add_argument('--split', choices=['claim_calibration', 'test'], default='claim_calibration')
    parser.add_argument('--results', nargs='+', help='Result directories containing completed review.json')
    parser.add_argument('--retrieval-eval-jsonl', help='Curator-labelled evidence queries: id, query, relevant_ids, optional context and k')
    parser.add_argument('--mock', action='store_true', help='Offline agent/encoder only; training still uses real BERTScore')
    args = parser.parse_args(argv)
    out = Path(args.out)
    if out.exists():
        parser.error('Output already exists; choose a new output path')
    if args.command != 'train' and not args.weights:
        parser.error('--weights is required after training')
    if args.command == 'predict' and not args.bundle:
        parser.error('--bundle is required for prediction')
    if args.command in {'calibrate-claims', 'evaluate-review'} and not args.results:
        parser.error('--results is required')
    cfg = Config.load(args.config)
    settings = tomllib.loads(Path(args.config).read_text(encoding='utf-8')).get('careplan_learning', {})
    try:
        pairs = load_pairs(args.pairs)
    except FileNotFoundError as error:
        parser.error(str(error))
    chunks = load_pubmed_xml(args.pubmed) if args.pubmed else load_jsonl(args.literature_jsonl)
    workflow = CarePlanWorkflow(cfg, pairs, chunks, out.parent / 'careplan-learning-audit.jsonl', mock=args.mock)
    if args.command == 'train':
        retrieval_eval=[]
        if args.retrieval_eval_jsonl:
            retrieval_eval=[json.loads(line) for line in Path(args.retrieval_eval_jsonl).read_text(encoding='utf-8').splitlines() if line.strip()]
        metric = PlanSimilarity(BertSimilarity(settings.get('bert_model', 'distilbert-base-uncased')),
                                settings.get('similarity_threshold', .85), settings.get('structural_floor', .9))
        artifact = workflow.train(metric, epochs=settings.get('epochs', 1),
            learning_rate=settings.get('learning_rate', .05), noise_std=settings.get('noise_std', .01),
            max_episodes=settings.get('max_episodes', 100), retrieval_eval_queries=retrieval_eval)
        write(out, artifact)
        print(f"Saved environment weights: {out}; accepted updates: {artifact['weights']['updates']}")
        return
    workflow.restore(read(args.weights))
    if args.claims:
        workflow.restore_claims(read(args.claims))
    if args.command == 'predict':
        save_result(out, workflow.predict(read(args.bundle), source_donor_id=args.source_donor_id))
    elif args.command == 'prepare-review':
        out.mkdir(parents=True)
        for i, row in enumerate(r for r in pairs if r['split'] == args.split):
            save_result(out / f'case-{i:04d}', workflow.predict(row['bundle'], row=row))
    elif args.command == 'calibrate-claims':
        reviewed = [(read(Path(p) / 'result.json'), read(Path(p) / 'review.json')) for p in args.results]
        write(out, workflow.calibrate_claims(reviewed))
    else:
        reports = []
        for path in args.results:
            result, review = read(Path(path) / 'result.json'), read(Path(path) / 'review.json')
            # Preserve the exact filter used for this result, not a subsequently loaded threshold.
            from onkorag.conformal.claims import ConformalClaimFilter
            stored = result['uncertainty']['hallucinations']['conformal']
            filt = ConformalClaimFilter(stored['alpha'])
            filt.n_calibration = stored['n_calibration_donors']
            filt.tau = stored['threshold'] if stored['threshold_kind'] == 'finite' else (
                float('inf') if stored['threshold_kind'] == 'positive_infinity' else -float('inf'))
            reports.append({'result': str(path), 'metrics': hallucination_report(result['plan'], filt, review, result)})
        write(out, reports)
    print(f'Saved {args.command} output: {out}')


if __name__ == '__main__':
    main()
