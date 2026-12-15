# onkorag\agent\protocol.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\agent\protocol.py](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/protocol.py)
Source SHA-256: `147ff531233f1c5908634136469689255bb03d910170a07bea4c7a6d1422c478`

## Module documentation

JSON action protocol between the agent and the LLM (model-agnostic: works with any
OpenAI-compatible JSON mode, no native function calling needed). Every call is stateless:
the full node state is sent each time.

## NodeAction

Defined at [onkorag\agent\protocol.py:26](C:/Users/radur/Desktop/onkorag/src/onkorag/agent/protocol.py:26).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: `dataclass`.
Directly declared methods: 0. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

```python
tool_calls: list[dict] = field(default_factory=list)
subprompts: list[str] = field(default_factory=list)
claims: list[dict] = field(default_factory=list)
done: bool = False
errors: list[str] = field(default_factory=list)
```


Instance attributes assigned directly in this class: none detected.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["NodeAction"]
```
