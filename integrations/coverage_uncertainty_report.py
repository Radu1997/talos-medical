def coverage_uncertainty_report(summary, confidence):
    '''Return coverage uncertainty report from summary and confidence.'''
    missing_confidence = 0
    for item in confidence:
        if item['confidence'] == 'unavailable':
            missing_confidence += 1
    return {
        'coverage_rate': summary['coverage_rate'],
        'missing_confidence': missing_confidence,
        'total': summary['total'],
    }
