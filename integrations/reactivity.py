"""Heuristic warhead reactivity score (declared, not QM/ML).

Adds electron-withdrawing features around the electrophile to the declared
warhead tier. The score is an explicit toy assumption used only for ranking and
must never be reported as a measured rate.
"""
from rdkit import Chem

MODEL = "heuristic-reactivity-v1"

FEATURES = [
    ("fluorine", "[F]"),
    ("nitrile", "[NX1]#[CX2]"),
    ("nitro", "[N+](=O)[O-]"),
    ("sulfonyl", "S(=O)(=O)"),
    ("carbonyl", "[CX3](=O)[#6,#7,#8]"),
]


def _import_rdkit():
    return Chem


def reactivity_score(smiles, tier):
    """Return {status, score, tier, features, model, scope} or raise ValueError."""
    if not isinstance(smiles, str) or smiles.strip() == "" or smiles.strip() != smiles:
        raise ValueError("smiles must be a clean non-empty string")
    if isinstance(tier, bool) or not isinstance(tier, int) or tier not in (1, 2, 3):
        raise ValueError("tier must be an integer 1, 2 or 3")
    Chem = _import_rdkit()
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError("invalid SMILES")

    features = {}
    for name, smarts in FEATURES:
        pattern = Chem.MolFromSmarts(smarts)
        matches = mol.GetSubstructMatches(pattern) if pattern is not None else ()
        features[name] = len(matches)

    bonus = 0.5 * min(3, features["fluorine"] + features["nitrile"] + features["nitro"])
    score = float(tier) + bonus
    return {
        "status": "heuristic",
        "score": score,
        "tier": tier,
        "features": features,
        "model": MODEL,
        "scope": "explicit_toy_assumption; not a measured rate",
    }
