"""Real-slide conditional VAE. Binary variant features; independent donor holdout."""

import base64, hashlib, io, json
from pathlib import Path
import numpy as np

SCHEMA = 'real-slide-cvae-v1'


def variant_key(build, chromosome, position, reference, alternate):
    aliases = {'hg19': 'GRCh37', 'GRCh37/hg19': 'GRCh37', 'hg38': 'GRCh38'}
    build = aliases.get(build, build)
    if build not in {'GRCh37', 'GRCh38'} or type(position) is not int or position < 1:
        raise ValueError('Variant needs known assembly and positive one-based position')
    ref, alt = str(reference).upper(), str(alternate).upper()
    if not ref or not alt or any(x not in 'ACGT-' for x in ref + alt):
        raise ValueError('Unsupported allele')
    return '|'.join(map(str, (build, str(chromosome).removeprefix('chr'), position, ref, alt)))


def bundle_variants(bundle):
    values = []
    for entry in bundle.get('entry', []):
        r = entry.get('resource', {})
        ref = r.get('referenceSeq', {})
        if r.get('resourceType') != 'MolecularSequence' or r.get('coordinateSystem') not in (0, 1):
            continue
        for v in r.get('variant', []):
            try:
                values.append(
                    variant_key(
                        ref.get('genomeBuild'),
                        ref.get('chromosome', {}).get('text', ''),
                        v['start'] + (r['coordinateSystem'] == 0),
                        v['referenceAllele'],
                        v['observedAllele'],
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
    return sorted(set(values))


def validate_manifest(rows, family):
    donors = {}
    for row in rows:
        if row['family'] != family:
            raise ValueError('Cancer family mismatch')
        if row['split'] not in {'train', 'test'}:
            raise ValueError('Explicit split required')
        if donors.setdefault(row['donor_id'], row['split']) != row['split']:
            raise ValueError('Donor leakage across splits')
        if (
            row.get('variant_patient_id') != row['donor_id']
            or not row.get('variant_source')
            or row.get('variants_observed') is not True
        ):
            raise ValueError('Variants must be observed and matched to the slide donor')
        if not row.get('slide_md5') or not row.get('slide_source'):
            raise ValueError('Slide provenance/checksum required')
    if len([d for d, s in donors.items() if s == 'train']) < 2 or not any(
        s == 'test' for s in donors.values()
    ):
        raise ValueError('Need at least two training donors and one held-out donor')


def architecture(features, latent=32, resolution=64):
    import torch
    from torch import nn

    if resolution not in (64, 128, 256, 512):
        raise ValueError('Unsupported native model resolution')
    side = resolution // 8
    flat = 64 * side * side

    class CVAE(nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = nn.Sequential(
                nn.Conv2d(3, 16, 4, 2, 1),
                nn.ReLU(),
                nn.Conv2d(16, 32, 4, 2, 1),
                nn.ReLU(),
                nn.Conv2d(32, 64, 4, 2, 1),
                nn.ReLU(),
                nn.Flatten(),
            )
            self.condition = nn.Linear(features, 32, bias=False)
            self.mu = nn.Linear(flat + 32, latent)
            self.lv = nn.Linear(flat + 32, latent)
            self.fc = nn.Linear(latent + 32, flat)
            self.decoder = nn.Sequential(
                nn.ConvTranspose2d(64, 32, 4, 2, 1),
                nn.ReLU(),
                nn.ConvTranspose2d(32, 16, 4, 2, 1),
                nn.ReLU(),
                nn.ConvTranspose2d(16, 3, 4, 2, 1),
                nn.Sigmoid(),
            )

        def decode(self, z, c):
            return self.decoder(self.fc(torch.cat([z, self.condition(c)], 1)).reshape(-1, 64, side, side))

        def forward(self, x, c, sample=True):
            h = torch.cat([self.encoder(x), self.condition(c)], 1)
            mu = self.mu(h)
            lv = self.lv(h).clamp(-8, 8)
            z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv) if sample else mu
            return self.decode(z, c), mu, lv

    return CVAE()


def tiles(row, limit=32, resolution=64):
    import openslide
    from PIL import Image

    p = Path(row['slide'])
    digest = hashlib.md5()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(block)
    if digest.hexdigest() != row['slide_md5']:
        raise ValueError('Slide checksum mismatch')
    images = []
    locations = []
    with openslide.OpenSlide(str(p)) as slide:
        w, h = slide.dimensions
        rng = np.random.default_rng(int(hashlib.sha256(row['donor_id'].encode()).hexdigest()[:8], 16))
        for _ in range(limit * 100):
            x = int(rng.integers(0, max(1, w - max(256, resolution))))
            y = int(rng.integers(0, max(1, h - max(256, resolution))))
            image = slide.read_region((x, y), 0, (max(256, resolution), max(256, resolution))).convert('RGB')
            rgb = np.asarray(image) / 255.0
            tissue = (rgb.min(2) < 0.85) & ((rgb.max(2) - rgb.min(2)) > 0.08)
            if tissue.mean() < 0.5:
                continue
            images.append(
                np.asarray(
                    image.resize((resolution, resolution), Image.Resampling.LANCZOS), dtype=np.float32
                ).transpose(2, 0, 1)
                / 255.0
            )
            locations.append(
                {
                    'x': x,
                    'y': y,
                    'level': 0,
                    'native_size': max(256, resolution),
                    'model_size': resolution,
                    'mpp_x': slide.properties.get('openslide.mpp-x'),
                    'mpp_y': slide.properties.get('openslide.mpp-y'),
                }
            )
            if len(images) == limit:
                break
    if not images:
        raise ValueError('No tissue tiles passed QC for ' + row['donor_id'])
    return images, locations


def train(
    manifest, out, family='breast', epochs=12, device='cuda', tile_limit=64, resolution=256, batch_size=4
):
    import torch
    from PIL import Image

    rows = json.loads(Path(manifest).read_text())
    validate_manifest(rows, family)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(42)
    vocab = sorted({v for r in rows if r['split'] == 'train' for v in r['variants']})
    if not vocab:
        raise ValueError('No observed training variants')
    arrays = []
    features = []
    splits = []
    donors = []
    audit = []
    for r in rows:
        images, locations = tiles(r, tile_limit, resolution)
        for image in images:
            arrays.append(image)
            features.append([float(v in r['variants']) for v in vocab])
            splits.append(r['split'])
            donors.append(r['donor_id'])
        audit.append(
            {**r, 'tile_locations': locations, 'unknown_variants': len(set(r['variants']) - set(vocab))}
        )
    (out / 'tile-audit.json').write_text(json.dumps(audit, indent=2))
    x = torch.tensor(np.array(arrays))
    c = torch.tensor(np.array(features), dtype=torch.float32)
    del arrays, features
    tr = [i for i, s in enumerate(splits) if s == 'train']
    te = [i for i, s in enumerate(splits) if s == 'test']
    m = architecture(len(vocab), resolution=resolution).to(device)
    optimizer = torch.optim.Adam(m.parameters(), lr=0.001)
    history = []
    for epoch in range(epochs):
        m.train()
        losses = []
        order = np.random.default_rng(epoch).permutation(tr).tolist()
        for start in range(0, len(order), batch_size):
            ix = order[start : start + batch_size]
            xb = x[ix].to(device)
            cb = c[ix].to(device)
            pred, mu, lv = m(xb, cb)
            recon = (pred - xb).square().mean()
            kl = (-0.5 * (1 + lv - mu.square() - lv.exp())).mean()
            loss = recon + 0.001 * kl
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach()))
        m.eval()
        held_values = {}
        deltas = []
        with torch.no_grad():
            for start in range(0, len(te), batch_size):
                ix = te[start : start + batch_size]
                xb = x[ix].to(device)
                cb = c[ix].to(device)
                pred, _, _ = m(xb, cb, sample=False)
                held = (pred - xb).square().mean((1, 2, 3)).cpu().tolist()
                for i, value in zip(ix, held):
                    held_values.setdefault(donors[i], []).append(value)
                if bool(cb.any()):
                    baseline, _, _ = m(xb, torch.zeros_like(cb), sample=False)
                    deltas.append(float((pred - baseline).abs().mean()))
        by_donor = {d: sum(v) / len(v) for d, v in held_values.items()}
        effect = sum(deltas) / len(deltas) if deltas else None
        history.append(
            {
                'epoch': epoch + 1,
                'train_elbo': sum(losses) / len(losses),
                'test_donor_mean_reconstruction_mse': sum(by_donor.values()) / len(by_donor),
                'conditioning_ablation_pixel_delta': effect,
            }
        )
        (out / 'metrics.json').write_text(json.dumps(history, indent=2))
    torch.save(
        {
            'schema': SCHEMA,
            'resolution': resolution,
            'family': family,
            'vocab': vocab,
            'weights': {k: v.cpu() for k, v in m.state_dict().items()},
            'metrics': history,
            'train_donors': sorted(set(donors[i] for i in tr)),
            'test_donors': sorted(set(donors[i] for i in te)),
            'test_variant_feature_coverage': {
                r['donor_id']: len(set(r['variants']) & set(vocab)) for r in rows if r['split'] == 'test'
            },
            'training_target': 'Observed H&E tiles; donor-matched observed variants; no drug-derived labels',
        },
        out / 'model.pt',
    )
    with torch.no_grad():
        reconstruction, _, _ = m(x[te[:4]].to(device), c[te[:4]].to(device), sample=False)
    pairs = []
    for a, b in zip(x[te[:4]], reconstruction):
        pairs.append(np.concatenate([a.cpu().numpy(), b.cpu().numpy()], axis=2))
    image = np.concatenate(pairs, axis=1).transpose(1, 2, 0)
    Image.fromarray((image * 255).clip(0, 255).astype('uint8')).resize((512, len(pairs) * 256)).save(
        out / 'reconstruction.png'
    )
    return {
        'checkpoint': str(out / 'model.pt'),
        'donors': len(set(donors)),
        'tiles': len(x),
        'metrics': history,
        'binding_training': 'not performed: no independent binding labels',
    }


def render(bundle, checkpoint):
    import os, torch
    from PIL import Image

    ck = torch.load(checkpoint, map_location='cpu', weights_only=True)
    device = os.getenv('ONKORAG_PATHOLOGY_DEVICE', 'cpu')
    v = set(bundle_variants(bundle))
    c = torch.tensor([[float(k in v) for k in ck['vocab']]], device=device)
    resolution = ck.get('resolution', 64)
    m = architecture(len(ck['vocab']), resolution=resolution).to(device)
    m.load_state_dict(ck['weights'])
    m.eval()
    images = []
    gen = torch.Generator(device=device).manual_seed(42)
    with torch.no_grad():
        for _ in range(16):
            image = (
                m.decode(torch.randn((1, 32), generator=gen, device=device), c)[0]
                .cpu()
                .numpy()
                .transpose(1, 2, 0)
            )
            buf = io.BytesIO()
            Image.fromarray((image * 255).astype('uint8')).save(buf, format='PNG')
            images.append('data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode())
    return {
        'status': SCHEMA,
        'family': ck['family'],
        'section_images': images,
        'volume_image': None,
        'positions': [],
        'native_tile_resolution': resolution,
        'protein_structure_source': 'sequence_and_variants_via_Boltz_not_slide_pixels',
        'variant_features_present': len(v & set(ck['vocab'])),
        'unknown_variants': len(v - set(ck['vocab'])),
        'note': 'Generated 2D patches from real-slide training. Independent latent samples, not serial sections, WSI or a 3D reconstruction. Drug binding is evaluated separately.',
    }
