"""Deterministic non-clinical 3D phantom and linkage artifacts."""

import hashlib
import numpy as np


def generate_toy_phantom(shape=(32, 64, 64), seed=11):
    if tuple(shape) != (32, 64, 64):
        raise ValueError("toy phantom shape must be 32x64x64")
    z, y, x = np.mgrid[-1 : 1 : complex(shape[0]), -1 : 1 : complex(shape[1]), -1 : 1 : complex(shape[2])]
    volume = np.zeros(shape, dtype=np.float32)
    ellipsoids = [
        (1.0, 0, 0, 0, 0.78, 0.9, 0.82),
        (-0.42, 0, 0.08, 0, 0.62, 0.72, 0.68),
        (0.28, -0.18, -0.1, 0.08, 0.2, 0.16, 0.22),
        (0.18, 0.22, 0.12, -0.06, 0.14, 0.2, 0.16),
    ]
    for value, cx, cy, cz, rx, ry, rz in ellipsoids:
        volume[((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 + ((z - cz) / rz) ** 2 <= 1] += value
    rng = np.random.default_rng(seed)
    volume += rng.normal(0, 0.015, shape).astype(np.float32)
    volume = np.clip((volume - volume.min()) / (volume.max() - volume.min()), 0, 1).astype(np.float32)
    return volume


def toy_imaging_linkage(volume_sha256, case_key="toy-case"):
    if not isinstance(volume_sha256, str) or len(volume_sha256) != 64:
        raise ValueError("volume digest required")
    integer = int(volume_sha256[:30], 16)
    study_uid = f"2.25.{integer}"
    imaging_id = "toy-mri-" + volume_sha256[:12]
    dicom_like = {
        "schema": "dicom-like-toy-v1",
        "StudyInstanceUID": study_uid,
        "Modality": "MR",
        "SeriesDescription": "Synthetic mathematical phantom",
        "PatientIdentity": "absent",
        "deidentified": True,
        "clinical_image": False,
        "volume_sha256": volume_sha256,
    }
    fhir = {
        "resourceType": "ImagingStudy",
        "id": imaging_id,
        "status": "available",
        "subject": {"reference": "Patient/" + case_key},
        "identifier": [{"system": "urn:dicom:uid", "value": "urn:oid:" + study_uid}],
        "modality": [{"system": "http://dicom.nema.org/resources/ontology/DCM", "code": "MR"}],
        "description": "Non-clinical deterministic synthetic phantom; not acquired MRI.",
        "series": [{"uid": study_uid + ".1", "modality": {"code": "MR"}, "numberOfInstances": 32}],
        "extension": [
            {"url": "urn:onkorag:toy-image", "valueBoolean": True},
            {"url": "urn:onkorag:volume-sha256", "valueString": volume_sha256},
        ],
    }
    return {
        "dicom_like": dicom_like,
        "imaging_study": fhir,
        "linkage": {"imagingStudy": "ImagingStudy/" + imaging_id, "observed_patient_scan": False},
    }
