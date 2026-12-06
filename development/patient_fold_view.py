"""Read-only patient view of durable fold links; no inference entry points."""
import json
import re
import sqlite3

LIMITATION = 'Single-variant prediction on a canonical reference background; phase and full patient haplotype remain unresolved. Model confidence is not clinical certainty.'


def load_patient_folds(root, case_id):
    if not isinstance(case_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',case_id):
        raise ValueError('Invalid case ID')
    result={'status':'unresolved','variants':[],'reason':'no_durable_patient_fold','interpretation':LIMITATION}
    database=root/'data/development-agent/specialists.sqlite'
    if not database.is_file():return result
    try:
        with sqlite3.connect(database.as_uri()+'?mode=ro',uri=True) as db:
            row=db.execute('SELECT result FROM cohort_fold_results WHERE case_id=?',(case_id,)).fetchone()
        if not row:return result
        links=json.loads(row[0])
    except (sqlite3.Error,ValueError,TypeError):return result
    for link in links.get('variants',[]):
        key=link.get('job_id')
        if not isinstance(key,str) or not re.fullmatch('[a-f0-9]{24}',key):continue
        try:
            artifact=json.loads((root/'data/mutant-fold-jobs'/key/'result.json').read_text(encoding='utf-8'))
            if artifact.get('job_id')!=key:continue
            status=artifact.get('status')
            if status!='completed':
                result['variants'].append({'job_id':key,'status':status if status in ('failed','queued','running') else 'unresolved'})
                continue
            backbone=artifact.get('backbone')
            if not isinstance(backbone,list) or not backbone:continue
            # Restrict public fields, including nested metadata, to avoid exposing
            # private reference/mutant sequence material from artifact extensions.
            clean_backbone=[{k:r[k] for k in ('xyz','chain','residue','amino_acid','insertion_code','plddt') if k in r} for r in backbone if isinstance(r,dict)]
            if not clean_backbone:continue
            variant={'job_id':key,'status':'completed','backbone':clean_backbone,'ligand_atoms':[],
                     'structure_kind':'single_variant_mutant_prediction','patient_specific':False,
                     'complete_patient_haplotype':False,'phase_status':'unknown_not_selected','interpretation':LIMITATION}
            for key_name in ('highlight_residue','model_version'):
                if key_name in artifact:variant[key_name]=artifact[key_name]
            variant['gene']=link.get('gene')
            mutation=artifact.get('mutation',{})
            variant['mutation']={k:mutation[k] for k in ('residue','reference','alternate','label') if k in mutation}
            provenance=artifact.get('provenance',{})
            variant['provenance']={k:provenance[k] for k in ('gene','transcript','protein_id','uniprot','reference_sequence_sha256','mutant_sequence_sha256') if k in provenance}
            confidence=artifact.get('uncertainty',{})
            pae=confidence.get('pae',{})
            variant['uncertainty']={'plddt':{'status':'available' if any(r.get('plddt') is not None for r in clean_backbone) else 'unavailable'},'pae':{'status':'unavailable'}}
            from onkorag.integrations.fold_uncertainty_summary import summarize_uncertainty
            variant['uncertainty_summary']=summarize_uncertainty(clean_backbone,pae.get('matrix') if pae.get('status')=='available' else None)
            variant['uncertainty']['plddt']['status']=variant['uncertainty_summary']['plddt']['status']
            variant['uncertainty']['pae']={'status':variant['uncertainty_summary']['pae']['status'],'units':'angstrom','source':'Boltz output artifact','full_matrix_retained_in_durable_artifact':True}
            result['variants'].append(variant)
        except (OSError,ValueError,TypeError,AttributeError):continue
    unresolved=links.get('unresolved_mapping_count',0)
    result['unresolved_mapping_count']=unresolved
    statuses=[v['status'] for v in result['variants']]
    if statuses and all(s=='completed' for s in statuses) and not unresolved:result['status']='completed'
    elif 'completed' in statuses:result['status']='partial'
    elif any(s in ('queued','running') for s in statuses):result['status']='running'
    elif statuses and all(s=='failed' for s in statuses):result['status']='failed'
    if result['status']!='unresolved':result.pop('reason',None)
    return result
