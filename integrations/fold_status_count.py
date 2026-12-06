def fold_status_count(patients, status):
    count = 0
    for patient in patients:
        if patient["status"] == status:
            count += 1
    return count
