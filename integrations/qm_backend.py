"""Bounded xTB single-point adapter for physics-derived barriers.

Runs an external binary with an argument array (never a shell), in a temporary
directory, with a hard timeout. Parses the total energy from xTB output. A
runner callable can be injected for tests so no binary is required.
"""
from onkorag.core.numbers import positive_number as _positive
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ENERGY_PATTERN = re.compile(r"TOTAL ENERGY\s+(-?\d+\.\d+)\s+Eh")
HARTREE_TO_KCAL = 627.509474


def available(binary="xtb"):
    return shutil.which(binary)


def _run(command, workdir, timeout, runner):
    if runner is not None:
        return runner(command, workdir, timeout)
    if shutil.which(command[0]) is None:
        raise RuntimeError("QM binary not available: " + command[0])
    completed = subprocess.run(command, cwd=workdir, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=timeout)
    return completed.returncode, completed.stdout + completed.stderr


def run_single_point(xyz_text, binary="xtb", timeout=60, runner=None, workdir=None):
    """Return {status, energy_hartree, command} for one structure.

    With an injected runner no file is written and workdir is passed through as
    None; real execution uses the given existing workdir or a temp directory.
    """
    if not isinstance(xyz_text, str) or xyz_text.strip() == "":
        raise ValueError("xyz_text must be a non-empty string")
    timeout = _positive(timeout, "timeout")
    command = [binary, "input.xyz", "--sp"]
    if runner is not None:
        returncode, output = runner(command, workdir, timeout)
    else:
        if workdir is not None:
            directory = Path(workdir)
            if not directory.is_dir():
                raise ValueError("workdir must be an existing directory")
            Path(directory, "input.xyz").write_text(xyz_text, encoding="utf-8")
            returncode, output = _run(command, str(directory), timeout, runner)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                Path(tmp, "input.xyz").write_text(xyz_text, encoding="utf-8")
                returncode, output = _run(command, tmp, timeout, runner)
    if returncode != 0:
        raise RuntimeError("QM single point failed with exit code " + str(returncode))
    matches = ENERGY_PATTERN.findall(output)
    if not matches:
        raise RuntimeError("QM output did not contain a total energy")
    energy = float(matches[-1])
    return {"status": "completed", "energy_hartree": energy, "command": command}


def barrier_from_frames(frames, binary="xtb", timeout=60, runner=None, workdir=None):
    """Return a barrier in kcal/mol from a list of XYZ frames along a path."""
    if not isinstance(frames, list) or len(frames) < 2:
        raise ValueError("frames must be a list with at least two structures")
    energies = [run_single_point(frame, binary=binary, timeout=timeout, runner=runner,
                                 workdir=workdir)["energy_hartree"]
                for frame in frames]
    barrier = (max(energies) - min(energies)) * HARTREE_TO_KCAL
    return {
        "status": "computed",
        "barrier_kcal": barrier,
        "energies_hartree": energies,
        "frames": len(frames),
        "binary": binary,
    }
