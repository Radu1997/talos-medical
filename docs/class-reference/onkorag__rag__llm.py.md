# onkorag\rag\llm.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\rag\llm.py](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/llm.py)
Source SHA-256: `fb420c24f3833f5df88fcfdaaf0ac0680e74d10a10db3ef1b9e04eb19cb1528b`

## Module documentation

LLM clients. Production: on-prem vLLM (OpenAI-compatible). Tests/demo: extractive MockLLM.

## LLM

Defined at [onkorag\rag\llm.py:35](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/llm.py:35).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: `Protocol`.
Decorators: none.
Directly declared methods: 1. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: none detected.

### Method `complete_json`

```python
def complete_json(self, system: str, user: str) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `...`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["LLM"]
  C --> M0["complete_json"]
```

## OpenAICompatibleLLM

Defined at [onkorag\rag\llm.py:39](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/llm.py:39).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._last_request`, `self.chat_template_kwargs`, `self.last_usage`, `self.reasoning_effort`, `self.url`.

### Method `__init__`

```python
def __init__(self, base_url: str, model: str, egress: EgressPolicy, temperature: float=0.0, timeout: float=120.0, api_key: str='', *, min_interval_seconds: float=0.0, max_tokens: int=2048, chat_template_kwargs: dict | None=None, reasoning_effort: str | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `egress.check(base_url)`
- `self.url = base_url.rstrip('/') + '/chat/completions'`
- `self.model, self.temperature, self.timeout = (model, temperature, timeout)`
- `self._api_key, self.egress = (api_key, egress)`
- Conditional branch: `not math.isfinite(min_interval_seconds) or min_interval_seconds < 0 or max_tokens < 1`.
- `self.min_interval_seconds, self.max_tokens = (min_interval_seconds, max_tokens)`
- Conditional branch: `chat_template_kwargs is not None and (not isinstance(chat_template_kwargs, dict))`.
- `self.chat_template_kwargs = dict(chat_template_kwargs or {})`
- `self.reasoning_effort = reasoning_effort`
- `self._last_request = None`
- `self.last_usage = None`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Invalid LLM pacing or output budget')
raise ValueError('chat_template_kwargs must be a table')
```


#### Collaborators and side effects

`ValueError`, `base_url.rstrip`, `dict`, `egress.check`, `isinstance`, `math.isfinite`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_request`

```python
def _request(self, system: str, user: str, *, json_mode: bool) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `self._last_request is not None`.
- `self._last_request = time.monotonic()`
- `payload = {'model': self.model, 'temperature': self.temperature, 'max_tokens': self.max_tokens, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}]}`
- Conditional branch: `json_mode`.
- Conditional branch: `self.chat_template_kwargs`.
- Conditional branch: `self.reasoning_effort`.
- `attempts = getattr(self, 'transport_attempts', 3)`
- Iteration: `attempt` over `range(attempts)`.
- `self.last_usage = data.get('usage') if isinstance(data, dict) else None`
- `return data`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
data
```


Explicitly raised exceptions:

```python
raise
```


#### Collaborators and side effects

`_is_retryable`, `data.get`, `getattr`, `isinstance`, `max`, `post_json`, `range`, `time.monotonic`, `time.sleep`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_json`

```python
def complete_json(self, system: str, user: str) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `data = self._request(system, user, json_mode=True)`
- Protected execution with handlers for (KeyError, IndexError, TypeError, ValueError).

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
result
```


Explicitly raised exceptions:

```python
raise ProviderError('Structured answer exceeded output budget', code='truncated_completion')
raise ProviderError('Provider refused structured request', code='refusal')
raise
raise ValueError('expected object')
raise ProviderError('LLM returned no usable JSON object (malformed output or refusal)', code='invalid_json_completion') from None
```


#### Collaborators and side effects

`ProviderError`, `ValueError`, `data['choices'][0].get`, `isinstance`, `json.loads`, `message.get`, `re.sub`, `self._request`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_text`

```python
def complete_text(self, system: str, user: str) -> str
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `data = self._request(system, user, json_mode=False)`
- Protected execution with handlers for (KeyError, IndexError, TypeError).

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
text.strip()
```


Explicitly raised exceptions:

```python
raise ProviderError('Plain-text answer exceeded output budget', code='truncated_completion')
raise ProviderError('Provider refused the request', code='refusal')
raise ProviderError('Provider returned empty text', code='empty_completion')
raise ProviderError('Provider response envelope is invalid', code='invalid_response_envelope') from None
```


#### Collaborators and side effects

`ProviderError`, `choice.get`, `isinstance`, `message.get`, `self._request`, `text.strip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["OpenAICompatibleLLM"]
  C --> M0["__init__"]
  C --> M1["_request"]
  C --> M2["complete_json"]
  M2 --> M1
  C --> M3["complete_text"]
  M3 --> M1
```

## MockLLM

Defined at [onkorag\rag\llm.py:146](C:/Users/radur/Desktop/onkorag/src/onkorag/rag/llm.py:146).

### Class documentation

Deterministic extractive 'generator': one claim per retrieved chunk (first sentence),
plus optional injected unsupported claims to exercise the conformal claim filter.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.hallucinate`.

### Method `__init__`

```python
def __init__(self, hallucinate: list[str] | None=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.hallucinate = hallucinate or []`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `complete_json`

```python
def complete_json(self, system: str, user: str) -> dict
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `payload = json.loads(user.split('### DATA\n', 1)[1])`
- `options = []`
- Iteration: `opt` over `payload['candidates']`.
- `return {'options': options}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'options': options}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`ch['text'].split`, `claims.append`, `json.loads`, `options.append`, `user.split`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["MockLLM"]
  C --> M0["__init__"]
  C --> M1["complete_json"]
```
