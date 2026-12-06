def message_target(kind):
    if kind == "growth_request":
        return "training_data"
    if kind == "field_request" or kind == "cohort":
        return "research"
    if kind == "field_patch":
        return "variant_mapping"
    return "unknown"
