def deviation_stats(lineages):
    n = len(lineages)
    if n == 0:
        return {'n': 0, 'mean_deviation': 0.0, 'max_deviation': 0.0, 'progress_rate': 0.0}

    total = 0.0
    maximum = -1.0
    progress = 0

    for item in lineages:
        deviation = item['deviation']
        total = total + deviation
        if deviation > maximum:
            maximum = deviation
        if item['outcome'] == 'progress':
            progress = progress + 1

    return {
        'n': n,
        'mean_deviation': total / n,
        'max_deviation': maximum,
        'progress_rate': progress / n
    }
