def build_growth_request(case_id, sigma, seed):
    return {
        "case_id": case_id,
        "sigma": sigma,
        "seed": seed,
        "max_administered_therapies": 2,
        "provenance": "reviewed-rule",
    }
