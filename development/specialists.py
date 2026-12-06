"""Durable specialist orchestration. The reasoning supervisor decides; DeepSeek implements contracts."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import json
import sqlite3
import time

ROLES = {
 'training_data': {'goal':'Grow breast cohorts using reviewed cached rules', 'inputs':['growth_request'], 'outputs':['cohort'], 'questions':['Which cached population rules support longitudinal variation without inventing causality?', 'How do we preserve patient-level splits, two administered therapy episodes and time-indexed simulated survival?']},
 'variant_mapping': {'goal':'Efficiently approximate transcript, protein and structure', 'inputs':['patient','field_patch','candidate_feedback'], 'outputs':['structure','field_request','growth_request'], 'questions':['Which assembly, allele, strand, transcript version, phase and residue checks are missing?', 'Which missing FHIR fields should research populate, and which reference-protein approximations remain explicit?', 'Which patients need data expansion under reviewed rules?']},
 'research': {'goal':'Ask questions and select cohorts toward supported careplans', 'inputs':['patient','cohort','field_request'], 'outputs':['study','field_patch'], 'questions':['Should this question use within-patient time or between-patient cohorts?', 'Which pre-decision biomarkers, treatment lines, organ function and medication history determine eligibility and toxicity?', 'Can graph-edge policy rewards improve supported completeness without rewarding significance or target leakage?']},
 'drug_interaction': {'goal':'Visualize uncertain protein-drug interaction and exposure', 'inputs':['structure','study'], 'outputs':['interaction'], 'questions':['Do target identity, ligand chemistry and prepared structures support Boltz or docking?', 'Which binding kinetics, mass-balanced PK parameters and uncertainty ranges are available?', 'Do affinity, tumor exposure, selectivity and toxicity remain separate endpoints?']},
 'drug_synthesis': {'goal':'Prioritize feasible chemical edits with uncertainty', 'inputs':['interaction','study'], 'outputs':['candidate_feedback'], 'questions':['Which chemically valid edits improve a multiobjective score versus the unchanged drug?', 'Are fluorination and alternative edits supported by matched controls and AiZynthFinder routes?', 'Can candidate feedback be routed through variant mapping without becoming established therapy evidence?']},
}
ROUTES = {
 ('variant_mapping','training_data'):{'growth_request'},
 ('variant_mapping','research'):{'field_request'},
 ('training_data','research'):{'cohort'},
 ('research','training_data'):{'longitudinal_rule_set'},
 ('research','variant_mapping'):{'field_patch'},
 ('research','drug_interaction'):{'study'},
 ('variant_mapping','drug_interaction'):{'structure'},
 ('drug_interaction','drug_synthesis'):{'interaction'},
 ('research','drug_synthesis'):{'study'},
 ('drug_synthesis','variant_mapping'):{'candidate_feedback'},
}

@dataclass(frozen=True)
class Result:
 value: object = None
 errors: tuple = ()
 def map(self, fn):
  return self if self.errors else Result(fn(self.value))
 def bind(self, fn):
  if self.errors:return self
  result=fn(self.value)
  if not isinstance(result,Result):raise TypeError('bind requires Result')
  return result

class SpecialistHarness:
 def __init__(self, root):
  self.root=Path(root).resolve()
  self.path=self.root/'data/development-agent/specialists.sqlite'
  self.path.parent.mkdir(parents=True,exist_ok=True)
  with self.db() as db:
   db.executescript("""
    CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, sender TEXT, recipient TEXT, kind TEXT, payload TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS contracts(id TEXT PRIMARY KEY, role TEXT, spec TEXT, deps TEXT, status TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS traces(seq INTEGER PRIMARY KEY, event TEXT, entity TEXT, detail TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS rules(id TEXT PRIMARY KEY, content TEXT, version TEXT);
   """)
 def db(self):return sqlite3.connect(self.path,timeout=20)
 def trace(self,db,event,entity,detail):
  db.execute('INSERT INTO traces(event,entity,detail,created) VALUES(?,?,?,?)',(event,entity,json.dumps(detail,sort_keys=True),time.time()))
 def send(self,sender,recipient,kind,payload):
  if kind not in ROUTES.get((sender,recipient),set()):raise ValueError('Unsupported specialist route')
  if not isinstance(payload,dict) or payload.get('population')!='breast':raise ValueError('Breast-only payload required')
  if not payload.get('provenance'):raise ValueError('Provenance required')
  from .variant_evidence import attach as _attach_variant_evidence
  payload=_attach_variant_evidence(payload)
  if kind in {'structure','study','interaction','candidate_feedback','cohort','field_patch','longitudinal_rule_set'}:
   from .specialist_artifacts import assess_artifact
   verdict=assess_artifact(kind,payload)
   if verdict['status']!='ready':raise ValueError('Incomplete artifact: '+json.dumps(verdict))
  # Feedback cycles are explicitly bounded, not unbounded recursive inference.
  hop=payload.get('hop',0)
  if type(hop)!=int or not 0<=hop<=12:raise ValueError('Feedback hop budget exceeded')
  if kind=='growth_request' and payload.get('max_administered_therapies')!=2:raise ValueError('Growth must cap therapy episodes at two')
  body=json.dumps(payload,sort_keys=True,allow_nan=False)
  key=hashlib.sha256((sender+recipient+kind+body).encode()).hexdigest()
  with self.db() as db:
   cur=db.execute('INSERT OR IGNORE INTO messages VALUES(?,?,?,?,?,?)',(key,sender,recipient,kind,body,time.time()))
   if cur.rowcount:self.trace(db,'message',key,{'sender':sender,'recipient':recipient,'kind':kind})
  return key
 def ready_inputs(self,role,case_id):
  if role not in ROLES or not isinstance(case_id,str) or not case_id:raise ValueError('Role and case id required')
  required={'training_data':{'growth_request'},'drug_interaction':{'study','structure'},'drug_synthesis':{'study','interaction'}}.get(role,set())
  with self.db() as db:
   rows=db.execute('SELECT kind,payload FROM messages WHERE recipient=? ORDER BY created',(role,)).fetchall()
  inputs={kind:json.loads(body) for kind,body in rows if json.loads(body).get('case_id')==case_id}
  missing=sorted(required-set(inputs))
  return Result(inputs,tuple(missing)) if inputs else Result(errors=('No case-matched input',))
 def add_rule(self,rule,*,reviewed=False):
  from .rule_contract import validate_rule
  verdict=validate_rule(rule)
  if not reviewed or not verdict['valid']:raise ValueError('Reviewed valid rule required: '+str(verdict['errors']))
  body=json.dumps(rule,sort_keys=True,allow_nan=False);version=hashlib.sha256(body.encode()).hexdigest()
  with self.db() as db:
   old=db.execute('SELECT version FROM rules WHERE id=?',(rule['id'],)).fetchone()
   if old and old[0]!=version:raise ValueError('Rule revisions require a new versioned id')
   db.execute('INSERT OR IGNORE INTO rules VALUES(?,?,?)',(rule['id'],body,version))
  return version
 def compile(self,role,contract,*,supervisor_approved=False):
  if role not in ROLES or not supervisor_approved:raise ValueError('Supervisor-approved specialist contract required')
  # Fixed code-only surface; never allow model-generated shell commands or secret files.
  for key in ('id','question','spec','file','tests','acceptance'):
   if not contract.get(key):raise ValueError('Missing compiler field: '+key)
  if not isinstance(contract['tests'],list) or not isinstance(contract['acceptance'],list):raise ValueError('Lists required')
  rel=Path(contract['file'])
  target=(self.root/rel).resolve()
  if rel.is_absolute() or not target.is_relative_to(self.root/'src/onkorag') or target.suffix!='.py':raise ValueError('Target outside implementation boundary')
  if 'development' in rel.parts and rel.name not in {'rule_contract.py','specialist_rules.py','specialist_artifacts.py'}:raise ValueError('Generated code cannot change its controller')
  for test in contract['tests']:
   path=(self.root/test).resolve()
   if not path.is_relative_to(self.root/'tests') or path.suffix!='.py' or not path.is_file():raise ValueError('Independent existing tests required')
  deps=contract.get('depends_on',[])
  if not isinstance(deps,list) or contract['id'] in deps:raise ValueError('Invalid dependencies')
  test_hashes={test:hashlib.sha256((self.root/test).read_bytes()).hexdigest() for test in contract['tests']}
  payload={**contract,'test_hashes':test_hashes,'spec':contract['spec']+'\nAcceptance criteria: '+json.dumps(contract['acceptance'])+'\nPure code only; no patient data, credentials, IO or scientific planning.'}
  body=json.dumps(payload,sort_keys=True)
  with self.db() as db:
   for dependency in deps:
    if not db.execute('SELECT 1 FROM contracts WHERE id=?',(dependency,)).fetchone():raise ValueError('Unknown dependency')
   old=db.execute('SELECT spec,role FROM contracts WHERE id=?',(contract['id'],)).fetchone()
   if old and old!=(body,role):raise ValueError('Immutable contract id reused')
   cur=db.execute('INSERT OR IGNORE INTO contracts VALUES(?,?,?,?,?,?)',(contract['id'],role,body,json.dumps(deps),'approved',time.time()))
   if cur.rowcount:self.trace(db,'compiled',contract['id'],{'role':role,'acceptance':contract['acceptance']})
  return contract['id']
 def register_next_backlog(self,backlog_path):
  """Register the next unconsumed backlog contract; returns True if one was added."""
  path=Path(backlog_path)
  if not path.is_file():return False
  try:
   data=json.loads(path.read_text(encoding='utf-8'))
  except (OSError,ValueError):return False
  entries=data.get('contracts',[]) if isinstance(data,dict) else []
  with self.db() as db:
   existing={row[0] for row in db.execute('SELECT id FROM contracts').fetchall()}
  for entry in entries:
   role=entry.get('role');contract=entry.get('contract')
   if role not in ROLES or not isinstance(contract,dict) or contract.get('id') in existing:continue
   deps=contract.get('depends_on',[])
   if not isinstance(deps,list):continue
   try:
    self.compile(role,contract,supervisor_approved=True)
    return True
   except (ValueError,OSError):continue
  return False
 def restore_ready(self,registry,lookup):
  # Sequential compiler thread: expose one unfinished contract at a time.
  with self.db() as db:
   rows=db.execute('SELECT id,spec,deps,status,role FROM contracts ORDER BY created,id').fetchall()
   ready=None
   for key,body,deps,status,role in rows:
    task=lookup(key) or {};current=task.get('status',status)
    if current!=status:
     db.execute('UPDATE contracts SET status=? WHERE id=?',(current,key));self.trace(db,'integration_result',key,{'status':current})
    if current in {'verified','superseded'}:continue
    if ready is None and all((lookup(d) or {}).get('status')=='verified' for d in json.loads(deps)):
     candidate=json.loads(body)
     candidate['role']=role
     if any(hashlib.sha256((self.root/p).read_bytes()).hexdigest()!=h for p,h in candidate['test_hashes'].items()):raise ValueError('Independent tests changed; supervisor must recompile a new contract')
     ready=key;registry[key]=candidate
   return ready
 def snapshot(self):
  with self.db() as db:
   tasks=[{'id':a,'role':b,'status':c,'question':json.loads(d)['question']} for a,b,c,d in db.execute('SELECT id,role,status,spec FROM contracts ORDER BY created')]
   messages=[{'id':a,'from':b,'to':c,'kind':d} for a,b,c,d in db.execute('SELECT id,sender,recipient,kind FROM messages ORDER BY created DESC LIMIT 30')]
   counts={table:db.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ('rules','messages','traces','contracts')}
  seed_path=self.root/'data/development-agent/specialist-seeds.json'
  seeds=json.loads(seed_path.read_text(encoding='utf-8')).get('seeds',[]) if seed_path.exists() else []
  return {'seeds':seeds,'population':'breast','reasoning_owner':'Configured reasoning supervisor','implementation_owner':'DeepSeek','roles':ROLES,'routes':[{'from':a,'to':b,'artifacts':sorted(c)} for (a,b),c in ROUTES.items()], 'contracts':tasks,'messages':messages,'metrics':counts,'execution':'Specialist contracts use the existing sequential, stoppable patch controller; domain simulations require explicit adapters.'}
