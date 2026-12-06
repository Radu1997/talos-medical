"""Local-only validation wrapper; deliberately disconnected from patient queues."""
from onkorag.integrations.ensembl_release import validate_ensembl_release
from onkorag.integrations.transcript_sequence import validate_transcript_sequence
from onkorag.integrations.reference_translation import validate_reference_translation
from onkorag.integrations.cds_indel_editor import edit_cds_indel

def edit_with_verified_reference(edit, *, release_payload, expected_release, cds_payload,
                                 transcript_id, transcript_version, protein_payload,
                                 protein_id, protein_version):
    release=validate_ensembl_release(release_payload,expected_release)
    cds=validate_transcript_sequence(cds_payload,transcript_id,transcript_version)
    protein=validate_reference_translation(protein_payload,protein_id,protein_version,edit.get('reference_protein'))
    if release['release_status']!='verified_expected' or cds['version_status']!='verified' or protein['version_status']!='verified':
        raise ValueError('Pinned release and independently expected versions required')
    return edit_cds_indel({**edit,'cds':cds['cds'],'release_verified':True,
        'transcript_version_verified':True,'protein_version_verified':True,'reference_identity_verified':True})
