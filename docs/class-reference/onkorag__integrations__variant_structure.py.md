# onkorag\integrations\variant_structure.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\integrations\variant_structure.py](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/variant_structure.py)
Source SHA-256: `451f51c17da63619cb9c2740f38803f9258992586d8fa03ea572f770297d093e`

## Module documentation

GRCh37/GRCh38 SNV -> VEP transcript -> exact peptide/UniProt -> AlphaFold mapping.

Shows reference structure context, not a predicted drug-bound or mutant fold.

## VariantStructureAdapter

Defined at [onkorag\integrations\variant_structure.py:39](C:/Users/radur/Desktop/onkorag/src/onkorag/integrations/variant_structure.py:39).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 4. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self.cache`.

### Method `__init__`

```python
def __init__(self, cache)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.cache = Path(cache)`
- `self.cache.mkdir(parents=True, exist_ok=True)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`Path`, `self.cache.mkdir`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `get`

```python
def get(self, url, params=None, text=False)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `urlparse(url).hostname not in {'grch37.rest.ensembl.org', 'rest.ensembl.org', 'rest.uniprot.org', 'alphafold.ebi.ac.uk'}`.
- `key = hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()`
- `path = self.cache / (key + ('.txt' if text else '.json'))`
- Conditional branch: `path.exists()`.
- `r = requests.get(url, params=params, timeout=30)`
- `r.raise_for_status()`
- `value = r.text if text else r.json()`
- `path.write_text(value if text else json.dumps(value), encoding='utf-8')`
- `return value`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
raw if text else json.loads(raw)
value
```


Explicitly raised exceptions:

```python
raise ValueError('Unexpected structure-source host')
```


#### Collaborators and side effects

`(url + json.dumps(params, sort_keys=True)).encode`, `ValueError`, `hashlib.sha256`, `hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest`, `json.dumps`, `json.loads`, `path.exists`, `path.read_text`, `path.write_text`, `r.json`, `r.raise_for_status`, `requests.get`, `urlparse`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `map_sequence`

```python
def map_sequence(self, variant, assembly)
```

Decorators: none.

Verify the translated sequence without requiring existing fold coordinates.

#### Implementation behavior

- `return self.map(variant, assembly, require_structure=False)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self.map(variant, assembly, require_structure=False)
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self.map`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `map`

```python
def map(self, variant, assembly, require_structure=True)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Conditional branch: `assembly in ('GRCh37', 'GRCh37/hg19')`.
- `chrom = str(variant.get('chromosome', ''))`
- Conditional branch: `chrom.startswith('chr')`.
- `ref, alt = (variant.get('ref', ''), variant.get('alt', ''))`
- `gene = variant.get('gene', '')`
- `pos = variant.get('position')`
- Conditional branch: `not re.fullmatch('(?:[1-9]|1[0-9]|2[0-2]|X|Y)', chrom)`.
- Conditional branch: `isinstance(pos, bool) or not isinstance(pos, int) or pos < 1`.
- Conditional branch: `not isinstance(ref, str) or not isinstance(alt, str) or ref not in list('ACGT') or (alt not in list('ACGT')) or (ref == alt)`.
- Conditional branch: `not isinstance(gene, str) or not gene or gene != gene.upper()`.
- `url = f'https://{host}/vep/human/region/{chrom}:{pos}-{pos}:1/{alt}'`
- `rows = self.get(url, {'content-type': 'application/json', 'canonical': 1, 'protein': 1, 'uniprot': 1})`
- Conditional branch: `not isinstance(rows, list) or len(rows) != 1`.
- `row = rows[0]`
- Conditional branch: `row.get('assembly_name') != expected_assembly or row.get('seq_region_name') != chrom or row.get('start') != pos or (row.get('end') != pos) or (row.get('strand') != 1) or (row.get('allele_string') != f'{ref}/{alt}')`.
- `canonical = []`
- `others = []`
- Iteration: `t` over `row.get('transcript_consequences', [])`.
- `ordered = canonical + others`
- Iteration: `t` over `ordered`.
- `return {'status': 'unmapped', 'reason': 'No exact transcript/UniProt/reference structure match. Noncoding variants cannot be assigned a protein residue by this adapter.'}`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
{'status': 'unmapped', 'reason': 'Only explicitly supported GRCh37 or GRCh38 coordinates can be mapped.'}
{'status': 'unmapped', 'reason': 'Only canonical chromosome SNVs supported.'}
{'status': 'unmapped', 'reason': 'VEP locus, assembly, strand or allele mismatch.'}
{'status': 'mapped_reference_sequence', 'assembly': expected_assembly, 'variant': variant, 'gene': gene, 'patient_specific': False, 'structure_kind': 'canonical_reference_sequence', 'transcript_id': transcript_id, 'protein_id': protein_id, 'uniprot': accession, 'reference_protein': useq, 'residue': ps, 'amino_acids': amino_acids, 'sequence_verified': True, 'coordinates': [], 'codons': t.get('codons'), 'strand': t.get('strand'), 'sources': [url, f'https://{host}/sequence/id/' + protein_id, 'https://rest.uniprot.org/uniprotkb/' + accession], 'interpretation': 'Exact canonical peptide identity verified. Fold prediction is a separate step.'}
{'status': 'mapped_reference_structure', 'assembly': expected_assembly, 'variant': variant, 'gene': gene, 'patient_specific': False, 'structure_kind': 'canonical_reference_prediction', 'transcript_id': transcript_id, 'protein_id': protein_id, 'uniprot': accession, 'reference_protein': useq, 'residue': residue, 'amino_acids': amino_acids, 'codons': t.get('codons'), 'strand': t.get('strand'), 'coordinates': coords, 'sources': [url, f'https://{host}/sequence/id/' + protein_id, 'https://rest.uniprot.org/uniprotkb/' + accession, pdb_url], 'interpretation': 'Canonical reference coordinates only; not mutant, patient-specific, binding, or efficacy inference.'}
{'status': 'unmapped', 'reason': 'No exact transcript/UniProt/reference structure match. Noncoding variants cannot be assigned a protein residue by this adapter.'}
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`amino_acids.split`, `canonical.append`, `chrom.startswith`, `coords.append`, `float`, `gene.upper`, `int`, `isinstance`, `len`, `line.startswith`, `line[12:16].strip`, `line[17:20].strip`, `list`, `math.isfinite`, `model.get`, `others.append`, `pdb.splitlines`, `pdb_url.startswith`, `peptide.rstrip`, `peptide_resp.get`, `re.fullmatch`, `row.get`, `self.get`, `seq_obj.get`, `str`, `t.get`, `u.get`, `variant.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["VariantStructureAdapter"]
  C --> M0["__init__"]
  C --> M1["get"]
  C --> M2["map_sequence"]
  M2 --> M3
  C --> M3["map"]
  M3 --> M1
```
