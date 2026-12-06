"""Current persisted subgoals, separate from historical compiler attempts."""
MOLECULAR_STATE_FIELDS = {
    'status', 'reason', 'patients', 'timestamps', 'molecular_states', 'minimum_variants_per_state',
    'molecular_variant_states', 'molecular_events', 'protein_abundance_states',
    'gene_expression_measurements', 'careplan_proposal_indices', 'administered_therapy_inferred',
    'temporal_states_observed', 'patient_facts_modified', 'source_resources_preserved',
    'gpu_jobs_launched', 'external_requests',
}


def development_status(history, controller, specialists, molecular_state=None):
    active = set(controller.get('active_roles', []))
    goals = controller.get('cohort_plan', {}).get('subgoals', [])
    statuses = {g['id']: g.get('status') for g in goals}
    questions = []
    verified={t['id'] for t in history.get('tasks',[]) if t.get('status')=='verified'}
    evidence=controller.get('cohort_plan',{}).get('next_objectives',{})
    completed_history=[]
    for g in goals:
        if g.get('role') not in active: continue
        if g.get('status') == 'completed':
            completed_history.append(g);continue
        if g['id']=='coverage_uncertainty' and 'publish_fold_uncertainty_v1' in verified and evidence.get('confidence_complete'):
            completed_history.append({**g,'display_status':'completed_from_durable_evidence'});continue
        deps = list(g.get('depends_on', []))
        questions.append({'id':g['id'], 'role':g['role'], 'question':g.get('objective',''),
            'status':g.get('status','pending_supervisor'), 'depends_on':deps, 'execution_evidence':g.get('execution_evidence'),
            'blocked_by':[d for d in deps if statuses.get(d) != 'completed'],
            'executing':g.get('status') == 'running' and controller.get('task') == g['id']})
    known={q['id'] for q in questions}
    for action in controller.get('cohort_plan', {}).get('next_objectives', {}).get('actions', []):
        if action.get('role') not in active or action.get('status') == 'completed' or action.get('id') in known: continue
        if action.get('id')=='publish_fold_uncertainty' and 'publish_fold_uncertainty_v1' in verified:continue
        question=action.get('question') or action.get('id','').replace('_',' ').capitalize()
        questions.append({'id':action.get('id'), 'role':action.get('role'), 'question':question,
            'status':action.get('status','pending'), 'depends_on':[], 'execution_evidence':{'count':action.get('count',0)},
            'blocked_by':[], 'executing':False})
    return {**history, 'historical_status':history.get('status'), 'status':controller.get('status','unavailable'),
            'questions':[q['question'] for q in questions], 'development_questions':questions,
            'completed_subgoal_history':completed_history,
            'activity':{'status':controller.get('status'),'executing':controller.get('status') in ('delegating','testing','retesting'),
                        'task':controller.get('task'),'updated':controller.get('updated'),
                        'message':'Waiting for supervisor action; no compiler task is executing.' if controller.get('status')=='awaiting_supervisor' else controller.get('message','')},
            'controller':controller, 'specialists':specialists,
            'molecular_state':{key:value for key,value in (molecular_state or {'status':'unavailable'}).items()
                               if key in MOLECULAR_STATE_FIELDS}}
