def fold_request(case_id, sequence, model_version):
    return {
        "case_id": case_id,
        "input": {
            "version": 1,
            "sequences": [
                {
                    "protein": {
                        "id": "A",
                        "sequence": sequence,
                    }
                }
            ],
            "model_version": model_version,
        },
    }
