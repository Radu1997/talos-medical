def dose_ratio(given, prescribed):
    if prescribed == 0:
        return 0.0
    return given / prescribed
