"""Bounded, model-backed orchestration decisions with durable audit records.

The supervisor proposes one action. Controller and SpecialistHarness retain all
execution, scope, test and rollback authority. No hidden reasoning is requested.
"""
from pathlib import Path
import json
import threading
import time

from onkorag.development.specialists import ROLES


def _latest_jsonl(path, maximum=4000):
    """Return the last record of a JSONL audit file as bounded text, or None."""
    if not path.is_file():
        return None
    last = None
    try:
        with path.open('r', encoding='utf-8') as stream:
            for line in stream:
                line = line.strip()
                if not line:
                    continue
                try:
                    last = json.loads(line)
                except json.JSONDecodeError:
                    continue
    except OSError:
        return None
    if last is None:
        return None
    return json.dumps(last, ensure_ascii=False, sort_keys=True)[:maximum]

ACTIONS = {'wait', 'queue_subgoal', 'followup', 'compile_contract'}
FIELDS = {'action', 'summary', 'finding', 'evidence_refs', 'unknowns', 'subgoal_id',
          'parent', 'question', 'role', 'contract'}
def _text(value, name, maximum=2000, minimum=0):
    if not isinstance(value, str) or not minimum <= len(value) <= maximum:
        raise ValueError('Invalid supervisor field: ' + name)
    return value


def _refs(value, known):
    if not isinstance(value, list) or len(value) > 20:
        raise ValueError('Invalid evidence references')
    if any(not isinstance(item, str) or item not in known for item in value):
        raise ValueError('Unknown supervisor evidence reference')
    return value


def supervisor_brief(root):
    """Load the sole supervisor charter; no other agent project is inherited."""
    path = Path(root).resolve() / 'agent-projects/reasoning_supervisor.md'
    brief = path.read_text(encoding='utf-8').strip()
    if not brief:
        raise ValueError('Reasoning supervisor brief is empty')
    return brief + '\nReturn one JSON object only.\n'


def validate_supervisor_decision(raw, known, roles):
    """Validate one structured decision without contacting a model or changing state."""
    if not isinstance(raw, dict) or set(raw) - FIELDS:
        raise ValueError('Unexpected supervisor decision fields')
    action = raw.get('action')
    if action not in ACTIONS:
        raise ValueError('Unsupported supervisor action')
    result = {key: raw.get(key) for key in FIELDS if key in raw}
    result['summary'] = _text(raw.get('summary'), 'summary', 500, 1)
    result['finding'] = _text(raw.get('finding'), 'finding', 2000, 1)
    result['evidence_refs'] = _refs(raw.get('evidence_refs'), known)
    unknowns = raw.get('unknowns')
    if not isinstance(unknowns, list) or len(unknowns) > 10:
        raise ValueError('Invalid supervisor unknowns')
    result['unknowns'] = [_text(item, 'unknowns', 500, 1) for item in unknowns]
    if action == 'queue_subgoal':
        result['subgoal_id'] = _text(raw.get('subgoal_id'), 'subgoal_id', 200, 1)
        if result['subgoal_id'] not in known:
            raise ValueError('Unknown subgoal')
    elif action == 'followup':
        result['parent'] = _text(raw.get('parent'), 'parent', 200, 1)
        result['question'] = _text(raw.get('question'), 'question', 2000, 10)
        if result['parent'] not in known:
            raise ValueError('Unknown follow-up parent')
    elif action == 'compile_contract':
        role = raw.get('role')
        if role not in roles:
            raise ValueError('Inactive or unknown specialist role')
        result['role'] = role
        result['question'] = _text(raw.get('question'), 'question', 2000, 10)
        contract = raw.get('contract')
        if not isinstance(contract, dict) or not isinstance(contract.get('id'), str) or not 1 <= len(contract['id']) <= 200:
            raise ValueError('Contract identifier required')
        allowed_contract = {'id', 'question', 'spec', 'file', 'tests', 'acceptance', 'depends_on'}
        if set(contract) - allowed_contract:
            raise ValueError('Unexpected contract fields')
        result['contract'] = contract
    result['executable'] = True
    return result


class ExternalSupervisor:
    """ChatGPT external-session handoff; no local model is called or relabeled."""

    def __init__(self, root, roles):
        self.root = Path(root).resolve()
        self.system = supervisor_brief(self.root)
        self.roles = set(roles)
        if not self.roles or not self.roles.issubset(ROLES):
            raise ValueError('Explicit known active roles required')
        self.model = 'ChatGPT (external session)'
        self.lock = threading.Lock()
        self.receipts = {}
        self.state = {
            'model': self.model,
            'status': 'awaiting-assessment',
            'last_action': None,
            'summary': 'Awaiting a real ChatGPT external-session decision; no local model response is used.',
            'finding': None,
            'unknowns': ['No external ChatGPT assessment has been submitted.'],
            'decisions': 0,
        }

    def _check_context(self, context):
        if not isinstance(context, dict) or set(context.get('active_roles', [])) != self.roles:
            raise ValueError('Supervisor context does not match active roles')
        known = set(context.get('evidence_refs', []))
        if not all(isinstance(item, str) for item in known):
            raise ValueError('Evidence reference identifiers required')

    def assessment(self, context):
        self._check_context(context)
        from .external_supervisor import assessment_revision, build_assessment
        with self.lock:
            revision = assessment_revision(context)
            state = dict(self.state, assessment_revision=revision)
            result = build_assessment(context, state)
            self.state['assessment_revision'] = revision
            return result

    def assess(self, context):
        self.assessment(context)
        with self.lock:
            self.state.update(
                status='awaiting-assessment',
                summary='Awaiting ChatGPT external-session assessment; no local model was called.',
                unknowns=['A real external decision is required before supervised action.'],
            )
        return {
            'action': 'wait',
            'summary': 'Awaiting ChatGPT external-session assessment.',
            'finding': 'No external decision has been submitted for the current assessment.',
            'evidence_refs': [],
            'unknowns': ['A real external decision is required before supervised action.'],
            'executable': False,
        }

    def submit(self, context, body, dispatch):
        self._check_context(context)
        from .external_supervisor import prepare_decision, request_fingerprint
        fingerprint = request_fingerprint(body)
        key = body['idempotency_key']
        with self.lock:
            receipt = self.receipts.get(key)
            if receipt is not None:
                if receipt['fingerprint'] != fingerprint:
                    return 409, {'error': 'Idempotency key already identifies another request.'}
                return 200, dict(receipt['response'], idempotent_replay=True)
            status, prepared = prepare_decision(context, body)
            if status != 200:
                return status, prepared
            dispatched = dispatch(prepared['decision'])
            response = {
                'status': 'accepted',
                'assessment_revision': prepared['assessment_revision'],
                'idempotency_key': key,
                'idempotent_replay': False,
                'decision': prepared['decision'],
                'controller_action': ('wait_no_execution' if prepared['decision']['action'] == 'wait'
                                      else 'validated_and_dispatched'),
            }
            if isinstance(dispatched, str):
                response['task_id'] = dispatched
            self.receipts[key] = {'fingerprint': fingerprint, 'response': response}
            self.state.update(
                status='decision-received',
                last_action=prepared['decision']['action'],
                summary=prepared['decision']['summary'],
                finding=prepared['decision'].get('finding'),
                unknowns=list(prepared['decision']['unknowns']),
                decisions=self.state['decisions'] + 1,
                assessment_revision=prepared['assessment_revision'],
            )
            path = self.root / 'data/development-agent/external-supervisor-decisions.jsonl'
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps({
                    'at': time.time(), 'model': self.model, 'external_session': True,
                    'idempotency_key': key,
                    'assessment_revision': prepared['assessment_revision'],
                    'decision': prepared['decision'],
                }, ensure_ascii=False, sort_keys=True) + '\n')
            return 200, response

    def snapshot(self):
        with self.lock:
            state = dict(self.state, unknowns=list(self.state['unknowns']))
        state['last_output'] = _latest_jsonl(self.root / 'data/development-agent/external-supervisor-decisions.jsonl')
        return state


class ReasoningSupervisor:
    def __init__(self, root, llm, roles, model='configured-local-model'):
        self.root = Path(root).resolve()
        self.system = supervisor_brief(self.root)
        self.llm = llm
        self.roles = set(roles)
        if not self.roles or not self.roles.issubset(ROLES):
            raise ValueError('Explicit known active roles required')
        self.model = model
        self.provider = 'deepseek'
        self.lock = threading.Lock()
        self.state = {'model': model, 'status': 'not_run', 'last_action': None,
                      'summary': 'No supervisor assessment has run.', 'finding': None,
                      'unknowns': [], 'decisions': 0}

    @classmethod
    def from_config(cls, root, config_path=None, roles=('variant_mapping', 'training_data', 'research')):
        from onkorag.core.config import Config
        from onkorag.privacy.egress import EgressPolicy
        from onkorag.rag.llm import OpenAICompatibleLLM
        path = Path(config_path) if config_path else Path(root) / 'config/local.toml'
        cfg = Config.load(path)
        llm = OpenAICompatibleLLM(
            cfg.llm.base_url, cfg.llm.model, EgressPolicy(cfg.privacy.egress_allowlist),
            temperature=0.0, timeout=min(cfg.llm.timeout, 120.0), api_key=cfg.llm.token(),
            min_interval_seconds=cfg.llm.min_interval_seconds,
            max_tokens=min(cfg.llm.max_tokens, 1024),
            chat_template_kwargs=cfg.llm.chat_template_kwargs)
        instance = cls(root, llm, roles, cfg.llm.model)
        instance.provider = 'local'
        return instance

    @classmethod
    def from_kimi_config(cls, root, config_path=None, roles=('variant_mapping', 'training_data', 'research')):
        import tomllib
        from onkorag.privacy.egress import EgressPolicy
        from onkorag.rag.llm import OpenAICompatibleLLM
        path = Path(config_path) if config_path else Path(root) / 'config/local.toml'
        with path.open('rb') as stream:
            data = tomllib.load(stream)
        key = data['kimi']['key']
        model = 'kimi-k3.1-pro-highspeed'
        llm = OpenAICompatibleLLM(
            'https://api.moonshot.ai/v1', model, EgressPolicy(['api.moonshot.ai']),
            temperature=1.0, timeout=120.0, api_key=key,
            min_interval_seconds=3.1, max_tokens=2048)
        instance = cls(root, llm, roles, model)
        instance.provider = 'kimi'
        return instance

    @classmethod
    def from_deepseek_config(cls, root, config_path=None, roles=('variant_mapping', 'training_data', 'research')):
        from .harness_config import resolve
        from onkorag.privacy.egress import EgressPolicy
        from onkorag.rag.llm import OpenAICompatibleLLM
        spec = resolve(root, config_path).orchestrator
        llm = OpenAICompatibleLLM(
            spec.base_url, spec.model, EgressPolicy([spec.host]),
            temperature=0.0, timeout=120.0, api_key=spec.api_key,
            min_interval_seconds=3.1, max_tokens=8192,
            reasoning_effort=spec.reasoning_effort or None)
        instance = cls(root, llm, roles, spec.model)
        instance.provider = spec.provider
        return instance

    def _audit(self, kind, record):
        path = self.root / 'data/development-agent' / ('supervisor-' + kind + '.jsonl')
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + '\n')

    def assessment(self, context):
        """Return the current snapshot with a fresh assessment revision; no model call."""
        if not isinstance(context, dict) or set(context.get('active_roles', [])) != self.roles:
            raise ValueError('Supervisor context does not match active roles')
        known = set(context.get('evidence_refs', []))
        if not all(isinstance(item, str) for item in known):
            raise ValueError('Evidence reference identifiers required')
        from .external_supervisor import assessment_revision, build_assessment
        with self.lock:
            revision = assessment_revision(context)
            state = dict(self.state, assessment_revision=revision)
            result = build_assessment(context, state)
            self.state['assessment_revision'] = revision
            return result

    def assess(self, context):
        """Return one validated decision; provider/schema failures always fail closed."""
        if not isinstance(context, dict) or set(context.get('active_roles', [])) != self.roles:
            raise ValueError('Supervisor context does not match active roles')
        known = set(context.get('evidence_refs', []))
        if not all(isinstance(item, str) for item in known):
            raise ValueError('Evidence reference identifiers required')
        bounded = {key: context[key] for key in ('active_roles', 'controller', 'tasks',
                   'subgoals', 'contracts', 'messages', 'evidence_refs') if key in context}
        user = '### AGGREGATE STATE\n' + json.dumps(bounded, ensure_ascii=False, sort_keys=True)
        prompt = {'at': time.time(), 'model': self.model,
                  'messages': [{'role': 'system', 'content': self.system}, {'role': 'user', 'content': user}]}
        with self.lock:
            print('=== REASONING SUPERVISOR PROMPT ===', flush=True)
            print('[system]\n' + self.system, flush=True)
            print('[user]\n' + user, flush=True)
            self._audit('prompts', prompt)
            try:
                raw = self.llm.complete_json(self.system, user)
                usage = getattr(self.llm, 'last_usage', None) or {}
                from . import token_budget
                token_budget.record(self.root, self.provider, self.model,
                                    usage.get('prompt_tokens', 0), usage.get('completion_tokens', 0))
                output = {'at': time.time(), 'model': self.model, 'output': raw}
                print('=== REASONING SUPERVISOR OUTPUT ===', flush=True)
                print(json.dumps(raw, ensure_ascii=False, sort_keys=True), flush=True)
                self._audit('outputs', output)
                result = self._validate(raw, known)
            except Exception as exc:
                result = {'action': 'wait', 'summary': 'Supervisor unavailable; no action taken.',
                          'finding': 'Provider or decision validation failed.',
                          'evidence_refs': [], 'unknowns': ['A valid local supervisor assessment is required.'],
                          'executable': False, 'error_type': type(exc).__name__,
                          'error_code': getattr(exc, 'code', None),
                          'error_status': getattr(exc, 'status', None)}
                self.state.update(status='unavailable', last_action='wait',
                                  summary=result['summary'], finding=result['finding'],
                                  unknowns=result['unknowns'])
                self._audit('outputs', {'at': time.time(), 'model': self.model,
                                       'error_type': type(exc).__name__,
                                       'error_code': result['error_code'],
                                       'error_status': result['error_status']})
                return result
            self.state.update(status='ready', last_action=result['action'],
                              summary=result['summary'], finding=result['finding'],
                              unknowns=result['unknowns'],
                              decisions=self.state['decisions'] + 1)
            return result

    def _validate(self, raw, known):
        return validate_supervisor_decision(raw, known, self.roles)

    def snapshot(self):
        with self.lock:
            state = dict(self.state, unknowns=list(self.state['unknowns']))
        state['last_output'] = _latest_jsonl(self.root / 'data/development-agent/supervisor-outputs.jsonl')
        state['last_prompt'] = _latest_jsonl(self.root / 'data/development-agent/supervisor-prompts.jsonl')
        return state


def configured_supervisor(root, roles, mode=None):
    if mode is None:
        from .harness_config import orchestrator_mode
        mode = orchestrator_mode(root)
    if mode == 'external':
        return ExternalSupervisor(root, roles)
    if mode == 'kimi':
        return ReasoningSupervisor.from_kimi_config(root, roles=roles)
    if mode == 'deepseek':
        return ReasoningSupervisor.from_deepseek_config(root, roles=roles)
    raise ValueError('Unsupported reasoning supervisor mode: ' + str(mode))
