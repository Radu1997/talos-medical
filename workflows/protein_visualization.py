"""Render individual Boltz protein structures as confidence-coloured CA traces."""
from __future__ import annotations

import json
from pathlib import Path

import gemmi
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / "experiments/fold-cache/index.json"
OUT = ROOT / "experiments/protein-structures"


def _chains(path):
    structure = gemmi.read_structure(str(path))
    model = structure[0]
    chains = []
    for chain in model:
        atoms = [atom for residue in chain for atom in residue
                 if atom.name == "CA" and atom.pos.x is not None]
        if not atoms:
            continue
        xyz = np.array([[atom.pos.x, atom.pos.y, atom.pos.z] for atom in atoms], dtype=float)
        plddt = np.array([atom.b_iso if atom.b_iso is not None else 0.0 for atom in atoms], dtype=float)
        chains.append((chain.name, xyz, plddt))
    return chains


def render(cif_path, out_png, width=6.2, height=6.2, dpi=110):
    chains = _chains(cif_path)
    if not chains:
        raise ValueError("No CA atoms in structure")
    fig = plt.figure(figsize=(width, height), dpi=dpi, facecolor="#0f1115")
    ax = fig.add_subplot(111, projection="3d")
    ax.set_facecolor("#0f1115")
    values = np.concatenate([plddt for _, _, plddt in chains])
    mean_plddt = float(values.mean()) if len(values) else 0.0
    vmin = float(np.percentile(values, 2)) if len(values) else 0.0
    vmax = float(np.percentile(values, 98)) if len(values) else 100.0
    for name, xyz, plddt in chains:
        ax.plot(xyz[:, 0], xyz[:, 1], xyz[:, 2], color="#3a4656", linewidth=0.7, zorder=1)
        ax.scatter(xyz[:, 0], xyz[:, 1], xyz[:, 2], c=plddt, cmap="RdYlBu_r",
                   vmin=vmin, vmax=vmax, s=7, linewidths=0, zorder=2, depthshade=False)
    total = sum(len(xyz) for _, xyz, _ in chains)
    fig.text(0.5, 0.94, f"Boltz model · {total} residues · mean pLDDT {mean_plddt:.1f}",
             ha="center", va="top", color="#f2f4f8", fontsize=10, fontweight=600)
    fig.text(0.5, 0.03, "CA backbone · colour = per-residue pLDDT (red high, blue low)",
             ha="center", va="bottom", color="#8a8a8f", fontsize=8)
    ax.set_axis_off()
    ax.set_box_aspect((np.ptp([c[1][:, 0] for c in chains]) if chains else 1,
                       np.ptp([c[1][:, 1] for c in chains]) if chains else 1,
                       np.ptp([c[1][:, 2] for c in chains]) if chains else 1))
    plt.subplots_adjust(left=0, right=1, top=0.88, bottom=0.08)
    fig.savefig(out_png, facecolor="#0f1115", bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    return mean_plddt


def build_index():
    data = json.loads(CACHE.read_bytes())
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for row in data["rows"]:
        cif = ROOT / row["cif"]
        png = OUT / (row["job_id"] + ".png")
        try:
            mean_plddt = render(cif, png)
            rows.append({"job_id": row["job_id"], "gene": row.get("gene"),
                         "uniprot": row.get("uniprot"), "mutation": row.get("mutation"),
                         "length": row["length"], "cif": row["cif"],
                         "png": str(png.relative_to(ROOT)), "mean_plddt": mean_plddt})
        except Exception as exc:  # noqa: BLE001
            rows.append({"job_id": row["job_id"], "gene": row.get("gene"),
                         "uniprot": row.get("uniprot"), "mutation": row.get("mutation"),
                         "length": row["length"], "cif": row["cif"],
                         "png": None, "error": type(exc).__name__ + ": " + str(exc)[:300]})
    (OUT / "index.json").write_text(json.dumps(
        {"clinical_release": False, "status": "protein_structure_visualizations",
         "structures": rows, "note": "Predicted structures; colour shows model confidence, not experimental resolution."},
        indent=2, sort_keys=True) + "\n")
    return rows


if __name__ == "__main__":
    rows = build_index()
    print(json.dumps({"structures": len(rows),
                      "rendered": sum(row["png"] is not None for row in rows)}, indent=2))
