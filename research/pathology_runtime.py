"""Describe runtime input availability without inferring tissue from sequence."""


def inspect_inputs(bundle):
    entries = bundle.get('entry', []) if isinstance(bundle, dict) else []
    images = []
    dna = []
    for entry in entries:
        resource = entry.get('resource', {})
        kind = resource.get('resourceType')
        if kind == 'ImagingStudy':
            modalities = [c.get('code') for c in resource.get('modality', []) if isinstance(c, dict)]
            if 'SM' in modalities:
                images.append(
                    {
                        'resource_type': kind,
                        'id': resource.get('id'),
                        'accession': resource.get('identifier', []),
                    }
                )
        if kind == 'MolecularSequence' and resource.get('observedSeq'):
            dna.append(
                {'resource_type': kind, 'id': resource.get('id'), 'length': len(resource['observedSeq'])}
            )
    return {
        'whole_slide_imaging': {
            'status': 'reference_present' if images else 'unavailable',
            'studies': images,
            'note': 'Image pixels and access to a WSI server are not verified.',
        },
        'sequence': {
            'status': 'sequence_present' if dna else 'unavailable',
            'sequences': dna,
            'note': 'Coding transcript, orientation and residue mapping still require verification.',
        },
        'ligand': {
            'status': 'requires_drug_identity',
            'note': 'Small-molecule drugs are not encoded by DNA codons; resolve their chemical identity separately.',
        },
        'tumor_3d': {
            'status': 'unavailable',
            'note': 'DNA alone cannot establish tumor spatial morphology. Reconstruction requires spatial or volumetric tissue inputs and a validated model.',
        },
        'student_teacher': {
            'status': 'not_configured',
            'note': 'Teacher predictions can be pseudo-labels but cannot serve as independent ground truth.',
        },
    }
