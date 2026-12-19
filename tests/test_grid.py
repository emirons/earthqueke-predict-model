import hashlib
import json

import h3
import numpy as np
import polars as pl
import pytest

from eqds import config
from eqds.grid import h3grid

GRID = config.load("grid")
TR = GRID["turkey"]
WORLD_RES = GRID["world"]["h3_resolution"]


@pytest.fixture(scope="module")
def turkey_cells():
    return h3grid.bbox_cells(**TR["bbox"], res=TR["h3_resolution"])


def test_turkey_grid_covers_known_places(turkey_cells):
    cells = set(turkey_cells)
    places = {
        "Kahramanmaraş 2023 merkez üssü": (37.226, 37.014),
        "İzmit 1999 merkez üssü": (40.748, 29.864),
        "Ankara": (39.93, 32.86),
        "Van": (38.50, 43.38),
    }
    for name, (lat, lon) in places.items():
        assert h3.latlng_to_cell(lat, lon, TR["h3_resolution"]) in cells, name


def test_turkey_grid_is_deterministic_and_unique(turkey_cells):
    again = h3grid.bbox_cells(**TR["bbox"], res=TR["h3_resolution"])
    assert turkey_cells == again
    assert len(set(turkey_cells)) == len(turkey_cells)


def test_cell_table_neighbours(turkey_cells):
    table = h3grid.cell_table(turkey_cells[:50])
    for row in table.iter_rows(named=True):
        expected1, expected2 = (5, 10) if row["is_pentagon"] else (6, 12)
        assert len(row["ring1"]) == expected1
        assert len(row["ring2"]) == expected2
        assert row["cell_id"] not in row["ring1"]
    assert 150 < table["area_km2"].mean() < 350


def test_world_cells_count():
    # H3 hücre sayısı formülü: 2 + 120 * 7^res
    assert len(h3grid.world_cells(WORLD_RES)) == 2 + 120 * 7**WORLD_RES


def test_densify_respects_step():
    line = np.array([[30.0, 40.0], [32.0, 40.0]])  # ~170 km
    points = h3grid.densify_line(line, 10.0)
    xyz = h3grid.to_unit_xyz(points[:, 1], points[:, 0])
    gaps = 2 * h3grid.EARTH_RADIUS_KM * np.arcsin(np.linalg.norm(np.diff(xyz, axis=0), axis=1) / 2)
    assert gaps.max() <= 10.0 + 1e-6
    assert np.allclose(points[-1], line[-1])


def test_nearest_distance_matches_known_value():
    # İstanbul - Ankara büyük daire mesafesi ~350 km
    dist = h3grid.nearest_distance_km(np.array([41.01]), np.array([28.98]), np.array([[32.86, 39.93]]))
    assert 340 < dist[0] < 360


def test_active_rule_each_condition():
    res = 3
    quake_cell = h3.latlng_to_cell(38.0, 37.0, res)
    neighbour = sorted(h3.grid_ring(quake_cell, 1))[0]
    far_cell = h3.latlng_to_cell(-30.0, -150.0, res)       # hiçbir koşulu sağlamaz
    fault_cell = h3.latlng_to_cell(10.0, 100.0, res)
    fault_lat, fault_lon = h3.cell_to_latlng(fault_cell)
    table = h3grid.cell_table([quake_cell, neighbour, far_cell, fault_cell])

    result = h3grid.apply_active_rule(
        table,
        event_lat=np.array([38.0]),
        event_lon=np.array([37.0]),
        fault_points=np.array([[fault_lon + 0.3, fault_lat]]),
        plate_points=np.empty((0, 2)),
        res=res,
        fault_distance_km=100.0,
    )
    active = dict(zip(result["cell_id"], result["is_active"]))
    assert active[quake_cell] and active[neighbour] and active[fault_cell]
    assert not active[far_cell]


def test_frozen_lists_match_manifest():
    manifest_path = config.DOCS_DIR / "grid_manifest.json"
    if not manifest_path.exists():
        pytest.skip("ızgara henüz üretilmedi")
    manifest = json.loads(manifest_path.read_text())
    for key, filename, digest_key in [
        ("turkey", f"turkey_cells_r{TR['h3_resolution']}.csv", "sha256"),
        ("world", f"world_active_cells_r{WORLD_RES}.csv", "sha256_active"),
    ]:
        cells = pl.read_csv(config.FROZEN_DIR / filename)["cell_id"].to_list()
        assert hashlib.sha256("\n".join(cells).encode()).hexdigest() == manifest[key][digest_key]


def test_frozen_turkey_list_matches_config(turkey_cells):
    path = config.FROZEN_DIR / f"turkey_cells_r{TR['h3_resolution']}.csv"
    if not path.exists():
        pytest.skip("ızgara henüz üretilmedi")
    assert pl.read_csv(path)["cell_id"].to_list() == turkey_cells
