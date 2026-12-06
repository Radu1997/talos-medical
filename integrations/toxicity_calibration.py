'''Calibration of toxicity heuristics against margins and binary labels.'''
import math


def _validate_positive_finite_number(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + ' must be a finite positive number, not bool')
    if not math.isfinite(value) or value <= 0:
        raise ValueError(name + ' must be a finite positive number')


def _validate_threshold(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError('threshold must be a finite number in [0, 1], not bool')
    if not math.isfinite(value) or value < 0 or value > 1:
        raise ValueError('threshold must be a finite number in [0, 1]')


def _pair_prediction(pair):
    return pair[0]


def herg_risk_from_margin(margin):
    _validate_positive_finite_number(margin, 'margin')
    score = (2.0 - math.log10(margin)) / 3.0
    if score < 0.0:
        score = 0.0
    elif score > 1.0:
        score = 1.0
    if score >= 0.66:
        band = 'high'
    elif score >= 0.33:
        band = 'moderate'
    else:
        band = 'low'
    return {'score': score, 'band': band, 'method': 'ic50_margin'}


def binary_metrics(predictions, labels, threshold=0.5):
    if not isinstance(predictions, list) or not isinstance(labels, list):
        raise TypeError('predictions and labels must be lists')
    if len(predictions) == 0 or len(labels) == 0:
        raise ValueError('predictions and labels must be non-empty')
    if len(predictions) != len(labels):
        raise ValueError('predictions and labels must have equal length')
    _validate_threshold(threshold)
    tp = 0
    fp = 0
    tn = 0
    fn = 0
    n = len(predictions)
    for idx in range(n):
        pred = predictions[idx]
        if isinstance(pred, bool) or not isinstance(pred, (int, float)):
            raise ValueError('predictions must be finite numbers in [0, 1], not bool')
        if not math.isfinite(pred) or pred < 0 or pred > 1:
            raise ValueError('predictions must be finite numbers in [0, 1]')
        label = labels[idx]
        if isinstance(label, bool) or not isinstance(label, int):
            raise ValueError('labels must be integers 0 or 1, not bool')
        if label != 0 and label != 1:
            raise ValueError('labels must be integers 0 or 1')
        predicted = 1 if pred >= threshold else 0
        if predicted == 1 and label == 1:
            tp += 1
        elif predicted == 1 and label == 0:
            fp += 1
        elif predicted == 0 and label == 0:
            tn += 1
        else:
            fn += 1
    sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    accuracy = (tp + tn) / n
    return {'tp': tp, 'fp': fp, 'tn': tn, 'fn': fn,
            'sensitivity': sensitivity, 'specificity': specificity,
            'accuracy': accuracy, 'n': n}


def auc_score(predictions, labels):
    if not isinstance(predictions, list) or not isinstance(labels, list):
        raise TypeError('predictions and labels must be lists')
    n = len(predictions)
    if n == 0:
        raise ValueError('predictions and labels must be non-empty')
    if len(labels) != n:
        raise ValueError('predictions and labels must have equal length')
    positive_count = 0
    pairs = []
    for idx in range(n):
        pred = predictions[idx]
        if isinstance(pred, bool) or not isinstance(pred, (int, float)):
            raise ValueError('predictions must be finite numbers, not bool')
        if not math.isfinite(pred):
            raise ValueError('predictions must be finite')
        label = labels[idx]
        if isinstance(label, bool) or not isinstance(label, int):
            raise ValueError('labels must be integers 0 or 1, not bool')
        if label != 0 and label != 1:
            raise ValueError('labels must be integers 0 or 1')
        if label == 1:
            positive_count += 1
        pairs.append([pred, label])
    if positive_count == 0 or positive_count == n:
        raise ValueError('labels must contain both classes')
    pairs = sorted(pairs, key=_pair_prediction)
    sum_ranks_positive = 0.0
    i = 0
    while i < n:
        j = i + 1
        while j < n and pairs[j][0] == pairs[i][0]:
            j += 1
        avg_rank = (i + 1 + j) / 2.0
        group_positive_count = 0
        for k in range(i, j):
            if pairs[k][1] == 1:
                group_positive_count += 1
        sum_ranks_positive += avg_rank * group_positive_count
        i = j
    n_pos = positive_count
    n_neg = n - positive_count
    auc = (sum_ranks_positive - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)
    return float(auc)
