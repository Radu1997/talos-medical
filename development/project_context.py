import os

ALLOWED_ROLES = ('training_data', 'research', 'variant_mapping', 'drug_interaction', 'drug_synthesis')


def project_spec(task: dict, root: str) -> str:
    """Return the role brief for a known role plus the task spec.

    - Missing/empty/None role: return the task spec immediately (no file I/O).
    - Unknown role: raise ValueError before any file I/O.
    - Known role: read ONLY <root>/agent-projects/<role>.md and append the spec.
    """
    if not isinstance(task, dict):
        raise ValueError("task required")

    role = task.get('role')
    if role is None or role == '':
        return str(task['spec'])

    if role not in ALLOWED_ROLES:
        raise ValueError(f"Unknown role: {role!r}. Allowed: {ALLOWED_ROLES}")

    # role is validated against allowlist; join prevents traversal.
    path = os.path.join(root, 'agent-projects', role + '.md')
    with open(path, 'r', encoding='utf-8') as f:
        brief = f.read()

    spec = str(task['spec'])
    return brief + '\n\n' + spec
