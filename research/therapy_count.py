def therapy_count(careplan):
    return len(careplan.get("therapy", []))
