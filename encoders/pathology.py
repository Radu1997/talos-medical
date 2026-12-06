"""Digital pathology: tile embeddings from a pathology foundation model, mean-pooled per slide.

Backends (gated on Hugging Face, check licences):
  - UNI2-h   : timm "hf-hub:MahmoodLab/UNI2-h"
  - Virchow2 : timm "hf-hub:paige-ai/Virchow2"
Tile extraction from WSI (OpenSlide / DICOM-WSI) is delegated to a TileSource.
"""
from __future__ import annotations

from typing import Protocol

import numpy as np

from onkorag.core.domain import PatientCase
from onkorag.encoders.base import ModalityEncoder


class TileSource(Protocol):
    def tiles(self, case: PatientCase) -> list[np.ndarray]: ...  # RGB uint8, 224x224


class PathologyFMEncoder(ModalityEncoder):
    name = "pathology"

    def __init__(self, tile_source: TileSource, hub_id: str = "hf-hub:MahmoodLab/UNI2-h",
                 dim: int = 1536, device: str = "cuda", max_tiles: int = 512):
        self.src, self.hub_id, self.dim, self.device, self.max_tiles = tile_source, hub_id, dim, device, max_tiles
        self._model = None

    def available(self, case: PatientCase) -> bool:
        return any(i.modality == "SM" for i in case.imaging)

    def _load(self):
        import timm, torch  # noqa: E401  (optional dependency)
        kw = {"pretrained": True}
        if "UNI2" in self.hub_id:  # architecture kwargs per model card
            kw.update(img_size=224, patch_size=14, depth=24, num_heads=24, init_values=1e-5,
                      embed_dim=1536, mlp_ratio=2.66667 * 2, num_classes=0, no_embed_class=True,
                      mlp_layer=timm.layers.SwiGLUPacked, act_layer=torch.nn.SiLU,
                      reg_tokens=8, dynamic_img_size=True)
        self._model = timm.create_model(self.hub_id, **kw).eval().to(self.device)

    def _encode(self, case: PatientCase) -> np.ndarray:
        import torch
        if self._model is None:
            self._load()
        tiles = self.src.tiles(case)[: self.max_tiles]
        x = torch.from_numpy(np.stack(tiles)).permute(0, 3, 1, 2).float() / 255.0
        mean = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
        std = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
        x = ((x - mean) / std).to(self.device)
        with torch.inference_mode():
            emb = self._model(x)
        return emb.mean(0).cpu().numpy()  # naive mean pooling; replace by ABMIL / TITAN slide encoder
