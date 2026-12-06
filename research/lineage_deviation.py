import random


def synthesize_deviated_lineages(anchors, n=1000, sigma=0.1, seed=0):
    rng = random.Random(seed)
    lineages = []
    for _ in range(n):
        idx = rng.randrange(len(anchors))
        anchor = anchors[idx]

        condition = {}
        for key, value in anchor["condition"].items():
            base = float(value)
            delta = rng.gauss(0.0, sigma * max(1.0, abs(base)))
            new = base + delta
            if base >= 0.0:
                new = max(0.0, new)
            else:
                new = min(0.0, new)
            condition[key] = new

        careplan = anchor["careplan"].copy()
        careplan_error = 0.0

        if rng.random() < 0.5:
            careplan["therapy"] = "wrong-" + str(careplan["therapy"])
            careplan_error = 1.0

        if rng.random() < 0.5:
            careplan["dose"] = float(careplan["dose"]) * rng.uniform(0.5, 1.5)
            careplan_error = 1.0

        careplan["dose"] = float(careplan["dose"])

        condition_error = 0.0
        for key, value in anchor["condition"].items():
            base = float(value)
            new = condition[key]
            condition_error += abs(new - base) / max(1.0, abs(base))
        condition_error = condition_error / max(1, len(condition))

        deviation = min(1.0, condition_error + careplan_error)
        progression_probability = deviation
        outcome = "progress" if rng.random() < progression_probability else "regress"

        lineages.append({
            "anchor_index": idx,
            "condition": condition,
            "careplan": careplan,
            "deviation": deviation,
            "progression_probability": progression_probability,
            "outcome": outcome
        })

    return lineages
