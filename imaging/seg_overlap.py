"""Physical overlap of a DICOM functional segmentation with a parallel native MRI grid."""
import itertools
import numpy as np


def plane_intersection(predicted, reference, offset):
    """Intersect unit voxel boxes, including fractional translations, without rounding centers."""
    origin = np.floor(offset).astype(int)
    frac = np.asarray(offset)-origin
    intersection = 0.
    for dx,dy,dz in itertools.product((0,1),repeat=3):
        x,y,z = origin + (dx,dy,dz)
        weight = np.prod(np.where([dx,dy,dz],frac,1-frac))
        if weight==0 or not 0<=z<predicted.shape[2]:
            continue
        x0,y0=max(0,-x),max(0,-y)
        x1,y1=min(reference.shape[0],predicted.shape[0]-x),min(reference.shape[1],predicted.shape[1]-y)
        if x1>x0 and y1>y0:
            sub=predicted[x+x0:x+x1,y+y0:y+y1,z]
            intersection += weight*np.count_nonzero(sub & reference[x0:x1,y0:y1])
    return float(intersection)


def compare(mask, affine, dcm, expected_count):
    group=dcm.SharedFunctionalGroupsSequence[0]
    direction=np.array(group.PlaneOrientationSequence[0].ImageOrientationPatient).reshape(2,3)
    spacing=np.array(group.PixelMeasuresSequence[0].PixelSpacing)
    lps_to_ras=np.array([-1.,-1.,1.])
    if not np.allclose((direction*spacing[::-1,None]*lps_to_ras).T,affine[:3,:2],atol=1e-4):
        raise ValueError("Functional segmentation and prediction have incompatible in-plane geometry")
    if not np.isclose(float(group.PixelMeasuresSequence[0].SliceThickness),np.linalg.norm(affine[:3,2]),atol=1e-3):
        raise ValueError("Incompatible through-plane thickness")
    seg=np.asarray(dcm.pixel_array).reshape(-1,int(dcm.Rows),int(dcm.Columns))>0
    predicted_count=int(np.count_nonzero(mask))
    if (len(dcm.SegmentSequence)!=1 or dcm.SegmentSequence[0].SegmentLabel!="PE Tumor"
            or int(seg.sum())!=expected_count):
        raise ValueError("Source functional segmentation differs from its quantitative header")
    seen=set()
    overlap=0.
    for frame, pixels in zip(dcm.PerFrameFunctionalGroupsSequence,seg,strict=True):
        pos=np.asarray(frame.PlanePositionSequence[0].ImagePositionPatient)*lps_to_ras
        center=np.linalg.solve(affine,np.r_[pos,1])[:3]
        plane=round(center[2])
        if abs(plane-center[2])>1e-3 or plane in seen or not 0<=plane<mask.shape[2]:
            raise ValueError("Invalid source plane")
        seen.add(plane)
        overlap+=plane_intersection(mask,pixels.T,center)
    return {"core_lab_voxels":expected_count,"predicted_voxels":predicted_count,
            "intersection_voxel_equivalents":overlap,
            "spatial_dice_vs_functional_region":2*overlap/(expected_count+predicted_count)
                if expected_count+predicted_count else None}
