def build_imaging_feature_manifest(variant_features, latent_dimensions, corpus_available):
    if not isinstance(variant_features, list):
        raise TypeError("variant_features must be a list")
    if len(variant_features) == 0:
        raise ValueError("variant_features must be nonempty")
    seen = []
    for feature in variant_features:
        if not isinstance(feature, str):
            raise TypeError("each variant feature must be a string")
        if len(feature) == 0:
            raise ValueError("variant features must be nonempty strings")
        if feature in seen:
            raise ValueError("variant features must be unique")
        seen.append(feature)
    if isinstance(latent_dimensions, bool):
        raise TypeError("latent_dimensions must be an integer, not bool")
    if not isinstance(latent_dimensions, int):
        raise TypeError("latent_dimensions must be an integer")
    if latent_dimensions < 2 or latent_dimensions > 512:
        raise ValueError("latent_dimensions must be between 2 and 512")
    if not isinstance(corpus_available, bool):
        raise TypeError("corpus_available must be a bool")
    copied_features = []
    for feature in variant_features:
        copied_features.append(feature)
    if corpus_available:
        generation_mode = "licensed_public_corpus_vae"
    else:
        generation_mode = "synthetic_phantom_fallback"
    manifest = {
        "architecture": "convolutional_vae",
        "variant_features": copied_features,
        "variant_feature_count": len(copied_features),
        "latent_dimensions": latent_dimensions,
        "generation_mode": generation_mode,
        "corpus_required": True,
        "license_review_required": True,
        "deidentification_required": True,
        "trained_on_patient_pool": False,
        "clinical_interpretation": False,
        "observed": False,
    }
    return manifest
