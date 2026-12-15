# onkorag\development\harness_config.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\harness_config.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/harness_config.py)
Source SHA-256: `e1d7039e633c60c31d91e8b70ce10d35b2a93afc9c8391299eb23e0cd2d66cf4`

## Module documentation

Resolve development-harness model/provider variables.

Single source of truth for the orchestrator, compiler and executor providers.
Resolution order per field: environment variable -> ``[harness.models]`` in
``config/local.toml`` -> built-in fallback (all DeepSeek).

A single ``preset`` switch reconfigures the whole harness in one flip:

* ``deepseek`` (default): orchestrator/compiler/executor = DeepSeek.
* ``legacy``:            orchestrator = external (ChatGPT handoff),
                         compiler = Kimi (Moonshot), executor = DeepSeek.

Set it via ``ONKORAG_HARNESS_PRESET`` or ``[harness.models] preset``. Per-role
``ONKORAG_<ROLE>_PROVIDER/MODEL/BASE_URL`` and ``DEEPSEEK_API_KEY`` /
``KIMI_API_KEY`` override the preset for a single role.

## ProviderSpec

Defined at [onkorag\development\harness_config.py:62](C:/Users/radur/Desktop/onkorag/src/onkorag/development/harness_config.py:62).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
provider: str
model: str
base_url: str
endpoint: str
api_key: str
host: str
reasoning_effort: str = ''
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ProviderSpec"]
```

## HarnessModels

Defined at [onkorag\development\harness_config.py:73](C:/Users/radur/Desktop/onkorag/src/onkorag/development/harness_config.py:73).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass(frozen=True)`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
preset: str
orchestrator: ProviderSpec
compiler: ProviderSpec
executor: ProviderSpec
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["HarnessModels"]
```
