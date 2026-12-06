def _as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def _text(value):
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return str(value)


def _norm(value):
    text = _text(value)
    if text is None:
        return None
    return text.strip().lower()


def _provenance(edge):
    prov = edge.get("provenance")
    if prov is None:
        return {"source": None, "unknown": True}
    if isinstance(prov, dict):
        out = {}
        for key in prov.keys():
            out[key] = prov.get(key)
        if "unknown" not in out:
            out["unknown"] = False
        return out
    return {"source": prov, "unknown": False}


def _unknown_record(kind, reason, edge_id):
    return {
        "kind": kind,
        "status": "unknown",
        "reason": reason,
        "edge_id": edge_id,
    }


def _classify_origin(edge, edge_id):
    origin = edge.get("specimen_origin")
    if origin is None:
        origin = edge.get("origin")
    norm = _norm(origin)
    if norm is None:
        return _unknown_record("specimen_origin", "missing_specimen_origin", edge_id)
    if norm in ("patient", "donor", "subject", "individual"):
        return {"kind": "specimen_origin", "status": "classified", "value": norm, "edge_id": edge_id}
    if norm in ("cell_line", "xenograft", "organoid", "pdx", "model"):
        return {"kind": "specimen_origin", "status": "classified", "value": norm, "edge_id": edge_id}
    return {"kind": "specimen_origin", "status": "unrecognized", "value": norm, "edge_id": edge_id}


def _classify_site(edge, edge_id):
    site = edge.get("tissue_site")
    if site is None:
        site = edge.get("site")
    norm = _norm(site)
    if norm is None:
        return _unknown_record("tissue_site", "missing_tissue_site", edge_id)
    return {"kind": "tissue_site", "status": "classified", "value": norm, "edge_id": edge_id}


def _classify_expression(edge, edge_id):
    expr = edge.get("expression")
    if expr is None:
        return _unknown_record("expression", "missing_expression", edge_id)
    if isinstance(expr, dict):
        level = expr.get("level")
        norm = _norm(level)
        if norm is None:
            return _unknown_record("expression", "missing_expression_level", edge_id)
        return {"kind": "expression", "status": "classified", "value": norm, "edge_id": edge_id}
    norm = _norm(expr)
    if norm is None:
        return _unknown_record("expression", "missing_expression", edge_id)
    return {"kind": "expression", "status": "classified", "value": norm, "edge_id": edge_id}


def _classify_interactions(edge, edge_id):
    inter = edge.get("interactions")
    if inter is None:
        return _unknown_record("interactions", "missing_interactions", edge_id)
    items = _as_list(inter)
    if len(items) == 0:
        return _unknown_record("interactions", "empty_interactions", edge_id)
    classified = []
    for item in items:
        if isinstance(item, dict):
            partner = item.get("partner")
            itype = item.get("type")
            classified.append({
                "partner": _text(partner),
                "type": _norm(itype),
                "unknown": partner is None or itype is None,
            })
        else:
            classified.append({"partner": _text(item), "type": None, "unknown": True})
    return {"kind": "interactions", "status": "classified", "value": classified, "edge_id": edge_id}


def _boltz_guard(edge, edge_id):
    if edge.get("boltz") is not None or edge.get("boltz_architecture") is not None:
        return {
            "kind": "boltz_architecture",
            "status": "unsupported",
            "reason": "boltz_architecture_inference_not_permitted",
            "edge_id": edge_id,
        }
    return None


def _patient_binding_guard(edge, edge_id):
    if edge.get("patient_specific_binding") is not None:
        return {
            "kind": "patient_specific_binding",
            "status": "unsupported",
            "reason": "patient_specific_binding_from_public_evidence_not_permitted",
            "edge_id": edge_id,
        }
    return None


def classify_linked_tissue_evidence(edges):
    if edges is None:
        return {
            "status": "unsupported",
            "reason": "missing_crossscale_evidence_edges_input",
            "records": [],
        }
    edge_list = _as_list(edges)
    records = []
    for index in range(len(edge_list)):
        edge = edge_list[index]
        if not isinstance(edge, dict):
            records.append(_unknown_record("edge", "non_mapping_edge", index))
            continue
        edge_id = edge.get("edge_id")
        if edge_id is None:
            edge_id = edge.get("id")
        if edge_id is None:
            edge_id = index
        prov = _provenance(edge)
        guard = _boltz_guard(edge, edge_id)
        if guard is not None:
            guard["provenance"] = prov
            records.append(guard)
            continue
        guard = _patient_binding_guard(edge, edge_id)
        if guard is not None:
            guard["provenance"] = prov
            records.append(guard)
            continue
        origin = _classify_origin(edge, edge_id)
        origin["provenance"] = prov
        records.append(origin)
        site = _classify_site(edge, edge_id)
        site["provenance"] = prov
        records.append(site)
        expr = _classify_expression(edge, edge_id)
        expr["provenance"] = prov
        records.append(expr)
        inter = _classify_interactions(edge, edge_id)
        inter["provenance"] = prov
        records.append(inter)
    return {"status": "ok", "records": records}


def crossscale_evidence_edges(edges):
    return classify_linked_tissue_evidence(edges)


def run_synthetic_tests():
    results = []

    full_edge = {
        "edge_id": "e1",
        "specimen_origin": "Patient",
        "tissue_site": "Lung",
        "expression": {"level": "High"},
        "interactions": [{"partner": "GENE_A", "type": "Binds"}],
        "provenance": {"source": "curated", "unknown": False},
    }
    out = classify_linked_tissue_evidence([full_edge])
    results.append(out.get("status") == "ok")
    recs = out.get("records")
    results.append(len(recs) == 4)
    kinds = []
    for r in recs:
        kinds.append(r.get("kind"))
    results.append("specimen_origin" in kinds)
    results.append("tissue_site" in kinds)
    results.append("expression" in kinds)
    results.append("interactions" in kinds)
    for r in recs:
        results.append(r.get("provenance").get("source") == "curated")

    unknown_edge = {"edge_id": "e2"}
    out2 = classify_linked_tissue_evidence([unknown_edge])
    recs2 = out2.get("records")
    results.append(len(recs2) == 4)
    for r in recs2:
        results.append(r.get("status") == "unknown")
        results.append(r.get("provenance").get("unknown") is True)

    boltz_edge = {"edge_id": "e3", "boltz": {"structure": "x"}, "provenance": {"source": "boltz"}}
    out3 = classify_linked_tissue_evidence([boltz_edge])
    recs3 = out3.get("records")
    results.append(len(recs3) == 1)
    results.append(recs3[0].get("status") == "unsupported")
    results.append(recs3[0].get("reason") == "boltz_architecture_inference_not_permitted")

    binding_edge = {"edge_id": "e4", "patient_specific_binding": True, "provenance": {"source": "public"}}
    out4 = classify_linked_tissue_evidence([binding_edge])
    recs4 = out4.get("records")
    results.append(len(recs4) == 1)
    results.append(recs4[0].get("status") == "unsupported")
    results.append(recs4[0].get("reason") == "patient_specific_binding_from_public_evidence_not_permitted")

    out5 = classify_linked_tissue_evidence(None)
    results.append(out5.get("status") == "unsupported")
    results.append(out5.get("reason") == "missing_crossscale_evidence_edges_input")

    out6 = crossscale_evidence_edges([full_edge])
    results.append(out6.get("status") == "ok")

    passed = True
    for r in results:
        if r is not True:
            passed = False
    return {"passed": passed, "checks": len(results)}
