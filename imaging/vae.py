"""Reproducible optional 3D VAE architecture; construction is not training."""


def build_mri_vae(input_shape=(32, 64, 64), latent_dim=32, seed=23):
    if tuple(input_shape) != (32, 64, 64) or not isinstance(latent_dim, int) or latent_dim < 2:
        raise ValueError("supported shape is 32x64x64 and latent_dim >=2")
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("Torch optional dependency is required to construct the MRI VAE") from exc
    torch.manual_seed(seed)
    if hasattr(torch, "use_deterministic_algorithms"):
        torch.use_deterministic_algorithms(True)
    nn = torch.nn

    class MRIConvVAE(nn.Module):
        def __init__(self):
            super().__init__()
            self.input_shape = input_shape
            self.latent_dim = latent_dim
            self.encoder = nn.Sequential(
                nn.Conv3d(1, 8, 4, 2, 1),
                nn.ReLU(),
                nn.Conv3d(8, 16, 4, 2, 1),
                nn.ReLU(),
                nn.Conv3d(16, 32, 4, 2, 1),
                nn.ReLU(),
            )
            self.mu = nn.Linear(32 * 4 * 8 * 8, latent_dim)
            self.logvar = nn.Linear(32 * 4 * 8 * 8, latent_dim)
            self.expand = nn.Linear(latent_dim, 32 * 4 * 8 * 8)
            self.decoder = nn.Sequential(
                nn.ConvTranspose3d(32, 16, 4, 2, 1),
                nn.ReLU(),
                nn.ConvTranspose3d(16, 8, 4, 2, 1),
                nn.ReLU(),
                nn.ConvTranspose3d(8, 1, 4, 2, 1),
                nn.Sigmoid(),
            )

        def encode(self, x):
            h = self.encoder(x).flatten(1)
            return self.mu(h), self.logvar(h)

        def reparameterize(self, mu, logvar, generator=None):
            eps = torch.randn(mu.shape, device=mu.device, dtype=mu.dtype, generator=generator)
            return mu + eps * torch.exp(0.5 * logvar)

        def decode(self, z):
            return self.decoder(self.expand(z).reshape(-1, 32, 4, 8, 8))

        def forward(self, x, generator=None):
            mu, logvar = self.encode(x)
            return self.decode(self.reparameterize(mu, logvar, generator)), mu, logvar

    model = MRIConvVAE()
    model.architecture_manifest = {
        "name": "MRIConvVAE3D",
        "input_shape": list(input_shape),
        "latent_dim": latent_dim,
        "seed": seed,
        "trained": False,
        "clinical_use": False,
        "purpose": "research architecture only",
    }
    return model
