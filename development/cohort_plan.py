"""Supervisor-defined, durable subgoals. Planning does not submit inference jobs."""
import json
import time
from .specialists import SpecialistHarness

SUBGOALS = (
    ('inventory', 'variant_mapping', [], 'Inventory every patient and cache existing assembly, alleles, transcript and protein evidence; emit missing-input requests.'),
    ('longitudinal_public_evidence', 'research', ['inventory'], 'Validate supervisor-reviewed public-corpus aggregate rules for longitudinal biomarkers, progression and medication effects; no patient data or runtime fetching.'),
    ('longitudinal_training_bridge', 'training_data', ['longitudinal_public_evidence'], 'Bind reviewed aggregate rules to the local synthetic-data workflow with exactly 10 timestamps and careplans at indices 3 and 7.'),
    ('minimal_genomics', 'training_data', ['inventory'], 'Build the smallest reusable synthetic genomic scenarios from reviewed variants; keep simulated overlays separate from original patient facts and preserve provenance.'),
    ('sequence_mapping', 'variant_mapping', ['inventory'], 'Audit observed variants against cached assembly, allele, transcript and protein evidence; retain unresolved inputs. Synthetic scenarios require separate review.'),
    ('regulatory_annotation', 'variant_mapping', ['sequence_mapping'], 'Cache AlphaGenome annotation by normalized variant, assembly, ontology and model; annotate only distinct supported scenarios.'),
    ('mutant_folding', 'variant_mapping', ['sequence_mapping'], 'Run one Boltz worker and reuse folds by full sequence, model and inference settings; link every eligible patient to its scenario result.'),
    ('coverage_uncertainty', 'variant_mapping', ['regulatory_annotation', 'mutant_folding'], 'Inspect parser artifacts and preserve real pLDDT and PAE; mark missing confidence unavailable. Publish per-patient scenario coverage and simulated-input uncertainty; scenario coverage does not establish a complete phased patient haplotype.'),
    ('spatial_embedding', 'variant_mapping', ['regulatory_annotation'], 'Build cohort_spatial_embedding retaining per-tissue-track AlphaGenome modality values.'),
    ('cellular_potts_tissue', 'research', ['spatial_embedding'], 'Build a Cellular-Potts tissue simulator producing cohort_tissue_cells with a spatial uncertainty heatmap.'),
)

def prepare(root):
    harness = SpecialistHarness(root)
    dataset = root / 'experiments/evidence-variants-reviewed'
    manifest_path = dataset / 'input-manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else []
    inventory = {'patients': len(manifest), 'with_molecular_sequence': 0, 'without_molecular_sequence': 0, 'unreadable': 0}
    for item in manifest:
        cid = item.get('case_id', '')
        if not isinstance(cid, str) or not cid or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in cid):
            inventory['unreadable'] += 1
            continue
        try:
            case_path = dataset / 'cases' / (cid + '.json')
            case = json.loads(case_path.read_text(encoding='utf-8')) if case_path.exists() else {}
            bundle = case.get('bundle')
            if not bundle:
                bundle = json.loads((dataset / 'bundles' / (cid + '.json')).read_text(encoding='utf-8'))
            present = any(e.get('resource', {}).get('resourceType') == 'MolecularSequence' for e in bundle.get('entry', []))
            inventory['with_molecular_sequence' if present else 'without_molecular_sequence'] += 1
        except (OSError, ValueError, TypeError, AttributeError):
            inventory['unreadable'] += 1
    with harness.db() as db:
        db.execute('CREATE TABLE IF NOT EXISTS cohort_inventory (id INTEGER PRIMARY KEY, summary TEXT)')
        db.execute('INSERT OR REPLACE INTO cohort_inventory VALUES(1,?)', (json.dumps(inventory),))
        db.execute('CREATE TABLE IF NOT EXISTS cohort_subgoals (id TEXT PRIMARY KEY, role TEXT, deps TEXT, objective TEXT, status TEXT, created REAL)')
        for key, role, deps, objective in SUBGOALS:
            cur = db.execute('INSERT OR IGNORE INTO cohort_subgoals VALUES(?,?,?,?,?,?)',
                             (key, role, json.dumps(deps), objective, 'pending_supervisor', time.time()))
            if cur.rowcount:
                harness.trace(db, 'cohort_subgoal_requested', key, {'role': role, 'depends_on': deps})
        db.execute("UPDATE cohort_subgoals SET deps=?, objective=? WHERE id='sequence_mapping' AND status='pending_supervisor'", (json.dumps(['inventory']), SUBGOALS[2][3]))
    return snapshot(root)

def snapshot(root):
    path = root / 'data/development-agent/specialists.sqlite'
    if not path.exists():
        return {'status': 'not_started', 'subgoals': []}
    import sqlite3
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cohort_subgoals'").fetchone():
            return {'status': 'not_started', 'subgoals': []}
        rows = db.execute('SELECT id,role,deps,objective,status FROM cohort_subgoals ORDER BY created,id').fetchall()
        order = {goal[0]: index for index, goal in enumerate(SUBGOALS)}
        rows.sort(key=lambda row: order.get(row[0], len(order)))
        inventory = db.execute('SELECT summary FROM cohort_inventory WHERE id=1').fetchone()
        executions = {}
        cache_summary={};provenance_summary={}
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='cohort_cache_request_summary'").fetchone():
            row=db.execute('SELECT summary FROM cohort_cache_request_summary WHERE id=1').fetchone()
            if row:cache_summary=json.loads(row[0])
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='cohort_version_provenance_summary'").fetchone():
            row=db.execute('SELECT summary FROM cohort_version_provenance_summary WHERE id=1').fetchone()
            if row:provenance_summary=json.loads(row[0])
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='execution_tasks'").fetchone():
            executions = {k: json.loads(v) for k,v in db.execute('SELECT id,task FROM execution_tasks')}
    from onkorag.integrations.cohort_scheduler import select_next
    subgoals = [dict(id=k, role=r, depends_on=json.loads(d), objective=o, status=s) for k,r,d,o,s in rows]
    for goal in subgoals:
        execution = executions.get(goal['id'], {})
        goal['attempts'] = execution.get('attempts', 0)
        goal['status'] = execution.get('status',goal['status'])
        goal['execution_evidence'] = execution.get('result', {}).get('evidence')
        if goal['id']=='regulatory_annotation' and goal['status']!='completed':
            goal['objective']='AlphaGenome patient transmission awaits explicit authorization; no regulatory annotation is executing.'
        if goal['id']=='minimal_genomics' and goal['status']=='pending_supervisor':
            goal['objective']='Review and explicitly queue the installed local scenario-preview handler; approved simulated descriptors do not establish observed genomes or fold readiness.'
    scheduling = select_next(subgoals)
    next_objectives = {'status':'awaiting_compiler','actions':[]}
    compiler_state = root/'data/development-agent/state.sqlite'
    completed_contracts=set()
    if compiler_state.exists():
        with sqlite3.connect(compiler_state.as_uri()+'?mode=ro',uri=True) as db:
            completed_contracts={row[0] for row in db.execute("SELECT id FROM tasks WHERE status='verified'")}
            verified = db.execute("SELECT status FROM tasks WHERE id='cohort_mapping_gap_plan_v1'").fetchone()
        if verified and verified[0]=='verified':
            from onkorag.integrations.mapping_gap_plan import plan_mapping_gaps
            inventory_counts=json.loads(inventory[0]) if inventory else {}
            mapping_counts=executions.get('sequence_mapping',{}).get('result',{}).get('evidence',{})
            next_objectives=plan_mapping_gaps({
                'cache_missing':mapping_counts.get('cache_missing',0),
                'invalid_snvs':inventory_counts.get('unsupported_variant_occurrences',0),
                'unmapped_variants':mapping_counts.get('unresolved_variants',0),
                'verified_sequences':mapping_counts.get('mapped_variants',0),
                'local_boltz_available':executions.get('mutant_folding',{}).get('result',{}).get('evidence',{}).get('completed_jobs',0)>0})
    fold_counts=executions.get('mutant_folding',{}).get('result',{}).get('evidence',{})
    completed_folds=fold_counts.get('completed_jobs',0)
    if completed_folds>0:
        actions=[]
        unresolved=fold_counts.get('unresolved_variants',0)
        invalid=(json.loads(inventory[0]) if inventory else {}).get('unsupported_variant_occurrences',0)
        review=(json.loads(inventory[0]) if inventory else {}).get('patients_requiring_genomic_review',0)
        if unresolved:
            protein=cache_summary.get('unique_requests_by_stage',{}).get('protein_sequence',0)
            vep=cache_summary.get('unique_requests_by_stage',{}).get('variant_annotation',0)
            if protein:
                actions.append({'id':'resolve_protein_version_provenance','role':'variant_mapping','count':protein,'status':'awaiting_evidence',
                    'question':f'{protein} protein candidates need release-pinned transcript CDS and validated translation evidence; {provenance_summary.get("with_version_links",0)} have independently linked versions. No cache reuse is approved yet.'})
            if vep:
                actions.append({'id':'resolve_missing_annotation_evidence','role':'variant_mapping','count':vep,'status':'awaiting_evidence',
                    'question':f'{vep} exact VEP annotation requests remain missing locally. Identify authorized source evidence without inventing patient facts.'})
            if not protein and not vep:
                actions.append({'id':'review_unresolved_mapping_evidence','role':'variant_mapping','count':unresolved,'status':'awaiting_evidence',
                    'question':f'Review remaining evidence gaps for {unresolved} unresolved variant occurrences.'})
        if invalid:
            actions.append({'id':'review_unsupported_variants','role':'training_data','count':invalid,'status':'pending',
                'question':'Which unsupported variant records need a provenance-preserving training-data scenario or corrected source evidence?'})
        if review:
            actions.append({'id':'prepare_minimal_genomic_scenarios','role':'training_data','count':review,'status':'pending',
                'question':'Which reviewed minimal genomic scenarios can cover unresolved patients while remaining explicitly simulated?'})
        if 'publish_fold_uncertainty_v1' not in completed_contracts:
            actions.append({'id':'publish_fold_uncertainty','role':'variant_mapping','count':completed_folds,'status':'pending',
                'question':'Can the completed patient fold be published with its genuine pLDDT and PAE heatmap and canonical-background limitations?'})
        next_objectives={'status':'partial_complete' if unresolved else 'folds_complete','actions':actions,
            'folds_completed':completed_folds,'patients_with_folds':fold_counts.get('patients_with_folds',0),
            'unresolved_variants':unresolved,'confidence_complete':fold_counts.get('jobs_with_plddt',0)==completed_folds and fold_counts.get('jobs_with_pae',0)==completed_folds,
            'boltz_execution_authorized':True,'external_execution_allowed':False}
    from onkorag.development.cohort_fold_coverage import snapshot as fold_coverage_snapshot
    fold_coverage=fold_coverage_snapshot(root)
    return {'status': 'planned', 'inventory': json.loads(inventory[0]) if inventory else {}, 'subgoals': subgoals,
            'next_objectives':next_objectives,
            'patient_fold_coverage':fold_coverage,
            'scheduling': {**scheduling, 'readiness_only': True, 'reason': 'Scheduling view; controller cohort_execution reports registered handlers and execution results.'},
            'resource_policy': 'Reuse scenario annotations and sequence-keyed folds; at most two authorized Boltz workers; no automatic retries.',
            'execution': 'Registered local handlers audit genomic evidence and cached sequence mapping. Missing handlers remain blocked; recording a plan does not run inference.'}
