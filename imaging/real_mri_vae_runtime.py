"""Conditional 3D VAE for licensed, deidentified real MRI volumes only.

Generated volumes are toy research artifacts, never clinical images or patient anatomy.
No phantom fallback is provided. Patient-disjoint splits and all variant features are mandatory.
"""
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn.functional import interpolate, max_pool3d, mse_loss


class ConditionalMRIVAE(nn.Module):
    def __init__(self, variant_count, latent_dimensions=16, shape=(32, 64, 64), base_channels=4):
        super().__init__()
        if type(variant_count) is not int or variant_count < 1:
            raise ValueError("Every patient-pool variant feature must be represented")
        self.variant_count = variant_count
        self.latent_dimensions = latent_dimensions
        self.shape = tuple(shape)
        channels = base_channels
        self.encoder = nn.Sequential(
            nn.Conv3d(1, channels, 3, stride=2, padding=1), nn.ReLU(),
            nn.Conv3d(channels, channels * 2, 3, stride=2, padding=1), nn.ReLU(),
            nn.Conv3d(channels * 2, channels * 4, 3, stride=2, padding=1), nn.ReLU(),
        )
        with torch.no_grad():
            encoded_shape = self.encoder(torch.zeros(1, 1, *self.shape)).shape[1:]
        self.encoded_shape = encoded_shape
        flat = int(np.prod(encoded_shape))
        self.mu = nn.Linear(flat + variant_count, latent_dimensions)
        self.logvar = nn.Linear(flat + variant_count, latent_dimensions)
        self.decode_input = nn.Linear(latent_dimensions + variant_count, flat)
        self.decoder = nn.Sequential(
            nn.ConvTranspose3d(channels * 4, channels * 2, 4, stride=2, padding=1), nn.ReLU(),
            nn.ConvTranspose3d(channels * 2, channels, 4, stride=2, padding=1), nn.ReLU(),
            nn.ConvTranspose3d(channels, 1, 4, stride=2, padding=1), nn.Sigmoid(),
        )

    def encode(self, volume, features):
        hidden = self.encoder(volume).flatten(1)
        hidden = torch.cat((hidden, features), dim=1)
        return self.mu(hidden), self.logvar(hidden)

    def decode(self, latent, features):
        hidden = self.decode_input(torch.cat((latent, features), dim=1))
        hidden = hidden.reshape((-1, *self.encoded_shape))
        return self.decoder(hidden)

    def forward(self, volume, features):
        mu, logvar = self.encode(volume, features)
        latent = mu + torch.randn_like(mu) * torch.exp(0.5 * logvar)
        return self.decode(latent, features), mu, logvar


def validate_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("MRI manifest required")
    features = manifest.get("variant_features")
    samples = manifest.get("samples")
    if not isinstance(features, list) or not features or any(not isinstance(x, str) or not x for x in features) or len(set(features)) != len(features):
        raise ValueError("Every unique patient-pool variant feature is required")
    if not isinstance(samples, list) or not samples:
        raise ValueError("Real MRI samples are required; no phantom fallback exists")
    patients = {"train": set(), "validation": set(), "test": set()}
    for row in samples:
        if not isinstance(row, dict) or row.get("modality") != "MR" or row.get("real_world") is not True or row.get("deidentified") is not True:
            raise ValueError("Only deidentified real-world MR samples are eligible")
        if not all(isinstance(row.get(key), str) and row[key] for key in ("sample_id", "patient_id", "license", "path")):
            raise ValueError("Sample identity, license and local path required")
        if row.get("split") not in patients:
            raise ValueError("train, validation or test split required")
        if row["patient_id"] in patients[row["split"]]:
            raise ValueError("A patient may contribute only one sample per split")
        observed = row.get("variant_features")
        if not isinstance(observed, list) or any(feature not in features for feature in observed):
            raise ValueError("Sample features must reference the complete variant catalogue")
        patients[row["split"]].add(row["patient_id"])
    if any(not rows for rows in patients.values()):
        raise ValueError("All three real-sample splits required")
    if patients["train"] & patients["validation"] or patients["train"] & patients["test"] or patients["validation"] & patients["test"]:
        raise ValueError("Patient leakage between splits is forbidden")
    return features, samples


def load_volume(path, shape):
    array = np.load(path, allow_pickle=False)
    if array.ndim != 3 or not np.isfinite(array).all():
        raise ValueError("Finite 3D MRI volume required")
    tensor = torch.from_numpy(np.asarray(array, dtype=np.float32))[None, None]
    tensor = interpolate(tensor, size=shape, mode="trilinear", align_corners=False)
    low = tensor.amin(dim=(2, 3, 4), keepdim=True)
    high = tensor.amax(dim=(2, 3, 4), keepdim=True)
    return ((tensor - low) / (high - low).clamp_min(1e-8)).clamp(0, 1)


def feature_vector(observed, features):
    selected = set(observed)
    return torch.tensor([[1.0 if feature in selected else 0.0 for feature in features]], dtype=torch.float32)


def toy_tumor_mask(shape):
    """Return a centered ellipsoidal mask for explicit toy boundary conditioning."""
    axes = [torch.linspace(-1, 1, size) for size in shape]
    grid = torch.meshgrid(*axes, indexing="ij")
    distance = grid[0].square() / 0.25 + grid[1].square() / 0.16 + grid[2].square() / 0.16
    return (distance <= 1).to(torch.float32)[None, None]


def apply_tumor_boundary(volume, tumor_mask, disease_status):
    """Grow/shrink only the toy tumor boundary; never infer clinical progression."""
    if disease_status not in {"stable", "progressed", "regressed"}:
        raise ValueError("disease_status must be stable, progressed or regressed")
    if volume.shape != tumor_mask.shape or volume.ndim != 5:
        raise ValueError("Volume and tumor mask must share a five-dimensional shape")
    if not torch.all((tumor_mask == 0) | (tumor_mask == 1)):
        raise ValueError("Binary tumor mask required")
    if disease_status == "progressed":
        conditioned_mask = max_pool3d(tumor_mask, kernel_size=5, stride=1, padding=2)
    elif disease_status == "regressed":
        conditioned_mask = 1 - max_pool3d(1 - tumor_mask, kernel_size=5, stride=1, padding=2)
    else:
        conditioned_mask = tumor_mask.clone()
    conditioned = torch.where(conditioned_mask > 0, torch.maximum(volume, torch.full_like(volume, 0.65)), volume)
    return conditioned.clamp(0, 1), conditioned_mask


def vae_loss(output, volume, mu, logvar):
    reconstruction = mse_loss(output, volume)
    divergence = -0.5 * torch.mean(1 + logvar - mu.square() - logvar.exp())
    return reconstruction + 0.001 * divergence


def train_and_generate(manifest_path, output, epochs=1, latent_dimensions=16, shape=(32, 64, 64), seed=11, disease_status="stable"):
    import json
    manifest_path = Path(manifest_path)
    output = Path(output)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    features, samples = validate_manifest(manifest)
    if type(epochs) is not int or epochs < 1:
        raise ValueError("Positive epoch count required")
    if disease_status not in {"stable", "progressed", "regressed"}:
        raise ValueError("disease_status must be stable, progressed or regressed")
    torch.manual_seed(seed)
    model = ConditionalMRIVAE(len(features), latent_dimensions, shape)
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    history = []
    for epoch in range(epochs):
        model.train()
        losses = []
        for row in samples:
            if row["split"] != "train":
                continue
            volume = load_volume(manifest_path.parent / row["path"], shape)
            conditions = feature_vector(row["variant_features"], features)
            optimizer.zero_grad()
            reconstruction, mu, logvar = model(volume, conditions)
            loss = vae_loss(reconstruction, volume, mu, logvar)
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach()))
        history.append({"epoch": epoch + 1, "training_loss": sum(losses) / len(losses)})
    output.mkdir(parents=True, exist_ok=True)
    checkpoint = {"architecture": "conditional_convolutional_3d_vae", "variant_features": features,
                  "latent_dimensions": latent_dimensions, "shape": list(shape), "state_dict": model.state_dict(),
                  "real_life_samples": True, "deidentified": True, "clinical_interpretation": False}
    torch.save(checkpoint, output / "model.pt")
    model.eval()
    generated = []
    with torch.no_grad():
        for index, feature in enumerate(features):
            conditions = feature_vector([feature], features)
            volume = model.decode(torch.zeros(1, latent_dimensions), conditions)
            volume, tumor_mask = apply_tumor_boundary(volume, toy_tumor_mask(shape), disease_status)
            path = output / ("toy-mri-" + str(index).zfill(4) + ".npy")
            np.save(path, volume[0, 0].numpy().astype(np.float32), allow_pickle=False)
            np.save(output / ("toy-tumor-mask-" + str(index).zfill(4) + ".npy"), tumor_mask[0, 0].numpy().astype(np.uint8), allow_pickle=False)
            generated.append({"variant_feature": feature, "path": path.name, "disease_status": disease_status,
                              "tumor_voxels": int(tumor_mask.sum()), "boundary_condition": "explicit_toy_geometric_rule",
                              "clinical_image": False, "observed": False})
    summary = {"status": "toy_mri_generated", "architecture": "conditional_convolutional_3d_vae",
               "real_life_training_samples": len(samples), "variant_feature_count": len(features),
               "every_variant_retained": True, "generated": generated, "history": history,
               "disease_status": disease_status, "tumor_boundary_rule": "progressed_grows_regressed_shrinks_stable_unchanged",
               "trained_on_patient_pool": False, "clinical_interpretation": False,
               "limitations": ["Toy generated volumes, not acquired MRI", "Not patient anatomy", "Not diagnostic", "Tumor growth is an explicit geometric toy rule, not a learned or clinical prediction"]}
    (output / "manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
