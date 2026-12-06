"""Deterministic 3D Cellular-Potts tissue simulator seeded from variant effects.

A cube lattice of cells (stroma / tumour / necrotic).  Metropolis relaxation with
adhesion + volume constraints, a diffusing oxygen morphogen supplied at the rim
and consumed by tumour cells, and hypoxia-driven necrosis producing a necrotic
core while the oxygenated rim expands.  Deterministic via an internal
``random.Random(0)`` that seeds the numpy generator.

Public API
----------
``CellularPotts3D``      - 3D lattice with ``seed`` and ``run``.
``simulate_case_3d``     - convenience wrapper returning per-cell records.
"""
import math
import random

import numpy as np

STROMA = 0
TUMOUR = 1
NECROTIC = 2
CELL_TYPE_NAMES = {STROMA: 'stroma', TUMOUR: 'tumour', NECROTIC: 'necrotic'}

DEFAULT_SIZE_3D = 64
STROMA_BLOCK_3D = 2
INITIAL_RADIUS_3D = 8.0
INITIAL_VOLUME_3D = 8.0

STROMA_ADHESION = 0.25
TUMOUR_ADHESION = 1.0
NECROTIC_ADHESION = 0.5
MEDIUM_ADHESION = 1.8
CONTACT_BASE = 0.12

TUMOUR_LAMBDA = 0.55
STROMA_LAMBDA = 1.0
NECROTIC_LAMBDA = 1.6
TEMPERATURE = 1.0
MOVES_PER_SITE = 0.12

GROWTH_RATE = 0.30
MITOSIS_VOLUME = 14.0
GROWTH_EAGER = 0.5
OXYGEN_GROWTH_FLOOR = 0.15
OXYGEN_GROWTH_RAMP = 0.25
DEFAULT_EFFECT = 0.5
EFFECT_ADHESION_GAIN = 0.35

OXYGEN_RIM = 0.95
OXYGEN_CORE = 0.70
OXYGEN_DIFFUSION = 0.15
OXYGEN_SUPPLY = 0.08
OXYGEN_CONSUMPTION = 0.042
NECROTIC_CONSUMPTION = 0.008

NECROSIS_OXYGEN = 0.30
NECROSIS_STEPS = 3
NECROTIC_TARGET_FRACTION = 0.7

DEFAULT_STEPS_3D = 60

# --- surrounding-tissue heterogeneity -------------------------------------
# Wire the breast tissue micro-environment into the stroma: instead of a single
# uniform adhesion, the surrounding tissue is seeded as patches of adipose /
# fibrous / glandular whose adhesion scales with their measured stiffness, so the
# tumour invades soft fat more easily than stiff fibrous stroma.
from onkorag.imaging.breast_tissue_properties import TISSUE_PROPERTIES  # noqa: E402

STROMA_LABELS = ('adipose', 'fibrous', 'glandular')


def stroma_adhesion(label):
    """Map a surrounding-tissue label to a Cellular-Potts adhesion energy.

    Higher measured stiffness -> higher adhesion -> the tumour has to pay a
    larger boundary cost to invade that tissue. Returns ``STROMA_ADHESION`` for
    unknown labels (uniform background).
    """
    prop = TISSUE_PROPERTIES.get(label)
    if prop is None:
        return STROMA_ADHESION
    # adipose 4 kPa -> 0.15, glandular 12 kPa -> ~0.28, fibrous 25 kPa -> 0.50
    return round(0.15 + 0.35 * (prop.stiffness_kpa - 4.0) / 21.0, 4)


def _clip01(v):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(v):
        return 0.0
    return max(0.0, min(1.0, v))


def _ramp(v, floor, width):
    if width <= 0:
        return 0.0
    return max(0.0, min(1.0, (v - floor) / width))


def _variant_fields(row):
    if isinstance(row, dict):
        return row
    out = {}
    for k in ('gene', 'hgvs', 'effect', 'uncertainty'):
        try:
            out[k] = row[k]
        except (KeyError, IndexError, TypeError):
            out[k] = None
    return out


class CellularPotts3D:
    def __init__(self, size=DEFAULT_SIZE_3D, rng_seed=0, stroma_block=STROMA_BLOCK_3D,
                 initial_tumour_radius=INITIAL_RADIUS_3D, tissue_composition=None):
        self.size = int(size)
        if self.size < 8:
            raise ValueError('lattice must be at least 8^3 sites')
        self.rng = random.Random(0 if rng_seed is None else int(rng_seed))
        self._np = np.random.default_rng(self.rng.getrandbits(32))
        self.stroma_block = max(1, int(stroma_block))
        self.initial_tumour_radius = max(1.0, float(initial_tumour_radius))
        # optional {label: fraction} dict seeding heterogeneous surrounding tissue
        self.tissue_composition = dict(tissue_composition or {})
        self.moves_per_step = max(256, int(self.size ** 3 * MOVES_PER_SITE))
        self._zz, self._yy, self._xx = np.indices((self.size,) * 3)
        self._radial = self._build_radial()
        self.lattice = np.zeros((self.size,) * 3, dtype=np.int32)
        self.cells = {}
        self.oxygen = np.zeros((self.size,) * 3)
        self.variants = []
        self.clones = []
        self.step_index = 0
        self._next_id = 1

    def seed(self, per_case_variants):
        variants = []
        seen = set()
        for row in per_case_variants or []:
            f = _variant_fields(row)
            gene = str(f.get('gene') or '').strip() or None
            hgvs = str(f.get('hgvs') or '').strip() or None
            if gene is None and hgvs is None:
                continue
            key = (gene, hgvs)
            if key in seen:
                continue
            seen.add(key)
            variants.append({'gene': gene, 'hgvs': hgvs,
                             'effect': _clip01(f.get('effect', 0.0)),
                             'uncertainty': _clip01(f.get('uncertainty', 0.0))})
        variants.sort(key=lambda v: (-v['effect'], v['gene'] or '', v['hgvs'] or ''))
        self.variants = variants
        self.clones = variants or [{'gene': None, 'hgvs': None, 'effect': DEFAULT_EFFECT, 'uncertainty': 0.0}]
        self._build_tissue()
        return self

    def run(self, steps=DEFAULT_STEPS_3D, snapshot_every=10):
        steps = int(steps)
        snapshot_every = max(1, int(snapshot_every))
        rows = self._snapshot(0)
        for step in range(1, steps + 1):
            self._advance()
            self.step_index = step
            if step % snapshot_every == 0 or step == steps:
                rows.extend(self._snapshot(step))
        return rows

    # -- construction ---------------------------------------------------------
    def _build_radial(self):
        c = (self.size - 1) / 2.0
        d = np.sqrt((self._xx - c) ** 2 + (self._yy - c) ** 2 + (self._zz - c) ** 2)
        span = max(1.0, 0.5 * self.size)
        return OXYGEN_CORE + (OXYGEN_RIM - OXYGEN_CORE) * np.clip(d / span, 0, 1) ** 1.5

    def _new_cell_id(self):
        cid = self._next_id
        self._next_id += 1
        return cid

    def _make_cell(self, ctype, target, adhesion, lam, clone=None):
        cell = {'type': ctype, 'target': float(max(1.0, target)), 'adhesion': float(adhesion),
                'lam': float(lam), 'volume': 0, 'oxygen': 1.0, 'hypoxic': 0,
                'gene': None, 'hgvs': None, 'effect': 0.0, 'uncertainty': 0.0}
        if clone is not None:
            cell.update({'gene': clone['gene'], 'hgvs': clone['hgvs'],
                         'effect': clone['effect'], 'uncertainty': clone['uncertainty']})
        return cell

    def _build_tissue(self):
        self.lattice = np.zeros((self.size,) * 3, dtype=np.int32)
        self.cells = {}
        self._next_id = 1
        self._seed_stroma()
        self._seed_tumour_blob()
        self.oxygen = self._radial.copy()
        self._sync_cell_oxygen()
        self._sync_volumes()
        self.step_index = 0

    def _seed_stroma(self):
        """Seed the surrounding tissue: uniform stroma by default, or heterogeneous
        patches of adipose/fibrous/glandular when ``tissue_composition`` is set
        (adhesion mapped from the tissue's measured stiffness)."""
        if not self.tissue_composition:
            b = self.stroma_block
            for z0 in range(0, self.size, b):
                for y0 in range(0, self.size, b):
                    for x0 in range(0, self.size, b):
                        z1, y1, x1 = min(self.size, z0 + b), min(self.size, y0 + b), min(self.size, x0 + b)
                        cid = self._new_cell_id()
                        self.lattice[z0:z1, y0:y1, x0:x1] = cid
                        self.cells[cid] = self._make_cell(STROMA, (z1 - z0) * (y1 - y0) * (x1 - x0),
                                                          STROMA_ADHESION, STROMA_LAMBDA)
            return
        labels = [lab for lab in STROMA_LABELS if self.tissue_composition.get(lab, 0.0) > 0]
        if not labels:
            labels = ['fibrous']
        k = max(1, min(12, len(labels) * 3))
        centres = self.rng.sample(range(self.size ** 3), k)
        cz = np.array([p // (self.size ** 2) for p in centres])
        cy = np.array([(p % (self.size ** 2)) // self.size for p in centres])
        cx = np.array([p % self.size for p in centres])
        centre_labels = [self.rng.choice(labels) for _ in range(k)]
        zz, yy, xx = np.indices((self.size,) * 3)
        best = np.zeros((self.size,) * 3, dtype=np.int32)
        best_dist = np.full((self.size,) * 3, np.inf)
        for i in range(k):
            d = (zz - cz[i]) ** 2 + (yy - cy[i]) ** 2 + (xx - cx[i]) ** 2
            m = d < best_dist
            best[m] = i
            best_dist[m] = d[m]
        for i in range(k):
            mask = best == i
            if not mask.any():
                continue
            cid = self._new_cell_id()
            self.lattice[mask] = cid
            adhesion = stroma_adhesion(centre_labels[i])
            cell = self._make_cell(STROMA, int(mask.sum()), adhesion, STROMA_LAMBDA)
            cell['tissue_label'] = centre_labels[i]
            self.cells[cid] = cell

    def _seed_tumour_blob(self):
        c = (self.size - 1) / 2.0
        blob = ((self._xx - c) ** 2 + (self._yy - c) ** 2 + (self._zz - c) ** 2) <= self.initial_tumour_radius ** 2
        sites = list(zip(*np.nonzero(blob)))
        if not sites:
            return
        clone_count = len(self.clones)
        seed_count = min(max(clone_count, 8), len(sites))
        picks = self.rng.sample(sites, seed_count)
        seeds = []
        for i, (z, y, x) in enumerate(picks):
            clone = self.clones[i % clone_count]
            cid = self._new_cell_id()
            self.cells[cid] = self._make_cell(TUMOUR, INITIAL_VOLUME_3D,
                                              TUMOUR_ADHESION + EFFECT_ADHESION_GAIN * clone['effect'],
                                              TUMOUR_LAMBDA, clone=clone)
            seeds.append((cid, x, y, z))
        for (z, y, x) in sites:
            best = min(range(len(seeds)), key=lambda k: ((x - seeds[k][1]) ** 2 + (y - seeds[k][2]) ** 2 + (z - seeds[k][3]) ** 2, k))
            self.lattice[z, y, x] = seeds[best][0]

    # -- simulation -----------------------------------------------------------
    def _advance(self):
        self._metropolis(self.moves_per_step)
        self._update_oxygen()
        self._grow()
        self._proliferate()
        self._necrosis()
        self._sync_volumes()

    def _metropolis(self, proposals):
        lat = self.lattice
        s = self.size
        n = max(1, int(proposals))
        sx = self._np.integers(0, s, n)
        sy = self._np.integers(0, s, n)
        sz = self._np.integers(0, s, n)
        d = self._np.integers(0, 6, n)
        dx = np.array([1, -1, 0, 0, 0, 0])[d]
        dy = np.array([0, 0, 1, -1, 0, 0])[d]
        dz = np.array([0, 0, 0, 0, 1, -1])[d]
        tx, ty, tz = sx + dx, sy + dy, sz + dz
        inside = (tx >= 0) & (tx < s) & (ty >= 0) & (ty < s) & (tz >= 0) & (tz < s)
        sxf = np.where(inside, tx, 0); syf = np.where(inside, ty, 0); szf = np.where(inside, tz, 0)
        src = lat[sz, sy, sx].astype(np.int64)
        dst = lat[szf, syf, sxf].astype(np.int64)
        valid = inside & (src != dst)
        max_id = max(int(lat.max()), max(self.cells)) if self.cells else int(lat.max())
        adh = np.zeros(max_id + 1); lam = np.zeros(max_id + 1)
        vol = np.zeros(max_id + 1); tvol = np.zeros(max_id + 1)
        for cid, cell in self.cells.items():
            adh[cid] = cell['adhesion']; lam[cid] = cell['lam']
            vol[cid] = cell['volume']; tvol[cid] = cell['target']
        src_c = np.clip(src, 0, max_id); dst_c = np.clip(dst, 0, max_id)
        cross = np.abs(adh[src_c] - adh[dst_c]) + CONTACT_BASE
        delta = np.zeros(n)
        for (ddx, ddy, ddz) in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            pz, py, px = sz + ddz, sy + ddy, sx + ddx
            outside = (px < 0) | (px >= s) | (py < 0) | (py >= s) | (pz < 0) | (pz >= s)
            probe = np.where(outside, -1, lat[np.where(outside, 0, pz), np.where(outside, 0, py), np.where(outside, 0, px)]).astype(np.int64)
            p_adh = np.where(probe >= 0, adh[np.clip(probe, 0, max_id)], MEDIUM_ADHESION)
            before = np.abs(adh[src_c] - p_adh) + CONTACT_BASE
            after = np.abs(adh[dst_c] - p_adh) + CONTACT_BASE
            delta += np.where(probe == src, cross, np.where(probe == dst, -cross, after - before))
        delta += (lam[src_c] * (((vol[src_c] - 1 - tvol[src_c]) ** 2) - ((vol[src_c] - tvol[src_c]) ** 2))
                  + lam[dst_c] * (((vol[dst_c] + 1 - tvol[dst_c]) ** 2) - ((vol[dst_c] - tvol[dst_c]) ** 2)))
        accept = self._np.random(n)
        ok = valid & ((delta <= 0) | (accept < np.exp(-np.clip(delta, -40, 40) / TEMPERATURE)))
        idx = np.flatnonzero(ok)
        if idx.size == 0:
            return
        order = np.lexsort((sx[idx], sy[idx], sz[idx]))
        idx = idx[order]
        last = None
        for i in idx:
            x, y, z = int(sx[i]), int(sy[i]), int(sz[i])
            site = (z, y, x)
            if site == last:
                continue
            last = site
            new = int(dst[i]); cur = int(lat[z, y, x])
            if cur == new:
                continue
            c1 = self.cells.get(cur); c2 = self.cells.get(new)
            if c1 is None or c2 is None:
                continue
            lat[z, y, x] = new
            c1['volume'] -= 1; c2['volume'] += 1

    def _update_oxygen(self):
        o = self.oxygen
        nb = 0.1666667 * (np.roll(o, 1, 0) + np.roll(o, -1, 0) + np.roll(o, 1, 1)
                          + np.roll(o, -1, 1) + np.roll(o, 1, 2) + np.roll(o, -1, 2))
        o += OXYGEN_DIFFUSION * (nb - o)
        types = self._site_types()
        o -= np.where(types == TUMOUR, OXYGEN_CONSUMPTION, np.where(types == NECROTIC, NECROTIC_CONSUMPTION, 0.0))
        o += OXYGEN_SUPPLY * (self._radial - o)
        o[0, :, :] = o[-1, :, :] = o[:, 0, :] = o[:, -1, :] = o[:, :, 0] = o[:, :, -1] = OXYGEN_RIM
        np.clip(o, 0.0, 1.0, out=o)
        self._sync_cell_oxygen()

    def _sync_cell_oxygen(self):
        flat = self.lattice.ravel()
        cnt = np.bincount(flat); tot = np.bincount(flat, weights=self.oxygen.ravel())
        mean = tot / np.maximum(cnt, 1)
        for cid, cell in self.cells.items():
            cell['oxygen'] = float(mean[cid]) if cid < mean.size else 0.0

    def _site_types(self):
        max_id = max(int(self.lattice.max()), max(self.cells)) if self.cells else int(self.lattice.max())
        lut = np.zeros(max_id + 1, dtype=np.int8)
        for cid, cell in self.cells.items():
            lut[cid] = cell['type']
        return lut[self.lattice]

    def _grow(self):
        for cid in list(self.cells):
            cell = self.cells.get(cid)
            if cell is None or cell['type'] != TUMOUR:
                continue
            of = _ramp(cell['oxygen'], OXYGEN_GROWTH_FLOOR, OXYGEN_GROWTH_RAMP)
            ef = 0.35 + 0.65 * cell['effect']
            cell['target'] += GROWTH_RATE * ef * of
            if cell['volume'] >= MITOSIS_VOLUME:
                self._mitosis(cid)

    def _mitosis(self, cid):
        cell = self.cells[cid]
        zz, yy, xx = np.nonzero(self.lattice == cid)
        if xx.size < 8:
            return
        half = xx.size // 2
        order = np.argsort(xx * 1.0 + yy * 2.0 + zz * 3.0, kind='stable')
        daughter = order[half:]
        if daughter.size == 0 or daughter.size == order.size:
            return
        did = self._new_cell_id()
        self.lattice[zz[daughter], yy[daughter], xx[daughter]] = did
        self.cells[did] = self._make_cell(TUMOUR, INITIAL_VOLUME_3D, cell['adhesion'], TUMOUR_LAMBDA, clone=cell)
        self.cells[did]['volume'] = int(daughter.size)
        cell['target'] = INITIAL_VOLUME_3D
        cell['volume'] = int(order.size - daughter.size)

    def _proliferate(self):
        lat = self.lattice
        s = self.size
        deficient = {cid for cid, c in self.cells.items() if c['type'] == TUMOUR and c['target'] - c['volume'] >= GROWTH_EAGER}
        if not deficient:
            return
        max_id = max(int(lat.max()), max(self.cells))
        ctype = np.zeros(max_id + 1, dtype=np.int8)
        for cid, c in self.cells.items():
            ctype[cid] = c['type']
        tumor_sites = np.flatnonzero(ctype[lat] == TUMOUR)
        if tumor_sites.size == 0:
            return
        sample = min(tumor_sites.size, max(64, len(deficient) * 8))
        picks = self._np.choice(tumor_sites, size=sample, replace=False)
        sz, sy, sx = np.unravel_index(picks, (s, s, s))
        owner = lat[sz, sy, sx].astype(np.int64)
        d = self._np.integers(0, 6, sample)
        dx = np.array([1, -1, 0, 0, 0, 0])[d]; dy = np.array([0, 0, 1, -1, 0, 0])[d]; dz = np.array([0, 0, 0, 0, 1, -1])[d]
        tx, ty, tz = sx + dx, sy + dy, sz + dz
        inside = (tx >= 0) & (tx < s) & (ty >= 0) & (ty < s) & (tz >= 0) & (tz < s)
        txf = np.where(inside, tx, 0); tyf = np.where(inside, ty, 0); tzf = np.where(inside, tz, 0)
        neigh = lat[tzf, tyf, txf].astype(np.int64)
        eager = np.zeros(max_id + 1, dtype=bool); eager[list(deficient)] = True
        elig = (inside & (ctype[np.clip(owner, 0, max_id)] == TUMOUR)
                & (ctype[np.clip(neigh, 0, max_id)] == STROMA)
                & eager[np.clip(owner, 0, max_id)] & (owner != neigh))
        if not elig.any():
            return
        rows = np.flatnonzero(elig)
        _, first = np.unique(owner[rows], return_index=True)
        rows = rows[np.sort(first)]
        for i in rows:
            g = self.cells.get(int(owner[i])); a = self.cells.get(int(neigh[i]))
            x, y, z = int(tx[i]), int(ty[i]), int(tz[i])
            if g is None or a is None:
                continue
            if g['target'] - g['volume'] < GROWTH_EAGER:
                continue
            if int(lat[z, y, x]) != int(neigh[i]):
                continue
            lat[z, y, x] = int(owner[i])
            g['volume'] += 1; a['volume'] -= 1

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
        cnt = np.bincount(self.lattice.ravel())
        for cid in list(self.cells):
            v = int(cnt[cid]) if cid < cnt.size else 0
            if v <= 0:
                del self.cells[cid]
            else:
                self.cells[cid]['volume'] = v

    # -- records --------------------------------------------------------------
    def _snapshot(self, step):
        flat = self.lattice.ravel()
        zz, yy, xx = self._zz.ravel(), self._yy.ravel(), self._xx.ravel()
        max_id = int(flat.max())
        cnt = np.bincount(flat, minlength=max_id + 1).astype(np.float64)
        safe = np.maximum(cnt, 1.0)
        cx = np.bincount(flat, weights=xx, minlength=max_id + 1) / safe
        cy = np.bincount(flat, weights=yy, minlength=max_id + 1) / safe
        cz = np.bincount(flat, weights=zz, minlength=max_id + 1) / safe
        ox = np.bincount(flat, weights=self.oxygen.ravel(), minlength=max_id + 1) / safe
        dist = (xx - cx[flat]) ** 2 + (yy - cy[flat]) ** 2 + (zz - cz[flat]) ** 2
        order = np.lexsort((np.arange(flat.size), dist, flat))
        sids = flat[order]
        first = np.ones(order.size, dtype=bool)
        first[1:] = sids[1:] != sids[:-1]
        rep = order[first]
        rx, ry, rz = xx[rep], yy[rep], zz[rep]
        rows = []
        for i, cid in enumerate(np.flatnonzero(cnt)):
            cell = self.cells.get(int(cid))
            if cell is None:
                continue
            rows.append({'step': int(step), 'x': int(rx[i]), 'y': int(ry[i]), 'z': int(rz[i]),
                         'cell_type': CELL_TYPE_NAMES[cell['type']],
                         'variant_gene': cell['gene'], 'variant_hgvs': cell['hgvs'],
                         'effect': round(float(cell['effect']), 3),
                         'uncertainty': round(float(cell['uncertainty']), 3),
                         'oxygen': round(float(ox[cid]), 4)})
        return rows


def simulate_case_3d(rows, steps=DEFAULT_STEPS_3D, snapshot_every=10, size=DEFAULT_SIZE_3D):
    model = CellularPotts3D(size=size)
    model.seed(rows)
    return model.run(steps=steps, snapshot_every=snapshot_every)
