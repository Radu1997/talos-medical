def _blank(x):
    return not isinstance(x, str) or x.strip() == ''


def _canon(chains):
    if not isinstance(chains, list):
        return None
    acc = {}
    for c in chains:
        if not isinstance(c, dict):
            return None
        h = c.get('sequence_hash')
        n = c.get('copy_count')
        if _blank(h):
            return None
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            return None
        acc[h] = acc.get(h, 0) + n
    return tuple(sorted(acc.items()))


def _identity(version, chains):
    if _blank(version):
        return None
    canon = _canon(chains)
    if canon is None:
        return None
    return (version, canon)


def _finite(v):
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return True
    if isinstance(v, float):
        return v == v and v not in (float('inf'), float('-inf'))
    return False


def resolve_crossscale_view_graph_v3(input):
    if not isinstance(input, dict):
        return {'nodes': [], 'edges': [], 'unresolved_node_ids': [], 'ambiguous_node_ids': []}
    nodes = input.get('nodes')
    if not isinstance(nodes, list):
        nodes = []
    artifacts = input.get('artifacts')
    if not isinstance(artifacts, list):
        artifacts = []
    refs = input.get('artifact_refs')
    if not isinstance(refs, list):
        refs = []
    confs = input.get('confidence')
    if not isinstance(confs, list):
        confs = []
    selections = input.get('selections')
    if not isinstance(selections, list):
        selections = []

    node_counts = {}
    for n in nodes:
        if isinstance(n, dict):
            nid = n.get('node_id')
            if isinstance(nid, str):
                node_counts[nid] = node_counts.get(nid, 0) + 1
    art_counts = {}
    for a in artifacts:
        if isinstance(a, dict):
            aid = a.get('artifact_id')
            if isinstance(aid, str):
                art_counts[aid] = art_counts.get(aid, 0) + 1

    art_by_id = {}
    for a in artifacts:
        if not isinstance(a, dict):
            continue
        aid = a.get('artifact_id')
        if _blank(aid):
            continue
        if art_counts.get(aid, 0) != 1:
            continue
        ident = _identity(a.get('protein_version'), a.get('chains'))
        if ident is None:
            continue
        art_by_id[aid] = ident

    refs_by_node = {}
    for r in refs:
        if not isinstance(r, dict):
            continue
        nid = r.get('node_id')
        if isinstance(nid, str):
            refs_by_node.setdefault(nid, []).append(r)

    sel_by_node = {}
    for s in selections:
        if not isinstance(s, dict):
            continue
        nid = s.get('node_id')
        aid = s.get('artifact_id')
        if isinstance(nid, str) and isinstance(aid, str):
            sel_by_node[nid] = aid

    conf_by_pair = {}
    for c in confs:
        if not isinstance(c, dict):
            continue
        nid = c.get('node_id')
        aid = c.get('artifact_id')
        v = c.get('value')
        if isinstance(nid, str) and isinstance(aid, str) and _finite(v):
            conf_by_pair[(nid, aid)] = v

    out_nodes = []
    unresolved = []
    ambiguous = []
    for idx, n in enumerate(nodes):
        if not isinstance(n, dict):
            fallback = 'malformed_node_' + str(idx)
            out_nodes.append({'node_id': fallback, 'state': 'unresolved', 'artifact_id': None,
                              'candidate_artifact_ids': [], 'confidence': None,
                              'reason': 'malformed node'})
            unresolved.append(fallback)
            continue
        nid = n.get('node_id')
        if _blank(nid):
            fallback = 'malformed_node_' + str(idx)
            out_nodes.append({'node_id': fallback, 'state': 'unresolved', 'artifact_id': None,
                              'candidate_artifact_ids': [], 'confidence': None,
                              'reason': 'missing or invalid node identity'})
            unresolved.append(fallback)
            continue
        dup = node_counts.get(nid, 0) != 1

        na = False
        if not dup:
            for r in refs_by_node.get(nid, []):
                if r.get('node_id') == nid and r.get('context_applicability') == 'not_applicable':
                    na = True
                    break
        if na:
            out_nodes.append({'node_id': nid, 'state': 'not_applicable', 'artifact_id': None,
                              'candidate_artifact_ids': [], 'confidence': None,
                              'reason': 'explicit not_applicable'})
            continue

        if dup:
            out_nodes.append({'node_id': nid, 'state': 'unresolved', 'artifact_id': None,
                              'candidate_artifact_ids': [], 'confidence': None,
                              'reason': 'duplicate node identity'})
            unresolved.append(nid)
            continue

        ident = _identity(n.get('expected_protein_version'), n.get('expected_chains'))
        if ident is None:
            out_nodes.append({'node_id': nid, 'state': 'unresolved', 'artifact_id': None,
                              'candidate_artifact_ids': [], 'confidence': None,
                              'reason': 'missing or invalid expected identity'})
            unresolved.append(nid)
            continue

        cand = []
        for r in refs_by_node.get(nid, []):
            aid = r.get('artifact_id')
            if not isinstance(aid, str) or aid == '':
                continue
            if aid in art_by_id and art_by_id[aid] == ident:
                if aid not in cand:
                    cand.append(aid)
        cand = sorted(cand)

        if len(cand) == 0:
            out_nodes.append({'node_id': nid, 'state': 'unresolved', 'artifact_id': None,
                              'candidate_artifact_ids': [], 'confidence': None,
                              'reason': 'no matching candidate artifact'})
            unresolved.append(nid)
            continue
        if len(cand) == 1:
            aid = cand[0]
            out_nodes.append({'node_id': nid, 'state': 'resolved', 'artifact_id': aid,
                              'candidate_artifact_ids': cand,
                              'confidence': conf_by_pair.get((nid, aid)),
                              'reason': 'single matching candidate'})
            continue
        sel = sel_by_node.get(nid)
        if isinstance(sel, str) and sel in cand:
            out_nodes.append({'node_id': nid, 'state': 'resolved', 'artifact_id': sel,
                              'candidate_artifact_ids': cand,
                              'confidence': conf_by_pair.get((nid, sel)),
                              'reason': 'selection resolved ambiguity'})
            continue
        out_nodes.append({'node_id': nid, 'state': 'ambiguous', 'artifact_id': None,
                          'candidate_artifact_ids': cand, 'confidence': None,
                          'reason': 'multiple matching candidates without valid selection'})
        ambiguous.append(nid)

    return {'nodes': out_nodes, 'edges': [], 'unresolved_node_ids': unresolved,
            'ambiguous_node_ids': ambiguous}
