def growth_result(request, lineages):
    """Return growth result summary for a request and lineages."""
    return {
        "case_id": request["case_id"],
        "lineages_generated": len(lineages),
        "status": "completed" if len(lineages) > 0 else "empty",
    }
