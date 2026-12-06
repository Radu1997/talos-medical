"""Shared JSON fingerprints and strict service-contract validation."""
import hashlib
import json
import math
import re

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def fields(obj, expected):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise ValueError("RT object fields do not match the documented contract")


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Expected nonempty RT identifier")
    return value


def number(value, positive=False):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0 or (positive and value <= 0):
        raise ValueError("Expected finite nonnegative RT measurement (positive where required)")
    return float(value)


def asset(value):
    fields(value, {"id", "sha256"})
    text(value["id"])
    if not isinstance(value["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", value["sha256"]):
        raise ValueError("Asset requires a SHA-256 digest")


