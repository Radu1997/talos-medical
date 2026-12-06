"""Build case, search and degraded-mode responses for variant evidence consumers."""
def _case_sort_key(variant):
    return (variant["gene"], variant["hgvs"])


def variant_summary(document):
    effect_class = document["effect_class"]
    if effect_class == "frameshift":
        consequence_rank = 3
    elif effect_class == "nonsense":
        consequence_rank = 2
    elif effect_class == "missense":
        consequence_rank = 1
    elif effect_class == "synonymous":
        consequence_rank = 0
    else:
        raise ValueError("unknown effect_class: {!r}".format(effect_class))

    return {
        "doc_id": document["doc_id"],
        "gene": document["gene"],
        "hgvs": document["hgvs"],
        "effect_class": effect_class,
        "consequence_rank": consequence_rank,
        "grch38_position": document["grch38_position"],
        "pathogenicity": document["pathogenicity"],
        "pathogenicity_source": document["pathogenicity_source"],
        "clinvar_sig": document["clinvar_sig"],
        "cadd_phred": document["cadd_phred"],
    }


def search_response(total, documents):
    if isinstance(total, bool) or not isinstance(total, int):
        raise TypeError("total must be an integer, not bool")
    return {
        "total": total,
        "count": len(documents),
        "variants": [variant_summary(d) for d in documents],
    }


def case_response(case_id, documents):
    if not isinstance(case_id, str) or case_id == "":
        raise ValueError("case_id must be a non-empty string")
    variants = [variant_summary(d) for d in documents]
    variants.sort(key=_case_sort_key)
    return {
        "case_id": case_id,
        "count": len(documents),
        "variants": variants,
    }


def degraded_response(reason):
    if not isinstance(reason, str) or reason == "":
        raise ValueError("reason must be a non-empty string")
    return {
        "degraded": True,
        "reason": reason,
        "variants": [],
    }


def evidence_refs(documents):
    doc_ids = set()
    for document in documents:
        doc_id = document["doc_id"]
        if not isinstance(doc_id, str) or doc_id == "":
            raise ValueError("doc_id must be a non-empty string")
        doc_ids.add(doc_id)
    return sorted(doc_ids)
