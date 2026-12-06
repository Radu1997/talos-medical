"""Link source material to final reports only with independent interpretation."""
from copy import deepcopy


def _unique_rows(rows, keys):
    if not isinstance(rows, list):
        raise ValueError("resource lists required")
    ids = set()
    for row in rows:
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key] for key in keys):
            raise ValueError("complete resource identity required")
        if row["id"] in ids:
            raise ValueError("duplicate resource id")
        ids.add(row["id"])


def link_independent_diagnostics(specimens, imaging_studies, reports):
    _unique_rows(specimens, ("id", "patient", "collector"))
    _unique_rows(imaging_studies, ("id", "patient", "modality", "acquisition_person"))
    _unique_rows(reports, ("id", "patient", "kind", "interpreter"))
    specimen_by_id = {row["id"]: row for row in specimens}
    image_by_id = {row["id"]: row for row in imaging_studies}
    linked = []
    unresolved = []
    for report in reports:
        if report.get("status") != "final" or report["kind"] not in {"pathology", "radiology"}:
            raise ValueError("final pathology or radiology report required")
        key = "specimen_id" if report["kind"] == "pathology" else "study_id"
        source_id = report.get(key)
        if not isinstance(source_id, str) or not source_id:
            raise ValueError("report source required")
        source = specimen_by_id.get(source_id) if report["kind"] == "pathology" else image_by_id.get(source_id)
        if source is None or source["patient"] != report["patient"]:
            unresolved.append({"report_id": report["id"], "reason": "source_not_found_or_patient_mismatch"})
            continue
        acquisition_actor = source["collector"] if report["kind"] == "pathology" else source["acquisition_person"]
        if report["interpreter"] == acquisition_actor:
            unresolved.append({"report_id": report["id"], "reason": "interpreter_not_independent"})
            continue
        row = deepcopy(report)
        row.update(source_id=source_id, independently_interpreted=True)
        linked.append(row)
    status = "linked" if linked and not unresolved else "partial" if linked else "unresolved"
    return {"status": status, "linked_reports": linked, "unresolved": unresolved,
            "clinical_interpretation_inferred": False}
