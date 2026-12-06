def study_metrics(studies):
    n = len(studies)
    with_top_careplan = 0
    for study in studies:
        result = study["result"]
        if result.get("top_careplan") is not None:
            with_top_careplan += 1
    return {"n": n, "with_top_careplan": with_top_careplan}
