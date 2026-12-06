"""Convert one I-SPY 1 dynamic acquisition to the three spatial inputs for MAMA-MIA."""
from collections import defaultdict
from pathlib import Path
import zipfile

import nibabel as nib
import numpy as np
import pydicom


def reorient(image, axes):
    """Permute or reverse voxel axes, preserving physical positions without interpolation."""
    transform=nib.orientations.ornt_transform(nib.orientations.io_orientation(image.affine),
                                              nib.orientations.axcodes2ornt(axes))
    return image.as_reoriented(transform)


def convert_series(path, output):
    with zipfile.ZipFile(path) as archive:
        slices = []
        for item in archive.infolist():
            if item.filename.lower().endswith(".dcm"):
                with archive.open(item) as stream:
                    slices.append(pydicom.dcmread(stream))
    if not slices:
        raise ValueError("Empty DICOM series")
    first = slices[0]
    orientation = np.array(first.ImageOrientationPatient, float).reshape(2, 3)
    if not np.allclose(orientation @ orientation.T, np.eye(2), atol=1e-4):
        raise ValueError("Invalid DICOM orientation")
    normal = np.cross(*orientation)
    spacing = np.array(first.PixelSpacing, float)
    if not np.all(spacing > 0):
        raise ValueError("Invalid pixel spacing")
    by_slice = defaultdict(list)
    for d in slices:
        if (d.SeriesInstanceUID != first.SeriesInstanceUID or d.PatientID != first.PatientID
                or d.StudyInstanceUID != first.StudyInstanceUID or d.StudyDate != first.StudyDate
                or (d.Rows,d.Columns) != (first.Rows,first.Columns)
                or not np.allclose(d.PixelSpacing,spacing)
                or not np.allclose(d.ImageOrientationPatient,orientation.ravel(),atol=1e-5)):
            raise ValueError("Mixed series or incompatible slice geometry")
        pos = np.array(d.ImagePositionPatient,float)
        by_slice[round(float(pos @ normal),3)].append(d)
    planes = sorted(by_slice)
    if len(planes) < 2 or {len(v) for v in by_slice.values()} != {3}:
        raise ValueError("Expected complete precontrast and two postcontrast volumes")
    def acquired(d):
        return (str(getattr(d, "AcquisitionDate", d.StudyDate)), pydicom.valuerep.TM(d.AcquisitionTime))
    stacks = [sorted(by_slice[z],key=acquired) for z in planes]
    for k in (0,1):
        if max(acquired(v[k]) for v in stacks) >= min(acquired(v[k+1]) for v in stacks):
            raise ValueError("Acquisition phases overlap or have ambiguous order")
    positions = np.array([v[0].ImagePositionPatient for v in stacks],float)
    steps = np.diff(positions,axis=0)
    if not np.allclose(steps, steps.mean(axis=0), atol=0.02):
        raise ValueError("Irregular slice spacing")
    affine = np.eye(4)
    affine[:3,:3] = np.column_stack([orientation[0]*spacing[1],orientation[1]*spacing[0],steps.mean(axis=0)])
    affine[:3,3] = positions[0]
    affine = np.diag([-1.,-1.,1.,1.]) @ affine  # DICOM LPS to NIfTI RAS
    case = "series_" + str(first.SeriesInstanceUID).split(".")[-1]
    Path(output).mkdir(parents=True,exist_ok=True)
    for k in range(3):
        pixels = []
        for v, pos in zip(stacks,positions):
            d = v[k]
            if not np.allclose(d.ImagePositionPatient,pos,atol=0.02):
                raise ValueError("Phases have different slice locations")
            pixels.append(d.pixel_array.T.astype(np.float32)*float(getattr(d,"RescaleSlope",1))
                          + float(getattr(d,"RescaleIntercept",0)))
        image = nib.Nifti1Image(np.stack(pixels,axis=-1),affine)
        image.header.set_xyzt_units("mm")
        nib.save(image,Path(output)/f"{case}_{k:04}.nii.gz")
    return {"case":case,"patient":str(first.PatientID),"date":str(first.StudyDate),
            "series_uid":str(first.SeriesInstanceUID),"study_uid":str(first.StudyInstanceUID),
            "voxel_mm3":abs(float(np.linalg.det(affine[:3,:3]))),
            "shape":list(image.shape), "affine_ras":affine.tolist()}
