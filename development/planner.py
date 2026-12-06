"""Supervisor-authored follow-ups; no autonomous model planning."""
import json
from . import agent

BASES=('medication_reference_robustness','icu_timestamp_integrity','external_supervisor_handoff','external_supervisor_idle_revision')

def restore():
 from .specialists import SpecialistHarness
 SpecialistHarness(agent.ROOT).restore_ready(agent.TASKS,agent.get)
 with agent.connect() as db:
  db.execute('CREATE TABLE IF NOT EXISTS followups (id TEXT PRIMARY KEY, parent TEXT, question TEXT, spec TEXT)')
  db.execute('CREATE TABLE IF NOT EXISTS supervisor_approvals (id TEXT PRIMARY KEY)')
  rows=db.execute('SELECT f.id,f.parent,f.question,f.spec FROM followups f JOIN supervisor_approvals a ON a.id=f.id').fetchall()
 for key,parent,question,spec in rows:
  if parent in BASES:agent.TASKS[key]={**agent.TASKS[parent],'question':question,'spec':spec}

def accept(result, *, supervisor_approved=False):
 if result.get('action')=='wait':return None
 if not supervisor_approved:raise ValueError('Follow-ups require supervising assistant approval')
 parent=result.get('parent')
 if parent not in BASES:raise ValueError('Planner selected an unsupported boundary')
 question=result.get('question');finding=result.get('finding')
 if not all(isinstance(x,str) and 10<=len(x)<=2000 for x in (question,finding)):raise ValueError('Follow-up requires a concrete question and finding')
 key='followup_'+agent.digest(parent+question+finding)[:16]
 if key in agent.TASKS:return None
 base=agent.TASKS[parent]
 spec=base['spec']+'\nInvestigate this engineering finding; preserve every existing contract. Do not change behavior unless the finding is reproducible. Finding: '+finding
 with agent.connect() as db:
  db.execute('INSERT OR REPLACE INTO followups VALUES (?,?,?,?)',(key,parent,question,spec))
  db.execute('INSERT OR REPLACE INTO supervisor_approvals VALUES (?)',(key,))
 agent.TASKS[key]={**base,'question':question,'spec':spec}
 agent.update(key,'queued',report=json.dumps({'finding':finding,'next_question':question}))
 return key

def reassess():
 """Record the need for supervisor reasoning; never call a model here."""
 restore()
 return {'action':'wait','reason':'Awaiting supervising assistant reasoning. DeepSeek implements approved programming contracts only.'}
