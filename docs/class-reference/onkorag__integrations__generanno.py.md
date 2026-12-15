# onkorag\integrations\generanno.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\generanno.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/generanno.py)
Source SHA-256: `c2f90526540d31afa72a7189d222dcdd8ae65147531a66d6aa03182b5626a184`

## Module documentation

Pinned GENERanno masked-SNV scoring. Drug context is not a model input.

## GenerannoScorer

Defined at [onkorag\integrations\generanno.py:23](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/generanno.py:23).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.model`, `self.tokenizer`, `self.torch`.

### Method `__init__`

```python
def __init__(self, cache_dir, device='cpu', window_bases=256)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `import os`
- `import sys`
- `from pathlib import Path`
- `runtime = Path(cache_dir).resolve().parent / 'generanno-runtime'`
- Conditional branch: `runtime.is_dir() and 'transformers' not in sys.modules`.
- `os.environ.setdefault('HF_HOME', str(Path(cache_dir).resolve()))`
- `os.environ.setdefault('HF_HUB_CACHE', str(Path(cache_dir).resolve() / 'hub'))`
- `os.environ.setdefault('TRANSFORMERS_CACHE', str(Path(cache_dir).resolve() / 'hub'))`
- `os.environ.setdefault('HF_MODULES_CACHE', str(Path(cache_dir).resolve() / 'modules'))`
- `os.environ.setdefault('HF_XET_CACHE', str(Path(cache_dir).resolve() / 'xet'))`
- `import torch`
- `import transformers`
- Conditional branch: `transformers.__version__ != '4.44.2'`.
- `from transformers import AutoTokenizer, AutoModelForMaskedLM`
- `self.torch = torch`
- `torch.set_num_threads(min(4, torch.get_num_threads()))`
- `self.device, self.window_bases = (device, window_bases)`
- `local = Path(cache_dir) / 'snapshot'`
- `use_local = (local / 'revision.txt').is_file() and (local / 'revision.txt').read_text().strip() == REVISION`
- `source = str(local) if use_local else MODEL`
- `self.tokenizer = AutoTokenizer.from_pretrained(source, revision=REVISION, cache_dir=cache_dir, trust_remote_code=True)`
- `self.model = AutoModelForMaskedLM.from_pretrained(source, revision=REVISION, cache_dir=cache_dir, trust_remote_code=True, use_safetensors=True, torch_dtype=torch.float32 if device == 'cpu' else torch.float16, attn_implementation='eager').to(device).eval()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise RuntimeError('GENERanno requires the isolated transformers==4.44.2 runtime. Start a fresh process with data/generanno-runtime first on PYTHONPATH.')
```


#### Collaborators and side effects

`(local / 'revision.txt').is_file`, `(local / 'revision.txt').read_text`, `(local / 'revision.txt').read_text().strip`, `AutoModelForMaskedLM.from_pretrained`, `AutoModelForMaskedLM.from_pretrained(source, revision=REVISION, cache_dir=cache_dir, trust_remote_code=True, use_safetensors=True, torch_dtype=torch.float32 if device == 'cpu' else torch.float16, attn_implementation='eager').to`, `AutoModelForMaskedLM.from_pretrained(source, revision=REVISION, cache_dir=cache_dir, trust_remote_code=True, use_safetensors=True, torch_dtype=torch.float32 if device == 'cpu' else torch.float16, attn_implementation='eager').to(device).eval`, `AutoTokenizer.from_pretrained`, `Path`, `Path(cache_dir).resolve`, `RuntimeError`, `min`, `os.environ.setdefault`, `runtime.is_dir`, `str`, `sys.path.insert`, `torch.get_num_threads`, `torch.set_num_threads`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `score`

```python
def score(self, reference, alternate)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `sequence, pos, ref, alt, start = snv_window(reference, alternate, self.window_bases)`
- `text = '<s>' + sequence[:pos] + '<mask>' + sequence[pos + 1:]`
- `inputs = self.tokenizer(text, add_special_tokens=False, return_tensors='pt')`
- `inputs = {k: v.to(self.device) for k, v in inputs.items() if k in {'input_ids', 'attention_mask'}}`
- `mask = (inputs['input_ids'][0] == self.tokenizer.mask_token_id).nonzero().flatten()`
- Conditional branch: `len(mask) != 1`.
- Context-managed execution: `self.torch.inference_mode()`.
- `score = float(logits[self.tokenizer.convert_tokens_to_ids(alt)] - logits[self.tokenizer.convert_tokens_to_ids(ref)])`
- `return {'status': 'scored', 'model': MODEL, 'revision': REVISION, 'alt_minus_ref_log_probability': score, 'window_start_in_catalog_sequence': start, 'window_bases': len(sequence), 'variant_offset_in_window': pos, 'interpretation': 'Sequence-context compatibility only; not drug sensitivity, dose, survival or clinical hypothesis validation.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'scored', 'model': MODEL, 'revision': REVISION, 'alt_minus_ref_log_probability': score, 'window_start_in_catalog_sequence': start, 'window_bases': len(sequence), 'variant_offset_in_window': pos, 'interpretation': 'Sequence-context compatibility only; not drug sensitivity, dose, survival or clinical hypothesis validation.'}
```


Explicitly raised exceptions:

```python
raise ValueError('Tokenizer must emit exactly one mask')
```


#### Collaborators and side effects

`(inputs['input_ids'][0] == self.tokenizer.mask_token_id).nonzero`, `(inputs['input_ids'][0] == self.tokenizer.mask_token_id).nonzero().flatten`, `ValueError`, `float`, `inputs.items`, `len`, `mask.item`, `self.model`, `self.model(**inputs).logits[0, mask.item()].float`, `self.model(**inputs).logits[0, mask.item()].float().log_softmax`, `self.tokenizer`, `self.tokenizer.convert_tokens_to_ids`, `self.torch.inference_mode`, `snv_window`, `v.to`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["GenerannoScorer"]
  C --> M0["__init__"]
  C --> M1["score"]
```
