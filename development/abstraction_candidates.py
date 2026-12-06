"""Derive pending abstraction reviews from verified local evidence only."""
import hashlib
import json
import sqlite3
from onkorag.integrations.mutant_fold_request import build_mutant_fold_request


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def derive_pending_candidates(root):
    path=root/'data/development-agent/specialists.sqlite'
    normalization_version='snv_contract_sha256:'+hashlib.sha256((root/'src/onkorag/integrations/snv_contract.py').read_bytes()).hexdigest()
    with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
        mappings=db.execute('SELECT case_id,result FROM cohort_sequence_mapping ORDER BY case_id').fetchall()
        audits={cid:json.loads(body) for cid,body in db.execute('SELECT case_id,audit FROM cohort_patient_eligibility')}
    candidates={};rejected=0;occurrences=0;unresolved=0
    for cid,body in mappings:
        mapped=json.loads(body);unresolved+=len(mapped.get('unresolved',[]))
        observed=[x.get('variant',{}) for x in audits.get(cid,{}).get('variants',[]) if x.get('status')=='normalized_snv']
        for mapping in mapped.get('structures',[]):
            try:
                if mapping.get('status')!='mapped_reference_sequence' or mapping.get('sequence_verified') is not True or mapping.get('structure_kind')!='canonical_reference_sequence':raise ValueError('Unverified identity')
                variant=mapping['variant'];assembly=mapping['assembly']
                matching=[v for v in observed if v.get('assembly')==assembly and all(v.get(k)==variant.get(k) for k in ('chromosome','position','ref','alt'))]
                if not matching:raise ValueError('No normalized source evidence match')
                prepared=build_mutant_fold_request(mapping)
                abstract_key=digest({'assembly':assembly,'normalized_variant':matching[0],'sequence_provenance':prepared['provenance']})
                evidence=['normalized_snv_sha256:'+digest(matching[0]),'verified_mapping_sha256:'+digest(mapping),
                          'mutant_request_provenance_sha256:'+digest(prepared['provenance'])]
                record={'id':'abstraction-'+abstract_key,'variant_key':abstract_key,'review_status':'pending','reviewer':'','review_id':'',
                        'evidence_refs':evidence,'reviewed_rule_ids':[],'normalized':True,'assembly':assembly,
                        'normalization_version':normalization_version,'ontology_terms':['UBERON:0008367'],
                        'alphagenome_model':'unselected_not_authorized','boltz_model':'boltz-2.2.1','source_ref':evidence[1],
                        'phase':'unknown','fold_ready':False,'scope':'canonical_single_variant_only'}
                if abstract_key not in candidates:candidates[abstract_key]={'record':record,'occurrences':0}
                candidates[abstract_key]['occurrences']+=1;occurrences+=1
            except (ValueError,TypeError,KeyError):rejected+=1
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS variant_abstraction_candidates(id TEXT PRIMARY KEY,candidate TEXT)')
        for item in candidates.values():
            record=item['record'];body=json.dumps(record,sort_keys=True)
            existing=db.execute('SELECT candidate FROM variant_abstraction_candidates WHERE id=?',(record['id'],)).fetchone()
            if existing and existing[0]!=body:raise ValueError('Pending abstraction identity conflicts with existing immutable record')
            db.execute('INSERT OR IGNORE INTO variant_abstraction_candidates VALUES(?,?)',(record['id'],body))
    return {'patients':len(mappings),'unchanged_unresolved_variants':unresolved,'supported_occurrences':occurrences,
            'rejected_mapping_records':rejected,'pending_candidates':len(candidates),'approved_candidates':0,
            'external_requests':0,'folds_submitted':0,'review_packets':list(candidates.values())}
