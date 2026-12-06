"""Build / load the public patient corpus.

out/
  bundles/<submitter_id>.json   MII-shaped FHIR Bundle
  index.jsonl                   one row per case: label, label quality, modality availability
  stats.json                    counts per project, label distribution, missingness
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from onkorag.core.domain import PatientCase
from onkorag.fhir.parser import parse_bundle
from onkorag.public.gdc import read_jsonl
from onkorag.public.mapping import derive_label, primary_diagnosis, to_bundle


def build(raw_dir: str | Path, out_dir: str | Path, cbio: dict[str, dict[str, str]] | None = None,
          proteins: dict[str, dict[str, float]] | None = None, window_days: int = 180) -> dict:
    raw, out = Path(raw_dir), Path(out_dir)
    (out / "bundles").mkdir(parents=True, exist_ok=True)
    cases = read_jsonl(raw / "cases.jsonl")
    muts, slides = defaultdict(list), defaultdict(list)
    for m in read_jsonl(raw / "mutations.jsonl"):
        muts[m.get("case", {}).get("case_id")].append(m)
    for f in read_jsonl(raw / "slides.jsonl"):
        for c in f.get("cases", []):
            slides[c.get("case_id")].append(f)

    rows = []
    for c in cases:
        if not c.get("diagnoses"):
            continue
        sid = c["submitter_id"]
        bundle, idx_date = to_bundle(c, muts.get(c["case_id"]), slides.get(c["case_id"]),
                                     (cbio or {}).get(sid), (proteins or {}).get(sid))
        lab = derive_label(primary_diagnosis(c), window_days)
        (out / "bundles" / f"{sid}.json").write_text(json.dumps(bundle))
        pc = parse_bundle(bundle, sid, index_date=idx_date)
        rows.append({"id": sid, "project": c.get("project", {}).get("project_id"), "entity": pc.entity,
                     "uicc": pc.uicc_stage, "label": lab.label, "label_quality": lab.quality,
                     "label_source": f"received_within_{window_days}d", "index_date": idx_date.isoformat(),
                     "n_variants": len(pc.variants), "biomarkers": sorted(pc.biomarkers),
                     "has_slide": bool(pc.imaging), "n_proteins": len(pc.proteins)})
    with (out / "index.jsonl").open("w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    stats = summarize(rows)
    (out / "stats.json").write_text(json.dumps(stats, indent=1))
    return stats


def summarize(rows: list[dict]) -> dict:
    n = len(rows) or 1
    by_proj = Counter(r["project"] for r in rows)
    return {
        "n_cases": len(rows),
        "by_project": dict(by_proj.most_common()),
        "by_entity": dict(Counter(r["entity"] for r in rows).most_common(15)),
        "label_quality": dict(Counter(r["label_quality"] for r in rows)),
        "top_labels": dict(Counter(r["label"] for r in rows if r["label"]).most_common(15)),
        "share_with_stage": round(sum(bool(r["uicc"]) for r in rows) / n, 3),
        "share_with_variants": round(sum(r["n_variants"] > 0 for r in rows) / n, 3),
        "share_with_slide": round(sum(r["has_slide"] for r in rows) / n, 3),
        "share_with_proteins": round(sum(r["n_proteins"] > 0 for r in rows) / n, 3),
    }


def load(out_dir: str | Path, qualities: tuple[str, ...] = ("explicit",)) -> list[PatientCase]:
    """PatientCases with board_label := received first-line therapy set, filtered by label quality."""
    out = Path(out_dir)
    cases = []
    for line in (out / "index.jsonl").open():
        r = json.loads(line)
        if r["label"] is None or r["label_quality"] not in qualities:
            continue
        bundle = json.loads((out / "bundles" / f"{r['id']}.json").read_text())
        pc = parse_bundle(bundle, r["id"], index_date=date.fromisoformat(r["index_date"]))
        pc.board_label = r["label"]
        cases.append(pc)
    return cases
