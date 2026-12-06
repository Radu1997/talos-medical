"""Bounded local diagnostic audit; never fetch missing reference data."""
import json
import sqlite3
from onkorag.development.local_cohort_handlers import CacheOnlyAdapter
from onkorag.integrations.patient_reference_structures import map_bundle_reference_structures

class DiagnosticAdapter(CacheOnlyAdapter):
    def __init__(self,cache):
        super().__init__(cache)
        self.occurrences=[]
    def map_sequence(self,variant,assembly):
        result=super().map_sequence(variant,assembly)
        if result.get('cache_requests'):
            self.occurrences.append(result['cache_requests'])
        return result

def audit(root):
    dataset=root/'experiments/evidence-variants-reviewed'
    manifest=json.loads((dataset/'input-manifest.json').read_text(encoding='utf-8'))
    adapter=DiagnosticAdapter(root/'data/fold-artifacts/variant-cache')
    outcomes=[];unique={};unresolved=0;mapped=0;occurrences=0
    for item in manifest:
        cid=item['case_id']
        if not isinstance(cid,str) or not cid or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in cid):
            raise ValueError('Invalid case identifier')
        casepath=dataset/'cases'/(cid+'.json')
        case=json.loads(casepath.read_text(encoding='utf-8')) if casepath.exists() else {}
        bundle=case.get('bundle') or json.loads((dataset/'bundles'/(cid+'.json')).read_text(encoding='utf-8'))
        adapter.occurrences=[]
        result=map_bundle_reference_structures(bundle,adapter,sequence_only=True)
        unresolved+=len(result['unresolved']);mapped+=len(result['structures'])
        occurrences+=len(adapter.occurrences)
        for requests in adapter.occurrences:
            for request in requests:unique[request['key']]=request
        outcomes.append((cid,json.dumps({'cache_requests_by_occurrence':adapter.occurrences})))
    stages={}
    for request in unique.values():stages[request['kind']]=stages.get(request['kind'],0)+1
    summary={'patients':len(manifest),'unresolved_variants':unresolved,'mapped_occurrences':mapped,
             'cache_gap_occurrences_with_exact_requests':occurrences,'unique_exact_requests':len(unique),
             'unique_requests_by_stage':stages,'known_transcript_identities':sum(r['transcript_identity'] is not None for r in unique.values()),
             'external_requests':0,'folds_submitted':0,'patient_facts_modified':False}
    with sqlite3.connect(root/'data/development-agent/specialists.sqlite') as db:
        db.execute('CREATE TABLE IF NOT EXISTS cohort_cache_request_diagnostics(case_id TEXT PRIMARY KEY,diagnostics TEXT)')
        db.executemany('INSERT OR REPLACE INTO cohort_cache_request_diagnostics VALUES(?,?)',outcomes)
        db.execute('CREATE TABLE IF NOT EXISTS cohort_cache_request_summary(id INTEGER PRIMARY KEY,summary TEXT)')
        db.execute('INSERT OR REPLACE INTO cohort_cache_request_summary VALUES(1,?)',(json.dumps(summary),))
    return summary
