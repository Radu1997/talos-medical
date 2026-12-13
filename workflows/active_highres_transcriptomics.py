"""Native 256x256 tissue-derived MRI and aligned 16x16 spatial transcriptomics.

This is a new, resumable model-artifact set for the same 1,000 synthetic patients.
It does not overwrite the old 16x16 model, call a VAE, or claim acquired imaging.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from onkorag.imaging.native_tissue_mri import native_geometry, native_tissue_mri_png, pool_geometry
from onkorag.imaging.synthetic_spatial import CELL_TYPES, dominant_tissue
from onkorag.workflows import active_spatial_transcriptomics as active

OUT = active.COHORT / "spatial-mechanistic-256"


def spatial_index(output_dir=OUT):
    return active.spatial_index(output_dir)


def read_patient_timeline(patient, output_dir=OUT):
    return active.read_patient_timeline(patient, output_dir)


def read_sample(patient, day, output_dir=OUT):
    return active.read_sample(patient, day, output_dir)


def materialize(patient=None, day=None, *, cohort_dir=active.COHORT, output_dir=OUT,
                geometry_size=256, transport_steps=240, library_size=1200, resume=True):
    return active.materialize(
        patient, day, cohort_dir=cohort_dir, output_dir=output_dir, size=16,
        geometry_size=geometry_size, transport_steps=transport_steps,
        library_size=library_size, resume=resume,
    )


def mri_path(patient, day, output_dir=OUT):
    patient = active._patient_id(patient)
    if isinstance(day, bool) or not isinstance(day, int) or not 0 <= day <= 10000:
        raise ValueError("invalid native MRI day")
    return Path(output_dir) / "mri" / patient / f"day-{day}.png"


def mri_png(sample, output_dir=OUT):
    """Read an exported PNG, or deterministically render a missing native image."""
    if sample.get("native_geometry_size", 16) <= 16:
        raise ValueError("native MRI is unavailable for a legacy 16x16 sample")
    path = mri_path(sample["patient"], sample["day"], output_dir)
    if path.is_file():
        png = path.read_bytes()
        if hashlib.sha256(png).hexdigest() != sample["mri_render_sha256"]:
            raise ValueError("exported native MRI does not match its timestamp")
        return png
    return native_tissue_mri_png(sample)


def export_mris(output_dir=OUT):
    """Export every journal timestamp as a directly viewable, resumable PNG."""
    output_dir = Path(output_dir)
    rows = active._resume_rows(output_dir)
    manifest = active._json(output_dir / "manifest.json")
    files = skipped = total_bytes = 0
    for patient_index, patient in enumerate(sorted({row["patient"] for row in rows})):
        artifact_rows = [row for row in rows if row["patient"] == patient]
        with np.load(output_dir / "samples" / f"{patient}.npz", allow_pickle=False) as source:
            data = {name: source[name] for name in (
                "sample_ids", "geometry_growth", "native_geometry_size", "mri_render_sha256",
            )}
        for row in artifact_rows:
            matches = np.flatnonzero(data["sample_ids"] == row["sample_id"])
            if len(matches) != 1:
                raise ValueError("native MRI export timestamp linkage failed")
            index = int(matches[0])
            sample = {
                "patient": patient, "day": row["day"],
                "geometry_growth": float(data["geometry_growth"][index]),
                "native_geometry_size": int(data["native_geometry_size"][index]),
            }
            png = native_tissue_mri_png(sample)
            if hashlib.sha256(png).hexdigest() != row["mri_render_sha256"]:
                raise ValueError("native MRI export bytes do not match their timestamp")
            path = mri_path(patient, row["day"], output_dir)
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists():
                if hashlib.sha256(path.read_bytes()).hexdigest() != row["mri_render_sha256"]:
                    raise ValueError("refusing to overwrite a mismatched native MRI")
                skipped += 1
            else:
                temporary = path.with_suffix(".tmp.png")
                try:
                    temporary.write_bytes(png)
                    temporary.replace(path)
                finally:
                    temporary.unlink(missing_ok=True)
            files += 1
            total_bytes += path.stat().st_size
        if (patient_index + 1) % 100 == 0 or patient_index + 1 == len({row["patient"] for row in rows}):
            print(json.dumps({"mri_files": files, "timestamps_total": len(rows)}), flush=True)
    result = {
        "status": "passed", "patients": len({row["patient"] for row in rows}),
        "timestamps": len(rows), "files": files, "written": files - skipped,
        "existing_verified": skipped, "bytes": total_bytes, "sha256_verified": True,
        "native_geometry_size": manifest["native_geometry_size"], "png_size": [512, 512],
        "path_pattern": "mri/<patient>/day-<day>.png", "observed": False, "clinical_release": False,
    }
    active._atomic_json(output_dir / "mri-export.json", result)
    return result


VERIFICATION_CONTRACT = "native-cell-fraction-pooling-v1"


def _completed_geometry_checks(output_dir, rows, geometry_size):
    path = output_dir / "native-geometry-verification.jsonl"
    if not path.is_file():
        return {}
    grouped = {}
    for row in rows:
        grouped.setdefault(row["patient"], []).append(row)
    completed = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line:
            continue
        check = active._json_line(line)
        patient = check["patient"]
        if patient in completed or patient not in grouped:
            raise ValueError("native verification journal contains an unknown or duplicate patient")
        artifact_rows = grouped[patient]
        expected = {
            "contract": VERIFICATION_CONTRACT, "native_geometry_size": geometry_size,
            "samples": len(artifact_rows), "sample_ids": sorted(row["sample_id"] for row in artifact_rows),
            "artifact_sha256": sorted({row["sha256"] for row in artifact_rows}),
        }
        if any(check.get(key) != value for key, value in expected.items()):
            raise ValueError("native verification resume state does not match its artifacts")
        completed[patient] = check
    return completed


def verify(output_dir=OUT, *, geometry_size=256, mri_checks=8, cohort_dir=active.COHORT):
    """Independently regenerate and check every native/pooled timestamp geometry."""
    output_dir = Path(output_dir)
    if type(mri_checks) is not int or mri_checks < 0:
        raise ValueError("MRI checks must be a nonnegative integer")
    manifest = active._json(output_dir / "manifest.json")
    if manifest.get("native_geometry_size") != [geometry_size, geometry_size]:
        raise ValueError("unexpected native geometry in high-resolution artifact set")
    result = active.verify(output_dir, compare_legacy=False, mri_checks=0, cohort_dir=cohort_dir,
                           write_result=False)
    rows = active._resume_rows(output_dir)
    completed = _completed_geometry_checks(output_dir, rows, geometry_size)
    inputs = active.load_inputs(cohort_dir)
    records = {row["synthetic_person_id"]: row for row in inputs["records"]}
    compared = sum(check["samples"] for check in completed.values())
    mri_compared = sum(check["mri_byte_comparisons"] for check in completed.values())
    patients = sorted({row["patient"] for row in rows})
    for patient_index, patient in enumerate(patients):
        if patient in completed:
            continue
        artifact_rows = [row for row in rows if row["patient"] == patient]
        patient_mri_checks = 0
        with np.load(output_dir / "samples" / f"{patient}.npz", allow_pickle=False) as source:
            data = {name: source[name] for name in source.files}
        visits = {visit["day"]: visit for visit in records[patient]["visits"]}
        for row in artifact_rows:
            matches = np.flatnonzero(data["sample_ids"] == row["sample_id"])
            if len(matches) != 1 or row["day"] not in visits:
                raise ValueError("high-resolution timestamp linkage failed")
            index = int(matches[0])
            expected_growth = (visits[row["day"]]["ftv_cm3"] / records[patient]["baseline_ftv_cm3"]) ** (1 / 3)
            if not np.isclose(data["geometry_growth"][index], expected_growth, rtol=0, atol=1e-12):
                raise ValueError("high-resolution FTV growth linkage failed")
            native = native_geometry(patient, expected_growth, size=geometry_size)
            pooled = pool_geometry(native, size=16)
            native_hash = active._geometry_hash(native["composition"])
            transport_hash = active._geometry_hash(pooled["composition"])
            if (native_hash != row["geometry_sha256"] or transport_hash != row["transport_geometry_sha256"]
                    or str(data["geometry_sha256"][index]) != native_hash
                    or str(data["transport_geometry_sha256"][index]) != transport_hash
                    or int(data["native_geometry_size"][index]) != geometry_size):
                raise ValueError("independent native geometry regeneration failed")
            yy, xx = np.indices((16, 16))
            spot_rows, spot_columns = yy.ravel(), xx.ravel()
            if (not np.array_equal(data["rows"], spot_rows)
                    or not np.array_equal(data["columns"], spot_columns)):
                raise ValueError("spatial spot coordinates changed")
            classes = dominant_tissue(pooled)
            expected_classes = np.array([str(classes[y, x]) for y, x in zip(spot_rows, spot_columns)])
            expected_cells = np.array([
                max(CELL_TYPES, key=lambda name, y=y, x=x: pooled["composition"][name][y, x])
                for y, x in zip(spot_rows, spot_columns)
            ])
            if (not np.array_equal(data["tissue_classes"][index], expected_classes)
                    or not np.array_equal(data["cell_types"][index], expected_cells)):
                raise ValueError("pooled tissue classes or dominant cells are not aligned")
            compared += 1
            if compared <= mri_checks:
                sample = active.read_sample(patient, row["day"], output_dir)
                png = native_tissue_mri_png(sample, geometry=native)
                if hashlib.sha256(png).hexdigest() != row["mri_render_sha256"]:
                    raise ValueError("native MRI bytes do not match their timestamp")
                mri_compared += 1
                patient_mri_checks += 1
        check = {
            "patient": patient, "contract": VERIFICATION_CONTRACT,
            "native_geometry_size": geometry_size, "samples": len(artifact_rows),
            "sample_ids": sorted(row["sample_id"] for row in artifact_rows),
            "artifact_sha256": sorted({row["sha256"] for row in artifact_rows}),
            "mri_byte_comparisons": patient_mri_checks,
        }
        with (output_dir / "native-geometry-verification.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(check, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
        if (patient_index + 1) % 50 == 0 or patient_index + 1 == len(patients):
            print(json.dumps({"native_timestamps_verified": compared, "timestamps_total": len(rows)}), flush=True)
    if compared != len(rows) or mri_compared != min(mri_checks, len(rows)):
        raise ValueError("native verification is incomplete or MRI check count differs from its resume state")
    result.update({
        "native_geometry_samples_compared": compared,
        "native_geometry_size": [geometry_size, geometry_size],
        "transport_grid": [16, 16],
        "geometry_pooling": "mean_cell_fractions_per_spot",
        "mri_byte_comparisons": mri_compared,
        "legacy_geometry_comparison": "not_applicable_new_native_resolution_model",
    })
    active._atomic_json(output_dir / "verification.json", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--patient")
    parser.add_argument("--day", type=int)
    parser.add_argument("--cohort", type=Path, default=active.COHORT)
    parser.add_argument("--output", type=Path, default=OUT)
    parser.add_argument("--geometry-size", type=int, default=256)
    parser.add_argument("--transport-steps", type=int, default=240)
    parser.add_argument("--library-size", type=int, default=1200)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--export-mris", action="store_true")
    parser.add_argument("--mri-checks", type=int, default=8)
    args = parser.parse_args()
    if args.verify:
        result = verify(args.output, geometry_size=args.geometry_size,
                        mri_checks=args.mri_checks, cohort_dir=args.cohort)
    elif args.export_mris:
        result = export_mris(args.output)
    else:
        result = materialize(args.patient, args.day, cohort_dir=args.cohort, output_dir=args.output,
                             geometry_size=args.geometry_size, transport_steps=args.transport_steps,
                             library_size=args.library_size)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
