"""Conditioned VAE for WSI H&E tile synthesis.

Two pieces:

* ``render_he_tile`` — a differentiable-free classical stain renderer that maps a
  2D tissue-class map (from the 64^3 segmented volume) to an H&E-looking RGB tile.
  This is the *training signal* until a real WSI corpus exists; it is honest about
  being a renderer, not pathology.
* ``WSI_VAE`` — a spatially-conditioned variational autoencoder. 512x512x3 -> f8
  latent (64x64x8), with the 7-channel tissue-composition map injected through
  SPADE at every decoder stage, plus a metadata embedding (histology / grade /
  site / lineage / timepoint).

The model is translation-equivariant and tileable with overlap blending, so a
gigapixel slide is a stitching problem, not an architecture change.
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

# tissue class -> H&E base colour (haematoxylin-blue nuclei over eosin-pink stroma)
_HE_PALETTE = np.array([
    [243, 232, 214],   # 0 adipose   (unstained, pale)
    [224, 168, 186],   # 1 fibrous   (eosinophilic collagen)
    [196, 150, 178],   # 2 glandular
    [104, 78, 148],    # 3 tumour    (haematoxylin-dense)
    [196, 130, 138],   # 4 necrotic  (eosinophilic ghost)
    [126, 150, 200],   # 5 immune    (lymphocyte blue)
    [186, 96, 104],    # 6 vessel    (erythrocyte red)
], dtype=np.float32)

CLASS_COUNT = 7


def render_he_tile(classes2d, rng=None, stain_jitter=0.06, add_texture=True):
    """Render a (H,W) uint8 class map to a (H,W,3) uint8 H&E tile.

    Deterministic given ``rng``; used to synthesise the VAE's training corpus.
    """
    rng = rng or np.random.default_rng(0)
    c = np.clip(classes2d.astype(np.int64), 0, CLASS_COUNT - 1)
    rgb = _HE_PALETTE[c].copy()

    if add_texture:
        h, w = c.shape
        # per-class multiplicative stain variation
        jit = 1.0 + rng.normal(0.0, stain_jitter, (CLASS_COUNT, 3)).astype(np.float32)
        jit = np.clip(jit, 0.75, 1.25)
        rgb *= jit[c]

        # nuclei: dark haematoxylin speckle where epithelium/tumour dominates
        dense = np.isin(c, (2, 3, 5))
        nuc = rng.random((h, w)).astype(np.float32)
        nuc = (nuc > 0.86) & dense
        rgb[nuc] *= np.array([0.62, 0.55, 0.72], np.float32)

        # collagen striation in fibrous regions
        fib = c == 1
        if fib.any():
            yy, xx = np.mgrid[0:h, 0:w]
            stripe = 0.5 + 0.5 * np.sin((xx * 0.7 + yy * 0.25) * 1.3)
            rgb[fib] *= (0.94 + 0.10 * stripe[fib])[..., None]

        # low-frequency illumination drift (scanner field)
        yy, xx = np.mgrid[0:h, 0:w]
        field = 1.0 + 0.04 * np.sin((xx / max(w, 1)) * np.pi) * np.cos((yy / max(h, 1)) * np.pi)
        rgb *= field[..., None]

    return np.clip(rgb, 0, 255).astype(np.uint8)


# ---------------------------------------------------------------------------
class SPADE(nn.Module):
    """Spatially-adaptive normalisation: inject the composition map per location."""

    def __init__(self, n_feat, cond_ch):
        super().__init__()
        self.norm = nn.GroupNorm(4, n_feat)
        self.mlp = nn.Sequential(
            nn.Conv2d(cond_ch, 64, 3, 1, 1), nn.SiLU(),
            nn.Conv2d(64, n_feat * 2, 3, 1, 1),
        )

    def forward(self, x, cond):
        if cond.shape[-2:] != x.shape[-2:]:
            cond = F.interpolate(cond, size=x.shape[-2:], mode='bilinear', align_corners=False)
        gamma, beta = self.mlp(cond).chunk(2, dim=1)
        return self.norm(x) * (1.0 + gamma) + beta


class ResBlock(nn.Module):
    def __init__(self, ch, cond_ch):
        super().__init__()
        self.spade1 = SPADE(ch, cond_ch)
        self.conv1 = nn.Conv2d(ch, ch, 3, 1, 1)
        self.spade2 = SPADE(ch, cond_ch)
        self.conv2 = nn.Conv2d(ch, ch, 3, 1, 1)

    def forward(self, x, cond):
        h = self.conv1(F.silu(self.spade1(x, cond)))
        h = self.conv2(F.silu(self.spade2(h, cond)))
        return x + h


class Encoder(nn.Module):
    """512x512x3 -> (64,64,z_ch) distribution, stride-8."""

    def __init__(self, base=64, z_ch=8):
        super().__init__()
        chans = [base, base, base * 2, base * 2]      # 4 entries -> 3 stride-2 stages
        self.stem = nn.Conv2d(3, chans[0], 3, 1, 1)
        self.blocks = nn.ModuleList([
            nn.Sequential(
                nn.Conv2d(chans[i], chans[i], 3, 1, 1), nn.SiLU(),
                nn.Conv2d(chans[i], chans[i + 1], 3, 2, 1), nn.SiLU(),
            ) for i in range(len(chans) - 1)
        ])
        self.mid = nn.Sequential(nn.Conv2d(chans[-1], chans[-1], 3, 1, 1), nn.SiLU())
        self.head = nn.Conv2d(chans[-1], z_ch * 2, 1)

    def forward(self, x):
        h = self.stem(x)
        for b in self.blocks:                          # 512 -> 256 -> 128 -> 64
            h = b(h)
        return self.head(self.mid(h))


class Decoder(nn.Module):
    """(64,64,z_ch) -> 512x512x3 with SPADE composition conditioning."""

    def __init__(self, base=64, z_ch=8, cond_ch=7):
        super().__init__()
        chans = [base * 4, base * 2, base * 2, base]   # 4 entries -> 3 upsamples -> 512
        self.inp = nn.Conv2d(z_ch, chans[0], 3, 1, 1)
        self.res = nn.ModuleList()
        self.up = nn.ModuleList()
        for i in range(len(chans) - 1):
            self.res.append(ResBlock(chans[i], cond_ch))
            self.up.append(nn.Sequential(
                nn.Upsample(scale_factor=2, mode='nearest'),
                nn.Conv2d(chans[i], chans[i + 1], 3, 1, 1), nn.SiLU(),
            ))
        self.out_res = ResBlock(chans[-1], cond_ch)
        self.out_conv = nn.Conv2d(chans[-1], 3, 3, 1, 1)

    def forward(self, z, cond):
        h = self.inp(z)
        for r, u in zip(self.res, self.up):
            h = u(r(h, cond))
        return torch.sigmoid(self.out_conv(self.out_res(h, cond)))


class WSI_VAE(nn.Module):
    def __init__(self, cond_ch=9, z_ch=8, meta_dim=32, base=64):
        super().__init__()
        self.z_ch = z_ch
        self.encoder = Encoder(base=base, z_ch=z_ch)
        self.decoder = Decoder(base=base, z_ch=z_ch, cond_ch=cond_ch)
        self.meta = nn.Sequential(nn.Linear(meta_dim, 128), nn.SiLU(), nn.Linear(128, z_ch))

    def encode(self, x):
        mu, logvar = self.encoder(x).chunk(2, dim=1)
        return mu, torch.clamp(logvar, -8.0, 8.0)

    def reparameterise(self, mu, logvar):
        return mu + torch.randn_like(mu) * torch.exp(0.5 * logvar)

    def forward(self, x, cond, meta=None):
        mu, logvar = self.encode(x)
        z = self.reparameterise(mu, logvar)
        if meta is not None:
            z = z + self.meta(meta).view(z.shape[0], -1, 1, 1)
        return self.decoder(z, cond), mu, logvar

    @torch.no_grad()
    def sample(self, cond, meta=None, temperature=1.0):
        n, _, h, w = cond.shape
        z = torch.randn(n, self.z_ch, h, w, device=cond.device) * temperature
        if meta is not None:
            z = z + self.meta(meta).view(n, -1, 1, 1)
        return self.decoder(z, cond)


def vae_loss(recon, target, mu, logvar, beta=1.0, l1_w=1.0):
    l1 = F.l1_loss(recon, target)
    kl = -0.5 * torch.mean(1 + logvar - mu.pow(2) - logvar.exp())
    return l1_w * l1 + beta * kl, {'l1': l1.item(), 'kl': kl.item()}
