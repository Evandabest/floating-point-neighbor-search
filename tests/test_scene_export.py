import json
from pathlib import Path

from neighbor_study.export_scene import export, standalone_html
from neighbor_study.spatial_demo import spatial_case


ROOT = Path(__file__).resolve().parents[1]


def test_exported_grid_matches_the_python_results_at_every_scale(tmp_path):
    path = tmp_path / "scenarios.js"
    export(path)
    assignment = path.read_text().split("window.PRECISION_SCENARIOS = ", 1)[1]
    payload = json.loads(assignment.removesuffix(";\n"))
    assert len(payload["cases"]) == 31
    for exponent, case in enumerate(payload["cases"]):
        assert case == spatial_case(exponent)
    # The checked-in browser payload must remain identical to the generated one.
    checked_in = (ROOT / "visualizer/scenarios.js").read_text()
    assert json.loads(checked_in.split("window.PRECISION_SCENARIOS = ", 1)[1].removesuffix(";\n"))["cases"] == payload["cases"]


def test_standalone_scene_has_current_assets_and_no_network_dependencies():
    directory = ROOT / "visualizer"
    html = standalone_html(directory)
    assert '<script src=' not in html
    assert '<link rel="stylesheet"' not in html
    assert html.index('id="scene"') < html.index('window.PRECISION_SCENARIOS = ')
    assert html.index('window.PRECISION_SCENARIOS = ') < html.index('const data = window.PRECISION_SCENARIOS;')
    assert html == (directory / 'Precision_in_3D.html').read_text()
