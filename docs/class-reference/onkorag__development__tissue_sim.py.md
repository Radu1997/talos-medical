# onkorag\development\tissue_sim.py

Generated source reference. This document contains class-level documentation outside executable code. Signatures, branches, calls and exceptions are static observations, not proof of runtime behavior. Imported base-class behavior and dynamically installed methods require their own implementation references.

Source: [onkorag\development\tissue_sim.py](C:/Users/radur/Desktop/onkorag/src/onkorag/development/tissue_sim.py)
Source SHA-256: `416ca012179047e11baeb509cf3b47568e564fd44fb1a430772d3df762f9ae71`

## Module documentation

Deterministic Cellular-Potts tissue simulator seeded from variant effects.

Every lattice site belongs to a biological cell (stroma, tumour or necrotic).
A cell carries a volume target, an adhesion energy and an inverse volume
constraint (lambda).  The simulation relaxes the tissue with a Metropolis
Cellular-Potts update, grows tumour clones whose variant effect is high,
and tracks a diffusing oxygen morphogen that is supplied at the lattice rim
and consumed by living tumour cells.  A tumour that outgrows its oxygen
supply develops a hypoxic core that converts to necrosis while the
oxygenated rim keeps expanding into the surrounding stroma.

The simulator is deterministic: an internal ``random.Random(0)`` is the only
source of stochastic decisions and it seeds the numpy generator.  Dependencies
are limited to numpy and the standard library.

Public API
----------
``CellularPotts``      - lattice model with ``seed`` and ``run``.
``simulate_case(rows)`` - convenience wrapper returning the row records.

## CellularPotts

Defined at [onkorag\development\tissue_sim.py:110](C:/Users/radur/Desktop/onkorag/src/onkorag/development/tissue_sim.py:110).

### Class documentation

Two-dimensional Cellular Potts model seeded from per-case variant effects.

Inheritance: implicit object base.
Decorators: none.
Directly declared methods: 19. Constructor behavior inherited from a base is not reproduced here.

### Declared fields and configuration

No class-body assignments or annotated fields are declared. Instance attributes may be introduced by methods or base classes.

Instance attributes assigned directly in this class: `self._next_id`, `self._np_rng`, `self._radial`, `self.cells`, `self.clones`, `self.height`, `self.initial_tumour_radius`, `self.lattice`, `self.moves_per_step`, `self.oxygen`, `self.rng`, `self.step_index`, `self.stroma_block`, `self.temperature`, `self.variants`, `self.width`.

### Method `__init__`

```python
def __init__(self, width=DEFAULT_SIZE, height=DEFAULT_SIZE, rng_seed=0, stroma_block=STROMA_BLOCK, initial_tumour_radius=INITIAL_TUMOUR_RADIUS)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `width = int(width)`
- `height = int(height)`
- Conditional branch: `width < 8 or height < 8`.
- `self.width = width`
- `self.height = height`
- `self.stroma_block = max(1, int(stroma_block))`
- `self.initial_tumour_radius = max(1.0, float(initial_tumour_radius))`
- `self.rng = random.Random(0 if rng_seed is None else int(rng_seed))`
- `self._np_rng = np.random.default_rng(self.rng.getrandbits(32))`
- `self.temperature = TEMPERATURE`
- `self.moves_per_step = max(64, int(width * height * MOVES_PER_SITE))`
- `self._yy, self._xx = np.indices((height, width))`
- `self._radial = self._build_radial_profile()`
- `self.lattice = np.zeros((height, width), dtype=np.int32)`
- `self.cells = {}`
- `self.oxygen = np.zeros((height, width), dtype=np.float64)`
- `self.variants = []`
- `self.clones = []`
- `self.step_index = 0`
- `self._next_id = 1`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

No explicit return detected; ordinary functions implicitly return None. Generator/coroutine semantics depend on yield/async declarations.

Explicitly raised exceptions:

```python
raise ValueError('lattice must be at least 8x8 sites')
```


#### Collaborators and side effects

`ValueError`, `float`, `int`, `max`, `np.indices`, `np.random.default_rng`, `np.zeros`, `random.Random`, `self._build_radial_profile`, `self.rng.getrandbits`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `seed`

```python
def seed(self, per_case_variants)
```

Decorators: none.

Seed tumour clones from ``{gene, hgvs, effect, uncertainty}`` records.

#### Implementation behavior

- `variants = []`
- `seen = set()`
- Iteration: `row` over `per_case_variants or []`.
- `variants.sort(key=lambda item: (-item['effect'], item['gene'] or '', item['hgvs'] or ''))`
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

`_clip01`, `_variant_fields`, `fields.get`, `seen.add`, `self._build_tissue`, `set`, `str`, `str(gene).strip`, `str(hgvs).strip`, `variants.append`, `variants.sort`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `run`

```python
def run(self, steps=DEFAULT_STEPS, snapshot_every=1)
```

Decorators: none.

Advance the model and return per-cell records for the sampled steps.

#### Implementation behavior

- `steps = int(steps)`
- Conditional branch: `steps < 0`.
- Conditional branch: `not self.cells`.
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

```python
raise ValueError('steps must be non-negative')
```


#### Collaborators and side effects

`ValueError`, `int`, `max`, `range`, `rows.extend`, `self._advance`, `self._snapshot`, `self.seed`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_build_radial_profile`

```python
def _build_radial_profile(self)
```

Decorators: none.

Oxygen supply profile: high at the rim, low at the centre.

#### Implementation behavior

- `centre_x = (self.width - 1) / 2.0`
- `centre_y = (self.height - 1) / 2.0`
- `distance = np.hypot(self._xx - centre_x, self._yy - centre_y)`
- `span = max(1.0, 0.5 * min(self.width, self.height))`
- `norm = np.clip(distance / span, 0.0, 1.0)`
- `return OXYGEN_CORE + (OXYGEN_RIM - OXYGEN_CORE) * norm ** 1.5`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
OXYGEN_CORE + (OXYGEN_RIM - OXYGEN_CORE) * norm ** 1.5
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`max`, `min`, `np.clip`, `np.hypot`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_build_tissue`

```python
def _build_tissue(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `self.lattice = np.zeros((self.height, self.width), dtype=np.int32)`
- `self.cells = {}`
- `self._next_id = 1`
- Iteration: `block_y` over `range(0, self.height, self.stroma_block)`.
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

`min`, `np.zeros`, `range`, `self._make_cell`, `self._new_cell_id`, `self._radial.copy`, `self._seed_tumour_blob`, `self._sync_cell_oxygen`, `self._sync_volumes`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_make_cell`

```python
def _make_cell(self, cell_type, target, adhesion, lam, clone=None)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cell = {'type': cell_type, 'target': float(max(1.0, target)), 'adhesion': float(adhesion), 'lam': float(lam), 'volume': 0, 'oxygen': 1.0, 'hypoxic': 0, 'gene': None, 'hgvs': None, 'effect': 0.0, 'uncertainty': 0.0}`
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

### Method `_new_cell_id`

```python
def _new_cell_id(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cell_id = self._next_id`
- `self._next_id += 1`
- `return cell_id`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
cell_id
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

No direct function calls detected.

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_seed_tumour_blob`

```python
def _seed_tumour_blob(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `centre_x = (self.width - 1) / 2.0`
- `centre_y = (self.height - 1) / 2.0`
- `blob = (self._xx - centre_x) ** 2 + (self._yy - centre_y) ** 2 <= self.initial_tumour_radius ** 2`
- `sites = sorted(((int(y), int(x)) for y, x in zip(*np.nonzero(blob))))`
- Conditional branch: `not sites`.
- `clone_count = len(self.clones)`
- `seed_count = max(clone_count, SEED_CLONES_MIN)`
- `seed_count = min(seed_count, len(sites))`
- `picks = self.rng.sample(sites, seed_count)`
- `seeds = []`
- Iteration: `(index, (y, x))` over `enumerate(picks)`.
- `seed_ids = []`
- Iteration: `(x, y, clone)` over `seeds`.
- Iteration: `(y, x)` over `sites`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`enumerate`, `int`, `len`, `max`, `min`, `np.nonzero`, `range`, `seed_ids.append`, `seeds.append`, `self._make_cell`, `self._new_cell_id`, `self.rng.sample`, `sorted`, `zip`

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
- `width, height = (self.width, self.height)`
- `count = max(1, int(proposals))`
- `src_x = self._np_rng.integers(0, width, count)`
- `src_y = self._np_rng.integers(0, height, count)`
- `direction = self._np_rng.integers(0, 4, count)`
- `step_x = np.array([1, -1, 0, 0], dtype=np.int64)[direction]`
- `step_y = np.array([0, 0, 1, -1], dtype=np.int64)[direction]`
- `dst_x = src_x + step_x`
- `dst_y = src_y + step_y`
- `inside = (dst_x >= 0) & (dst_x < width) & (dst_y >= 0) & (dst_y < height)`
- `safe_x = np.where(inside, dst_x, 0)`
- `safe_y = np.where(inside, dst_y, 0)`
- `source = lat[src_y, src_x].astype(np.int64)`
- `target = lat[safe_y, safe_x].astype(np.int64)`
- `valid = inside & (source != target)`
- `max_id = max(int(lat.max()), max(self.cells)) if self.cells else int(lat.max())`
- `adhesion = np.zeros(max_id + 1)`
- `lam = np.zeros(max_id + 1)`
- `volume = np.zeros(max_id + 1)`
- `target_volume = np.zeros(max_id + 1)`
- Iteration: `(cell_id, cell)` over `self.cells.items()`.
- `src = np.clip(source, 0, max_id)`
- `dst = np.clip(target, 0, max_id)`
- `cross = np.abs(adhesion[src] - adhesion[dst]) + CONTACT_BASE`
- `delta = np.zeros(count)`
- Iteration: `(dx, dy)` over `((1, 0), (-1, 0), (0, 1), (0, -1))`.
- `volume_delta = lam[src] * ((volume[src] - 1.0 - target_volume[src]) ** 2 - (volume[src] - target_volume[src]) ** 2) + lam[dst] * ((volume[dst] + 1.0 - target_volume[dst]) ** 2 - (volume[dst] - target_volume[dst]) ** 2)`
- `delta += volume_delta`
- `draw = self._np_rng.random(count)`
- `accepted = valid & ((delta <= 0.0) | (draw < np.exp(-np.clip(delta, -40.0, 40.0) / self.temperature)))`
- `indices = np.flatnonzero(accepted)`
- Conditional branch: `indices.size == 0`.
- `order = np.lexsort((src_x[indices], src_y[indices]))`
- `indices = indices[order]`
- `last_site = -1`
- Iteration: `index` over `indices`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`int`, `lat.max`, `lat[safe_y, safe_x].astype`, `lat[src_y, src_x].astype`, `max`, `np.abs`, `np.array`, `np.clip`, `np.exp`, `np.flatnonzero`, `np.lexsort`, `np.where`, `np.where(outside, -1, lat[np.where(outside, 0, probe_y), np.where(outside, 0, probe_x)]).astype`, `np.zeros`, `self._np_rng.integers`, `self._np_rng.random`, `self.cells.get`, `self.cells.items`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_update_oxygen`

```python
def _update_oxygen(self)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `oxygen = self.oxygen`
- `neighbour = 0.25 * (np.roll(oxygen, 1, 0) + np.roll(oxygen, -1, 0) + np.roll(oxygen, 1, 1) + np.roll(oxygen, -1, 1))`
- `oxygen += OXYGEN_DIFFUSION * (neighbour - oxygen)`
- `types = self._site_types()`
- `oxygen -= np.where(types == TUMOUR, OXYGEN_CONSUMPTION, np.where(types == NECROTIC, NECROTIC_CONSUMPTION, 0.0))`
- `oxygen += OXYGEN_SUPPLY * (self._radial - oxygen)`
- `oxygen[0, :] = OXYGEN_RIM`
- `oxygen[-1, :] = OXYGEN_RIM`
- `oxygen[:, 0] = OXYGEN_RIM`
- `oxygen[:, -1] = OXYGEN_RIM`
- `np.clip(oxygen, 0.0, 1.0, out=oxygen)`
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
- `counts = np.bincount(flat)`
- `totals = np.bincount(flat, weights=self.oxygen.ravel())`
- `means = totals / np.maximum(counts, 1)`
- Iteration: `(cell_id, cell)` over `self.cells.items()`.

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
- `lookup = np.zeros(max_id + 1, dtype=np.int8)`
- Iteration: `(cell_id, cell)` over `self.cells.items()`.
- `return lookup[self.lattice]`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
lookup[self.lattice]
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

- Iteration: `cell_id` over `list(self.cells)`.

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
def _mitosis(self, cell_id)
```

Decorators: none.

No author-written method docstring is present. Parameter names, defaults and annotations above are the declared input contract; constraints beyond the checks below are not inferred.

#### Implementation behavior

- `cell = self.cells[cell_id]`
- `ys, xs = np.nonzero(self.lattice == cell_id)`
- Conditional branch: `xs.size < 4`.
- `dx = xs - xs.mean()`
- `dy = ys - ys.mean()`
- `axis_x, axis_y = (1.0, 0.0)`
- Conditional branch: `dx.size > 1`.
- `projection = dx * axis_x + dy * axis_y`
- `order = np.argsort(projection, kind='stable')`
- `split = order.size // 2`
- `daughter = order[split:]`
- Conditional branch: `daughter.size == 0 or daughter.size == order.size`.
- `daughter_id = self._new_cell_id()`
- `self.lattice[ys[daughter], xs[daughter]] = daughter_id`
- `self.cells[daughter_id] = self._make_cell(TUMOUR, INITIAL_CELL_VOLUME, cell['adhesion'], TUMOUR_LAMBDA, clone=cell)`
- `self.cells[daughter_id]['volume'] = int(daughter.size)`
- `cell['target'] = INITIAL_CELL_VOLUME`
- `cell['volume'] = int(order.size - daughter.size)`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`(dx * dx).mean`, `(dx * dy).mean`, `(dy * dy).mean`, `float`, `int`, `np.argsort`, `np.array`, `np.linalg.eigh`, `np.nonzero`, `self._make_cell`, `self._new_cell_id`, `xs.mean`, `ys.mean`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Method `_proliferate`

```python
def _proliferate(self)
```

Decorators: none.

Targeted growth moves: a deficient tumour cell takes one stroma site.

Random Metropolis proposals alone cannot keep pace with the volume
target, so each proliferating cell is allowed one growth move per step:
a tumour boundary site is sampled and the stroma site beyond it is
absorbed.  Only stroma is consumed, so the necrotic core cannot be
refilled.

#### Implementation behavior

- `lat = self.lattice`
- `width, height = (self.width, self.height)`
- `deficient = {cell_id for cell_id, cell in self.cells.items() if cell['type'] == TUMOUR and cell['target'] - cell['volume'] >= GROWTH_EAGER}`
- Conditional branch: `not deficient`.
- `max_id = max(int(lat.max()), max(self.cells))`
- `cell_type = np.zeros(max_id + 1, dtype=np.int8)`
- Iteration: `(cell_id, cell)` over `self.cells.items()`.
- `tumour_sites = np.flatnonzero(cell_type[lat] == TUMOUR)`
- Conditional branch: `tumour_sites.size == 0`.
- `sample = min(tumour_sites.size, max(64, len(deficient) * 8))`
- `picked = self._np_rng.choice(tumour_sites, size=sample, replace=False)`
- `src_y, src_x = np.divmod(picked, width)`
- `owner = lat[src_y, src_x].astype(np.int64)`
- `direction = self._np_rng.integers(0, 4, sample)`
- `dst_x = src_x + np.array([1, -1, 0, 0], dtype=np.int64)[direction]`
- `dst_y = src_y + np.array([0, 0, 1, -1], dtype=np.int64)[direction]`
- `inside = (dst_x >= 0) & (dst_x < width) & (dst_y >= 0) & (dst_y < height)`
- `safe_x = np.where(inside, dst_x, 0)`
- `safe_y = np.where(inside, dst_y, 0)`
- `neighbour = lat[safe_y, safe_x].astype(np.int64)`
- `eager = np.zeros(max_id + 1, dtype=bool)`
- `eager[list(deficient)] = True`
- `eligible = inside & (cell_type[np.clip(owner, 0, max_id)] == TUMOUR) & (cell_type[np.clip(neighbour, 0, max_id)] == STROMA) & eager[np.clip(owner, 0, max_id)] & (owner != neighbour)`
- Conditional branch: `not eligible.any()`.
- `rows = np.flatnonzero(eligible)`
- `_, first = np.unique(owner[rows], return_index=True)`
- `rows = rows[np.sort(first)]`
- Iteration: `index` over `rows`.

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
None
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`eligible.any`, `int`, `lat.max`, `lat[safe_y, safe_x].astype`, `lat[src_y, src_x].astype`, `len`, `list`, `max`, `min`, `np.array`, `np.clip`, `np.divmod`, `np.flatnonzero`, `np.sort`, `np.unique`, `np.where`, `np.zeros`, `self._np_rng.choice`, `self._np_rng.integers`, `self.cells.get`, `self.cells.items`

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

- `counts = np.bincount(self.lattice.ravel())`
- Iteration: `cell_id` over `list(self.cells)`.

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
- `xs = self._xx.ravel()`
- `ys = self._yy.ravel()`
- `max_id = int(flat.max())`
- `counts = np.bincount(flat, minlength=max_id + 1).astype(np.float64)`
- `safe = np.maximum(counts, 1.0)`
- `centroid_x = np.bincount(flat, weights=xs, minlength=max_id + 1) / safe`
- `centroid_y = np.bincount(flat, weights=ys, minlength=max_id + 1) / safe`
- `oxygen_mean = np.bincount(flat, weights=self.oxygen.ravel(), minlength=max_id + 1) / safe`
- `distance = (xs - centroid_x[flat]) ** 2 + (ys - centroid_y[flat]) ** 2`
- `order = np.lexsort((np.arange(flat.size), distance, flat))`
- `sorted_ids = flat[order]`
- `first = np.ones(order.size, dtype=bool)`
- `first[1:] = sorted_ids[1:] != sorted_ids[:-1]`
- `representative = order[first]`
- `rep_x = xs[representative]`
- `rep_y = ys[representative]`
- `rows = []`
- Iteration: `(index, cell_id)` over `enumerate(np.flatnonzero(counts))`.
- `return rows`

#### Outputs and failure paths

Explicit return expressions (branches may return different types):

```python
rows
```


Explicitly raised exceptions:

No explicit raise detected. Called functions and Python operations may still raise exceptions.

#### Collaborators and side effects

`enumerate`, `flat.max`, `float`, `int`, `np.arange`, `np.bincount`, `np.bincount(flat, minlength=max_id + 1).astype`, `np.flatnonzero`, `np.lexsort`, `np.maximum`, `np.ones`, `round`, `rows.append`, `self._xx.ravel`, `self._yy.ravel`, `self.cells.get`, `self.lattice.ravel`, `self.oxygen.ravel`

Calls are listed without resolving runtime dispatch. File, network, database and mutable-state effects must be assessed in the linked source and called implementations; absence of an explicit exception or write here is not a purity guarantee.

### Class flowchart

This diagram maps the declared interface. Edges indicate containment and direct self-method calls, not guaranteed execution order.

```mermaid
flowchart TD
  C["CellularPotts"]
  C --> M0["__init__"]
  M0 --> M3
  C --> M1["seed"]
  M1 --> M4
  C --> M2["run"]
  M2 --> M8
  M2 --> M18
  M2 --> M1
  C --> M3["_build_radial_profile"]
  C --> M4["_build_tissue"]
  M4 --> M5
  M4 --> M6
  M4 --> M7
  M4 --> M11
  M4 --> M17
  C --> M5["_make_cell"]
  C --> M6["_new_cell_id"]
  C --> M7["_seed_tumour_blob"]
  M7 --> M5
  M7 --> M6
  C --> M8["_advance"]
  M8 --> M13
  M8 --> M9
  M8 --> M16
  M8 --> M15
  M8 --> M17
  M8 --> M10
  C --> M9["_metropolis"]
  C --> M10["_update_oxygen"]
  M10 --> M12
  M10 --> M11
  C --> M11["_sync_cell_oxygen"]
  C --> M12["_site_types"]
  C --> M13["_grow"]
  M13 --> M14
  C --> M14["_mitosis"]
  M14 --> M5
  M14 --> M6
  C --> M15["_proliferate"]
  C --> M16["_necrosis"]
  C --> M17["_sync_volumes"]
  C --> M18["_snapshot"]
```
