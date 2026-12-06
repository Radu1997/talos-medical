def near_splice_site(position, exons, margin):
    for start, end in exons:
        if abs(position - (start - 1)) <= margin or abs(position - end) <= margin:
            return True
    return False
