"""Adatbetöltés – Streamlit-gyorsítótárral (egyszer töltődik be, nem minden kattintásnál)."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"


@st.cache_data(show_spinner="Megyei adatok betöltése…")
def counties() -> tuple[pd.DataFrame, dict]:
    """Megyei tábla + GeoJSON (az azonosító a FIPS-kód)."""
    df = pd.read_csv(PROCESSED / "county.csv", dtype={"fips": str, "cbsa": str})
    shp = gpd.read_file(f"zip://{RAW / 'geo' / 'cb_2020_us_county_500k.zip'}!cb_2020_us_county_500k.shp")
    shp = shp[shp.STATEFP == "13"][["GEOID", "geometry"]].rename(columns={"GEOID": "fips"})
    cen = shp.to_crs("EPSG:5070").geometry.centroid.to_crs("EPSG:4326")
    df = df.merge(pd.DataFrame({"fips": shp.fips, "lon": cen.x, "lat": cen.y}), on="fips", how="left")
    shp = shp.to_crs("EPSG:4326")
    shp["geometry"] = shp.geometry.simplify(0.002, preserve_topology=True)
    geo = json.loads(shp.set_index("fips").to_json())
    for f in geo["features"]:
        f["id"] = f["id"] if "id" in f else f["properties"].get("fips")
    return df, geo


@st.cache_data(show_spinner="Atlanta-adatok betöltése…")
def tracts() -> tuple[pd.DataFrame, dict]:
    g = gpd.read_parquet(PROCESSED / "atlanta_tracts.parquet")
    g["geometry"] = g.geometry.simplify(0.0004, preserve_topology=True)
    for y in (2020, 2022, 2024):
        g[f"turnout_{y}_clip"] = g[f"turnout_{y}"].clip(upper=100)
    g["tract_label"] = g["county"] + " – " + g["NAME"].astype(str)
    geo = json.loads(g[["GEOID", "geometry"]].set_index("GEOID").to_json())
    return pd.DataFrame(g.drop(columns="geometry")), geo


@st.cache_data
def cpi() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "cpi_context.csv")


@st.cache_data
def docs(name: str) -> str:
    p = ROOT / "docs" / name
    return p.read_text(encoding="utf-8") if p.exists() else f"*Hiányzik: docs/{name}*"


@st.cache_data(show_spinner=False)
def roads() -> dict | None:
    import zoom_map
    return zoom_map.roads_geojson()
