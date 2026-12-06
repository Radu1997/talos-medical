"""Optional regulatory annotation; never used to infer a protein sequence."""

from onkorag.integrations.snv_contract import normalize_snv


SPATIAL_TABLE_SQL = (
    'CREATE TABLE IF NOT EXISTS cohort_spatial_embedding(case_id TEXT, gene TEXT, '
    'hgvs TEXT, modality TEXT, track TEXT, quantile_score REAL, raw_score REAL)'
)
SPATIAL_INDEX_SQL = (
    'CREATE INDEX IF NOT EXISTS cohort_spatial_embedding_gene_hgvs ON cohort_spatial_embedding(gene, hgvs)'
)


def ensure_spatial_table(db):
    """Create the per-tissue-track embedding table and its join index (idempotent)."""
    db.execute(SPATIAL_TABLE_SQL)
    db.execute(SPATIAL_INDEX_SQL)
    return db


def _optional_text(value):
    if value is None:
        return None
    if isinstance(value, float) and value != value:
        return None
    return str(value)


def _optional_score(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if number != number else number


def predict(variant, config):
    from alphagenome.data import genome
    from alphagenome.models import dna_client, variant_scorers

    client = dna_client.create(config.get('key') or config.get('api_key'), timeout=30)
    allele = genome.Variant(
        chromosome='chr' + variant['chromosome'],
        position=variant['position'],
        reference_bases=variant['ref'],
        alternate_bases=variant['alt'],
    )
    interval_length = dna_client.SEQUENCE_LENGTH_1MB
    ontology_terms = config.get('ontology_terms', ['UBERON:0008367'])
    scorers = (
        [variant_scorers.RECOMMENDED_VARIANT_SCORERS['RNA_SEQ']]
        if config.get('rna_only')
        else list(variant_scorers.RECOMMENDED_VARIANT_SCORERS.values())
    )
    result = client.score_variant(
        interval=allele.reference_interval.resize(interval_length), variant=allele, variant_scorers=scorers
    )
    df = variant_scorers.tidy_scores(result, match_gene_strand=True)
    modalities = {}
    tracks = []
    for _, row in df.iterrows():
        m = row.get('output_type')
        raw = row.get('raw_score')
        quant = row.get('quantile_score')
        if m is None or raw is None:
            continue
        key = str(m)
        q = float(quant) if quant is not None else None
        tracks.append(
            {
                'modality': key,
                'track': _optional_text(row.get('track_name')),
                'quantile_score': _optional_score(quant),
                'raw_score': _optional_score(raw),
                'gene_name': _optional_text(row.get('gene_name')),
            }
        )
        if key not in modalities:
            modalities[key] = {'raw_score': float(raw), 'quantile_score': q}
        elif q is not None and (
            modalities[key]['quantile_score'] is None or abs(q) > abs(modalities[key]['quantile_score'])
        ):
            modalities[key] = {'raw_score': float(raw), 'quantile_score': q}
    return {
        'modalities': modalities,
        'tracks': tracks,
        'output_type': 'multi_modality',
        'interval_length': interval_length,
        'ontology_terms': ontology_terms,
    }


def annotate_bundle(bundle, config, predictor=None):
    if not (config.get('key') or config.get('api_key')):
        return {'status': 'not_configured', 'variants': []}
    predictor = predictor or predict
    rows = []
    for entry in bundle.get('entry', []):
        resource = entry.get('resource', {})
        if resource.get('resourceType') != 'MolecularSequence':
            continue
        for allele in resource.get('variant', []):
            try:
                variant = normalize_snv({**resource, 'variant': [allele]})
            except (ValueError, TypeError):
                rows.append({'status': 'unresolved', 'reason': 'unsupported_or_incomplete_variant'})
                continue
            if variant['assembly'] != 'GRCh38':
                rows.append(
                    {'status': 'unresolved', 'reason': 'alphagenome_requires_verified_GRCh38_coordinates'}
                )
                continue
            try:
                result = predictor(variant, config)
                rows.append({'status': 'completed', 'variant': variant, 'regulatory_prediction': result})
            except ImportError:
                rows.append({'status': 'unavailable', 'reason': 'alphagenome_sdk_not_installed'})
            except Exception:
                rows.append({'status': 'unavailable', 'reason': 'alphagenome_prediction_failed'})
    return {
        'status': 'completed'
        if rows and all(r['status'] == 'completed' for r in rows)
        else 'partial'
        if any(r['status'] == 'completed' for r in rows)
        else 'unresolved',
        'variants': rows,
        'interpretation': 'Regulatory RNA track predictions; these do not specify a mutant protein or tertiary structure. No calibrated uncertainty is supplied.',
    }
