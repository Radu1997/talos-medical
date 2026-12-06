"""Authorized cohort submission of verified single-variant sequences."""
import json
import sqlite3
from onkorag.integrations.mutant_fold_request import build_mutant_fold_request


def fold_handler(root, stop_event, jobs):
    def run(task):
        import threading

        def _submit():
            database=root/'data/development-agent/specialists.sqlite'
            with sqlite3.connect(database, timeout=60) as db:
                rows=db.execute('SELECT case_id,result FROM cohort_sequence_mapping ORDER BY case_id').fetchall()
                db.execute('CREATE TABLE IF NOT EXISTS cohort_fold_results(case_id TEXT PRIMARY KEY,result TEXT)')
            counts={'patients':len(rows),'eligible_variant_occurrences':0,'unique_jobs':0,'completed_jobs':0,'failed_jobs':0,'unresolved_variants':0,'patients_with_folds':0}
            completed={}
            for cid,body in rows:
                mapping=json.loads(body); eligible=[]
                counts['unresolved_variants']+=len(mapping.get('unresolved',[]))
                for value in mapping.get('structures',[]):
                    try:
                        prepared=build_mutant_fold_request(value)
                        key=jobs._job_key(prepared['boltz_payload'])
                    except (ValueError,TypeError,KeyError):
                        counts['unresolved_variants']+=1;continue
                    eligible.append(value);counts['eligible_variant_occurrences']+=1
                    if key in completed:continue
                    if stop_event.is_set():return
                    ticket='cohort-'+key
                    result=jobs.start(ticket,[value],True)
                    completed[key]=result.get('status')
                    counts['unique_jobs']+=1
                    if result.get('status')=='completed':
                        counts['completed_jobs']+=1
                    elif result.get('status')=='failed':
                        counts['failed_jobs']+=1
                    # queued/running folds continue in the background worker; do not block the loop
                result=jobs.bind_existing(cid,eligible)
                if any(v.get('status')=='completed' for v in result.get('variants',[])):counts['patients_with_folds']+=1
                if mapping.get('unresolved'):result['unresolved_mapping_count']=len(mapping['unresolved'])
                durable={**result,'variants':[{k:v[k] for k in ('job_id','status','reason','gene') if k in v} for v in result.get('variants',[])]}
                with sqlite3.connect(database, timeout=60) as db:
                    db.execute('INSERT OR REPLACE INTO cohort_fold_results VALUES(?,?)',(cid,json.dumps(durable)))

        threading.Thread(target=_submit, daemon=True).start()
        return {'task_id':task['id'],'status':'completed',
                'evidence':{'status':'submitted_background'},
                'interpretation':'Cohort fold submission dispatched to a background worker; folds run on the GPU and results persist as they complete.'}
    return run
