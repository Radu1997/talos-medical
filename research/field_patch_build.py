def build_field_patch(case_id, field, value):
    return {"case_id": case_id, "field": field, "value": value, "provenance": "field_request"}
