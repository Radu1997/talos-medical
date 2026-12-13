"""Patient/donor-grouped split and training-only preprocessing contracts."""
from __future__ import annotations

import numpy as np

from .contract import ContractError, SPLITS, canonical_json, sha256_json


def _records(records):
    if not isinstance(records, list) or not records:
        raise ContractError("empty_cohort")
    identifiers = []
    for record in records:
        if not isinstance(record, dict) or not record.get("record_id") or not record.get("patient_id"):
            raise ContractError("invalid_split_record")
        identifiers.append(record["record_id"])
    if len(set(identifiers)) != len(identifiers):
        raise ContractError("duplicate_record_id")
    return records


def split_groups(records, duplicate_pairs=()):
    """Union every visit/section and explicit cross-release duplicate."""
    records = _records(records)
    by_id = {record["record_id"]: record for record in records}
    parent = {record_id: record_id for record_id in by_id}

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    def union(left, right):
        left, right = find(left), find(right)
        if left != right:
            parent[max(left, right)] = min(left, right)

    patient_first = {}
    donor_first = {}
    for record_id, record in by_id.items():
        if record["patient_id"] in patient_first:
            union(record_id, patient_first[record["patient_id"]])
        else:
            patient_first[record["patient_id"]] = record_id
        donor = record.get("source_donor_id")
        if donor:
            if donor in donor_first:
                union(record_id, donor_first[donor])
            else:
                donor_first[donor] = record_id
    for left, right in duplicate_pairs:
        if left not in by_id or right not in by_id:
            raise ContractError("unknown_duplicate_record")
        union(left, right)
    groups = {}
    for record_id in by_id:
        root = find(record_id)
        members = sorted(item for item in by_id if find(item) == root)
        group_id = "group-" + sha256_json(members)[:16]
        groups[record_id] = group_id
    return groups


def validate_splits(records, assignments, groups=None):
    records = _records(records)
    groups = groups or split_groups(records)
    by_id = {record["record_id"]: record for record in records}
    if set(assignments) != set(by_id) or any(split not in SPLITS for split in assignments.values()):
        raise ContractError("invalid_split_assignment")
    group_splits = {}
    for record_id, split in assignments.items():
        group = groups[record_id]
        if group in group_splits and group_splits[group] != split:
            raise ContractError("split_leakage")
        group_splits[group] = split
    return {
        "records": len(records), "groups": len(group_splits),
        "patients": {
            split: len({by_id[record_id]["patient_id"] for record_id, value in assignments.items() if value == split})
            for split in sorted(SPLITS)
        },
        "groups_by_split": {split: sorted(group for group, value in group_splits.items() if value == split)
                            for split in sorted(SPLITS)},
        "assignments": dict(sorted(assignments.items())), "group_assignments": dict(sorted(groups.items())),
        "canonical_sha256": sha256_json({"assignments": assignments, "groups": groups}),
    }


def fit_expression_normalizer(records, assignments):
    """Fit gene medians using training records only, never held-out outcomes."""
    records = _records(records)
    training = [record for record in records if assignments.get(record["record_id"]) == "train"]
    if not training:
        raise ContractError("insufficient_paired_patients")
    genes = sorted(set().union(*(set(record.get("expression", {})) for record in training)))
    if not genes:
        raise ContractError("missing_gene_expression")
    medians = {}
    for gene in genes:
        values = [record.get("expression", {}).get(gene) for record in training]
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value)
               for value in values):
            raise ContractError("invalid_training_expression")
        medians[gene] = float(np.median(np.asarray(values, dtype=np.float64)))
    result = {
        "method": "training_record_median_v1", "genes": genes, "medians": medians,
        "training_record_ids": sorted(record["record_id"] for record in training),
        "held_out_record_ids": sorted(record["record_id"] for record in records
                                      if assignments.get(record["record_id"]) != "train"),
    }
    result["normalizer_sha256"] = sha256_json(result)
    return result
