"""H3 ızgara üretimi ve aktif hücre kuralı (PLAN.md Bölüm 4)."""

from __future__ import annotations

import h3
import numpy as np
import polars as pl
from scipy.spatial import cKDTree

EARTH_RADIUS_KM = 6371.0088


def bbox_cells(lat_min: float, lat_max: float, lon_min: float, lon_max: float, res: int) -> list[str]:
    """Merkezi sınır kutusunun içinde kalan hücreler, sıralı."""
    ring = [(lat_min, lon_min), (lat_min, lon_max), (lat_max, lon_max), (lat_max, lon_min)]
    return sorted(h3.polygon_to_cells(h3.LatLngPoly(ring), res))


def world_cells(res: int) -> list[str]:
    """Verilen çözünürlükte tüm küre hücreleri, sıralı."""
    cells: list[str] = []
    for base in h3.get_res0_cells():
        cells.extend(h3.cell_to_children(base, res))
    return sorted(cells)


def cell_table(cells: list[str]) -> pl.DataFrame:
    """Hücre başına merkez, alan ve komşu halkaları."""
    centers = [h3.cell_to_latlng(c) for c in cells]
    return pl.DataFrame(
        {
            "cell_id": cells,
            "lat": [c[0] for c in centers],
            "lon": [c[1] for c in centers],
            "area_km2": [h3.cell_area(c, unit="km^2") for c in cells],
            "is_pentagon": [h3.is_pentagon(c) for c in cells],
            "ring1": [sorted(h3.grid_ring(c, 1)) for c in cells],
            "ring2": [sorted(h3.grid_ring(c, 2)) for c in cells],
        },
        schema_overrides={"lat": pl.Float64, "lon": pl.Float64, "area_km2": pl.Float32},
    )


def to_unit_xyz(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    lat_r, lon_r = np.radians(lat), np.radians(lon)
    return np.column_stack(
        [np.cos(lat_r) * np.cos(lon_r), np.cos(lat_r) * np.sin(lon_r), np.sin(lat_r)]
    )


def densify_line(coords: np.ndarray, step_km: float) -> np.ndarray:
    """(lon, lat) köşe dizisini, ardışık noktalar arası en çok step_km olacak şekilde sıklaştırır."""
    if len(coords) < 2:
        return coords
    xyz = to_unit_xyz(coords[:, 1], coords[:, 0])
    out = [coords[:1]]
    for i in range(len(coords) - 1):
        chord = np.linalg.norm(xyz[i + 1] - xyz[i])
        dist_km = 2 * EARTH_RADIUS_KM * np.arcsin(min(chord / 2, 1.0))
        n = max(int(np.ceil(dist_km / step_km)), 1)
        # Antimeridyeni geçen parçalarda boylam farkını kısa yoldan al
        dlon = (coords[i + 1, 0] - coords[i, 0] + 180) % 360 - 180
        frac = np.arange(1, n + 1)[:, None] / n
        seg = np.column_stack(
            [
                coords[i, 0] + frac[:, 0] * dlon,
                coords[i, 1] + frac[:, 0] * (coords[i + 1, 1] - coords[i, 1]),
            ]
        )
        out.append(seg)
    return np.vstack(out)


def geojson_line_points(geojson: dict, step_km: float) -> np.ndarray:
    """GeoJSON içindeki tüm LineString / MultiLineString geometrilerinden sıklaştırılmış (lon, lat) noktaları."""
    parts: list[np.ndarray] = []
    for feature in geojson["features"]:
        geom = feature.get("geometry")
        if not geom:
            continue
        if geom["type"] == "LineString":
            lines = [geom["coordinates"]]
        elif geom["type"] == "MultiLineString":
            lines = geom["coordinates"]
        else:
            continue
        for line in lines:
            arr = np.asarray(line, dtype=float)[:, :2]
            if len(arr):
                parts.append(densify_line(arr, step_km))
    return np.vstack(parts) if parts else np.empty((0, 2))


def nearest_distance_km(cell_lat: np.ndarray, cell_lon: np.ndarray, points_lonlat: np.ndarray) -> np.ndarray:
    """Her hücre merkezinden en yakın noktaya büyük daire mesafesi (km)."""
    if len(points_lonlat) == 0:
        return np.full(len(cell_lat), np.inf)
    tree = cKDTree(to_unit_xyz(points_lonlat[:, 1], points_lonlat[:, 0]))
    chord, _ = tree.query(to_unit_xyz(cell_lat, cell_lon))
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.clip(chord / 2, 0, 1))


def apply_active_rule(
    table: pl.DataFrame,
    event_lat: np.ndarray,
    event_lon: np.ndarray,
    fault_points: np.ndarray,
    plate_points: np.ndarray,
    res: int,
    fault_distance_km: float,
) -> pl.DataFrame:
    """Aktif hücre kuralını uygular; her koşul ayrı sütunda saklanır.

    Aktif = hücrede veya 1. halkada eşik üstü deprem VAR
            veya hücre merkezi faya / levha sınırına fault_distance_km'den yakın.
    """
    counts: dict[str, int] = {}
    for lat, lon in zip(event_lat, event_lon):
        cell = h3.latlng_to_cell(float(lat), float(lon), res)
        counts[cell] = counts.get(cell, 0) + 1

    cells = table["cell_id"].to_list()
    n_events = np.array([counts.get(c, 0) for c in cells])
    ring1_events = np.array(
        [sum(counts.get(n, 0) for n in ring) for ring in table["ring1"].to_list()]
    )
    lat, lon = table["lat"].to_numpy(), table["lon"].to_numpy()
    dist_fault = nearest_distance_km(lat, lon, fault_points)
    dist_plate = nearest_distance_km(lat, lon, plate_points)

    return table.with_columns(
        pl.Series("n_events_rule", n_events, dtype=pl.Int32),
        pl.Series("n_events_ring1_rule", ring1_events, dtype=pl.Int32),
        pl.Series("dist_fault_km", dist_fault, dtype=pl.Float32),
        pl.Series("dist_plate_boundary_km", dist_plate, dtype=pl.Float32),
    ).with_columns(
        (
            (pl.col("n_events_rule") > 0)
            | (pl.col("n_events_ring1_rule") > 0)
            | (pl.col("dist_fault_km") <= fault_distance_km)
            | (pl.col("dist_plate_boundary_km") <= fault_distance_km)
        ).alias("is_active")
    )
