"""All 25 ordered-set-partition toy CarePlans for OP, ST and CH."""


def _permutations(items):
    if not items:
        return [[]]
    rows = []
    for index, item in enumerate(items):
        for rest in _permutations(items[:index] + items[index + 1:]):
            rows.append([item] + rest)
    return rows


def _ordered_partitions(items):
    rows = []
    seen = set()
    for permutation in _permutations(items):
        for cuts in range(1 << (len(items) - 1)):
            phases = []
            group = [permutation[0]]
            for index in range(1, len(permutation)):
                if cuts & (1 << (index - 1)):
                    phases.append(group)
                    group = []
                group.append(permutation[index])
            phases.append(group)
            phases = [sorted(group, key=lambda code: ("OP", "ST", "CH").index(code)) for group in phases]
            signature = tuple(tuple(group) for group in phases)
            if signature not in seen:
                seen.add(signature)
                rows.append(phases)
    return rows


def enumerate_therapy_careplans():
    rows = []
    for mask in range(1, 8):
        modalities = [code for index, code in enumerate(("OP", "ST", "CH")) if mask & (1 << index)]
        for phases in _ordered_partitions(modalities):
            identity = "_then_".join("+".join(group) for group in phases)
            rows.append({"id": identity, "modalities": list(modalities), "phases": phases,
                         "resourceType": "CarePlan", "status": "draft", "intent": "proposal",
                         "observed": False, "provenance": "explicit_toy_assumption",
                         "eligibility_status": "unavailable", "clinical_recommendation": False})
    return rows
