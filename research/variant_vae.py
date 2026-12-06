"""Toy variant-conditioned VAE. Its labels and images are simulated, not observed tissue."""

import base64, hashlib, io, json
from pathlib import Path
import numpy as np


def variants(bundle):
    found = set()
    for e in bundle.get('entry', []):
        r = e.get('resource', {})
        if r.get('resourceType') == 'MolecularSequence':
            ref = r.get('referenceSeq', {})
            chrom = ref.get('chromosome', {}).get('text', '')
            for v in r.get('variant', []):
                if all(v.get(k) is not None for k in ('start', 'referenceAllele', 'observedAllele')):
                    found.add(
                        '|'.join(
                            map(
                                str,
                                (
                                    ref.get('genomeBuild', 'unknown'),
                                    chrom,
                                    r.get('coordinateSystem', 'unknown'),
                                    v['start'],
                                    v['referenceAllele'],
                                    v['observedAllele'],
                                ),
                            )
                        )
                    )
    return sorted(found)


def model(dim, latent=8):
    import torch
    from torch import nn

    class VAE(nn.Module):
        def __init__(self):
            super().__init__()
            self.enc = nn.Sequential(nn.Linear(256 + dim + 1, 128), nn.ReLU())
            self.mu = nn.Linear(128, latent)
            self.logvar = nn.Linear(128, latent)
            self.dec = nn.Sequential(
                nn.Linear(latent + dim + 1, 128), nn.ReLU(), nn.Linear(128, 256), nn.Sigmoid()
            )

        def forward(self, x, c, zpos):
            h = self.enc(torch.cat([x, c, zpos], 1))
            mu = self.mu(h)
            lv = self.logvar(h).clamp(-8, 8)
            z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv)
            return self.dec(torch.cat([z, c, zpos], 1)), mu, lv

        def generate(self, c, zpos):
            return self.dec(torch.cat([torch.zeros((len(c), latent), device=c.device), c, zpos], 1))

    return VAE()


def teacher(pcs, z):
    # Arbitrary smooth texture, explicitly not based on pathology evidence.
    y, x = np.mgrid[0:16, 0:16]
    v = np.zeros_like(x, dtype=float)
    for i, val in enumerate(pcs):
        v += val * np.sin((i % 4 + 1) * x / 5 + (i % 3 + 1) * y / 6 + z * (i + 1))
    return (1 / (1 + np.exp(-np.clip(v * 0.35, -6, 6)))).astype('float32').reshape(-1)


def train(paths, out, epochs=8):
    import torch
    from sklearn.decomposition import PCA

    torch.manual_seed(9)
    torch.set_num_threads(2)
    bundles = [json.loads(Path(p).read_text(encoding='utf8')) for p in paths]
    vs = [variants(b) for b in bundles]
    vocab = sorted(set().union(*map(set, vs)))
    if len(vs) < 3 or not vocab:
        raise ValueError('Need at least three bundles and one explicitly recorded variant')
    X = np.asarray([[float(v in row) for v in vocab] for row in map(set, vs)], dtype='float32')
    order = np.random.default_rng(9).permutation(len(X))
    n = max(2, int(len(X) * 0.8))
    tr, te = order[:n], order[n:]
    pca = PCA(n_components=min(8, len(vocab), len(tr) - 1), svd_solver='full')
    pca.fit(X[tr])
    Z = pca.transform(X).astype('float32')
    Z = np.clip(Z, -5, 5)
    records = [(i, z) for i in tr for z in (0.0, 0.25, 0.5, 0.75, 1.0)]
    c = torch.tensor(np.array([Z[i] for i, z in records]))
    t = torch.tensor(np.array([teacher(Z[i], z) for i, z in records]))
    pos = torch.tensor([[z] for i, z in records])
    m = model(Z.shape[1])
    optim = torch.optim.Adam(m.parameters(), lr=0.003)
    metrics = []
    for epoch in range(epochs):
        m.train()
        perm = torch.randperm(len(t))
        losses = []
        for ix in perm.split(64):
            pred, mu, lv = m(t[ix], c[ix], pos[ix])
            recon = torch.nn.functional.mse_loss(pred, t[ix])
            kl = (-0.5 * (1 + lv - mu.square() - lv.exp())).mean()
            loss = recon + 0.01 * kl
            optim.zero_grad()
            loss.backward()
            optim.step()
            losses.append(loss.item())
        m.eval()
        with torch.no_grad():
            q = torch.tensor(Z[te])
            p = torch.full((len(te), 1), 0.5)
            target = torch.tensor(np.array([teacher(Z[i], 0.5) for i in te]))
            test = torch.nn.functional.mse_loss(m.generate(q, p), target).item() if len(te) else None
        metrics.append(
            {'epoch': epoch + 1, 'train_loss': sum(losses) / len(losses), 'heldout_teacher_mse': test}
        )
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            'vocab': vocab,
            'pca_mean': pca.mean_.tolist(),
            'pca_components': pca.components_.tolist(),
            'weights': m.state_dict(),
            'metrics': metrics,
            'train_count': len(tr),
            'test_count': len(te),
            'training_target': 'arbitrary simulated texture, no real slide supervision',
        },
        out,
    )
    return {
        'bundles': len(vs),
        'unique_variant_features': len(vocab),
        'train': len(tr),
        'test': len(te),
        'metrics': metrics,
        'checkpoint': str(out),
    }


def render(bundle, checkpoint):
    import os
    import torch
    from PIL import Image

    ck = torch.load(checkpoint, map_location='cpu', weights_only=True)
    if ck.get('schema') == 'real-slide-cvae-v1':
        from .slide_vae import render as render_real

        return render_real(bundle, checkpoint)
    v = set(variants(bundle))
    vocab = ck['vocab']
    unknown = sorted(v - set(vocab))
    x = np.array([float(i in v) for i in vocab])
    p = (x - np.array(ck['pca_mean'])) @ np.array(ck['pca_components']).T
    p = np.clip(p, -5, 5)
    m = model(len(p))
    m.load_state_dict(ck['weights'])
    device = os.getenv('ONKORAG_PATHOLOGY_DEVICE', 'cpu')
    m.to(device)
    m.eval()
    imgs = []
    with torch.no_grad():
        for z in (0.0, 0.25, 0.5, 0.75, 1.0):
            values = (
                m.generate(
                    torch.tensor(p, dtype=torch.float32, device=device).reshape(1, -1),
                    torch.tensor([[z]], device=device),
                )
                .cpu()
                .numpy()
                .reshape(16, 16)
            )
            rgb = (
                np.stack([245 - values * 105, 216 - values * 130, 225 - values * 75], axis=-1)
                .clip(0, 255)
                .astype('uint8')
            )
            im = Image.fromarray(rgb).resize((256, 256), Image.Resampling.NEAREST)
            buf = io.BytesIO()
            im.save(buf, format='PNG')
            imgs.append('data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode())
    volume = Image.new('RGBA', (320, 300), (0, 0, 0, 0))
    for i, img in enumerate(imgs):
        layer = Image.open(io.BytesIO(base64.b64decode(img.split(',')[1]))).convert('RGBA').resize((210, 64))
        layer.putalpha(170)
        volume.alpha_composite(layer, (25 + i * 13, 185 - i * 35))
    buf = io.BytesIO()
    volume.save(buf, format='PNG')
    preview = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    return {
        'status': 'variant_conditioned_toy_vae',
        'section_images': imgs,
        'volume_image': preview,
        'positions': [0, 25, 50, 75, 100],
        'variant_features_present': len(v & set(vocab)),
        'unknown_variants': len(unknown),
        'note': 'Synthetic VAE texture trained on arbitrary simulated targets; not patient morphology, a WSI, or a physical 3D reconstruction. Volume preview stacks five generated slices; there is no spatial validation.',
    }
