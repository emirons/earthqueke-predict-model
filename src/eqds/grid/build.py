"""Izgarayı üretir ve hücre listelerini dondurur.

Çalıştırma:  uv run python -m eqds.grid.build
Çıktı:
  data/gold/grid/turkey_cells.parquet, world_cells.parquet   (tam tablolar)
  config/frozen/turkey_cells_r5.csv, world_active_cells_r3.csv (dondurulmuş listeler, git'te)
  docs/grid_manifest.json                                     (sayılar, özetler, indirme zamanları)
"""

from __future__ import annotations

import hashlib
import io
import json
from datetime import date, datetime, timezone
from pathlib import Path

import h3
import httpx
import polars as pl

from eqds import config
from eqds.grid import h3grid

USGS_QUERY = "https://earthquake.usgs.gov/fdsnws/event/1/query"
CHUNK_YEARS = 4  # M>=5 için 4 yıl ~8 bin olay; sorgu sınırı 20 bin


def fetch(url: str, dest: Path, params: dict | None = None) -> Path:
    """Dosya yoksa indirir. Ham veri değiştirilmez; indirme zamanı yanına yazılır."""
    if dest.exists():
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=300, headers={"User-Agent": config.USER_AGENT}) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
    dest.write_bytes(response.content)
    dest.with_suffix(dest.suffix + ".meta.json").write_text(
        json.dumps(
            {"url": str(response.url), "downloaded_at": datetime.now(timezone.utc).isoformat(), "bytes": len(response.content)}
        )
    )
    return dest


def rule_catalog(start: str, end: str, min_mag: float) -> pl.DataFrame:
    """Aktif hücre kuralı için USGS kataloğu (yalnızca deprem tipi olaylar)."""
    raw_dir = config.RAW_DIR / "usgs" / "active_rule"
    start_d, end_d = date.fromisoformat(start), date.fromisoformat(end)
    frames = []
    year = start_d.year
    while date(year, 1, 1) < end_d:
        chunk_start = max(start_d, date(year, 1, 1))
        chunk_end = min(end_d, date(year + CHUNK_YEARS, 1, 1))
        path = fetch(
            USGS_QUERY,
            raw_dir / f"m{min_mag}_{chunk_start}_{chunk_end}.csv",
            {
                "format": "csv",
                "starttime": str(chunk_start),
                "endtime": str(chunk_end),
                "minmagnitude": min_mag,
                "eventtype": "earthquake",
                "orderby": "time-asc",
            },
        )
        frame = pl.read_csv(io.BytesIO(path.read_bytes()), columns=["time", "latitude", "longitude", "mag", "id"])
        if frame.height >= 20000:
            raise RuntimeError(f"USGS sorgu sınırına ulaşıldı: {path.name}; CHUNK_YEARS küçültülmeli")
        frames.append(frame)
        year += CHUNK_YEARS
    return pl.concat(frames).unique(subset="id").sort("time")


def sha256_lines(values: list[str]) -> str:
    return hashlib.sha256("\n".join(values).encode()).hexdigest()


def main() -> None:
    grid_cfg = config.load("grid")
    sources = config.load("sources")["sources"]
    out_dir = config.GOLD_DIR / "grid"
    out_dir.mkdir(parents=True, exist_ok=True)
    config.FROZEN_DIR.mkdir(parents=True, exist_ok=True)

    # --- Türkiye ---
    tr = grid_cfg["turkey"]
    world_res = grid_cfg["world"]["h3_resolution"]
    tr_cells = h3grid.bbox_cells(**tr["bbox"], res=tr["h3_resolution"])
    tr_table = h3grid.cell_table(tr_cells).with_columns(
        pl.Series("world_cell_id", [h3.cell_to_parent(c, world_res) for c in tr_cells])
    )
    tr_table.write_parquet(out_dir / "turkey_cells.parquet", compression="zstd")

    # --- Dünya ---
    rule = grid_cfg["world"]["active_rule"]
    catalog = rule_catalog(rule["catalog_start"], rule["catalog_end"], rule["min_mag"])
    static_dir = config.RAW_DIR / "static"
    faults = json.loads(fetch(sources["gem_faults"]["probe"], static_dir / "gem_active_faults.geojson").read_text())
    plates = json.loads(fetch(sources["pb2002"]["probe"], static_dir / "pb2002_boundaries.json").read_text())
    fault_points = h3grid.geojson_line_points(faults, rule["densify_km"])
    plate_points = h3grid.geojson_line_points(plates, rule["densify_km"])

    world_table = h3grid.apply_active_rule(
        h3grid.cell_table(h3grid.world_cells(world_res)),
        catalog["latitude"].to_numpy(),
        catalog["longitude"].to_numpy(),
        fault_points,
        plate_points,
        world_res,
        rule["fault_distance_km"],
    )
    world_table.write_parquet(out_dir / "world_cells.parquet", compression="zstd")
    active = world_table.filter(pl.col("is_active"))["cell_id"].to_list()

    # --- Dondurma ---
    pl.DataFrame({"cell_id": tr_cells}).write_csv(config.FROZEN_DIR / f"turkey_cells_r{tr['h3_resolution']}.csv")
    pl.DataFrame({"cell_id": active}).write_csv(config.FROZEN_DIR / f"world_active_cells_r{world_res}.csv")

    covered = catalog.with_columns(
        pl.struct("latitude", "longitude")
        .map_elements(lambda r: h3.latlng_to_cell(r["latitude"], r["longitude"], world_res), return_dtype=pl.String)
        .alias("cell")
    )["cell"].is_in(active)
    manifest = {
        "frozen_at": datetime.now(timezone.utc).isoformat(),
        "turkey": {
            "h3_resolution": tr["h3_resolution"],
            "bbox": tr["bbox"],
            "n_cells": len(tr_cells),
            "mean_area_km2": round(float(tr_table["area_km2"].mean()), 1),
            "sha256": sha256_lines(tr_cells),
        },
        "world": {
            "h3_resolution": world_res,
            "n_cells_total": world_table.height,
            "n_cells_active": len(active),
            "mean_area_km2": round(float(world_table["area_km2"].mean()), 1),
            "sha256_active": sha256_lines(active),
            "rule": rule,
            "rule_catalog_events": catalog.height,
            "rule_catalog_events_in_active_cells": int(covered.sum()),
            "active_by_reason": {
                "event_in_cell": int((world_table["n_events_rule"] > 0).sum()),
                "event_in_ring1": int((world_table["n_events_ring1_rule"] > 0).sum()),
                "near_fault": int((world_table["dist_fault_km"] <= rule["fault_distance_km"]).sum()),
                "near_plate_boundary": int((world_table["dist_plate_boundary_km"] <= rule["fault_distance_km"]).sum()),
            },
            "fault_points": len(fault_points),
            "plate_points": len(plate_points),
        },
    }
    (config.DOCS_DIR / "grid_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
