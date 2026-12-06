def _is_nonempty_str(value):
    return isinstance(value, str) and len(value.strip()) > 0


def _is_nonempty_str_list(value):
    if not isinstance(value, list):
        return False
    if len(value) == 0:
        return False
    for item in value:
        if not _is_nonempty_str(item):
            return False
    return True


def _length_prefixed(value):
    return str(len(value)) + ':' + value


def _canonical_terms(terms):
    seen = {}
    for term in terms:
        if term not in seen:
            seen[term] = True
    ordered = sorted(seen.keys())
    return ordered


def _unique_first_seen(values):
    seen = {}
    result = []
    for value in values:
        if value not in seen:
            seen[value] = True
            result.append(value)
    return result


def _build_cache_key(assembly, variant_key, normalization_version, alphagenome_model, boltz_model, ontology_terms):
    parts = []
    parts.append(_length_prefixed(assembly))
    parts.append(_length_prefixed(variant_key))
    parts.append(_length_prefixed(normalization_version))
    parts.append(_length_prefixed(alphagenome_model))
    parts.append(_length_prefixed(boltz_model))
    parts.append(_length_prefixed(str(len(ontology_terms))))
    for term in ontology_terms:
        parts.append(_length_prefixed(term))
    return '|'.join(parts)


def _row_is_eligible(row):
    if row.get('reviewed') is not True:
        return False
    if row.get('normalized') is not True:
        return False
    assembly = row.get('assembly')
    if assembly != 'GRCh37' and assembly != 'GRCh38':
        return False
    for field in ('variant_key', 'normalization_version', 'alphagenome_model', 'boltz_model', 'source_ref'):
        if not _is_nonempty_str(row.get(field)):
            return False
    if not _is_nonempty_str_list(row.get('ontology_terms')):
        return False
    if not _is_nonempty_str_list(row.get('reviewed_rule_ids')):
        return False
    return True


def plan_minimal_scenarios(rows):
    if not isinstance(rows, list):
        raise ValueError('rows must be a list')
    seen_ids = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('each row must be a dict')
        row_id = row.get('id')
        if not _is_nonempty_str(row_id):
            raise ValueError('each row must have a distinct nonempty string id')
        if row_id in seen_ids:
            raise ValueError('duplicate row id: ' + row_id)
        seen_ids[row_id] = True

    scenarios = []
    scenario_index = {}
    unresolved = []

    for row in rows:
        row_id = row.get('id')
        if not _row_is_eligible(row):
            unresolved.append({'id': row_id, 'reason': 'missing_or_unreviewed_abstraction'})
            continue

        assembly = row.get('assembly')
        variant_key = row.get('variant_key')
        normalization_version = row.get('normalization_version')
        alphagenome_model = row.get('alphagenome_model')
        boltz_model = row.get('boltz_model')
        source_ref = row.get('source_ref')
        ontology_terms = _canonical_terms(row.get('ontology_terms'))
        reviewed_rule_ids = _unique_first_seen(row.get('reviewed_rule_ids'))

        cache_key = _build_cache_key(
            assembly,
            variant_key,
            normalization_version,
            alphagenome_model,
            boltz_model,
            ontology_terms,
        )

        if cache_key in scenario_index:
            existing = scenarios[scenario_index[cache_key]]
            merged_refs = _unique_first_seen(existing['source_refs'] + [source_ref])
            merged_rules = _unique_first_seen(existing['reviewed_rule_ids'] + reviewed_rule_ids)
            existing['source_refs'] = merged_refs
            existing['reviewed_rule_ids'] = merged_rules
        else:
            scenario = {
                'cache_key': cache_key,
                'variant_key': variant_key,
                'assembly': assembly,
                'normalization_version': normalization_version,
                'alphagenome_model': alphagenome_model,
                'boltz_model': boltz_model,
                'ontology_terms': ontology_terms,
                'source_refs': [source_ref],
                'reviewed_rule_ids': reviewed_rule_ids,
                'simulated': True,
                'observed_genome': False,
                'changes_original_facts': False,
                'full_patient_haplotype': False,
                'phase': 'unknown',
                'fold_ready': False,
                'scope': 'planning_overlay_on_canonical_background',
            }
            scenario_index[cache_key] = len(scenarios)
            scenarios.append(scenario)

    interpretation = (
        'Scenarios are simulated planning descriptors derived from reviewed, normalized abstraction rows. '
        'They do not represent observed genomes, do not contain or infer genomic coordinates, bases, or protein sequences, '
        'and do not submit folds or make external requests. Phase and full patient haplotype are unknown; '
        'fold_ready is false. Identical reviewed abstractions are deduplicated by cache_key while provenance is merged '
        'without mutating original facts. Rows lacking required reviewed/normalized evidence remain unresolved.'
    )

    return {
        'scenarios': scenarios,
        'unresolved': unresolved,
        'external_requests': 0,
        'folds_submitted': 0,
        'interpretation': interpretation,
    }
