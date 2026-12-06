def allele_hgvs(chrom, pos, ref, alt):
    return str(chrom) + ":g." + str(pos) + ref + ">" + alt
