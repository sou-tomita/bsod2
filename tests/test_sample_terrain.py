import ast
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image


def test_elevation_is_decoded_before_resizing():
    notebook = (
        Path(__file__).resolve().parents[1] / "sample" / "interactive_profile_plotly.ipynb"
    )
    cells = json.loads(notebook.read_text())["cells"]
    source = next(
        "".join(c["source"]) for c in cells
        if c["cell_type"] == "code" and "def fetch_elevation(" in "".join(c["source"])
    )
    # Load only the tile functions; running the notebook would access the network.
    tree = ast.Module(
        body=[
            node for node in ast.parse(source).body
            if isinstance(node, ast.FunctionDef)
            and node.name in {"fetch_tiles", "fetch_elevation"}
        ],
        type_ignores=[],
    )
    rgb = np.zeros((256, 256, 3), dtype=np.uint8)
    rgb[:, :128] = [128, 255, 0]  # 255 m
    rgb[:, 128:] = [129, 0, 0]    # 256 m (carry from G into R)
    data = io.BytesIO()
    Image.fromarray(rgb).save(data, format="PNG")
    namespace = dict(
        np=np, Image=Image, io=io, DEM_URL="test/{z}/{x}/{y}",
        download=lambda url: data.getvalue(),
    )
    exec(compile(tree, str(notebook), "exec"), namespace)
    grid = dict(tiles_x=[0], tiles_y=[0], zoom=0, box=(0, 0, 256, 256), size=(3, 2))

    elevation = namespace["fetch_elevation"](grid)
    assert elevation.shape == (2, 3)
    np.testing.assert_allclose(elevation[:, 1], 255.5)
    assert elevation.min() >= 255 and elevation.max() <= 256
    assert namespace["fetch_tiles"]("test/{z}/{x}/{y}", grid).size == (3, 2)
