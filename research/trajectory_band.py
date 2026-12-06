def trajectory_band(values):
    return {"min": min(values), "max": max(values), "mean": sum(values) / len(values)}
