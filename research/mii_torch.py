"""PyTorch adapter for MII FHIR bundle encoding and paired CarePlan retrieval."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import numpy as np

_SKIP = {"id", "identifier", "name", "telecom", "address", "photo", "contact", "reference", "fullUrl"}


def _walk(value: Any, path: str = "") -> list[str]:
    out: list[str] = []
    if isinstance(value, dict):
        for key, child in value.items():
            if key in _SKIP:
                continue
            next_path = f"{path}.{key}" if path else key
            if key == "coding" and isinstance(child, list):
                for coding in child:
                    if isinstance(coding, dict):
                        for k in ("system", "code", "display"):
                            if coding.get(k):
                                out.append(f"coding.{k}={coding[k]}")
            else:
                out.extend(_walk(child, next_path))
    elif isinstance(value, list):
        for child in value:
            out.extend(_walk(child, path))
    elif isinstance(value, (str, int, float, bool)):
        text = str(value).strip()
        if text:
            out.append(f"{path}={text[:120]}")
            out.extend(
                f"term={term.casefold()}"
                for term in re.findall(r"[A-Za-z0-9][A-Za-z0-9_.+/-]{1,}", text)[:24]
            )
    return out


def _vector(tokens: list[str], dimensions: int) -> np.ndarray:
    result = np.zeros(dimensions, dtype=np.float32)
    for token in tokens:
        hashed = int.from_bytes(hashlib.blake2b(token.casefold().encode(), digest_size=8).digest(), "little")
        result[hashed % dimensions] += 1 if (hashed >> 63) == 0 else -1
    norm = np.linalg.norm(result)
    return result / norm if norm else result


def bundle_features(bundle: dict, dimensions: int = 2048) -> np.ndarray:
    if not isinstance(bundle, dict) or bundle.get("resourceType") != "Bundle":
        raise ValueError("MII Torch adapter requires a FHIR Bundle")
    tokens = []
    for entry in bundle.get("entry", []):
        resource = entry.get("resource", {}) if isinstance(entry, dict) else {}
        if not isinstance(resource, dict):
            continue
        kind = resource.get("resourceType", "Unknown")
        tokens.append(f"resource={kind}")
        tokens.extend(
            f"mii_profile={p}" for p in resource.get("meta", {}).get("profile", []) if isinstance(p, str)
        )
        tokens.extend(f"resource.{kind}.{item}" for item in _walk(resource))
    return _vector(tokens, dimensions)


def careplan_features(careplan: dict, dimensions: int = 2048) -> np.ndarray:
    if not isinstance(careplan, dict):
        raise ValueError("A FHIR CarePlan is required")
    if careplan.get("resourceType") == "Bundle":
        careplan = next(
            (
                e.get("resource", {})
                for e in careplan.get("entry", [])
                if e.get("resource", {}).get("resourceType") == "CarePlan"
            ),
            {},
        )
    if careplan.get("resourceType") != "CarePlan":
        raise ValueError("A FHIR CarePlan is required")
    return _vector([f"careplan.{x}" for x in _walk(careplan)], dimensions)


class MIIClinicalTorchAdapter:
    """Learned dual encoder; retrievable plans are explicitly prototype references."""

    def __init__(
        self,
        *,
        dimensions: int = 2048,
        projection_size: int = 96,
        checkpoint: str | Path | None = None,
        seed: int = 20261020,
    ):
        try:
            import torch
            from torch import nn
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Install the optional torch dependency for the MII adapter") from exc
        self.torch, self.dimensions, self.projection_size = torch, dimensions, projection_size
        torch.manual_seed(seed)
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.bundle_projection = nn.Linear(dimensions, projection_size, bias=False).to(self.device)
        self.careplan_projection = nn.Linear(dimensions, projection_size, bias=False).to(self.device)
        self.trained = False
        if checkpoint:
            self.load(checkpoint)

    def _tensor(self, values):
        return self.torch.as_tensor(values, dtype=self.torch.float32, device=self.device)

    def _project_bundles(self, bundles):
        raw = self._tensor(np.stack([bundle_features(b, self.dimensions) for b in bundles]))
        return self.torch.nn.functional.normalize(self.bundle_projection(raw), dim=-1)

    def rank(self, query_bundle: dict, candidates: list[dict], *, limit: int = 10) -> list[tuple[int, float]]:
        if not candidates or limit < 1:
            return []
        self.bundle_projection.eval()
        with self.torch.no_grad():
            query = self._project_bundles([query_bundle])
            matrix = self._project_bundles(candidates)
            values, indices = self.torch.topk((query @ matrix.T).squeeze(0), min(limit, len(candidates)))
        return [(int(i), float(v)) for i, v in zip(indices.cpu(), values.cpu())]

    def fit(
        self,
        train_pairs: list[dict],
        validation_pairs: list[dict],
        *,
        epochs: int = 12,
        batch_size: int = 64,
        learning_rate: float = 0.001,
        temperature: float = 0.12,
    ) -> list[dict]:
        torch = self.torch
        if not train_pairs or not validation_pairs or epochs < 1 or batch_size < 2:
            raise ValueError("Training requires train and validation pairs and valid settings")
        tx = self._tensor(np.stack([bundle_features(p["bundle"], self.dimensions) for p in train_pairs]))
        ty = self._tensor(np.stack([careplan_features(p["careplan"], self.dimensions) for p in train_pairs]))
        vx = self._tensor(np.stack([bundle_features(p["bundle"], self.dimensions) for p in validation_pairs]))
        vy = self._tensor(
            np.stack([careplan_features(p["careplan"], self.dimensions) for p in validation_pairs])
        )
        optimizer = torch.optim.AdamW(
            list(self.bundle_projection.parameters()) + list(self.careplan_projection.parameters()),
            lr=learning_rate,
        )
        history = []
        for epoch in range(1, epochs + 1):
            self.bundle_projection.train()
            self.careplan_projection.train()
            order = torch.randperm(len(train_pairs), device=self.device)
            losses = []
            for start in range(0, len(train_pairs), batch_size):
                idx = order[start : start + batch_size]
                if len(idx) < 2:
                    continue
                x = torch.nn.functional.normalize(self.bundle_projection(tx[idx]), dim=-1)
                y = torch.nn.functional.normalize(self.careplan_projection(ty[idx]), dim=-1)
                logits = x @ y.T / temperature
                labels = torch.arange(len(idx), device=self.device)
                loss = (
                    torch.nn.functional.cross_entropy(logits, labels)
                    + torch.nn.functional.cross_entropy(logits.T, labels)
                ) / 2
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
                losses.append(float(loss.detach().cpu()))
            self.bundle_projection.eval()
            self.careplan_projection.eval()
            with torch.no_grad():
                x = torch.nn.functional.normalize(self.bundle_projection(vx), dim=-1)
                y = torch.nn.functional.normalize(self.careplan_projection(vy), dim=-1)
                val_logits = x @ y.T / temperature
                labels = torch.arange(len(validation_pairs), device=self.device)
                val_loss = (
                    torch.nn.functional.cross_entropy(val_logits, labels)
                    + torch.nn.functional.cross_entropy(val_logits.T, labels)
                ) / 2
                paired_cosine = float((x * y).sum(dim=-1).mean().cpu())
            history.append(
                {
                    "epoch": epoch,
                    "train_contrastive_loss": float(np.mean(losses)),
                    "validation_contrastive_loss": float(val_loss.cpu()),
                    "validation_paired_cosine": paired_cosine,
                    "train_pairs": len(train_pairs),
                    "validation_pairs": len(validation_pairs),
                }
            )
        self.trained = True
        return history

    def predict_careplan(self, bundle: dict, train_pairs: list[dict]) -> tuple[dict, dict]:
        ranked = self.rank(bundle, [p["bundle"] for p in train_pairs], limit=1)
        if not ranked:
            raise ValueError("No training cohort candidates are available")
        index, score = ranked[0]
        plan = json.loads(json.dumps(train_pairs[index]["careplan"]))
        patient = next(
            (
                entry.get("resource", {})
                for entry in bundle.get("entry", [])
                if entry.get("resource", {}).get("resourceType") == "Patient"
            ),
            {},
        )
        patient_ref = f"Patient/{patient['id']}" if patient.get("id") else None
        if patient_ref:
            plan["subject"] = {"reference": patient_ref}
            for resource in plan.get("contained", []):
                if resource.get("resourceType") in {"RequestGroup", "MedicationRequest", "ServiceRequest"}:
                    resource["subject"] = {"reference": patient_ref}
        plan["id"] = "retrieved-conditional-therapy-plan"
        plan["title"] = "Evidence-linked conditional MTB CarePlan"
        return plan, {
            "retrieved_training_case": train_pairs[index]["case_id"],
            "cosine_similarity": score,
            "output_kind": "nearest_neighbor_synthetic_careplan_retrieval_baseline",
        }

    def save(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        self.torch.save(
            {
                "schema": "onkorag.mii-torch-adapter/v1",
                "dimensions": self.dimensions,
                "projection_size": self.projection_size,
                "bundle_projection": self.bundle_projection.state_dict(),
                "careplan_projection": self.careplan_projection.state_dict(),
                "trained": self.trained,
            },
            target,
        )

    def load(self, path: str | Path) -> None:
        state = self.torch.load(path, map_location=self.device, weights_only=True)
        if (
            state.get("schema") != "onkorag.mii-torch-adapter/v1"
            or state.get("dimensions") != self.dimensions
            or state.get("projection_size") != self.projection_size
        ):
            raise ValueError("MII Torch checkpoint schema or dimensions do not match")
        self.bundle_projection.load_state_dict(state["bundle_projection"])
        self.careplan_projection.load_state_dict(state["careplan_projection"])
        self.trained = bool(state.get("trained"))
