"""External ChatGPT reasoning-supervisor handoff helpers.

Pure standard-library module. It builds assessments, computes deterministic
revision/fingerprint hashes, and prepares (but never dispatches) decisions.
The controller retains Stop, execution, scope, tests, and rollback.
"""

import hashlib
import json
import re

from onkorag.development.supervisor import validate_supervisor_decision


_BOUNDED_KEYS = (
    'active_roles',
    'controller',
    'tasks',
    'subgoals',
    'contracts',
    'messages',
    'evidence_refs',
)

_SUPERVISOR_KEYS = (
    'model',
    'status',
    'last_action',
    'summary',
    'unknowns',
    'decisions',
    'assessment_revision',
)

_REVISION_PATTERN = re.compile(r'^[0-9a-f]{64}$')
_IDEMPOTENCY_PATTERN = re.compile(r'^[A-Za-z0-9._:-]{8,200}$')

_BODY_KEYS = ('assessment_revision', 'idempotency_key', 'decision')

_STOP_STATUSES = ('stopping', 'stopped')


def _canonical_dumps(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
        allow_nan=False,
    )


def _canonical_hash(value):
    encoded = _canonical_dumps(value).encode('utf-8')
    return hashlib.sha256(encoded).hexdigest()


def _stable_controller(controller):
    if not isinstance(controller, dict):
        return controller
    stable = {}
    for key in controller:
        if key == 'cycles':
            continue
        if key == 'status':
            status = controller[key]
            if isinstance(status, str) and status in _STOP_STATUSES:
                stable[key] = status
            elif isinstance(status, str):
                stable[key] = 'active'
            else:
                stable[key] = status
            continue
        stable[key] = controller[key]
    return stable


def _bounded_subset(context):
    subset = {}
    for key in _BOUNDED_KEYS:
        if key in context:
            if key == 'controller':
                subset[key] = _stable_controller(context[key])
            else:
                subset[key] = context[key]
    return subset


def assessment_revision(context):
    """Return lowercase SHA256 of the canonical bounded context subset."""
    if not isinstance(context, dict):
        raise TypeError('context must be a dict')
    return _canonical_hash(_bounded_subset(context))


def _contract_schema():
    return {
        'type': 'object',
        'additionalProperties': False,
        'required': [
            'id',
            'question',
            'spec',
            'file',
            'tests',
            'acceptance',
        ],
        'properties': {
            'id': {
                'type': 'string',
                'minLength': 1,
            },
            'question': {
                'type': 'string',
                'minLength': 1,
            },
            'spec': {
                'type': 'string',
                'minLength': 1,
            },
            'file': {
                'type': 'string',
                'minLength': 1,
                'description': 'Implementation target file.',
            },
            'tests': {
                'type': 'array',
                'items': {'type': 'string'},
                'description': (
                    'Independent existing regression tests.'
                ),
            },
            'acceptance': {
                'type': 'array',
                'items': {'type': 'string'},
                'description': 'Required behavior list.',
            },
            'depends_on': {
                'type': 'array',
                'items': {'type': 'string'},
                'description': 'Existing contract dependencies.',
            },
        },
    }


def _decision_request_schema():
    action_fields = {
        'subgoal_id': {'type': 'string'},
        'parent': {'type': 'string'},
        'question': {'type': 'string'},
        'role': {'type': 'string'},
        'contract': _contract_schema(),
    }
    decision_properties = {
        'action': {
            'type': 'string',
            'enum': ['wait', 'queue_subgoal', 'followup', 'compile_contract'],
        },
        'summary': {'type': 'string'},
        'finding': {'type': 'string'},
        'evidence_refs': {
            'type': 'array',
            'items': {'type': 'string'},
        },
        'unknowns': {
            'type': 'array',
            'items': {'type': 'string'},
        },
        'subgoal_id': action_fields['subgoal_id'],
        'parent': action_fields['parent'],
        'question': action_fields['question'],
        'role': action_fields['role'],
        'contract': action_fields['contract'],
    }
    return {
        'type': 'object',
        'additionalProperties': False,
        'required': ['assessment_revision', 'idempotency_key', 'decision'],
        'properties': {
            'assessment_revision': {
                'type': 'string',
                'pattern': '^[0-9a-f]{64}$',
            },
            'idempotency_key': {
                'type': 'string',
                'pattern': '^[A-Za-z0-9._:-]{8,200}$',
            },
            'decision': {
                'type': 'object',
                'additionalProperties': False,
                'required': [
                    'action',
                    'summary',
                    'finding',
                    'evidence_refs',
                    'unknowns',
                ],
                'properties': decision_properties,
            },
        },
        'endpoints': {
            'assessment': 'GET /api/development/supervisor/assessment',
            'decision': 'POST /api/development/supervisor/decision',
        },
    }


def decision_request_schema():
    """Return the decision request schema with the revised contract."""
    return _decision_request_schema()


def build_assessment(context, supervisor):
    """Build the external supervision assessment payload."""
    if not isinstance(context, dict):
        raise TypeError('context must be a dict')
    if not isinstance(supervisor, dict):
        raise TypeError('supervisor must be a dict')

    filtered_supervisor = {}
    for key in _SUPERVISOR_KEYS:
        if key in supervisor:
            filtered_supervisor[key] = supervisor[key]

    assessment = {
        'schema_version': 'talos.external-supervision.v1',
        'assessment_revision': assessment_revision(context),
        'supervisor': filtered_supervisor,
        'decision_request_schema': _decision_request_schema(),
    }
    for key in _BOUNDED_KEYS:
        if key in context:
            assessment[key] = context[key]
    return assessment


def request_fingerprint(body):
    """Validate a decision request body and return its canonical SHA256."""
    if not isinstance(body, dict):
        raise TypeError('body must be a dict')
    if set(body.keys()) != set(_BODY_KEYS):
        raise ValueError(
            'body must contain exactly assessment_revision, '
            'idempotency_key, decision'
        )

    revision = body['assessment_revision']
    if not isinstance(revision, str) or not _REVISION_PATTERN.fullmatch(revision):
        raise ValueError(
            'assessment_revision must be a lowercase 64-character hex string'
        )

    idempotency_key = body['idempotency_key']
    if not isinstance(idempotency_key, str) or not _IDEMPOTENCY_PATTERN.fullmatch(
        idempotency_key
    ):
        raise ValueError(
            'idempotency_key must be 8-200 ASCII letters, digits, dot, '
            'underscore, colon, or hyphen'
        )

    if not isinstance(body['decision'], dict):
        raise ValueError('decision must be a dict')

    return _canonical_hash(body)


def prepare_decision(context, body):
    """Validate a decision request against the current assessment revision."""
    if not isinstance(context, dict):
        raise TypeError('context must be a dict')
    fingerprint = request_fingerprint(body)
    current = assessment_revision(context)
    if body['assessment_revision'] != current:
        return (
            409,
            {
                'error': 'Assessment revision is stale.',
                'current_assessment_revision': current,
            },
        )

    evidence_refs = set(context.get('evidence_refs', []))
    active_roles = set(context.get('active_roles', []))
    validated = validate_supervisor_decision(
        body['decision'], evidence_refs, active_roles
    )
    return (
        200,
        {
            'assessment_revision': current,
            'request_fingerprint': fingerprint,
            'decision': validated,
        },
    )
