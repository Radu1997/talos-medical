def dosage_effect(zygosity, effect):
    if zygosity == "homozygous":
        return effect
    elif zygosity == "heterozygous":
        return effect / 2
    elif zygosity == "absent":
        return 0.0
