def vaf_to_zygosity(vaf):
    if vaf >= 0.8:
        return "homozygous"
    if vaf >= 0.2:
        return "heterozygous"
    return "absent"
