"""Deterministic Cellular-Potts tissue simulator seeded from variant effects.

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
"""

import math
import random

import numpy as np

STROMA = 0
TUMOUR = 1
NECROTIC = 2

CELL_TYPE_NAMES = {STROMA: 'stroma', TUMOUR: 'tumour', NECROTIC: 'necrotic'}

# --- lattice / tissue geometry -------------------------------------------------
DEFAULT_SIZE = 64
STROMA_BLOCK = 4
INITIAL_TUMOUR_RADIUS = 4.0
INITIAL_CELL_VOLUME = 10.0
SEED_CLONES_MIN = 8

# --- per-cell adhesion energies -------------------------------------------------
STROMA_ADHESION = 0.25
TUMOUR_ADHESION = 1.0
NECROTIC_ADHESION = 0.5
MEDIUM_ADHESION = 1.8
CONTACT_BASE = 0.12

# --- volume constraints ---------------------------------------------------------
TUMOUR_LAMBDA = 0.55
STROMA_LAMBDA = 1.0
NECROTIC_LAMBDA = 1.6
TEMPERATURE = 1.0
MOVES_PER_SITE = 0.2

# --- growth ---------------------------------------------------------------------
GROWTH_RATE = 0.30
MITOSIS_VOLUME = 14.0
GROWTH_EAGER = 0.5
OXYGEN_GROWTH_FLOOR = 0.15
OXYGEN_GROWTH_RAMP = 0.25
DEFAULT_EFFECT = 0.5
EFFECT_ADHESION_GAIN = 0.35

# --- oxygen morphogen ------------------------------------------------------------
OXYGEN_RIM = 0.95
OXYGEN_CORE = 0.70
OXYGEN_DIFFUSION = 0.15
OXYGEN_SUPPLY = 0.08
OXYGEN_CONSUMPTION = 0.042
NECROTIC_CONSUMPTION = 0.008

# --- necrosis -------------------------------------------------------------------
NECROSIS_OXYGEN = 0.30
NECROSIS_STEPS = 3
NECROTIC_TARGET_FRACTION = 0.7

DEFAULT_STEPS = 80


def _clip01(value):
    """Coerce a value to a finite float in [0, 1]."""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(value):
        return 0.0
    return max(0.0, min(1.0, value))


def _ramp(value, floor, width):
    """Clamp ``(value - floor) / width`` to [0, 1]."""
    if width <= 0.0:
        return 0.0
    return max(0.0, min(1.0, (value - floor) / width))


def _variant_fields(row):
    """Read a variant record from a dict or any mapping-like row (e.g. sqlite3.Row)."""
    if isinstance(row, dict):
        return row
    fields = {}
    for key in ('gene', 'hgvs', 'effect', 'uncertainty'):
        try:
            fields[key] = row[key]
        except (KeyError, IndexError, TypeError):
            fields[key] = None
    return fields


class CellularPotts:
    """Two-dimensional Cellular Potts model seeded from per-case variant effects."""

    def __init__(self, width=DEFAULT_SIZE, height=DEFAULT_SIZE, rng_seed=0,
                 stroma_block=STROMA_BLOCK, initial_tumour_radius=INITIAL_TUMOUR_RADIUS):
        width = int(width)
        height = int(height)
        if width < 8 or height < 8:
            raise ValueError('lattice must be at least 8x8 sites')
        self.width = width
        self.height = height
        self.stroma_block = max(1, int(stroma_block))
        self.initial_tumour_radius = max(1.0, float(initial_tumour_radius))
        # Spec: deterministic internal generator, seeded at zero.
        self.rng = random.Random(0 if rng_seed is None else int(rng_seed))
        self._np_rng = np.random.default_rng(self.rng.getrandbits(32))
        self.temperature = TEMPERATURE
        self.moves_per_step = max(64, int(width * height * MOVES_PER_SITE))
        self._yy, self._xx = np.indices((height, width))
        self._radial = self._build_radial_profile()
        self.lattice = np.zeros((height, width), dtype=np.int32)
        self.cells = {}
        self.oxygen = np.zeros((height, width), dtype=np.float64)
        self.variants = []
        self.clones = []
        self.step_index = 0
        self._next_id = 1

    # -- public API -------------------------------------------------------------
    def seed(self, per_case_variants):
        """Seed tumour clones from ``{gene, hgvs, effect, uncertainty}`` records."""
        variants = []
        seen = set()
        for row in per_case_variants or []:
            fields = _variant_fields(row)
            gene = fields.get('gene')
            hgvs = fields.get('hgvs')
            gene = str(gene).strip() if gene not in (None, '') else None
            hgvs = str(hgvs).strip() if hgvs not in (None, '') else None
            if gene is None and hgvs is None:
                continue
            key = (gene, hgvs)
            if key in seen:
                continue
            seen.add(key)
            variants.append({'gene': gene, 'hgvs': hgvs,
                             'effect': _clip01(fields.get('effect', 0.0)),
                             'uncertainty': _clip01(fields.get('uncertainty', 0.0))})
        variants.sort(key=lambda item: (-item['effect'], item['gene'] or '', item['hgvs'] or ''))
        self.variants = variants
        self.clones = variants or [{'gene': None, 'hgvs': None,
                                    'effect': DEFAULT_EFFECT, 'uncertainty': 0.0}]
        self._build_tissue()
        return self

    def run(self, steps=DEFAULT_STEPS, snapshot_every=1):
        """Advance the model and return per-cell records for the sampled steps."""
        steps = int(steps)
        if steps < 0:
            raise ValueError('steps must be non-negative')
        if not self.cells:
            self.seed([])
        snapshot_every = max(1, int(snapshot_every))
        rows = self._snapshot(0)
        for step in range(1, steps + 1):
            self._advance()
            self.step_index = step
            if step % snapshot_every == 0 or step == steps:
                rows.extend(self._snapshot(step))
        return rows

    # -- construction -----------------------------------------------------------
    def _build_radial_profile(self):
        """Oxygen supply profile: high at the rim, low at the centre."""
        centre_x = (self.width - 1) / 2.0
        centre_y = (self.height - 1) / 2.0
        distance = np.hypot(self._xx - centre_x, self._yy - centre_y)
        span = max(1.0, 0.5 * min(self.width, self.height))
        norm = np.clip(distance / span, 0.0, 1.0)
        return OXYGEN_CORE + (OXYGEN_RIM - OXYGEN_CORE) * norm ** 1.5

    def _build_tissue(self):
        self.lattice = np.zeros((self.height, self.width), dtype=np.int32)
        self.cells = {}
        self._next_id = 1
        for block_y in range(0, self.height, self.stroma_block):
            for block_x in range(0, self.width, self.stroma_block):
                y0 = block_y
                y1 = min(self.height, block_y + self.stroma_block)
                x0 = block_x
                x1 = min(self.width, block_x + self.stroma_block)
                cell_id = self._new_cell_id()
                self.lattice[y0:y1, x0:x1] = cell_id
                self.cells[cell_id] = self._make_cell(STROMA, (y1 - y0) * (x1 - x0),
                                                      STROMA_ADHESION, STROMA_LAMBDA)
        self._seed_tumour_blob()
        self.oxygen = self._radial.copy()
        self._sync_cell_oxygen()
        self._sync_volumes()
        self.step_index = 0

    def _make_cell(self, cell_type, target, adhesion, lam, clone=None):
        cell = {'type': cell_type, 'target': float(max(1.0, target)),
                'adhesion': float(adhesion), 'lam': float(lam),
                'volume': 0, 'oxygen': 1.0, 'hypoxic': 0,
                'gene': None, 'hgvs': None, 'effect': 0.0, 'uncertainty': 0.0}
        if clone is not None:
            cell.update({'gene': clone['gene'], 'hgvs': clone['hgvs'],
                         'effect': clone['effect'], 'uncertainty': clone['uncertainty']})
        return cell

    def _new_cell_id(self):
        cell_id = self._next_id
        self._next_id += 1
        return cell_id

    def _seed_tumour_blob(self):
        centre_x = (self.width - 1) / 2.0
        centre_y = (self.height - 1) / 2.0
        blob = (self._xx - centre_x) ** 2 + (self._yy - centre_y) ** 2 <= self.initial_tumour_radius ** 2
        sites = sorted((int(y), int(x)) for y, x in zip(*np.nonzero(blob)))
        if not sites:
            return
        clone_count = len(self.clones)
        seed_count = max(clone_count, SEED_CLONES_MIN)
        seed_count = min(seed_count, len(sites))
        picks = self.rng.sample(sites, seed_count)
        seeds = []
        for index, (y, x) in enumerate(picks):
            clone = self.clones[index % clone_count]
            seeds.append((x, y, clone))
        # Materialise one tumour cell per seed, then assign blob sites to the
        # nearest seed centroid (deterministic tie-break by seed index).
        seed_ids = []
        for x, y, clone in seeds:
            cell_id = self._new_cell_id()
            adhesion = TUMOUR_ADHESION + EFFECT_ADHESION_GAIN * clone['effect']
            self.cells[cell_id] = self._make_cell(TUMOUR, INITIAL_CELL_VOLUME, adhesion,
                                                  TUMOUR_LAMBDA, clone=clone)
            seed_ids.append((cell_id, x, y))
        for y, x in sites:
            best = min(range(len(seed_ids)),
                       key=lambda k: ((x - seed_ids[k][1]) ** 2 + (y - seed_ids[k][2]) ** 2, k))
            self.lattice[y, x] = seed_ids[best][0]

    # -- simulation loop --------------------------------------------------------
    def _advance(self):
        self._metropolis(self.moves_per_step)
        self._update_oxygen()
        self._grow()
        self._proliferate()
        self._necrosis()
        self._sync_volumes()

    def _metropolis(self, proposals):
        lat = self.lattice
        width, height = self.width, self.height
        count = max(1, int(proposals))
        src_x = self._np_rng.integers(0, width, count)
        src_y = self._np_rng.integers(0, height, count)
        direction = self._np_rng.integers(0, 4, count)
        step_x = np.array([1, -1, 0, 0], dtype=np.int64)[direction]
        step_y = np.array([0, 0, 1, -1], dtype=np.int64)[direction]
        dst_x = src_x + step_x
        dst_y = src_y + step_y
        inside = (dst_x >= 0) & (dst_x < width) & (dst_y >= 0) & (dst_y < height)
        safe_x = np.where(inside, dst_x, 0)
        safe_y = np.where(inside, dst_y, 0)
        source = lat[src_y, src_x].astype(np.int64)
        target = lat[safe_y, safe_x].astype(np.int64)
        valid = inside & (source != target)

        max_id = max(int(lat.max()), max(self.cells)) if self.cells else int(lat.max())
        adhesion = np.zeros(max_id + 1)
        lam = np.zeros(max_id + 1)
        volume = np.zeros(max_id + 1)
        target_volume = np.zeros(max_id + 1)
        for cell_id, cell in self.cells.items():
            adhesion[cell_id] = cell['adhesion']
            lam[cell_id] = cell['lam']
            volume[cell_id] = cell['volume']
            target_volume[cell_id] = cell['target']
        src = np.clip(source, 0, max_id)
        dst = np.clip(target, 0, max_id)
        cross = np.abs(adhesion[src] - adhesion[dst]) + CONTACT_BASE

        delta = np.zeros(count)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            probe_x = src_x + dx
            probe_y = src_y + dy
            outside = (probe_x < 0) | (probe_x >= width) | (probe_y < 0) | (probe_y >= height)
            probe = np.where(outside, -1,
                             lat[np.where(outside, 0, probe_y), np.where(outside, 0, probe_x)]).astype(np.int64)
            probe_adhesion = np.where(probe >= 0, adhesion[np.clip(probe, 0, max_id)], MEDIUM_ADHESION)
            before = np.abs(adhesion[src] - probe_adhesion) + CONTACT_BASE
            after = np.abs(adhesion[dst] - probe_adhesion) + CONTACT_BASE
            delta += np.where(probe == source, cross,
                              np.where(probe == target, -cross, after - before))

        volume_delta = (lam[src] * (((volume[src] - 1.0 - target_volume[src]) ** 2)
                                    - ((volume[src] - target_volume[src]) ** 2))
                        + lam[dst] * (((volume[dst] + 1.0 - target_volume[dst]) ** 2)
                                      - ((volume[dst] - target_volume[dst]) ** 2)))
        delta += volume_delta

        draw = self._np_rng.random(count)
        accepted = valid & ((delta <= 0.0)
                            | (draw < np.exp(-np.clip(delta, -40.0, 40.0) / self.temperature)))
        indices = np.flatnonzero(accepted)
        if indices.size == 0:
            return
        order = np.lexsort((src_x[indices], src_y[indices]))
        indices = indices[order]
        last_site = -1
        for index in indices:
            x = int(src_x[index])
            y = int(src_y[index])
            site = y * width + x
            if site == last_site:
                continue  # one accepted move per source site per sweep
            last_site = site
            new_id = int(target[index])
            current_id = int(lat[y, x])
            if current_id == new_id:
                continue
            current = self.cells.get(current_id)
            incoming = self.cells.get(new_id)
            if current is None or incoming is None:
                continue
            lat[y, x] = new_id
            current['volume'] -= 1
            incoming['volume'] += 1

    def _update_oxygen(self):
        oxygen = self.oxygen
        neighbour = 0.25 * (np.roll(oxygen, 1, 0) + np.roll(oxygen, -1, 0)
                            + np.roll(oxygen, 1, 1) + np.roll(oxygen, -1, 1))
        oxygen += OXYGEN_DIFFUSION * (neighbour - oxygen)
        types = self._site_types()
        oxygen -= np.where(types == TUMOUR, OXYGEN_CONSUMPTION,
                           np.where(types == NECROTIC, NECROTIC_CONSUMPTION, 0.0))
        oxygen += OXYGEN_SUPPLY * (self._radial - oxygen)
        oxygen[0, :] = OXYGEN_RIM
        oxygen[-1, :] = OXYGEN_RIM
        oxygen[:, 0] = OXYGEN_RIM
        oxygen[:, -1] = OXYGEN_RIM
        np.clip(oxygen, 0.0, 1.0, out=oxygen)
        self._sync_cell_oxygen()

    def _sync_cell_oxygen(self):
        flat = self.lattice.ravel()
        counts = np.bincount(flat)
        totals = np.bincount(flat, weights=self.oxygen.ravel())
        means = totals / np.maximum(counts, 1)
        for cell_id, cell in self.cells.items():
            cell['oxygen'] = float(means[cell_id]) if cell_id < means.size else 0.0

    def _site_types(self):
        max_id = max(int(self.lattice.max()), max(self.cells)) if self.cells else int(self.lattice.max())
        lookup = np.zeros(max_id + 1, dtype=np.int8)
        for cell_id, cell in self.cells.items():
            lookup[cell_id] = cell['type']
        return lookup[self.lattice]

    def _grow(self):
        for cell_id in list(self.cells):
            cell = self.cells.get(cell_id)
            if cell is None or cell['type'] != TUMOUR:
                continue
            oxygen_factor = _ramp(cell['oxygen'], OXYGEN_GROWTH_FLOOR, OXYGEN_GROWTH_RAMP)
            effect_factor = 0.35 + 0.65 * cell['effect']
            cell['target'] += GROWTH_RATE * effect_factor * oxygen_factor
            if cell['volume'] >= MITOSIS_VOLUME:
                self._mitosis(cell_id)

    def _mitosis(self, cell_id):
        cell = self.cells[cell_id]
        ys, xs = np.nonzero(self.lattice == cell_id)
        if xs.size < 4:
            return
        dx = xs - xs.mean()
        dy = ys - ys.mean()
        axis_x, axis_y = 1.0, 0.0
        if dx.size > 1:
            covariance = np.array([[float((dx * dx).mean()), float((dx * dy).mean())],
                                   [float((dx * dy).mean()), float((dy * dy).mean())]])
            _, vectors = np.linalg.eigh(covariance)
            axis_x, axis_y = float(vectors[0, -1]), float(vectors[1, -1])
        projection = dx * axis_x + dy * axis_y
        order = np.argsort(projection, kind='stable')
        split = order.size // 2
        daughter = order[split:]
        if daughter.size == 0 or daughter.size == order.size:
            return
        daughter_id = self._new_cell_id()
        self.lattice[ys[daughter], xs[daughter]] = daughter_id
        self.cells[daughter_id] = self._make_cell(TUMOUR, INITIAL_CELL_VOLUME, cell['adhesion'],
                                                  TUMOUR_LAMBDA, clone=cell)
        self.cells[daughter_id]['volume'] = int(daughter.size)
        cell['target'] = INITIAL_CELL_VOLUME
        cell['volume'] = int(order.size - daughter.size)

    def _proliferate(self):
        """Targeted growth moves: a deficient tumour cell takes one stroma site.

        Random Metropolis proposals alone cannot keep pace with the volume
        target, so each proliferating cell is allowed one growth move per step:
        a tumour boundary site is sampled and the stroma site beyond it is
        absorbed.  Only stroma is consumed, so the necrotic core cannot be
        refilled.
        """
        lat = self.lattice
        width, height = self.width, self.height
        deficient = {cell_id for cell_id, cell in self.cells.items()
                     if cell['type'] == TUMOUR and cell['target'] - cell['volume'] >= GROWTH_EAGER}
        if not deficient:
            return
        max_id = max(int(lat.max()), max(self.cells))
        cell_type = np.zeros(max_id + 1, dtype=np.int8)
        for cell_id, cell in self.cells.items():
            cell_type[cell_id] = cell['type']
        tumour_sites = np.flatnonzero(cell_type[lat] == TUMOUR)
        if tumour_sites.size == 0:
            return
        sample = min(tumour_sites.size, max(64, len(deficient) * 8))
        picked = self._np_rng.choice(tumour_sites, size=sample, replace=False)
        src_y, src_x = np.divmod(picked, width)
        owner = lat[src_y, src_x].astype(np.int64)
        direction = self._np_rng.integers(0, 4, sample)
        dst_x = src_x + np.array([1, -1, 0, 0], dtype=np.int64)[direction]
        dst_y = src_y + np.array([0, 0, 1, -1], dtype=np.int64)[direction]
        inside = (dst_x >= 0) & (dst_x < width) & (dst_y >= 0) & (dst_y < height)
        safe_x = np.where(inside, dst_x, 0)
        safe_y = np.where(inside, dst_y, 0)
        neighbour = lat[safe_y, safe_x].astype(np.int64)
        eager = np.zeros(max_id + 1, dtype=bool)
        eager[list(deficient)] = True
        eligible = (inside & (cell_type[np.clip(owner, 0, max_id)] == TUMOUR)
                    & (cell_type[np.clip(neighbour, 0, max_id)] == STROMA)
                    & eager[np.clip(owner, 0, max_id)]
                    & (owner != neighbour))
        if not eligible.any():
            return
        rows = np.flatnonzero(eligible)
        _, first = np.unique(owner[rows], return_index=True)
        rows = rows[np.sort(first)]
        for index in rows:
            growing = self.cells.get(int(owner[index]))
            absorbed = self.cells.get(int(neighbour[index]))
            x = int(dst_x[index])
            y = int(dst_y[index])
            if growing is None or absorbed is None:
                continue
            if growing['target'] - growing['volume'] < GROWTH_EAGER:
                continue
            if int(lat[y, x]) != int(neighbour[index]):
                continue
            lat[y, x] = int(owner[index])
            growing['volume'] += 1
            absorbed['volume'] -= 1

    def _necrosis(self):
        for cell in self.cells.values():
            if cell['type'] != TUMOUR:
                continue
            if cell['oxygen'] < NECROSIS_OXYGEN:
                cell['hypoxic'] += 1
            else:
                cell['hypoxic'] = 0
            if cell['hypoxic'] >= NECROSIS_STEPS:
                cell['type'] = NECROTIC
                cell['target'] = max(3.0, cell['volume'] * NECROTIC_TARGET_FRACTION)
                cell['adhesion'] = NECROTIC_ADHESION
                cell['lam'] = NECROTIC_LAMBDA
                cell['hypoxic'] = 0

    def _sync_volumes(self):
        counts = np.bincount(self.lattice.ravel())
        for cell_id in list(self.cells):
            volume = int(counts[cell_id]) if cell_id < counts.size else 0
            if volume <= 0:
                del self.cells[cell_id]
            else:
                self.cells[cell_id]['volume'] = volume

    # -- records ----------------------------------------------------------------
    def _snapshot(self, step):
        flat = self.lattice.ravel()
        xs = self._xx.ravel()
        ys = self._yy.ravel()
        max_id = int(flat.max())
        counts = np.bincount(flat, minlength=max_id + 1).astype(np.float64)
        safe = np.maximum(counts, 1.0)
        centroid_x = np.bincount(flat, weights=xs, minlength=max_id + 1) / safe
        centroid_y = np.bincount(flat, weights=ys, minlength=max_id + 1) / safe
        oxygen_mean = np.bincount(flat, weights=self.oxygen.ravel(), minlength=max_id + 1) / safe
        distance = (xs - centroid_x[flat]) ** 2 + (ys - centroid_y[flat]) ** 2
        # Representative site: the site of each cell closest to its centroid
        # (ties broken by lattice order), so (x, y) is unique per cell and step.
        order = np.lexsort((np.arange(flat.size), distance, flat))
        sorted_ids = flat[order]
        first = np.ones(order.size, dtype=bool)
        first[1:] = sorted_ids[1:] != sorted_ids[:-1]
        representative = order[first]
        rep_x = xs[representative]
        rep_y = ys[representative]
        rows = []
        for index, cell_id in enumerate(np.flatnonzero(counts)):
            cell = self.cells.get(int(cell_id))
            if cell is None:
                continue
            rows.append({
                'step': int(step),
                'x': int(rep_x[index]),
                'y': int(rep_y[index]),
                'cell_type': CELL_TYPE_NAMES[cell['type']],
                'variant_gene': cell['gene'],
                'variant_hgvs': cell['hgvs'],
                'effect': round(float(cell['effect']), 3),
                'uncertainty': round(float(cell['uncertainty']), 3),
                'oxygen': round(float(oxygen_mean[cell_id]), 4),
            })
        return rows


def simulate_case(rows, steps=DEFAULT_STEPS, snapshot_every=10):
    """Run one case's tissue simulation and return its per-cell records.

    ``snapshot_every`` defaults to every tenth step so a whole cohort stays
    small: 0, 10, ..., 80 covers the standard 0/20/40/60/80 comparison points
    while keeping the per-case record count in the low thousands.
    """
    model = CellularPotts()
    model.seed(rows)
    return model.run(steps=steps, snapshot_every=snapshot_every)
