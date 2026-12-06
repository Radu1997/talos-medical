from copy import deepcopy


def _is_pos_int(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, int) and v > 0:
        return True
    return False


def _norm_version(rec):
    if 'version' not in rec:
        return None
    v = rec['version']
    if v is None:
        return None
    if not _is_pos_int(v):
        raise ValueError('invalid version')
    return v


def _supported_transcript(rec):
    if not isinstance(rec, dict):
        return False
    tid = rec.get('id')
    if not isinstance(tid, str) or tid == '':
        return False
    tr = rec.get('Translation')
    if not isinstance(tr, dict) or len(tr) == 0:
        return False
    return True


def _supported_consequence(rec, supported_ids):
    if not isinstance(rec, dict):
        return False
    tid = rec.get('transcript_id')
    if not isinstance(tid, str) or tid not in supported_ids:
        return False
    if not _is_pos_int(rec.get('cds_start')):
        return False
    if not _is_pos_int(rec.get('cds_end')):
        return False
    if rec.get('cds_start') != rec.get('cds_end'):
        return False
    return True


def _is_canonical(rec):
    v = rec.get('is_canonical')
    if v is True:
        return True
    if isinstance(v, int) and not isinstance(v, bool) and v == 1:
        return True
    return False


def select_coding_transcript(transcripts, consequences):
    if not isinstance(transcripts, list):
        raise ValueError('transcripts must be list')
    if not isinstance(consequences, list):
        raise ValueError('consequences must be list')

    by_id = {}
    for rec in transcripts:
        if not _supported_transcript(rec):
            continue
        _norm_version(rec)
        tid = rec.get('id')
        if tid in by_id:
            if by_id[tid] != rec:
                raise ValueError('conflicting duplicate transcript id')
        else:
            by_id[tid] = rec

    supported_ids = set(by_id.keys())

    cons_by_tid = {}
    for rec in consequences:
        if not _supported_consequence(rec, supported_ids):
            continue
        tid = rec.get('transcript_id')
        if tid in cons_by_tid:
            if cons_by_tid[tid] != rec:
                raise ValueError('conflicting consequences for transcript')
        else:
            cons_by_tid[tid] = rec

    candidate_ids = []
    for tid in by_id.keys():
        if tid in cons_by_tid:
            candidate_ids.append(tid)

    if len(candidate_ids) == 0:
        raise ValueError('no candidates')

    candidate_ids = sorted(candidate_ids)

    selected_id = None
    for tid in candidate_ids:
        if _is_canonical(by_id[tid]):
            selected_id = tid
            break

    if selected_id is not None:
        selection = 'reference_canonical_preference'
    else:
        selected_id = candidate_ids[0]
        selection = 'reference_lexical_fallback'

    selected_transcript = deepcopy(by_id[selected_id])
    selected_consequence = deepcopy(cons_by_tid[selected_id])

    version = _norm_version(by_id[selected_id])
    if version is None:
        version_status = 'missing'
    else:
        version_status = 'known'

    audit = {
        'candidate_transcripts': candidate_ids,
        'ambiguous': len(candidate_ids) > 1,
        'patient_isoform_verified': False,
        'transcript_version': version,
        'version_status': version_status,
        'selection': selection,
    }

    return (selected_transcript, selected_consequence, audit)
