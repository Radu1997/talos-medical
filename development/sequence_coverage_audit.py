"""Local planning over recorded mapping evidence; no new mapping or networking."""
import hashlib
import json
import sqlite3
from onkorag.integrations.sequence_coverage_plan import plan_sequence_coverage
from onkorag.integrations.mutant_fold_request import build_mutant_fold_request


def audit_coverage(root):
    path=root/'data/development-agent/specialists.sqlite'
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        stored=db.execute('SELECT case_id,result FROM cohort_sequence_mapping ORDER BY case_id').fetchall()
    rows=[];original_unresolved=0
    for cid,body in stored:
        mapped=json.loads(body)
        for i,item in enumerate(mapped.get('unresolved',[])):
            original_unresolved+=1
            reason=item.get('reason','unknown')
            classified=('cache_missing' if reason=='local_reference_cache_missing_or_invalid' else
                        'invalid_snv' if reason=='variant_normalization_failed' else
                        'no_exact_sequence_match' if reason.startswith('No exact transcript/UniProt/') else 'other')
            rows.append({'id':cid+':unresolved:'+str(i),'reason':classified,
                         'cache_requests':item.get('cache_requests',[])})
        for i,mapping in enumerate(mapped.get('structures',[])):
            row={'id':cid+':mapped:'+str(i)}
            try:
                prepared=build_mutant_fold_request(mapping)
                if mapping.get('status')!='mapped_reference_sequence' or mapping.get('sequence_verified') is not True or mapping.get('structure_kind')!='canonical_reference_sequence':
                    raise ValueError('Sequence identity evidence missing')
                key=hashlib.sha256(json.dumps(prepared['provenance'],sort_keys=True).encode()).hexdigest()
                row['candidate']={'key':key,'sequence_verified':True,'canonical':True,'residue_verified':True,
                                  'alleles_verified':True,'protein_identity_verified':True}
            except (ValueError,TypeError,KeyError):row['reason']='insufficient_verified_evidence'
            rows.append(row)
    plan=plan_sequence_coverage(rows)
    counts={}
    for row in plan['unresolved']:counts[row['action']]=counts.get(row['action'],0)+1
    summary={'patients':len(stored),'original_unresolved_variants':original_unresolved,
             'retained_unresolved_variants':len(plan['unresolved']),
             'unique_supported_candidates':len(plan['supported_candidates']),
             'supported_occurrences':sum(len(r['row_ids']) for r in plan['supported_candidates']),
             'unique_explicit_cache_requests':len(plan['cache_work']), 'next_actions':counts,
             'new_sequences_inferred':0,'folds_submitted':0,'external_requests':0,
             'limitation':'Supported candidates are existing single-variant canonical-background evidence; phase and full patient haplotype remain unknown.'}
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS cohort_sequence_coverage_plan(id INTEGER PRIMARY KEY,plan TEXT,summary TEXT)')
        db.execute('INSERT OR REPLACE INTO cohort_sequence_coverage_plan VALUES(1,?,?)',(json.dumps(plan),json.dumps(summary)))
    return summary
