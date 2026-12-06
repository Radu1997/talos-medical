'''Flatten per-track AlphaGenome predictions into spatial embedding rows.'''
import math


def _clean_text(value):
    if not isinstance(value, str):
        return False
    stripped = value.strip()
    return stripped != '' and stripped == value


def _is_valid_score(value):
    if value is None:
        return True
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    return False


def spatial_embedding_rows(case_id, gene, hgvs, regulatory_prediction):
    '''Return one row per track for a validated spatial embedding request.'''
    if not _clean_text(case_id):
        raise ValueError('case_id must be a clean non-empty string')
    if not _clean_text(gene):
        raise ValueError('gene must be a clean non-empty string')
    if not _clean_text(hgvs):
        raise ValueError('hgvs must be a clean non-empty string')

    if not isinstance(regulatory_prediction, dict):
        raise ValueError('regulatory_prediction must be a dict')
    if 'tracks' not in regulatory_prediction:
        raise ValueError('regulatory_prediction must contain tracks')
    tracks = regulatory_prediction['tracks']
    if not isinstance(tracks, list) or len(tracks) == 0:
        raise ValueError('tracks must be a non-empty list')

    rows = []
    for track in tracks:
        if not isinstance(track, dict):
            raise ValueError('each track must be a dict')
        if 'modality' not in track or not _clean_text(track['modality']):
            raise ValueError('modality must be a clean non-empty string')
        if 'track' not in track or not _clean_text(track['track']):
            raise ValueError('track must be a clean non-empty string')
        if 'quantile_score' not in track:
            raise ValueError('quantile_score is required')
        if 'raw_score' not in track:
            raise ValueError('raw_score is required')
        quantile_score = track['quantile_score']
        raw_score = track['raw_score']
        if not _is_valid_score(quantile_score):
            raise ValueError('quantile_score must be None or finite int/float')
        if not _is_valid_score(raw_score):
            raise ValueError('raw_score must be None or finite int/float')
        rows.append({
            'case_id': case_id,
            'gene': gene,
            'hgvs': hgvs,
            'modality': track['modality'],
            'track': track['track'],
            'quantile_score': quantile_score,
            'raw_score': raw_score,
        })
    return rows
