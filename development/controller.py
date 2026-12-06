"""Continuous, scope-bounded development controller with rollback and stop."""
import json,os,subprocess,sys,threading,time
from pathlib import Path
from . import agent
from .code_gate import check_source

class Controller:
 def __init__(self, roles=None, cohort_handlers=None, local_only=False, allow_compiler=None, fold_jobs=None, supervisor=None):
  from .specialists import ROLES
  self.supervisor=supervisor
  if supervisor is not None and roles is not None and set(supervisor.roles)!=(set(roles.split(',')) if isinstance(roles,str) else set(roles)):raise ValueError('Supervisor and controller roles must match')
  configured=os.getenv('ONKORAG_DEVELOPMENT_ROLES','variant_mapping') if roles is None else roles
  self.roles=set(configured.split(',')) if isinstance(configured,str) else set(configured)
  if not self.roles or not self.roles.issubset(ROLES):raise ValueError('Explicit known specialist roles required')
  self.lock=threading.RLock();self.stop_event=threading.Event();self.thread=None
  self.state={'status':'stopped','task':None,'cycles':0,'integrated':0,'rollbacks':0,'message':'Press Start to run the scoped improvement loop.'}
  self.attempts={};self.exhausted=set();self.signatures={};self.owner=None;self.next_assessment=0;self.retry_after={}
  self.operation_lock=threading.RLock();self.cohort_runtime=None;self.local_only=local_only
  self.allow_compiler=(not local_only) if allow_compiler is None else allow_compiler
  if type(self.allow_compiler) is not bool:raise ValueError('allow_compiler must be boolean')
  if local_only and cohort_handlers is None:
   from .local_cohort_handlers import inventory_handler, sequence_handler, minimal_genomics_handler, regulatory_annotation_handler, coverage_uncertainty_handler, cohort_imputation_handler, splice_isoform_fold_handler, variant_effect_vector_handler, tumour_projection_handler, uncertainty_heatmap_handler, spatial_embedding_handler, cellular_potts_tissue_handler
   from .research_longitudinal import public_evidence_handler, training_bridge_handler
   cohort_handlers={'inventory':inventory_handler(agent.ROOT,self.stop_event),'sequence_mapping':sequence_handler(agent.ROOT,self.stop_event),'minimal_genomics':minimal_genomics_handler(agent.ROOT,self.stop_event),'longitudinal_public_evidence':public_evidence_handler(agent.ROOT,self.stop_event),'longitudinal_training_bridge':training_bridge_handler(agent.ROOT,self.stop_event),'regulatory_annotation':regulatory_annotation_handler(agent.ROOT,self.stop_event),'coverage_uncertainty':coverage_uncertainty_handler(agent.ROOT,self.stop_event),'cohort_imputation':cohort_imputation_handler(agent.ROOT,self.stop_event),'splice_isoform_fold':splice_isoform_fold_handler(agent.ROOT,self.stop_event),'variant_effect_vector':variant_effect_vector_handler(agent.ROOT,self.stop_event),'tumour_projection':tumour_projection_handler(agent.ROOT,self.stop_event),'uncertainty_heatmap':uncertainty_heatmap_handler(agent.ROOT,self.stop_event),'spatial_embedding':spatial_embedding_handler(agent.ROOT,self.stop_event),'cellular_potts_tissue':cellular_potts_tissue_handler(agent.ROOT,self.stop_event)}
  self.boltz_authorized=fold_jobs is not None
  if fold_jobs is not None:
   from .cohort_fold_handler import fold_handler
   cohort_handlers=dict(cohort_handlers or {})
   cohort_handlers['mutant_folding']=fold_handler(agent.ROOT,self.stop_event,fold_jobs)
  if cohort_handlers is not None:
   from .cohort_runtime import CohortRuntime
   self.cohort_runtime=CohortRuntime(agent.ROOT/'data/development-agent/specialists.sqlite',cohort_handlers,self.stop_event,self.operation_lock)
   self.cohort_runtime.reset_crashed_claims()
 def snapshot(self):
  from .cohort_plan import snapshot
  with self.lock:state=dict(self.state)
  with agent.connect() as db:
   verified=db.execute("SELECT COUNT(*) FROM tasks WHERE status='verified'").fetchone()[0]
  state['session_integrated']=state.get('integrated',0)
  state['integrated']=verified
  return {**state,'active_roles':sorted(self.roles),'local_only':self.local_only,'allow_compiler':self.allow_compiler,'boltz_authorized':self.boltz_authorized,'provider_policy':('Approved scoped DeepSeek code compilation enabled; ' if self.allow_compiler else 'Code compilation disabled; ')+('verified mutant sequences may use configured Boltz; AlphaGenome regulatory annotation enabled' if self.boltz_authorized else 'patient processing uses local handlers only; external inference disabled'), 'fold_blocker':None if self.boltz_authorized else 'Local Boltz runtime unavailable; external fallback disabled','cohort_plan':snapshot(agent.ROOT), 'cohort_execution':self.cohort_runtime.snapshot() if self.cohort_runtime else {'status':'not_connected','missing_handlers':[]},'supervisor':self.supervisor.snapshot() if self.supervisor else {'status':'manual','model':None,'decisions':0}}
 def scoped_tasks(self):
  from .specialists import SpecialistHarness
  harness=SpecialistHarness(agent.ROOT)
  with harness.db() as db:
   rows=db.execute('SELECT id,role,spec,deps FROM contracts ORDER BY created,id').fetchall()
  tasks={}
  for key,role,body,deps in rows:
   if role not in self.roles:continue
   if not all((agent.get(d) or {}).get('status')=='verified' for d in json.loads(deps)):continue
   contract=json.loads(body)
   import hashlib
   if any(hashlib.sha256((agent.ROOT/p).read_bytes()).hexdigest()!=h for p,h in contract['test_hashes'].items()):continue
   tasks[key]=contract
  agent.TASKS.update(tasks)
  return tasks
 def supervisor_context(self):
  from .specialists import SpecialistHarness
  harness=SpecialistHarness(agent.ROOT)
  specialists=harness.snapshot()
  tasks=[{'id':key,'status':(agent.get(key) or {}).get('status','queued')} for key in sorted(agent.TASKS)[:40]]
  subgoals=[{'id':g['id'],'role':g.get('role'),'status':g.get('status'),'depends_on':g.get('depends_on',[])} for g in (self.cohort_runtime.snapshot().get('tasks',[]) if self.cohort_runtime else [])][:40]
  contracts=[{'id':t['id'],'role':t['role'],'status':t['status']} for t in specialists['contracts'] if t['role'] in self.roles][:40]
  messages=[{'id':m['id'],'from':m['from'],'to':m['to'],'kind':m['kind']} for m in specialists['messages'][:20]]
  refs={x['id'] for x in tasks+subgoals+contracts+messages}
  return {'active_roles':sorted(self.roles),'controller':{'status':self.state['status'],'cycles':self.state['cycles'],'integrated':self.state['integrated'],'rollbacks':self.state['rollbacks']},'tasks':tasks,'subgoals':subgoals,'contracts':contracts,'messages':messages,'evidence_refs':sorted(refs)}
 def supervisor_assessment(self):
  if self.supervisor is None or not hasattr(self.supervisor,'assessment'):raise ValueError('External supervisor session is not configured')
  return self.supervisor.assessment(self.supervisor_context())
 def submit_supervisor_decision(self,body):
  if self.supervisor is None or not hasattr(self.supervisor,'submit'):raise ValueError('External supervisor session is not configured')
  return self.supervisor.submit(self.supervisor_context(),body,self.dispatch_external_supervisor)
 def dispatch_external_supervisor(self,result):
  if self.stop_event.is_set():raise ValueError('Controller is stopped; decision was not dispatched.')
  return self.dispatch_supervisor(result,strict=True)
 def dispatch_supervisor(self,result,strict=False):
  if not result.get('executable'):return None
  action=result.get('action')
  try:
   if action=='wait':return None
   if action=='queue_subgoal':
    if not self.cohort_runtime:raise ValueError('No cohort runtime connected')
    self.cohort_runtime.queue_reviewed(result['subgoal_id']);return None
   if action=='followup':
    if not self.allow_compiler:raise ValueError('Code compiler disabled')
    from . import planner
    planner.restore()
    return planner.accept(result,supervisor_approved=True)
   if action=='compile_contract':
    if not self.allow_compiler:raise ValueError('Code compiler disabled')
    if result.get('role') not in self.roles:raise ValueError('Inactive specialist role')
    from .specialists import SpecialistHarness
    key=SpecialistHarness(agent.ROOT).compile(result['role'],result['contract'],supervisor_approved=True)
    ready=self.scoped_tasks()
    return key if key in ready else None
   raise ValueError('Unsupported supervisor action')
  except Exception as exc:
   self.set(message='Supervisor action rejected: '+type(exc).__name__+'. No scope was broadened.')
   if strict:raise
   return None
 def set(self,**values):
  with self.lock:
   self.state.update(values,updated=time.time())
   with agent.connect() as db:
    db.execute('CREATE TABLE IF NOT EXISTS controller_state (id INTEGER PRIMARY KEY, state TEXT)')
    db.execute('INSERT OR REPLACE INTO controller_state VALUES (1,?)',(json.dumps(self.state),))
 def start(self):
  with self.lock:
   if self.thread and self.thread.is_alive():return self.snapshot()
   agent.DB.parent.mkdir(parents=True,exist_ok=True)
   owner=(agent.DB.parent/'controller.lock').open('a+b')
   try:
    owner.seek(0);owner.write(b'0');owner.flush();owner.seek(0)
    if os.name=='nt':
     import msvcrt
     msvcrt.locking(owner.fileno(),msvcrt.LK_NBLCK,1)
    else:
     import fcntl
     fcntl.flock(owner.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
   except OSError:
    owner.close();raise ValueError('Another development controller owns the workspace')
   self.owner=owner
   try:
    self.scoped_tasks();self.recover()
    if {'variant_mapping','training_data'}.issubset(self.roles):
     from .cohort_plan import prepare
     prepare(agent.ROOT)
     if self.cohort_runtime:
      self.cohort_runtime.sync()
      for goal in self.cohort_runtime.snapshot()['tasks']:
       default_goals=('inventory','sequence_mapping','mutant_folding') if self.boltz_authorized else ('inventory','sequence_mapping')
       research_goals=('longitudinal_public_evidence','longitudinal_training_bridge') if 'research' in self.roles and (agent.ROOT/'data/research/longitudinal-public-rules.json').exists() else ()
       if goal['id'] in default_goals+research_goals and goal.get('status')=='pending_supervisor':self.cohort_runtime.queue_reviewed(goal['id'])
   except Exception:
    owner.close();self.owner=None;raise
   self.stop_event.clear();self.attempts={};self.exhausted=set()
   self.set(status='starting',message='Reassessing supported modules and test contracts.')
   self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
   return self.snapshot()
 def recover(self):
  pending=agent.DB.parent/'pending-patch.json'
  if not pending.exists():return
  item=json.loads(pending.read_text(encoding='utf-8'))
  allowed={t['file'] for t in agent.TASKS.values()}
  if item['file'] not in allowed:raise ValueError('Interrupted patch is outside current task scope')
  path=agent.ROOT/item['file']
  if path.exists() and agent.digest(path.read_text(encoding='utf-8'))==item['draft_hash']:
   if item['existed']:path.write_bytes(bytes.fromhex(item['original_hex']))
   else:path.unlink()
  elif (path.read_bytes() if path.exists() else None)!=(bytes.fromhex(item['original_hex']) if item['existed'] else None):
   raise ValueError('Interrupted patch has concurrent edits; automatic recovery refused')
  agent.update(item['task'],'tests_failed',report=json.dumps({'finding':'Recovered interrupted unverified patch; original restored.','next_question':'Can the patch pass the tests on a fresh attempt?'}))
  pending.unlink()
 def stop(self):
  self.stop_event.set();self.set(status='stopping' if self.thread and self.thread.is_alive() else 'stopped',message='No further patches will be applied. An in-flight provider call may take up to its timeout to return.')
  return self.snapshot()
 def tests(self,task):
  folder=agent.DB.parent/('autotest-'+str(time.time_ns()));folder.mkdir(parents=True)
  log=folder/'output.txt'
  with log.open('w',encoding='utf-8') as out:
   p=subprocess.Popen([sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider','--basetemp',str(folder/'temp'),*agent.TASKS[task]['tests']],cwd=agent.ROOT,stdout=out,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
   deadline=time.monotonic()+180
   while p.poll() is None:
    if self.stop_event.wait(.2) or time.monotonic()>deadline:
     p.terminate()
     try:p.wait(timeout=5)
     except subprocess.TimeoutExpired:p.kill();p.wait()
     return False,'Tests stopped or exceeded 180 seconds.'
  return p.returncode==0,log.read_text(encoding='utf-8',errors='replace')[-10000:]
 def apply(self,task):
  with self.operation_lock:return self._apply(task)
 def _apply(self,task):
  r=agent.get(task);path=agent.ROOT/agent.TASKS[task]['file']
  if not r or r['status']!='awaiting_review':return
  check_source(r['draft'])
  old=path.read_bytes() if path.exists() else None
  original=path.read_text(encoding='utf-8-sig') if old is not None else ''
  if agent.digest(original)!=r['base_hash']:raise ValueError('Source changed during delegation')
  if self.stop_event.is_set():return
  backup=agent.DB.parent/('backup-'+task+'-'+str(time.time_ns())+'.json')
  recovery={'task':task,'file':agent.TASKS[task]['file'],'original_hex':old.hex() if old is not None else '', 'existed':old is not None,'draft_hash':r['draft_hash']}
  backup.write_text(json.dumps(recovery),encoding='utf-8')
  pending=agent.DB.parent/'pending-patch.json';temp=pending.with_suffix('.tmp');temp.write_text(json.dumps(recovery),encoding='utf-8');temp.replace(pending)
  self.set(status='testing',task=task,message='Applying screened patch and running immutable tests.')
  agent.update(task,'testing');path.write_text(r['draft'],encoding='utf-8')
  ok=False;report='Interrupted before tests completed.'
  try:ok,report=self.tests(task)
  finally:
   if not ok or self.stop_event.is_set():
    if agent.digest(path.read_text(encoding='utf-8'))!=r['draft_hash']:raise ValueError('Concurrent edit detected; automatic rollback refused')
    if old is None:path.unlink()
    else:path.write_bytes(old)
    pending.unlink(missing_ok=True)
    self.set(rollbacks=self.state['rollbacks']+1)
    agent.update(task,'tests_failed',report=json.dumps({'output':report,'next_question':'Which contract failed, and what minimal correction addresses it?','rolled_back':True}))
   else:
    pending.unlink(missing_ok=True)
    self.set(integrated=self.state['integrated']+1)
    agent.update(task,'verified',report=json.dumps({'output':report,'finding':'Automatically screened, integrated and tested.','next_question':'Do changed inputs or new tests reveal another supported gap?'}))
 def _record_failure(self,task,exc):
  from .compiler import normalize_stage, normalize_error_type, normalize_provider, normalize_finish_reason
  stage=normalize_stage(getattr(exc,'stage',None))
  error_type=normalize_error_type(getattr(exc,'error_type',None))
  provider=normalize_provider(getattr(exc,'provider',None))
  finish_reason=normalize_finish_reason(getattr(exc,'finish_reason',None))
  retryable=bool(getattr(exc,'retryable',False))
  if stage!='unknown' and error_type!='unknown':
   report={'error_type':error_type,'stage':stage,'provider':provider,'finish_reason':finish_reason,'retryable':retryable,'next_question':'Can a smaller pure-data patch satisfy the contract and code gate?'}
  else:
   report={'error_type':normalize_error_type(type(exc).__name__),'next_question':'Can a smaller pure-data patch satisfy the contract and code gate?'}
  agent.update(task,'failed',report=json.dumps(report))
 def attempt_task(self,task):
  """Run one bounded delegation/apply attempt for task; shared by loop and tests."""
  if task not in agent.TASKS:raise ValueError('Unknown task')
  if task in self.exhausted:return False
  if self.attempts.get(task,0)>=3:
   self._exhaust(task);return False
  if not self.allow_compiler:raise RuntimeError('External compiler disabled')
  if self.stop_event.is_set():return False
  self.attempts[task]=self.attempts.get(task,0)+1
  self.set(status='delegating',task=task,message=agent.TASKS[task]['question'])
  try:
   agent.delegate(task)
   if self.stop_event.is_set():return False
   self.apply(task)
  except Exception as exc:
   if self.stop_event.is_set():return False
   self._record_failure(task,exc)
  if self.stop_event.is_set():return False
  status=(agent.get(task) or {}).get('status')
  if status=='verified':
   self.next_assessment=0
   return True
  if self.stop_event.is_set():return False
  if self.attempts.get(task,0)>=3:
   self._exhaust(task)
  else:
   self.retry_after[task]=time.monotonic()+min(600,30*2**min(self.attempts[task],4))
  return False
 def _exhaust(self,task):
  self.exhausted.add(task)
  prior={}
  row=agent.get(task)
  if row and row.get('report'):
   try:
    parsed=json.loads(row['report'])
    if isinstance(parsed,dict):prior=parsed
   except (TypeError,ValueError):prior={}
  report=dict(prior)
  report['finding']='Attempt cap reached for this controller start.'
  report['attempts']=self.attempts.get(task,0)
  report['retry_exhausted']=True
  report['next_question']='Review the contract and provider failures before a fresh controller start.'
  agent.update(task,'attempts_exhausted',report=json.dumps(report))
 def loop(self):
  try:
   while not self.stop_event.is_set():
    self.set(status='reassessing',task=None,cycles=self.state['cycles']+1,message='Checking task results and supported follow-up contracts.')
    selected=None
    eligible=self.scoped_tasks() if self.allow_compiler else {}
    for task,contract in eligible.items():
     paths=[agent.ROOT/contract['file'],*[agent.ROOT/x for x in contract['tests']]]
     signature=tuple(agent.digest(p.read_text(encoding='utf-8-sig')) if p.exists() else '' for p in paths)
     previous=self.signatures.get(task);self.signatures[task]=signature
     r=agent.get(task)
     if previous is not None and previous!=signature and r and r['status']=='verified':
      self.set(status='retesting',task=task,message='Source or tests changed; checking integration before requesting another patch.')
      ok,output=self.tests(task)
      if not ok and not self.stop_event.is_set():
       self.attempts[task]=0
       agent.update(task,'tests_failed',report=json.dumps({'output':output,'next_question':'What changed and which contract regressed?'}))
     if self.stop_event.is_set():break
    if self.stop_event.is_set():break
    for task in sorted(eligible,key=lambda name:self.attempts.get(name,0)):
     if task in self.exhausted:continue
     r=agent.get(task)
     if (not r or r['status'] not in ('verified','superseded','attempts_exhausted')) and time.monotonic()>=self.retry_after.get(task,0):selected=task;break
    if selected is None or time.monotonic()>=self.next_assessment:
     if time.monotonic()>=self.next_assessment:
      self.set(status='awaiting_supervisor',message='Collecting results for supervising assistant review.')
      try:
       if self.supervisor:
        result=self.supervisor.assess(self.supervisor_context())
        new_task=self.dispatch_supervisor(result) if not self.stop_event.is_set() else None
       else:
        from . import planner
        result=planner.reassess();new_task=planner.accept(result,supervisor_approved=True)
       if self.stop_event.is_set():break
       self.set(message=result.get('question') or result.get('summary') or result.get('reason','Reassessment complete.'))
       if new_task and new_task not in self.exhausted:selected=new_task
      except Exception as exc:self.set(message='Reassessment unavailable: '+type(exc).__name__+'. Retrying after cooldown.')
      self.next_assessment=time.monotonic()+120
     if selected is None:
      if self.allow_compiler:
       from .specialists import SpecialistHarness
       if SpecialistHarness(agent.ROOT).register_next_backlog(agent.ROOT/'data/development-agent/contract-backlog.json'):
        continue
      if self.cohort_runtime:
       self.set(status='checking_subgoals',message='Checking explicitly queued subgoals and registered executors.')
       runtime_result=self.cohort_runtime.tick()
       if runtime_result['status'] in ('completed','failed'):
        self.set(status='subgoal_result',task=runtime_result['task_id'],message='Subgoal execution result recorded: '+runtime_result['status'])
        if self.stop_event.wait(1):break
        continue
      self.set(status='awaiting_supervisor',message='Approved queue exhausted or cooling down. Waiting for supervising assistant questions; DeepSeek does not plan. Stop ends the loop.')
      if self.stop_event.wait(5):break
      continue
    self.attempt_task(selected)
    if self.stop_event.wait(1):break
  finally:
   self.set(status='stopped',task=None,message='Development loop stopped. Verified changes remain; failed patches were reverted.')
   if self.owner:self.owner.close();self.owner=None
