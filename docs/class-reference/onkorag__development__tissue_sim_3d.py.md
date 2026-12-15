# onkorag\development\tissue_sim_3d.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\tissue_sim_3d.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/tissue_sim_3d.py)
Source SHA-256: `4f8600205ecce3b9e0208f4b316ffd7d7932a6f010ae7b63620ccb769f02a013`

## Module documentation

Deterministic 3D Cellular-Potts tissue simulator seeded from variant effects.

A cube lattice of cells (stroma / tumour / necrotic).  Metropolis relaxation with
adhesion + volume constraints, a diffusing oxygen morphogen supplied at the rim
and consumed by tumour cells, and hypoxia-driven necrosis producing a necrotic
core while the oxygenated rim expands.  Deterministic via an internal
``random.Random(0)`` that seeds the numpy generator.

Public API
----------
``CellularPotts3D``      - 3D lattice with ``seed`` and ``run``.
``simulate_case_3d``     - convenience wrapper returning per-cell records.

## CellularPotts3D

Defined at [onkorag\development\tissue_sim_3d.py:114](C:/Users/radur/Desktop/onkorag/src/onkorag/development/tissue_sim_3d.py:114).

### Class documentation

No author-written class docstring is present. The following reference describes the declared interface and visible implementation without assigning an unverified domain purpose.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 20. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._next_id`, `self._np`, `self._radial`, `self.cells`, `self.clones`, `self.initial_tumour_radius`, `self.lattice`, `self.moves_per_step`, `self.oxygen`, `self.rng`, `self.size`, `self.step_index`, `self.stroma_block`, `self.tissue_composition`, `self.variants`.

### Method `__init__`

```python
def __init__(self, size=DEFAULT_SIZE_3D, rng_seed=0, stroma_block=STROMA_BLOCK_3D, initial_tumour_radius=INITIAL_RADIUS_3D, tissue_composition=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.size = int(size)`
- Conditional branch: `self.size < 8`.
- `self.rng = random.Random(0 if rng_seed is None else int(rng_seed))`
- `self._np = np.random.default_rng(self.rng.getrandbits(32))`
- `self.stroma_block = max(1, int(stroma_block))`
- `self.initial_tumour_radius = max(1.0, float(initial_tumour_radius))`
- `self.tissue_composition = dict(tissue_composition or {})`
- `self.moves_per_step = max(256, int(self.size ** 3 * MOVES_PER_SITE))`
- `self._zz, self._yy, self._xx = np.indices((self.size,) * 3)`
- `self._radial = self._build_radial()`
- `self.lattice = np.zeros((self.size,) * 3, dtype=np.int32)`
- `self.cells = {}`
- `self.oxygen = np.zeros((self.size,) * 3)`
- `self.variants = []`
- `self.clones = []`
- `self.step_index = 0`
- `self._next_id = 1`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('lattice must be at least 8^3 sites')
```


#### Collaborators and side effects

`ValueError`, `dict`, `float`, `int`, `max`, `np.indices`, `np.random.default_rng`, `np.zeros`, `random.Random`, `self._build_radial`, `self.rng.getrandbits`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `seed`

```python
def seed(self, per_case_variants)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `variants = []`
- `seen = set()`
- Iteration: `row` over `per_case_variants or []`.
- `variants.sort(key=lambda v: (-v['effect'], v['gene'] or '', v['hgvs'] or ''))`
- `self.variants = variants`
- `self.clones = variants or [{'gene': None, 'hgvs': None, 'effect': DEFAULT_EFFECT, 'uncertainty': 0.0}]`
- `self._build_tissue()`
- `return self`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
self
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_clip01`, `_variant_fields`, `f.get`, `seen.add`, `self._build_tissue`, `set`, `str`, `str(f.get('gene') or '').strip`, `str(f.get('hgvs') or '').strip`, `variants.append`, `variants.sort`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, steps=DEFAULT_STEPS_3D, snapshot_every=10)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `steps = int(steps)`
- `snapshot_every = max(1, int(snapshot_every))`
- `rows = self._snapshot(0)`
- Iteration: `step` over `range(1, steps + 1)`.
- `return rows`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
rows
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`int`, `max`, `range`, `rows.extend`, `self._advance`, `self._snapshot`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_build_radial`

```python
def _build_radial(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `c = (self.size - 1) / 2.0`
- `d = np.sqrt((self._xx - c) ** 2 + (self._yy - c) ** 2 + (self._zz - c) ** 2)`
- `span = max(1.0, 0.5 * self.size)`
- `return OXYGEN_CORE + (OXYGEN_RIM - OXYGEN_CORE) * np.clip(d / span, 0, 1) ** 1.5`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
OXYGEN_CORE + (OXYGEN_RIM - OXYGEN_CORE) * np.clip(d / span, 0, 1) ** 1.5
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`max`, `np.clip`, `np.sqrt`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_new_cell_id`

```python
def _new_cell_id(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cid = self._next_id`
- `self._next_id += 1`
- `return cid`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
cid
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_make_cell`

```python
def _make_cell(self, ctype, target, adhesion, lam, clone=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cell = {'type': ctype, 'target': float(max(1.0, target)), 'adhesion': float(adhesion), 'lam': float(lam), 'volume': 0, 'oxygen': 1.0, 'hypoxic': 0, 'gene': None, 'hgvs': None, 'effect': 0.0, 'uncertainty': 0.0}`
- Conditional branch: `clone is not None`.
- `return cell`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
cell
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`cell.update`, `float`, `max`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_build_tissue`

```python
def _build_tissue(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.lattice = np.zeros((self.size,) * 3, dtype=np.int32)`
- `self.cells = {}`
- `self._next_id = 1`
- `self._seed_stroma()`
- `self._seed_tumour_blob()`
- `self.oxygen = self._radial.copy()`
- `self._sync_cell_oxygen()`
- `self._sync_volumes()`
- `self.step_index = 0`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.zeros`, `self._radial.copy`, `self._seed_stroma`, `self._seed_tumour_blob`, `self._sync_cell_oxygen`, `self._sync_volumes`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_seed_stroma`

```python
def _seed_stroma(self)
```

Decorators: none.

Seed the surrounding tissue: uniform stroma by default, or heterogeneous
patches of adipose/fibrous/glandular when ``tissue_composition`` is set
(adhesion mapped from the tissue's measured stiffness).

#### Implementation behavior

- Conditional branch: `not self.tissue_composition`.
- `labels = [lab for lab in STROMA_LABELS if self.tissue_composition.get(lab, 0.0) > 0]`
- Conditional branch: `not labels`.
- `k = max(1, min(12, len(labels) * 3))`
- `centres = self.rng.sample(range(self.size ** 3), k)`
- `cz = np.array([p // self.size ** 2 for p in centres])`
- `cy = np.array([p % self.size ** 2 // self.size for p in centres])`
- `cx = np.array([p % self.size for p in centres])`
- `centre_labels = [self.rng.choice(labels) for _ in range(k)]`
- `zz, yy, xx = np.indices((self.size,) * 3)`
- `best = np.zeros((self.size,) * 3, dtype=np.int32)`
- `best_dist = np.full((self.size,) * 3, np.inf)`
- Iteration: `i` over `range(k)`.
- Iteration: `i` over `range(k)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`int`, `len`, `mask.any`, `mask.sum`, `max`, `min`, `np.array`, `np.full`, `np.indices`, `np.zeros`, `range`, `self._make_cell`, `self._new_cell_id`, `self.rng.choice`, `self.rng.sample`, `self.tissue_composition.get`, `stroma_adhesion`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_seed_tumour_blob`

```python
def _seed_tumour_blob(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `c = (self.size - 1) / 2.0`
- `blob = (self._xx - c) ** 2 + (self._yy - c) ** 2 + (self._zz - c) ** 2 <= self.initial_tumour_radius ** 2`
- `sites = list(zip(*np.nonzero(blob)))`
- Conditional branch: `not sites`.
- `clone_count = len(self.clones)`
- `seed_count = min(max(clone_count, 8), len(sites))`
- `picks = self.rng.sample(sites, seed_count)`
- `seeds = []`
- Iteration: `(i, (z, y, x))` over `enumerate(picks)`.
- Iteration: `(z, y, x)` over `sites`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`enumerate`, `len`, `list`, `max`, `min`, `np.nonzero`, `range`, `seeds.append`, `self._make_cell`, `self._new_cell_id`, `self.rng.sample`, `zip`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_advance`

```python
def _advance(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self._metropolis(self.moves_per_step)`
- `self._update_oxygen()`
- `self._grow()`
- `self._proliferate()`
- `self._necrosis()`
- `self._sync_volumes()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`self._grow`, `self._metropolis`, `self._necrosis`, `self._proliferate`, `self._sync_volumes`, `self._update_oxygen`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_metropolis`

```python
def _metropolis(self, proposals)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `lat = self.lattice`
- `s = self.size`
- `n = max(1, int(proposals))`
- `sx = self._np.integers(0, s, n)`
- `sy = self._np.integers(0, s, n)`
- `sz = self._np.integers(0, s, n)`
- `d = self._np.integers(0, 6, n)`
- `dx = np.array([1, -1, 0, 0, 0, 0])[d]`
- `dy = np.array([0, 0, 1, -1, 0, 0])[d]`
- `dz = np.array([0, 0, 0, 0, 1, -1])[d]`
- `tx, ty, tz = (sx + dx, sy + dy, sz + dz)`
- `inside = (tx >= 0) & (tx < s) & (ty >= 0) & (ty < s) & (tz >= 0) & (tz < s)`
- `sxf = np.where(inside, tx, 0)`
- `syf = np.where(inside, ty, 0)`
- `szf = np.where(inside, tz, 0)`
- `src = lat[sz, sy, sx].astype(np.int64)`
- `dst = lat[szf, syf, sxf].astype(np.int64)`
- `valid = inside & (src != dst)`
- `max_id = max(int(lat.max()), max(self.cells)) if self.cells else int(lat.max())`
- `adh = np.zeros(max_id + 1)`
- `lam = np.zeros(max_id + 1)`
- `vol = np.zeros(max_id + 1)`
- `tvol = np.zeros(max_id + 1)`
- Iteration: `(cid, cell)` over `self.cells.items()`.
- `src_c = np.clip(src, 0, max_id)`
- `dst_c = np.clip(dst, 0, max_id)`
- `cross = np.abs(adh[src_c] - adh[dst_c]) + CONTACT_BASE`
- `delta = np.zeros(n)`
- Iteration: `(ddx, ddy, ddz)` over `((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))`.
- `delta += lam[src_c] * ((vol[src_c] - 1 - tvol[src_c]) ** 2 - (vol[src_c] - tvol[src_c]) ** 2) + lam[dst_c] * ((vol[dst_c] + 1 - tvol[dst_c]) ** 2 - (vol[dst_c] - tvol[dst_c]) ** 2)`
- `accept = self._np.random(n)`
- `ok = valid & ((delta <= 0) | (accept < np.exp(-np.clip(delta, -40, 40) / TEMPERATURE)))`
- `idx = np.flatnonzero(ok)`
- Conditional branch: `idx.size == 0`.
- `order = np.lexsort((sx[idx], sy[idx], sz[idx]))`
- `idx = idx[order]`
- `last = None`
- Iteration: `i` over `idx`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`int`, `lat.max`, `lat[sz, sy, sx].astype`, `lat[szf, syf, sxf].astype`, `max`, `np.abs`, `np.array`, `np.clip`, `np.exp`, `np.flatnonzero`, `np.lexsort`, `np.where`, `np.where(outside, -1, lat[np.where(outside, 0, pz), np.where(outside, 0, py), np.where(outside, 0, px)]).astype`, `np.zeros`, `self._np.integers`, `self._np.random`, `self.cells.get`, `self.cells.items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_update_oxygen`

```python
def _update_oxygen(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `o = self.oxygen`
- `nb = 0.1666667 * (np.roll(o, 1, 0) + np.roll(o, -1, 0) + np.roll(o, 1, 1) + np.roll(o, -1, 1) + np.roll(o, 1, 2) + np.roll(o, -1, 2))`
- `o += OXYGEN_DIFFUSION * (nb - o)`
- `types = self._site_types()`
- `o -= np.where(types == TUMOUR, OXYGEN_CONSUMPTION, np.where(types == NECROTIC, NECROTIC_CONSUMPTION, 0.0))`
- `o += OXYGEN_SUPPLY * (self._radial - o)`
- `o[0, :, :] = o[-1, :, :] = o[:, 0, :] = o[:, -1, :] = o[:, :, 0] = o[:, :, -1] = OXYGEN_RIM`
- `np.clip(o, 0.0, 1.0, out=o)`
- `self._sync_cell_oxygen()`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`np.clip`, `np.roll`, `np.where`, `self._site_types`, `self._sync_cell_oxygen`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_sync_cell_oxygen`

```python
def _sync_cell_oxygen(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `flat = self.lattice.ravel()`
- `cnt = np.bincount(flat)`
- `tot = np.bincount(flat, weights=self.oxygen.ravel())`
- `mean = tot / np.maximum(cnt, 1)`
- Iteration: `(cid, cell)` over `self.cells.items()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`float`, `np.bincount`, `np.maximum`, `self.cells.items`, `self.lattice.ravel`, `self.oxygen.ravel`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_site_types`

```python
def _site_types(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `max_id = max(int(self.lattice.max()), max(self.cells)) if self.cells else int(self.lattice.max())`
- `lut = np.zeros(max_id + 1, dtype=np.int8)`
- Iteration: `(cid, cell)` over `self.cells.items()`.
- `return lut[self.lattice]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
lut[self.lattice]
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`int`, `max`, `np.zeros`, `self.cells.items`, `self.lattice.max`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_grow`

```python
def _grow(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Iteration: `cid` over `list(self.cells)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`_ramp`, `list`, `self._mitosis`, `self.cells.get`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_mitosis`

```python
def _mitosis(self, cid)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cell = self.cells[cid]`
- `zz, yy, xx = np.nonzero(self.lattice == cid)`
- Conditional branch: `xx.size < 8`.
- `half = xx.size // 2`
- `order = np.argsort(xx * 1.0 + yy * 2.0 + zz * 3.0, kind='stable')`
- `daughter = order[half:]`
- Conditional branch: `daughter.size == 0 or daughter.size == order.size`.
- `did = self._new_cell_id()`
- `self.lattice[zz[daughter], yy[daughter], xx[daughter]] = did`
- `self.cells[did] = self._make_cell(TUMOUR, INITIAL_VOLUME_3D, cell['adhesion'], TUMOUR_LAMBDA, clone=cell)`
- `self.cells[did]['volume'] = int(daughter.size)`
- `cell['target'] = INITIAL_VOLUME_3D`
- `cell['volume'] = int(order.size - daughter.size)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`int`, `np.argsort`, `np.nonzero`, `self._make_cell`, `self._new_cell_id`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_proliferate`

```python
def _proliferate(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `lat = self.lattice`
- `s = self.size`
- `deficient = {cid for cid, c in self.cells.items() if c['type'] == TUMOUR and c['target'] - c['volume'] >= GROWTH_EAGER}`
- Conditional branch: `not deficient`.
- `max_id = max(int(lat.max()), max(self.cells))`
- `ctype = np.zeros(max_id + 1, dtype=np.int8)`
- Iteration: `(cid, c)` over `self.cells.items()`.
- `tumor_sites = np.flatnonzero(ctype[lat] == TUMOUR)`
- Conditional branch: `tumor_sites.size == 0`.
- `sample = min(tumor_sites.size, max(64, len(deficient) * 8))`
- `picks = self._np.choice(tumor_sites, size=sample, replace=False)`
- `sz, sy, sx = np.unravel_index(picks, (s, s, s))`
- `owner = lat[sz, sy, sx].astype(np.int64)`
- `d = self._np.integers(0, 6, sample)`
- `dx = np.array([1, -1, 0, 0, 0, 0])[d]`
- `dy = np.array([0, 0, 1, -1, 0, 0])[d]`
- `dz = np.array([0, 0, 0, 0, 1, -1])[d]`
- `tx, ty, tz = (sx + dx, sy + dy, sz + dz)`
- `inside = (tx >= 0) & (tx < s) & (ty >= 0) & (ty < s) & (tz >= 0) & (tz < s)`
- `txf = np.where(inside, tx, 0)`
- `tyf = np.where(inside, ty, 0)`
- `tzf = np.where(inside, tz, 0)`
- `neigh = lat[tzf, tyf, txf].astype(np.int64)`
- `eager = np.zeros(max_id + 1, dtype=bool)`
- `eager[list(deficient)] = True`
- `elig = inside & (ctype[np.clip(owner, 0, max_id)] == TUMOUR) & (ctype[np.clip(neigh, 0, max_id)] == STROMA) & eager[np.clip(owner, 0, max_id)] & (owner != neigh)`
- Conditional branch: `not elig.any()`.
- `rows = np.flatnonzero(elig)`
- `_, first = np.unique(owner[rows], return_index=True)`
- `rows = rows[np.sort(first)]`
- Iteration: `i` over `rows`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`elig.any`, `int`, `lat.max`, `lat[sz, sy, sx].astype`, `lat[tzf, tyf, txf].astype`, `len`, `list`, `max`, `min`, `np.array`, `np.clip`, `np.flatnonzero`, `np.sort`, `np.unique`, `np.unravel_index`, `np.where`, `np.zeros`, `self._np.choice`, `self._np.integers`, `self.cells.get`, `self.cells.items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_necrosis`

```python
def _necrosis(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- Iteration: `cell` over `self.cells.values()`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`max`, `self.cells.values`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_sync_volumes`

```python
def _sync_volumes(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cnt = np.bincount(self.lattice.ravel())`
- Iteration: `cid` over `list(self.cells)`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`int`, `list`, `np.bincount`, `self.lattice.ravel`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_snapshot`

```python
def _snapshot(self, step)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `flat = self.lattice.ravel()`
- `zz, yy, xx = (self._zz.ravel(), self._yy.ravel(), self._xx.ravel())`
- `max_id = int(flat.max())`
- `cnt = np.bincount(flat, minlength=max_id + 1).astype(np.float64)`
- `safe = np.maximum(cnt, 1.0)`
- `cx = np.bincount(flat, weights=xx, minlength=max_id + 1) / safe`
- `cy = np.bincount(flat, weights=yy, minlength=max_id + 1) / safe`
- `cz = np.bincount(flat, weights=zz, minlength=max_id + 1) / safe`
- `ox = np.bincount(flat, weights=self.oxygen.ravel(), minlength=max_id + 1) / safe`
- `dist = (xx - cx[flat]) ** 2 + (yy - cy[flat]) ** 2 + (zz - cz[flat]) ** 2`
- `order = np.lexsort((np.arange(flat.size), dist, flat))`
- `sids = flat[order]`
- `first = np.ones(order.size, dtype=bool)`
- `first[1:] = sids[1:] != sids[:-1]`
- `rep = order[first]`
- `rx, ry, rz = (xx[rep], yy[rep], zz[rep])`
- `rows = []`
- Iteration: `(i, cid)` over `enumerate(np.flatnonzero(cnt))`.
- `return rows`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
rows
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`enumerate`, `flat.max`, `float`, `int`, `np.arange`, `np.bincount`, `np.bincount(flat, minlength=max_id + 1).astype`, `np.flatnonzero`, `np.lexsort`, `np.maximum`, `np.ones`, `round`, `rows.append`, `self._xx.ravel`, `self._yy.ravel`, `self._zz.ravel`, `self.cells.get`, `self.lattice.ravel`, `self.oxygen.ravel`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CellularPotts3D"]
  C --> M0["__init__"]
  M0 --> M3
  C --> M1["seed"]
  M1 --> M6
  C --> M2["run"]
  M2 --> M9
  M2 --> M19
  C --> M3["_build_radial"]
  C --> M4["_new_cell_id"]
  C --> M5["_make_cell"]
  C --> M6["_build_tissue"]
  M6 --> M7
  M6 --> M8
  M6 --> M12
  M6 --> M18
  C --> M7["_seed_stroma"]
  M7 --> M5
  M7 --> M4
  C --> M8["_seed_tumour_blob"]
  M8 --> M5
  M8 --> M4
  C --> M9["_advance"]
  M9 --> M14
  M9 --> M10
  M9 --> M17
  M9 --> M16
  M9 --> M18
  M9 --> M11
  C --> M10["_metropolis"]
  C --> M11["_update_oxygen"]
  M11 --> M13
  M11 --> M12
  C --> M12["_sync_cell_oxygen"]
  C --> M13["_site_types"]
  C --> M14["_grow"]
  M14 --> M15
  C --> M15["_mitosis"]
  M15 --> M5
  M15 --> M4
  C --> M16["_proliferate"]
  C --> M17["_necrosis"]
  C --> M18["_sync_volumes"]
  C --> M19["_snapshot"]
```
