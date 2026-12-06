"""Materialize the one explicitly approved local abstraction; never infer approval."""
import json
import sqlite3
from onkorag.integrations.reviewed_abstraction_registry import validate_registry

APPROVED_ID='abstraction-929b140c6da78eb0cef62ac7a438aadb92db8c8ad874f4824d27dcacc4c32e29'
EVIDENCE=[
 'normalized_snv_sha256:54aeecdc0db35d5aa518f183b7428470bf066a9886f4dbe40d6d270e83a2e1a7',
 'verified_mapping_sha256:b60c2edd0a98cd14234f59475214a6a87056d8d2c41377d02e1af8cb6797bb44',
 'mutant_request_provenance_sha256:edd64e3aa9036b02430c9bc4070fae0ba823ffb69bdf014e0236e09bd39f00b8']

def materialize(root):
    path=root/'data/development-agent/specialists.sqlite'
    with sqlite3.connect(path) as db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('SELECT candidate FROM variant_abstraction_candidates WHERE id=?',(APPROVED_ID,)).fetchone()
        if not row:raise ValueError('Approved pending abstraction missing')
        candidate=json.loads(row[0])
        expected={'id':APPROVED_ID,'variant_key':APPROVED_ID.removeprefix('abstraction-'),
                  'normalization_version':'snv_contract_sha256:20222642e393d0a8866aaee386adcea03797f4fb3dc0742c7bcb0166b40d2bcf',
                  'source_ref':EVIDENCE[1],'boltz_model':'boltz-2.2.1'}
        if any(candidate.get(key)!=value for key,value in expected.items()) or candidate.get('normalized') is not True:
            raise ValueError('Approved abstraction identity or normalization changed')
        if candidate.get('review_status')!='pending' or candidate.get('evidence_refs')!=EVIDENCE or candidate.get('assembly')!='GRCh37':
            raise ValueError('Candidate differs from explicitly reviewed evidence')
        if candidate.get('alphagenome_model')!='unselected_not_authorized' or candidate.get('ontology_terms')!=['UBERON:0008367']:
            raise ValueError('Planning model or ontology scope changed')
        approved={**candidate,'review_status':'approved','reviewer':'codex-supervisor',
                  'review_id':'2026-11-05-reviewed-abstraction-001','reviewed_rule_ids':['reviewed_abstraction_registry_v1']}
        validated=validate_registry([approved])
        if len(validated['approved'])!=1 or validated['unresolved']:raise ValueError('Registry validation failed')
        approved={**validated['approved'][0],'rule_version':'reviewed_abstraction_registry_v1',
                  'scope':'canonical_background_single_snv_simulation_only','observed_genome':False,
                  'full_patient_haplotype':False,'phase':'unknown','fold_ready':False,
                  'alphagenome_authorized':False,'alphagenome_compatible':False,'ontology_planning_only':True}
        body=json.dumps(approved,sort_keys=True)
        db.execute('CREATE TABLE IF NOT EXISTS reviewed_variant_abstractions(id TEXT PRIMARY KEY,abstraction TEXT)')
        existing=db.execute('SELECT abstraction FROM reviewed_variant_abstractions WHERE id=?',(APPROVED_ID,)).fetchone()
        if existing and existing[0]!=body:raise ValueError('Immutable approved record differs; refusing overwrite')
        db.execute('INSERT OR IGNORE INTO reviewed_variant_abstractions VALUES(?,?)',(APPROVED_ID,body))
    return {'approved_records_materialized':1,'review_id':approved['review_id'],'phase':'unknown','fold_ready':False,
            'alphagenome_authorized':False,'alphagenome_compatible':False,'external_requests':0,'folds_submitted':0}
