# onkorag\core\config.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\core\config.py](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py)
Source SHA-256: `7e2a75a8fd327d95751fb4958f34c93e26db32f894dca8a9110f5854ff1e9d17`

## Module documentation

Load and validate typed configuration for the research pipeline and its providers.

## ConformalCfg

Defined at [onkorag\core\config.py:12](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:12).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
alpha_treatment: float = 0.1
alpha_claims: float = 0.1
score: str = 'aps'
mondrian_by_entity: bool = True
mondrian_min_n: int = 30
max_set_size: int = 3
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not (0 < self.alpha_treatment < 1 and 0 < self.alpha_claims < 1)`.
- Conditional branch: `self.score not in ('aps', 'lac') or self.mondrian_min_n < 1 or self.max_set_size < 0`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Conformal alpha values must be strictly between 0 and 1')
raise ValueError('Invalid conformal score, calibration group size or set size limit')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ConformalCfg"]
  C --> M0["__post_init__"]
```

## DSFCfg

Defined at [onkorag\core\config.py:28](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:28).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = False
endpoint: str = ''
api_token_env: str = 'ONKORAG_DSF_TOKEN'
timeout: float = 30.0
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.timeout <= 0 or not self.api_token_env`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid DSF endpoint configuration')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["DSFCfg"]
  C --> M0["__post_init__"]
```

## StudyAPICfg

Defined at [onkorag\core\config.py:40](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:40).

### Class documentation

Embedded, no-key SQLite study API plus optional loopback REST service.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = True
database_path: str = 'data/research/studies.sqlite3'
host: str = '127.0.0.1'
port: int = 8787
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.host not in {'127.0.0.1', 'localhost', '::1'} or not 1 <= self.port <= 65535`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Unauthenticated Study API must use a valid loopback host and port')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["StudyAPICfg"]
  C --> M0["__post_init__"]
```

## HypothesisPolicyCfg

Defined at [onkorag\core\config.py:53](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:53).

### Class documentation

REINFORCE policy over bounded hypothesis-prompt strategies (not LLM weights).

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = True
learning_rate: float = 0.03
baseline_rate: float = 0.1
weights_file: str = ''
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 0 < self.learning_rate <= 1 or not 0 < self.baseline_rate <= 1`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid hypothesis policy-gradient settings')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["HypothesisPolicyCfg"]
  C --> M0["__post_init__"]
```

## ResearchCfg

Defined at [onkorag\core\config.py:66](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:66).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = False
cohort_dataset: str = ''
public_evidence_file: str = ''
max_cohort_records: int = 5000
max_hypotheses: int = 8
min_cell_size: int = 5
mii_torch_enabled: bool = True
mii_torch_weights_file: str = ''
hypothesis_policy: HypothesisPolicyCfg = field(default_factory=HypothesisPolicyCfg)
study_api: StudyAPICfg = field(default_factory=StudyAPICfg)
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.max_cohort_records < 1 or self.max_hypotheses < 1 or self.min_cell_size < 1`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid research workflow limits')
```


#### Collaborators and side effects

`ValueError`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ResearchCfg"]
  C --> M0["__post_init__"]
```

## ClaimScorerCfg

Defined at [onkorag\core\config.py:85](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:85).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
model: str = 'cross-encoder/nli-deberta-v3-small'
revision: str = '9b04ba8f6b3dd4fdecba34bf349399f969b85ee5'
max_tokens: int = 512
local_files_only: bool = False
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `import re`
- Conditional branch: `not self.model or not re.fullmatch('[0-9a-f]{40}', self.revision)`.
- Conditional branch: `type(self.max_tokens) is not int or self.max_tokens < 16`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Claim scorer requires a model and pinned 40-character commit revision')
raise ValueError('Invalid NLI token limit')
```


#### Collaborators and side effects

`ValueError`, `re.fullmatch`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ClaimScorerCfg"]
  C --> M0["__post_init__"]
```

## PrivacyCfg

Defined at [onkorag\core\config.py:100](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:100).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
egress_allowlist: list[str] = field(default_factory=lambda: ['localhost', '127.0.0.1'])
consent_system: str = 'urn:oid:2.16.840.1.113883.3.1937.777.24.5.3'
consent_required_codes: list[str] = field(default_factory=lambda: ['2.16.840.1.113883.3.1937.777.24.5.3.8'])
pseudonym_key_env: str = 'ONKORAG_PSEUDONYM_KEY'
audit_log: str = 'audit.jsonl'
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PrivacyCfg"]
```

## LLMCfg

Defined at [onkorag\core\config.py:111](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:111).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
base_url: str = 'http://localhost:8000/v1'
model: str = 'local-model'
temperature: float = 0.0
api_key: str = field(default='', repr=False)
api_key_env: str = 'OPENAI_API_KEY'
timeout: float = 120.0
compact_prompts: bool = False
min_interval_seconds: float = 0.0
max_tokens: int = 2048
chat_template_kwargs: dict[str, object] = field(default_factory=dict)
```


Instance attributes assigned directly in this class: none detected.

### Method `token`

```python
def token(self) -> str
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return os.environ.get(self.api_key_env) or self.api_key`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
os.environ.get(self.api_key_env) or self.api_key
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`os.environ.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["LLMCfg"]
  C --> M0["token"]
```

## HuggingFaceCfg

Defined at [onkorag\core\config.py:128](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:128).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = False
model: str = 'BAAI/bge-small-en-v1.5'
endpoint: str = ''
dimensions: int = 384
api_token: str = field(default='', repr=False)
api_token_env: str = 'HF_TOKEN'
timeout: float = 120.0
```


Instance attributes assigned directly in this class: none detected.

### Method `token`

```python
def token(self) -> str
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return os.environ.get(self.api_token_env) or self.api_token`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
os.environ.get(self.api_token_env) or self.api_token
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`os.environ.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["HuggingFaceCfg"]
  C --> M0["token"]
```

## PatientEncoderCfg

Defined at [onkorag\core\config.py:142](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:142).

### Class documentation

Upstream patient features; retains the deployed foundation/v1 wire contract.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = False
endpoint: str = ''
model: str = ''
revision: str = ''
preprocessing_version: str = ''
dimensions: int = 0
inputs_file: str = ''
api_token: str = field(default='', repr=False)
api_token_env: str = 'HF_TOKEN'
timeout: float = 120.0
```


Instance attributes assigned directly in this class: none detected.

### Method `token`

```python
def token(self) -> str
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return os.environ.get(self.api_token_env) or self.api_token`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
os.environ.get(self.api_token_env) or self.api_token
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`os.environ.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["PatientEncoderCfg"]
  C --> M0["token"]
```

## RTServiceCfg

Defined at [onkorag\core\config.py:160](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:160).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = False
endpoint: str = ''
model: str = ''
revision: str = ''
api_token: str = field(default='', repr=False)
api_token_env: str = ''
timeout: float = 120.0
```


Instance attributes assigned directly in this class: none detected.

### Method `token`

```python
def token(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `return os.environ.get(self.api_token_env) or self.api_token`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
os.environ.get(self.api_token_env) or self.api_token
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`os.environ.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RTServiceCfg"]
  C --> M0["token"]
```

## RTCareCfg

Defined at [onkorag\core\config.py:174](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:174).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
inputs_file: str = ''
dose_calibration_file: str = ''
alpha_dose: float = 0.1
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["RTCareCfg"]
```

## ChemoCareCfg

Defined at [onkorag\core\config.py:181](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:181).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
inputs_file: str = ''
calibration_file: str = ''
alpha_response: float = 0.1
max_candidates: int = 10
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `not 0 < self.alpha_response < 1 or type(self.max_candidates) is not int or (not 1 <= self.max_candidates <= 100)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid chemotherapy alpha or candidate limit')
```


#### Collaborators and side effects

`ValueError`, `type`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ChemoCareCfg"]
  C --> M0["__post_init__"]
```

## ChemoNativeCfg

Defined at [onkorag\core\config.py:193](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:193).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
enabled: bool = False
design_model: str = 'genmol'
settings_file: str = ''
viability_model_file: str = ''
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["ChemoNativeCfg"]
```

## QwenFineTuneCfg

Defined at [onkorag\core\config.py:201](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:201).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
base_model: str = 'Qwen/Qwen3-4B-Instruct-2507'
method: str = 'qlora'
output_dir: str = 'models/qwen3-4b-mtb-lora'
max_length: int = 8192
epochs: float = 2.0
learning_rate: float = 0.0002
rank: int = 16
reward_bert_model: str = 'distilbert-base-uncased'
```


Instance attributes assigned directly in this class: none detected.

### Method `__post_init__`

```python
def __post_init__(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self.method != 'qlora' or self.max_length < 512 or self.epochs <= 0 or (self.learning_rate <= 0) or (self.rank < 1) or (not self.reward_bert_model.strip())`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid Qwen fine-tuning settings')
```


#### Collaborators and side effects

`ValueError`, `self.reward_bert_model.strip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["QwenFineTuneCfg"]
  C --> M0["__post_init__"]
```

## Config

Defined at [onkorag\core\config.py:218](C:/Users/radur/Desktop/onkorag/src/onkorag/core/config.py:218).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 3. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
claim_scorer: ClaimScorerCfg = field(default_factory=ClaimScorerCfg)
conformal: ConformalCfg = field(default_factory=ConformalCfg)
privacy: PrivacyCfg = field(default_factory=PrivacyCfg)
llm: LLMCfg = field(default_factory=LLMCfg)
huggingface: HuggingFaceCfg = field(default_factory=HuggingFaceCfg)
patient_encoders: dict[str, PatientEncoderCfg] = field(default_factory=dict)
radiotherapy: dict[str, RTServiceCfg] = field(default_factory=dict)
rt_care: RTCareCfg = field(default_factory=RTCareCfg)
chemotherapy: dict[str, RTServiceCfg] = field(default_factory=dict)
chemo_care: ChemoCareCfg = field(default_factory=ChemoCareCfg)
chemo_native: ChemoNativeCfg = field(default_factory=ChemoNativeCfg)
qwen_finetune: QwenFineTuneCfg = field(default_factory=QwenFineTuneCfg)
dsf: DSFCfg = field(default_factory=DSFCfg)
research: ResearchCfg = field(default_factory=ResearchCfg)
```


Instance attributes assigned directly in this class: `self.patient_encoders`.

### Method `foundation`

```python
def foundation(self)
```

Decorators: `property`.

Deprecated Python alias, excluded from dataclass serialization.

#### Implementation behavior

- `warnings.warn('Config.foundation is deprecated; use patient_encoders', DeprecationWarning, stacklevel=2)`
- `return self.patient_encoders`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.patient_encoders
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`warnings.warn`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `foundation`

```python
def foundation(self, value)
```

Decorators: `foundation.setter`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `warnings.warn('Config.foundation is deprecated; use patient_encoders', DeprecationWarning, stacklevel=2)`
- `self.patient_encoders = value`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`warnings.warn`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `load`

```python
def load(cls, path: str | Path | None=None) -> 'Config'
```

Decorators: `classmethod`.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `path is None`.
- `raw = tomllib.loads(Path(path).read_text())`
- Conditional branch: `'foundation' in raw and 'patient_encoders' in raw`.
- Conditional branch: `'foundation' in raw`.
- `patient_encoders = {}`
- Iteration: `(name, values)` over `raw.get('patient_encoders', raw.get('foundation', {})).items()`.
- `rt = raw.get('radiotherapy', {})`
- Conditional branch: `set(rt) - {'segmentation', 'planning', 'dose', 'verification', 'calibration'}`.
- `rt_care = RTCareCfg(**raw.get('rt_care', {}))`
- Iteration: `key` over `('inputs_file', 'dose_calibration_file')`.
- `chemo = raw.get('chemotherapy', {})`
- Conditional branch: `set(chemo) - {'design', 'response', 'genmol', 'molmim', 'boltz2'}`.
- `chemo_care = ChemoCareCfg(**raw.get('chemo_care', {}))`
- `native = ChemoNativeCfg(**raw.get('chemo_native', {}))`
- `qwen_finetune = QwenFineTuneCfg(**raw.get('qwen_finetune', {}))`
- `research_raw = raw.get('research', {})`
- Conditional branch: `'redcap' in research_raw`.
- `research = ResearchCfg(**{**research_raw, 'study_api': StudyAPICfg(**research_raw.get('study_api', {})), 'hypothesis_policy': HypothesisPolicyCfg(**research_raw.get('hypothesis_policy', {}))})`
- Conditional branch: `research.study_api.database_path`.
- Conditional branch: `research.hypothesis_policy.weights_file`.
- Conditional branch: `research.mii_torch_weights_file`.
- Conditional branch: `research.cohort_dataset`.
- Conditional branch: `research.public_evidence_file`.
- Conditional branch: `native.design_model not in {'genmol', 'molmim'}`.
- Iteration: `key` over `('settings_file', 'viability_model_file')`.
- Conditional branch: `qwen_finetune.output_dir`.
- Iteration: `key` over `('inputs_file', 'calibration_file')`.
- `return cls(claim_scorer=ClaimScorerCfg(**raw.get('claim_scorer', {})), conformal=ConformalCfg(**raw.get('conformal', {})), privacy=PrivacyCfg(**raw.get('privacy', {})), llm=LLMCfg(**raw.get('llm', {})), huggingface=HuggingFaceCfg(**raw.get('huggingface', {})), patient_encoders=patient_encoders, radiotherapy={k: RTServiceCfg(**v) for k, v in rt.items()}, rt_care=rt_care, chemotherapy={k: RTServiceCfg(**v) for k, v in chemo.items()}, chemo_care=chemo_care, chemo_native=native, qwen_finetune=qwen_finetune, dsf=DSFCfg(**raw.get('dsf', {})), research=research)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
cls()
cls(claim_scorer=ClaimScorerCfg(**raw.get('claim_scorer', {})), conformal=ConformalCfg(**raw.get('conformal', {})), privacy=PrivacyCfg(**raw.get('privacy', {})), llm=LLMCfg(**raw.get('llm', {})), huggingface=HuggingFaceCfg(**raw.get('huggingface', {})), patient_encoders=patient_encoders, radiotherapy={k: RTServiceCfg(**v) for k, v in rt.items()}, rt_care=rt_care, chemotherapy={k: RTServiceCfg(**v) for k, v in chemo.items()}, chemo_care=chemo_care, chemo_native=native, qwen_finetune=qwen_finetune, dsf=DSFCfg(**raw.get('dsf', {})), research=research)
```


Explicitly raised exceptions:

```python
raise ValueError('Use either [patient_encoders.*] or legacy [foundation.*], not both')
raise ValueError(f'Unknown patient encoder modality: {name}')
raise ValueError('Unknown radiotherapy service')
raise ValueError('Unknown chemotherapy service')
raise ValueError('[research.redcap] has been removed; configure [research.study_api]')
raise ValueError('Select genmol or molmim for native design')
```


#### Collaborators and side effects

`(Path(path).resolve().parent / getattr(chemo_care, key)).resolve`, `(Path(path).resolve().parent / getattr(native, key)).resolve`, `(Path(path).resolve().parent / getattr(rt_care, key)).resolve`, `(Path(path).resolve().parent / item.inputs_file).resolve`, `(Path(path).resolve().parent / qwen_finetune.output_dir).resolve`, `(Path(path).resolve().parent / research.cohort_dataset).resolve`, `(Path(path).resolve().parent / research.hypothesis_policy.weights_file).resolve`, `(Path(path).resolve().parent / research.mii_torch_weights_file).resolve`, `(Path(path).resolve().parent / research.public_evidence_file).resolve`, `(Path(path).resolve().parent / research.study_api.database_path).resolve`, `ChemoCareCfg`, `ChemoNativeCfg`, `ClaimScorerCfg`, `ConformalCfg`, `DSFCfg`, `HuggingFaceCfg`, `HypothesisPolicyCfg`, `LLMCfg`, `Path`, `Path(path).read_text`, `Path(path).resolve`, `PatientEncoderCfg`, `PrivacyCfg`, `QwenFineTuneCfg`, `RTCareCfg`, `RTServiceCfg`, `ResearchCfg`, `StudyAPICfg`, `ValueError`, `chemo.items`, `cls`, `getattr`, `raw.get`, `raw.get('patient_encoders', raw.get('foundation', {})).items`, `research_raw.get`, `rt.items`, `set`, `setattr`, `str`, `tomllib.loads`, `warnings.warn`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["Config"]
  C --> M1["foundation"]
  C --> M1["foundation"]
  C --> M2["load"]
```
