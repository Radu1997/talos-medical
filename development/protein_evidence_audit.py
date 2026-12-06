"""Supervisor-reviewed local evidence materialization; no network adapters."""
import hashlib,json,sqlite3
from onkorag.integrations.protein_evidence_completeness import classify_evidence

def summarize_audit(audit):
    rows=[]
    for index,item in enumerate(audit['results']):
        rows.append({'id':'protein-candidate-'+str(index+1),**item.get('version_evidence',{}),
            'version_link':item.get('explicit_uniprot_version_links',0)>0,
            'protein_equal':item.get('matching_uniprot_protein_sequence',0)>0,
            'release_verified':False,'cds_translation_verified':False})
    result=classify_evidence(rows)
    steps={'version_link':'Provide an independently recorded versioned transcript-to-protein cross-reference.',
        'protein_equal':'Verify exact canonical protein equality against the referenced protein record.',
        'release_verified':'Provide a pinned assembly/release record tied to the transcript and protein evidence.',
        'cds_translation_verified':'Provide versioned transcript CDS and validate its full translation against the protein.',
        'version_provenance_missing':'Provide missing independently recorded expected and observed versions.',
        'version_mismatch':'Resolve conflicting versions without substituting records from a different release.'}
    for record in result['records']:
        record['resolution_steps']=[steps[reason] for reason in record['missing']]
    return {**result,'scope':'Local evidence audit only; linked versions describe the UniProt cross-reference, not an independently validated CDS.',
        'patient_facts_modified':False,'external_requests':0,'folds_submitted':0}

def handler(root,audit_path):
    def run(task):
        raw=audit_path.read_bytes();evidence=summarize_audit(json.loads(raw))
        evidence['source_audit_sha256']=hashlib.sha256(raw).hexdigest()
        with sqlite3.connect(root/'data/development-agent/specialists.sqlite') as db:
            db.execute('CREATE TABLE IF NOT EXISTS cohort_protein_evidence_audits(source_digest TEXT PRIMARY KEY,evidence TEXT)')
            db.execute('INSERT OR IGNORE INTO cohort_protein_evidence_audits VALUES(?,?)',(evidence['source_audit_sha256'],json.dumps(evidence)))
        return {'task_id':task['id'],'status':'completed','evidence':evidence,
            'interpretation':'Evidence inspection completed; unresolved candidates remain unresolved and no inference is authorized by this result.'}
    return run
