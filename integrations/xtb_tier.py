"""xTB barrier tier: frame energies, constrained distance scans and provenance."""
from __future__ import annotations

from onkorag.core.numbers import positive_number as _positive
import re
import subprocess
from pathlib import Path

from onkorag.integrations.qm_backend import ENERGY_PATTERN, HARTREE_TO_KCAL, run_single_point

LEVEL = "GFN2-xTB"


def barrier_from_frames(frames, binary, workdir, timeout=600):
    """Barrier (kcal/mol) from explicit frames along a reaction path."""
    if not isinstance(frames, list) or len(frames) < 2:
        raise ValueError("frames must contain at least two XYZ strings")
    energies = [run_single_point(frame, binary=binary, timeout=timeout, workdir=workdir)["energy_hartree"]
                for frame in frames]
    barrier = (max(energies) - min(energies)) * HARTREE_TO_KCAL
    return {
        "status": "computed",
        "barrier_kcal": barrier,
        "energies_hartree": energies,
        "frames": len(frames),
        "level": LEVEL,
        "method": "frame_scan",
        "scope": "physics_derived; semiempirical barrier, not a measurement",
    }


def constrained_scan(system_xyz, atom_i, atom_j, distances, binary, workdir,
                     charge=0, timeout=600):
    """Constrained xTB geometry scan along one atom pair; returns a barrier."""
    if not isinstance(system_xyz, str) or system_xyz.strip() == "":
        raise ValueError("system_xyz must be a non-empty XYZ string")
    for index in (atom_i, atom_j):
        if isinstance(index, bool) or not isinstance(index, int) or index < 1:
            raise ValueError("atom indices must be positive integers")
    if atom_i == atom_j:
        raise ValueError("atom indices must differ")
    if not isinstance(distances, list) or len(distances) < 2:
        raise ValueError("distances must contain at least two values")
    distances = [_positive(value, "distance") for value in distances]
    if isinstance(charge, bool) or not isinstance(charge, int):
        raise ValueError("charge must be an integer")
    workdir = Path(workdir)
    if not workdir.is_dir():
        raise ValueError("workdir must be an existing directory")

    energies = []
    for distance in distances:
        (workdir / "input.xyz").write_text(system_xyz, encoding="utf-8")
        (workdir / "constrain.inp").write_text(
            "$constrain\n  force constant=1.0\n  distance: %d, %d, %.4f\n$end\n"
            % (atom_i, atom_j, distance), encoding="utf-8")
        command = [binary, "input.xyz", "--opt", "--input", "constrain.inp",
                   "--chrg", str(charge)]
        completed = subprocess.run(command, cwd=str(workdir), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=timeout)
        if completed.returncode != 0:
            raise RuntimeError("xTB constrained scan failed at %.3f A" % distance)
        matches = ENERGY_PATTERN.findall(completed.stdout)
        if not matches:
            raise RuntimeError("xTB output did not contain a total energy")
        energies.append(float(matches[-1]))
    return {
        "status": "computed",
        "barrier_kcal": (max(energies) - min(energies)) * HARTREE_TO_KCAL,
        "energies_hartree": energies,
        "distances_A": distances,
        "frames": len(distances),
        "level": LEVEL,
        "method": "constrained_distance_scan",
        "scope": "physics_derived; semiempirical barrier, not a measurement",
    }
