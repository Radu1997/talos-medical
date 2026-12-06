def references(value):
    if not isinstance(value, (dict, list)):
        raise ValueError("value must be a dict or list")
    stack = [value]
    result = []
    while stack:
        current = stack[-1]
        stack = stack[:-1]
        if isinstance(current, dict):
            ref_val = current.get("reference")
            if isinstance(ref_val, str) and "/" in ref_val:
                if ref_val not in result:
                    result.append(ref_val)
            children = [item for key, item in current.items() if isinstance(item, (dict, list))]
            for item in children[::-1]:
                stack.append(item)
        elif isinstance(current, list):
            children = [item for item in current if isinstance(item, (dict, list))]
            for item in children[::-1]:
                stack.append(item)
    return result

def unresolved_references(bundle):
    if not isinstance(bundle, dict):
        raise ValueError("bundle must be a dict")
    entries = bundle.get("entry")
    if not isinstance(entries, list) or len(entries) == 0:
        raise ValueError("bundle must contain a non-empty entry list")
    id_set = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("each entry must be a dict")
        resource = entry.get("resource")
        if not isinstance(resource, dict):
            raise ValueError("each entry must contain a resource dict")
        resource_id = resource.get("id")
        if not isinstance(resource_id, str) or len(resource_id) == 0 or resource_id != resource_id.strip():
            raise ValueError("resource id must be a clean non-empty string")
        id_set.add(resource_id)
    refs = references(bundle)
    unresolved = []
    for ref in refs:
        parts = ref.split("/", 1)
        if len(parts) > 1:
            id_part = parts[1]
            if id_part not in id_set:
                unresolved.append(ref)
    return sorted(unresolved)
