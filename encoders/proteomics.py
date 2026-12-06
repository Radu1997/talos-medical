"""Protein-level variant effect with a protein language model (masked-marginal scoring).

score = log p(alt | context) - log p(ref | context) at the mutated residue (Meier et al. 2021 style).
Needs the canonical protein sequence (local UniProt FASTA). Runs on-prem.
This is *protein variant effect*, not proteomics measurement data (MS / RPPA), which MII does not model.
"""
from __future__ import annotations

import re

from onkorag.core.domain import Variant

AA3 = {"Ala": "A", "Arg": "R", "Asn": "N", "Asp": "D", "Cys": "C", "Gln": "Q", "Glu": "E", "Gly": "G",
       "His": "H", "Ile": "I", "Leu": "L", "Lys": "K", "Met": "M", "Phe": "F", "Pro": "P", "Ser": "S",
       "Thr": "T", "Trp": "W", "Tyr": "Y", "Val": "V"}


def parse_missense(hgvs_p: str | None) -> tuple[str, int, str] | None:
    """'p.Val600Glu' or 'p.V600E' -> ('V', 600, 'E'); None for non-missense."""
    if not hgvs_p:
        return None
    m = re.match(r"p\.\(?([A-Z][a-z]{2}|[A-Z])(\d+)([A-Z][a-z]{2}|[A-Z])\)?$", hgvs_p)
    if not m:
        return None
    ref, pos, alt = m.groups()
    ref, alt = AA3.get(ref, ref), AA3.get(alt, alt)
    return (ref, int(pos), alt) if ref != alt else None


class ESMScorer:
    def __init__(self, sequences: dict[str, str], model_id: str = "facebook/esm2_t33_650M_UR50D",
                 device: str = "cuda"):
        self.seqs, self.model_id, self.device = sequences, model_id, device
        self._tok = self._model = None

    def _load(self):  # pragma: no cover - optional heavy dependency
        from transformers import AutoTokenizer, EsmForMaskedLM
        self._tok = AutoTokenizer.from_pretrained(self.model_id)
        self._model = EsmForMaskedLM.from_pretrained(self.model_id).eval().to(self.device)

    def score(self, v: Variant) -> float | None:  # pragma: no cover
        import torch
        mm = parse_missense(v.hgvs_p)
        seq = self.seqs.get(v.gene)
        if mm is None or seq is None:
            return None
        ref, pos, alt = mm
        if pos > len(seq) or seq[pos - 1] != ref:
            return None  # transcript mismatch -> refuse rather than guess
        if self._model is None:
            self._load()
        masked = seq[: pos - 1] + self._tok.mask_token + seq[pos:]
        ids = self._tok(masked, return_tensors="pt").to(self.device)
        with torch.inference_mode():
            logits = self._model(**ids).logits[0, pos]  # +1 for <cls>, -1 for 1-based => index pos
        lp = torch.log_softmax(logits, -1)
        return float(lp[self._tok.convert_tokens_to_ids(alt)] - lp[self._tok.convert_tokens_to_ids(ref)])
