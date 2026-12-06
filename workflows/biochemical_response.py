"""Shared biochemical response mapping used by synthetic generators A and B."""
from __future__ import annotations

from onkorag.integrations.synthetic_physics import adjustment

BIOCHEMICAL = {"beta_A": 0.08, "beta_B": 0.60, "beta_M": 0.10, "B_bar": 0.5582}


def biochemical_effect(A, B, M):
    """Return the shared, generator-independent biochemical response scalar."""
    return adjustment(A, B, M, BIOCHEMICAL["beta_A"], BIOCHEMICAL["beta_B"],
                      BIOCHEMICAL["beta_M"], BIOCHEMICAL["B_bar"])
