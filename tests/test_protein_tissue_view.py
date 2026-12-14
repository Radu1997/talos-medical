import json

import numpy as np
import pytest

from onkorag.data.spatial_mri.contract import ContractError
from onkorag.rendering.protein_tissue_view import (
    project_supported_spots, render_tissue_ensemble,
)
from onkorag.workflows.ispy1_synthetic_st import (
    ROOT, _affine_point, load_geometry, reimport_artifact, source_paths,
)
from onkorag.workflows.protein_tissue_bridge import generate_bridge, verify_export


@pytest.fixture(scope="module")
def geometry_and_spots():
    paths = source_paths(ROOT, "ISPY1_1002")
    geometry = load_geometry(paths["mri"]["path"], paths["mask"]["path"], margin=16)
    with np.load(ROOT / "experiments/ispy1-spatial-mri/ISPY1_1002/spatial-counts.npz", allow_pickle=False) as data:
        spots = data["voxel_ijk"].copy()
    return geometry, spots


def test_projection_preserves_mri_scatter_axis_and_support(geometry_and_spots):
    geometry, spots = geometry_and_spots
    projection = project_supported_spots(geometry, spots)
    manifest = reimport_artifact(ROOT / "experiments/ispy1-spatial-mri/ISPY1_1002/manifest.json")
    assert projection["displayed_spots"] == manifest["display"]["displayed_spots"]
    assert projection["display_array_order"] == "mri_transposed_to_j_i_scatter_x_i_y_j"
    index = projection["selected_spot_indices"][0]
    world = _affine_point(geometry["crop_affine"], spots[index:index + 1])
    expected = _affine_point(np.linalg.inv(geometry["mri_affine"]), world)[0]
    assert np.allclose(projection["points"][0], expected)


def test_zero_and_joint_realization_remain_distinct_from_unavailable(geometry_and_spots):
    geometry, spots = geometry_and_spots
    values = np.stack((np.zeros(len(spots)), np.ones(len(spots))))
    image, display = render_tissue_ensemble(geometry, spots, values, [0.5, 0.5],
                                            scenario_name="Test", joint_draw_ids=["zero", "one"],
                                            selected_draw_id="zero")
    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    assert display["selected_joint_draw_id"] == "zero"
    assert display["unsupported_regions_not_zero"] is True
    assert display["pointwise_not_simultaneous"] is True
    assert display["cells_resolved"] is False


def test_workflow_resume_verification_and_stale_scenario_rejection(tmp_path):
    source = ROOT / "experiments/protein-tissue-bridge/scenario.json"
    scenario = json.loads(source.read_text())
    scenario["draws"] = 4
    scenario["output_times_days"] = [0, 30]
    scenario_path = ROOT / ".tmp/test-protein-tissue-scenario.json"
    scenario_path.parent.mkdir(parents=True, exist_ok=True)
    original = json.dumps(scenario, indent=2, sort_keys=True) + "\n"
    scenario_path.write_text(original)
    output = tmp_path / "bridge"
    try:
        result = generate_bridge(root=ROOT, scenario_path=scenario_path, output_dir=output)
        assert result["status"] == "verified_assumed_scenario"
        assert result["structure_candidates"] == 3
        assert result["joint_draws"] == 4
        assert result["verification"]["simplex_error"] < 1e-8
        resumed = generate_bridge(root=ROOT, scenario_path=scenario_path, output_dir=output)
        assert set(resumed["writes"].values()) == {"resumed"}
        manifest = reimport_artifact(output / "manifest.json")
        assert manifest["protein_sequence_context_structure"]["patient_genotype_verified"] is False
        assert manifest["measured_patient_protein"] is False
        assert manifest["biological_validation_status"] == "not_run"
        assert manifest["resource_use"]["folding_jobs"] == 0
        scenario["seed"] += 1
        scenario_path.write_text(json.dumps(scenario))
        with pytest.raises(ContractError, match="stale_scenario_dependency"):
            verify_export(output, root=ROOT)
    finally:
        scenario_path.write_text(original)
