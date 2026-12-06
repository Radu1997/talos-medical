def deviation_span(lineages):
    values = []
    for item in lineages:
        if isinstance(item, dict):
            values.append(item.get("deviation"))
        else:
            values.append(item)
    if not values:
        return 0.0
    return max(values) - min(values)
