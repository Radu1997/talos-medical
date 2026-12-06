def fold_input_payload(sequence, model_version):
    return {'version': 1, 'sequences': [{'protein': {'id': 'A', 'sequence': sequence}}], 'model_version': model_version}
