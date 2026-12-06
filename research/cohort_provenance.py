"""Pure deterministic cohort provenance module."""


def cohort_provenance(manifest, lineages):
    """Return synthesized provenance data."""
    return {
        "digest": manifest["digest"],
        "lineage_count": len(lineages),
        "source": "synthesized",
    }
