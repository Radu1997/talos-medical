def prepare_real_mri_vae(samples, variant_features, latent_dimensions):
    if not isinstance(samples, list) or len(samples) == 0:
        raise ValueError('samples must be a nonempty list')
    if not isinstance(variant_features, list) or len(variant_features) == 0:
        raise ValueError('variant_features must be a nonempty list')
    if isinstance(latent_dimensions, bool) or not isinstance(latent_dimensions, int):
        raise ValueError('latent_dimensions must be an integer')
    if latent_dimensions < 2 or latent_dimensions > 512:
        raise ValueError('latent_dimensions must be between 2 and 512')

    seen_features = []
    for feature in variant_features:
        if not isinstance(feature, str) or feature.strip() == '':
            raise ValueError('variant feature must be a nonempty string')
        if feature in seen_features:
            raise ValueError('variant features must be unique')
        seen_features.append(feature)

    seen_ids = []
    split_patients = {'train': [], 'validation': [], 'test': []}
    split_counts = {'train': 0, 'validation': 0, 'test': 0}

    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError('sample must be a mapping')
        sample_id = sample.get('sample_id')
        if not isinstance(sample_id, str) or sample_id.strip() == '':
            raise ValueError('sample_id must be a nonempty string')
        if sample_id in seen_ids:
            raise ValueError('sample_id must be unique')
        seen_ids.append(sample_id)

        patient_id = sample.get('patient_id')
        if not isinstance(patient_id, str) or patient_id.strip() == '':
            raise ValueError('patient_id must be a nonempty string')

        modality = sample.get('modality')
        if not isinstance(modality, str) or modality.upper() != 'MR':
            raise ValueError('modality must be MR')

        if sample.get('real_world') is not True:
            raise ValueError('sample must be real_world')
        if sample.get('deidentified') is not True:
            raise ValueError('sample must be deidentified')

        license_value = sample.get('license')
        if not isinstance(license_value, str) or license_value.strip() == '':
            raise ValueError('license must be a nonempty string')

        split = sample.get('split')
        if not isinstance(split, str) or split not in split_patients:
            raise ValueError('split must be train, validation, or test')

        split_patients[split].append(patient_id)
        split_counts[split] = split_counts[split] + 1

    for split_name in ['train', 'validation', 'test']:
        if split_counts[split_name] == 0:
            raise ValueError('all three splits must be present')

    train_set = []
    for pid in split_patients['train']:
        if pid not in train_set:
            train_set.append(pid)
    validation_set = []
    for pid in split_patients['validation']:
        if pid not in validation_set:
            validation_set.append(pid)
    test_set = []
    for pid in split_patients['test']:
        if pid not in test_set:
            test_set.append(pid)

    for pid in train_set:
        if pid in validation_set or pid in test_set:
            raise ValueError('patient split leakage detected')
    for pid in validation_set:
        if pid in test_set:
            raise ValueError('patient split leakage detected')

    copied_features = []
    for feature in variant_features:
        copied_features.append(feature)

    return {
        'status': 'ready_for_training',
        'architecture': 'convolutional_3d_vae',
        'sample_count': len(samples),
        'real_life_samples': True,
        'deidentified': True,
        'license_review_required': True,
        'splits': {
            'train': split_counts['train'],
            'validation': split_counts['validation'],
            'test': split_counts['test'],
        },
        'variant_features': copied_features,
        'variant_feature_count': len(copied_features),
        'every_variant_retained': True,
        'latent_dimensions': latent_dimensions,
        'generation_target': 'toy_mri_not_clinical',
        'trained_on_patient_pool': False,
        'clinical_interpretation': False,
    }
