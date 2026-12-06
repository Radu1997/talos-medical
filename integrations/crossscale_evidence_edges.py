def qualify_evidence_edges(payload):
    nodes = payload.get("nodes", [])
    edges = payload.get("edges", [])
    catalog = payload.get("catalog", [])

    node_ids = []
    for node in nodes:
        node_ids.append(node.get("id"))

    catalog_ids = []
    for entry in catalog:
        catalog_ids.append(entry.get("provenance_id"))

    fields = ["source", "target", "relation", "evidence_kind", "provenance_id"]
    valid_kinds = ["observed", "predicted", "toy_assumed"]

    qualified = []
    unresolved = []
    occurrence_counts = []
    count_keys = []
    count_values = []

    for edge in edges:
        well_shaped = True
        for field in fields:
            value = edge.get(field)
            if not isinstance(value, str) or value.strip() == "":
                well_shaped = False

        if not well_shaped:
            unresolved.append({"edge": edge, "reasons": ["malformed_edge"]})
            continue

        canonical = {
            "source": edge.get("source"),
            "target": edge.get("target"),
            "relation": edge.get("relation"),
            "evidence_kind": edge.get("evidence_kind"),
            "provenance_id": edge.get("provenance_id"),
        }

        reasons = []

        if canonical["evidence_kind"] not in valid_kinds:
            reasons.append("invalid_evidence_kind")

        source_count = 0
        for node_id in node_ids:
            if node_id == canonical["source"]:
                source_count = source_count + 1
        if source_count == 0:
            reasons.append("unresolved_source")
        elif source_count > 1:
            reasons.append("ambiguous_source")
            reasons.append("duplicate_node_id")

        target_count = 0
        for node_id in node_ids:
            if node_id == canonical["target"]:
                target_count = target_count + 1
        if target_count == 0:
            reasons.append("unresolved_target")
        elif target_count > 1:
            reasons.append("ambiguous_target")
            reasons.append("duplicate_node_id")

        provenance_found = False
        for catalog_id in catalog_ids:
            if catalog_id == canonical["provenance_id"]:
                provenance_found = True
        if not provenance_found:
            reasons.append("missing_provenance")

        unique_reasons = []
        for reason in reasons:
            if reason not in unique_reasons:
                unique_reasons.append(reason)
        sorted_reasons = sorted(unique_reasons)

        if len(sorted_reasons) == 0:
            qualified.append(canonical)
        else:
            unresolved.append({"edge": edge, "reasons": sorted_reasons})

        key = (
            canonical["source"],
            canonical["target"],
            canonical["relation"],
            canonical["evidence_kind"],
            canonical["provenance_id"],
        )
        found_index = -1
        for index in range(len(count_keys)):
            if count_keys[index] == key:
                found_index = index
        if found_index == -1:
            count_keys.append(key)
            count_values.append(1)
            occurrence_counts.append({"edge": canonical, "count": 1})
        else:
            count_values[found_index] = count_values[found_index] + 1
            occurrence_counts[found_index] = {
                "edge": occurrence_counts[found_index]["edge"],
                "count": count_values[found_index],
            }

    return {
        "qualified": qualified,
        "unresolved": unresolved,
        "occurrence_counts": occurrence_counts,
    }
