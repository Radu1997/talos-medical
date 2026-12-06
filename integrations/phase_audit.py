def phase_audit(variant):
    phase_value = variant.get('phase')
    zygosity_value = variant.get('zygosity')
    phase_known = isinstance(phase_value, str) and phase_value != ''
    zygosity_known = isinstance(zygosity_value, str) and zygosity_value != ''
    if phase_known:
        haplotype_status = 'phased'
    elif zygosity_known:
        haplotype_status = 'unphased'
    else:
        haplotype_status = 'unknown'
    return {
        'phase_known': phase_known,
        'zygosity_known': zygosity_known,
        'haplotype_status': haplotype_status,
    }
