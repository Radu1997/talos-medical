def message_status_summary(messages, resolved):
    total = len(messages)
    resolved_count = 0
    for message in messages:
        if message["digest"] in resolved:
            resolved_count += 1
    open_count = total - resolved_count
    return {"total": total, "open": open_count, "resolved": resolved_count}
