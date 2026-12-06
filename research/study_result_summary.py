"""Pure module for summarizing ranked careplan study results.

This module exports exactly one public function:
    study_result_summary(ranked_careplans)
"""


def study_result_summary(ranked_careplans):
    """Return count, top careplan id, and top improvement probability.

    The top careplan is the first item encountered with rank == 1.
    """
    n = len(ranked_careplans)
    top_careplan = None
    top_probability = None

    for careplan in ranked_careplans:
        if careplan["rank"] == 1:
            top_careplan = careplan["id"]
            top_probability = careplan["improvement_probability"]
            break

    return {
        "n": n,
        "top_careplan": top_careplan,
        "top_probability": top_probability,
    }
