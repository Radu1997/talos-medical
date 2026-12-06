def scenario_label(haplotype_status):
    if haplotype_status == "phased":
        return "explicit phased haplotype"
    if haplotype_status == "unphased":
        return "unphased scenario"
    return "unknown haplotype scenario"
