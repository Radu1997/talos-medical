def validate_molecular_timeline(timeline):
    if not isinstance(timeline, list):
        return {"valid": False, "reason": "timeline_type"}
    previous_timestamp = None
    for entry in timeline:
        if not isinstance(entry, dict):
            return {"valid": False, "reason": "entry_type"}
        if "timestamp" not in entry:
            return {"valid": False, "reason": "missing_timestamp"}
        timestamp = entry["timestamp"]
        if isinstance(timestamp, bool) or not isinstance(timestamp, int):
            return {"valid": False, "reason": "timestamp_type"}
        if previous_timestamp is not None and timestamp < previous_timestamp:
            return {"valid": False, "reason": "timestamp_order"}
        previous_timestamp = timestamp
        if "value" not in entry:
            return {"valid": False, "reason": "missing_value"}
        value = entry["value"]
        if isinstance(value, bool) or not (isinstance(value, int) or isinstance(value, float)):
            return {"valid": False, "reason": "value_type"}
    return {"valid": True, "reason": "ok"}
