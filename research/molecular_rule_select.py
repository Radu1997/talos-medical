def select_molecular_rules(rules, field):
    result = []
    for rule in rules:
        if rule.get("field") == field:
            result.append(rule)
    return result
