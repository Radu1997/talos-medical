# onkorag\training\careplan_reward.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\training\careplan_reward.py](C:/Users/radur/Desktop/onkorag/src/onkorag/training/careplan_reward.py)
Source SHA-256: `bf486a840e22de4f07c42314d71252fc6e29c35ce60376bde3a8641b7636c37f`

## Module documentation

Metric-based reward for research-only FHIR CarePlan adapter tuning.

Free text and structured FHIR fields are scored separately. These similarity metrics
measure agreement with the supplied reference; they do not establish clinical validity.

## CarePlanReward

Defined at [onkorag\training\careplan_reward.py:46](C:/Users/radur/Desktop/onkorag/src/onkorag/training/careplan_reward.py:46).

### Class documentation

Field-aware reference agreement for non-differentiable policy-gradient rewards.

Evidence snapshots, aliases and resolved resources must come from the evaluator.
A model-authored DocumentReference is NOT an authoritative source snapshot.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 2. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.aliases`, `self.text_weights`, `self.version`, `self.weights`.

### Method `__init__`

```python
def __init__(self, bertscore, nli, *, text_weights=(0.25, 0.35, 0.4), structured_weights=(0.25, 0.3, 0.25, 0.2), field_weights=None, ingredient_aliases=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .field_scores import VERSION`
- Iteration: `(weights, n)` over `((text_weights, 3), (structured_weights, 4))`.
- `self.weights = field_weights or dict(medication=0.2, dose=0.25, regimen=0.15, references=0.1, citations=0.15, rationale=0.15)`
- Conditional branch: `set(self.weights) != {'medication', 'dose', 'regimen', 'references', 'citations', 'rationale'} or any((not math.isfinite(w) or w < 0 for w in self.weights.values())) or abs(sum(self.weights.values()) - 1) > 1e-08`.
- Conditional branch: `structured_weights != (0.25, 0.3, 0.25, 0.2)`.
- `self.bertscore, self.nli = (bertscore, nli)`
- `self.text_weights = text_weights`
- `self.aliases = ingredient_aliases or {}`
- `self.version = VERSION`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('Loss weights must be finite, non-negative and have the expected length')
raise ValueError('Each loss-weight group must sum to one')
raise ValueError('Field weights must be finite non-negative and sum to one')
raise ValueError('Legacy structured_weights are retired; configure field_weights instead')
```


#### Collaborators and side effects

`ValueError`, `abs`, `any`, `dict`, `len`, `math.isfinite`, `self.weights.values`, `set`, `sum`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `compare`

```python
def compare(self, generated, reference, *, bundle=None, reference_bundle=None, evidence=(), citations=(), resolved_resources=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `from .field_scores import Resources, medications, matched_score, concept_score, dose_score, dose_parts, regimen_signature, references, atomic_claims, probabilities, citation_score, medication_claims, shape_errors`
- `errors = shape_errors(generated)`
- Conditional branch: `errors`.
- Conditional branch: `shape_errors(reference)`.
- `pred_text, ref_text = (text_segments(generated), text_segments(reference))`
- `pred, ref = (' '.join(pred_text), ' '.join(ref_text))`
- `rouge = rouge_l(pred, ref) if pred and ref else 0.0`
- `raw = float(self.bertscore(pred, ref)) if pred and ref else 0.0`
- Conditional branch: `not math.isfinite(raw)`.
- `bert = max(0.0, min(1.0, raw))`
- `claims = [c for text in pred_text for c in atomic_claims(text)]`
- `target_claims = [c for text in ref_text for c in atomic_claims(text)]`
- `nli_details = []`
- Iteration: `claim` over `claims`.
- `nli_score = sum((p['score'] for p in nli_details)) / max(1, len(nli_details))`
- `contradiction = max((p['contradiction'] for p in nli_details), default=0.0)`
- `rationale = (self.text_weights[0] * rouge + self.text_weights[1] * bert + self.text_weights[2] * nli_score) * (1 - contradiction)`
- `pi = Resources(generated, bundle, resolved_resources)`
- `ri = Resources(reference, reference_bundle if reference_bundle is not None else bundle, resolved_resources)`
- `pm, rm = (medications(generated, pi, self.aliases), medications(reference, ri, self.aliases))`
- `medication, _ = matched_score(pm, rm, lambda a, b: concept_score(a['concept'], b['concept'], self.aliases))`
- `dose, _ = matched_score(pm, rm, lambda a, b: concept_score(a['concept'], b['concept'], self.aliases) * dose_score(a['dosages'], b['dosages']))`
- `regimen = medication * float(bool(pm and rm) and regimen_signature(generated, pi, self.aliases) == regimen_signature(reference, ri, self.aliases))`
- `refs = references(generated, pi)`
- `expected_refs = references(reference, ri)`
- `def reference_agreement(a, b):     if not a['valid'] or not b['valid'] or a['path'] != b['path'] or (a['actual_type'] != b['actual_type']):         return 0.0     if a['actual_type'] in {'Patient', 'Group'}:         return float(pi.resolve(a['reference']).get('id') == ri.resolve(b['reference']).get('id'))     return 1.0`
- `refscore, _ = matched_score(refs, expected_refs, reference_agreement)`
- `citation_details = citation_score(claims + medication_claims(pm), list(citations), list(evidence), self.nli)`
- `scores = dict(medication=medication, dose=dose, regimen=regimen, references=refscore, citations=citation_details['score'], rationale=rationale)`
- `losses = {k: 1 - v for k, v in scores.items()}`
- `total = sum((self.weights[k] * losses[k] for k in losses))`
- `nontext = sum((self.weights[k] * losses[k] for k in losses if k != 'rationale')) / (1 - self.weights['rationale']) if self.weights['rationale'] < 1 else 0.0`
- `return {'version': self.version, 'total_loss': total, 'reward': 1 - total, 'field_scores': scores, 'field_losses': losses, 'field_weights': self.weights, 'text_loss': 1 - rationale, 'text': {'rouge_l_f1': rouge, 'rouge_l_loss': 1 - rouge, 'bertscore_f1': bert, 'bertscore_f1_raw': raw, 'bertscore_loss': 1 - bert, 'nli_loss': 1 - nli_score, 'sentences_scored': len(nli_details), 'claims': nli_details}, 'nontext_loss': nontext, 'nontext': {'reference_loss': 1 - refscore, 'reference_validity': refscore, 'broken_fragment_references': sum((r['reference'].startswith('#') and (not r['resolved']) for r in refs))}, 'diagnostics': {'references': refs, 'reference_target_issues': [r for r in expected_refs if not r['valid']], 'citations': citation_details, 'medications_generated': len(pm), 'medications_expected': len(rm), 'dose_comparisons': [{'generated_medication': a['id'], 'reference_medication': b['id'], 'medication_agreement': concept_score(a['concept'], b['concept'], self.aliases), 'phases': [dose_parts(x, y) for x in a['dosages'] for y in b['dosages']]} for a in pm for b in rm]}, 'interpretation': 'Field agreement and evidence support; not evidence of clinical correctness.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'version': self.version, 'total_loss': 1.0, 'reward': 0.0, 'text_loss': 1.0, 'nontext_loss': 1.0, 'field_scores': {k: 0.0 for k in self.weights}, 'field_losses': {k: 1.0 for k in self.weights}, 'field_weights': self.weights, 'diagnostics': {'invalid_structure': errors}}
{'version': self.version, 'total_loss': total, 'reward': 1 - total, 'field_scores': scores, 'field_losses': losses, 'field_weights': self.weights, 'text_loss': 1 - rationale, 'text': {'rouge_l_f1': rouge, 'rouge_l_loss': 1 - rouge, 'bertscore_f1': bert, 'bertscore_f1_raw': raw, 'bertscore_loss': 1 - bert, 'nli_loss': 1 - nli_score, 'sentences_scored': len(nli_details), 'claims': nli_details}, 'nontext_loss': nontext, 'nontext': {'reference_loss': 1 - refscore, 'reference_validity': refscore, 'broken_fragment_references': sum((r['reference'].startswith('#') and (not r['resolved']) for r in refs))}, 'diagnostics': {'references': refs, 'reference_target_issues': [r for r in expected_refs if not r['valid']], 'citations': citation_details, 'medications_generated': len(pm), 'medications_expected': len(rm), 'dose_comparisons': [{'generated_medication': a['id'], 'reference_medication': b['id'], 'medication_agreement': concept_score(a['concept'], b['concept'], self.aliases), 'phases': [dose_parts(x, y) for x in a['dosages'] for y in b['dosages']]} for a in pm for b in rm]}, 'interpretation': 'Field agreement and evidence support; not evidence of clinical correctness.'}
```


Explicitly raised exceptions:

```python
raise ValueError('Reference CarePlan has malformed field structures')
raise ValueError('BERTScore F1 must be finite')
```


#### Collaborators and side effects

`' '.join`, `Resources`, `ValueError`, `atomic_claims`, `bool`, `citation_score`, `concept_score`, `dict`, `dose_parts`, `float`, `len`, `list`, `matched_score`, `math.isfinite`, `max`, `medication_claims`, `medications`, `min`, `nli_details.append`, `probabilities`, `r['reference'].startswith`, `references`, `regimen_signature`, `rouge_l`, `scores.items`, `self.bertscore`, `self.nli`, `shape_errors`, `sum`, `text_segments`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CarePlanReward"]
  C --> M0["__init__"]
  C --> M1["compare"]
```
