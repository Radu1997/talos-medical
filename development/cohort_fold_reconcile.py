"""Reconcile durable fold artifacts; never submit or execute a prediction."""
import hashlib
import json
import sqlite3
import time
from onkorag.integrations.mutant_fold_request import build_mutant_fold_request


def reconcile(root):
    database=root/'data/development-agent/specialists.sqlite'
    counts={'patients':0,'eligible_variant_occurrences':0,'unique_jobs':0,'completed_jobs':0,
            'failed_jobs':0,'unresolved_variants':0,'patients_with_folds':0,
            'jobs_with_plddt':0,'jobs_with_pae':0,'unavailable_jobs':0}
    artifacts={}; links=[]
    with sqlite3.connect(database) as db:
        mappings=db.execute('SELECT case_id,result FROM cohort_sequence_mapping ORDER BY case_id').fetchall()
    counts['patients']=len(mappings)
    for cid,body in mappings:
        mapped=json.loads(body); references=[]
        counts['unresolved_variants']+=len(mapped.get('unresolved',[]))
        for mapping in mapped.get('structures',[]):
            try:prepared=build_mutant_fold_request(mapping)
            except (ValueError,TypeError,KeyError):
                counts['unresolved_variants']+=1;continue
            identity={'boltz_payload':prepared['boltz_payload'],'model_version':'boltz-2.2.1'}
            key=hashlib.sha256(json.dumps(identity,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:24]
            counts['eligible_variant_occurrences']+=1
            if key not in artifacts:
                try:
                    value=json.loads((root/'data/mutant-fold-jobs'/key/'result.json').read_text(encoding='utf-8'))
                    if not isinstance(value,dict):raise ValueError('Invalid artifact')
                except (OSError,ValueError):value={'status':'unavailable'}
                # A status string alone is insufficient evidence of a parsed fold.
                if value.get('status')=='completed' and (value.get('job_id')!=key or not isinstance(value.get('backbone'),list) or not value['backbone']):
                    value={'status':'unavailable'}
                artifacts[key]=value
            value=artifacts[key]
            references.append({'job_id':key,'status':value.get('status','unavailable'),'gene':mapping.get('gene')})
        done=bool(references) and all(r['status']=='completed' for r in references)
        has_folds=any(r['status']=='completed' for r in references)
        counts['patients_with_folds']+=has_folds
        status='completed' if done and not mapped.get('unresolved') else 'partial' if has_folds else 'unresolved' if not references else 'failed' if all(r['status']=='failed' for r in references) else 'unavailable'
        links.append((cid,json.dumps({'status':status,'variants':references,'unresolved_mapping_count':len(mapped.get('unresolved',[]))})))
    counts['unique_jobs']=len(artifacts)
    for value in artifacts.values():
        status=value.get('status')
        counts['completed_jobs' if status=='completed' else 'failed_jobs' if status=='failed' else 'unavailable_jobs']+=1
        if status=='completed':
            counts['jobs_with_plddt']+=any(isinstance(r,dict) and isinstance(r.get('plddt'),(int,float)) and not isinstance(r.get('plddt'),bool) and 0<=r['plddt']<=100 for r in value['backbone'])
            pae=value.get('uncertainty',{}).get('pae',{})
            counts['jobs_with_pae']+=pae.get('status')=='available' and isinstance(pae.get('matrix'),list) and bool(pae['matrix'])
    with sqlite3.connect(database) as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute("SELECT task,token FROM execution_tasks WHERE id='mutant_folding'").fetchone()
        if not row:raise ValueError('Cohort execution task missing')
        task=json.loads(row[0])
        if task.get('status')=='running' or row[1]:raise ValueError('Fold execution still active')
        db.execute('CREATE TABLE IF NOT EXISTS cohort_reconciliation_history(id TEXT PRIMARY KEY,previous_task TEXT,previous_links TEXT,created REAL)')
        previous_links=db.execute('SELECT case_id,result FROM cohort_fold_results ORDER BY case_id').fetchall()
        history_id=hashlib.sha256((row[0]+json.dumps(previous_links)).encode()).hexdigest()
        evidence={**counts,'reconciled_from_durable_artifacts':True}
        if task.get('result',{}).get('evidence')==evidence:
            return counts
        db.execute('INSERT OR IGNORE INTO cohort_reconciliation_history VALUES(?,?,?,?)',(history_id,row[0],json.dumps(previous_links),time.time()))
        task['result']={**task.get('result',{}),'task_id':'mutant_folding','status':'completed','evidence':evidence,
                        'interpretation':'Reconciled existing fold artifacts; no inference submitted. Coverage counts retain unresolved patients.'}
        task['status']='completed'
        db.execute("UPDATE execution_tasks SET task=? WHERE id='mutant_folding'",(json.dumps(task),))
        db.executemany('INSERT OR REPLACE INTO cohort_fold_results VALUES(?,?)',links)
        db.execute("UPDATE cohort_subgoals SET status='completed' WHERE id='mutant_folding'")
    return counts
