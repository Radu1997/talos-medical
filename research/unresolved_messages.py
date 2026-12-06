def unresolved_messages(messages, resolved):
    result = []
    for message in messages:
        digest = message["digest"]
        if digest not in resolved:
            result.append(message)
    return result
