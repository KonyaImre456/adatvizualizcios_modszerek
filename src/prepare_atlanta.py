"""
Atlanta-nézet adatai: az 5 központi megye (Fulton, DeKalb, Cobb, Gwinnett, Clayton)
szavazóköri eredményeinek átvetítése a 2020-as census tractokra.

Bemenet:  data/raw/…  (VEST 2020, RDH 2022/2024, Census tracthatárok, CVAP, ACS)
          data/interim/acs_tract_atl.csv   (a prepare_county.py állítja elő)
Kimenet:  data/processed/atlanta_tracts.parquet  (GeoParquet, geometriával, EPSG:4326)
          data/processed/atlanta_tracts.csv    (geometria nélkül)
          data/interim/atl_interpolation_check.csv  (szavazatmegmaradás ellenőrzése)

Futtatás a projekt gyökeréből (a prepare_county.py után):
    python src/prepare_atlanta.py

Módszer – népesség-súlyozott (dasymetrikus) interpoláció census blockokkal
  A szavazókörök és a tractok határai nem esnek egybe, és a szavazókörök
  2020, 2022 és 2024 között változtak. Ezért minden évet ugyanarra a stabil
  egységre, a 2020-as tractokra vetítünk:
      szavazat(tract) = Σ_sz  szavazat(sz) × népesség(sz ∩ tract) / népesség(sz)
  ahol a népességet a 2020-as census blockokból (POP20) számoljuk: minden block
  a reprezentatív pontja alapján egy szavazókörhöz, a GEOID-ja alapján pedig
  pontosan egy tracthoz tartozik.

  Miért nem elég a területarányos súlyozás? Az egyenletes eloszlást feltételezi
  a szavazókör területén, ezért a ritkán lakott (nagy területű, kis népességű)
  tractok túl sok szavazatot kapnak → első futtatáskor 154 tractban 100% feletti
  "részvétel" adódott. A blockalapú súlyozás ezt megszünteti.

  Tartalék: ha egy szavazókörbe nem esik lakott block (pl. ipari terület),
  vagy a blockfájl hiányzik, területarányos súlyozást használunk.
  A súlyokat szavazókörönként 1-re normáljuk, így egyetlen szavazat sem vész el.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

STATE = "13"
CORE = {"121": "Fulton", "089": "DeKalb", "067": "Cobb", "135": "Gwinnett", "063": "Clayton"}
AREA_CRS = "EPSG:5070"  # CONUS Albers, egyenlő területű – a területszámításhoz

# Verseny → (D oszlop, R oszlop, egyéb oszlopok előtagja)
RACES = {
    "pres20": {"file": "vest2020", "dem": "C20PREDBID", "rep": "C20PRERTRU", "prefix": "C20PRE"},
    "sen22": {"file": "rdh2022", "dem": "G22USSDWAR", "rep": "G22USSRWAL", "prefix": "G22USS"},
    "gov22": {"file": "rdh2022", "dem": "G22GOVDABR", "rep": "G22GOVRKEM", "prefix": "G22GOV"},
    "pres24": {"file": "rdh2024", "dem": "G24PREDHAR", "rep": "G24PRERTRU", "prefix": "G24PRE"},
}
# Megjegyzés: 2020-ban a VEST 'C20' (újraszámlálás utáni, hivatalos) oszlopait használjuk.

MIN_CVAP = 200  # ennél kisebb CVAP-ú tractokban a részvétel és az arányok nem megbízhatók


def log(msg: str) -> None:
    print(f"• {msg}")


# --------------------------------------------------------------------------- #
# Betöltés
# --------------------------------------------------------------------------- #
def load_tracts() -> gpd.GeoDataFrame:
    t = gpd.read_file(f"zip://{RAW / 'geo' / 'cb_2020_13_tract_500k.zip'}!cb_2020_13_tract_500k.shp")
    t = t[t.COUNTYFP.isin(CORE)].copy()
    t["county"] = t.COUNTYFP.map(CORE)
    t = t[["GEOID", "COUNTYFP", "county", "NAME", "ALAND", "geometry"]].to_crs(AREA_CRS)
    log(f"Tractok: {len(t)} az 5 megyében")
    return t


def load_precincts(which: str) -> gpd.GeoDataFrame:
    if which == "vest2020":
        g = gpd.read_file(f"zip://{RAW / 'dataverse_files' / 'ga_2020.zip'}!ga_2020.shp")
        g["cfips"] = g["FIPS2"].astype(str).str.zfill(3)
    elif which == "rdh2022":
        g = gpd.read_file(next(RAW.glob("**/ga_2022_gen_st_prec.shp")))
        g["cfips"] = g["COUNTYFP"].astype(str).str.zfill(3)
    elif which == "rdh2024":
        g = gpd.read_file(next(RAW.glob("**/ga_2024_gen_all_prec.shp")))
        g["cfips"] = g["COUNTYFP"].astype(str).str.zfill(3)
    else:
        raise ValueError(which)
    g = g[g.cfips.isin(CORE)].copy()
    g = g.to_crs(AREA_CRS)
    g["geometry"] = g.geometry.make_valid()
    g = g[~g.geometry.is_empty]
    g["pid"] = np.arange(len(g))
    return g


def race_columns(g: gpd.GeoDataFrame, tag: str) -> gpd.GeoDataFrame:
    spec = RACES[tag]
    cols = [c for c in g.columns if c.startswith(spec["prefix"])]
    out = g[["pid", "cfips", "geometry"]].copy()
    out[f"{tag}_dem"] = g[spec["dem"]].astype(float)
    out[f"{tag}_rep"] = g[spec["rep"]].astype(float)
    out[f"{tag}_total"] = g[cols].astype(float).sum(axis=1)
    out[f"{tag}_oth"] = out[f"{tag}_total"] - out[f"{tag}_dem"] - out[f"{tag}_rep"]
    return out


# --------------------------------------------------------------------------- #
# Interpoláció
# --------------------------------------------------------------------------- #
def areal_interpolate(prec: gpd.GeoDataFrame, tracts: gpd.GeoDataFrame, value_cols: list[str]) -> pd.DataFrame:
    inter = gpd.overlay(prec[["pid"] + value_cols + ["geometry"]], tracts[["GEOID", "geometry"]],
                        how="intersection", keep_geom_type=True)
    inter["a"] = inter.geometry.area
    inter["w"] = inter.a / inter.groupby("pid").a.transform("sum")
    for c in value_cols:
        inter[c] = inter[c] * inter.w
    unmatched = set(prec.pid) - set(inter.pid)
    lost = prec[prec.pid.isin(unmatched)][value_cols].sum()
    if unmatched:
        log(f"  figyelem: {len(unmatched)} szavazókör nem metsz egyetlen tractot sem "
            f"(elveszett szavazat: {lost.to_dict()})")
    return inter.groupby("GEOID")[value_cols].sum()


def load_blocks() -> gpd.GeoDataFrame | None:
    z = RAW / "geo" / "tl_2020_13_tabblock20.zip"
    if not z.exists():
        log("FIGYELEM: nincs blockfájl (python src/download.py geo) → területarányos súlyozás")
        return None
    b = gpd.read_file(f"zip://{z}!tl_2020_13_tabblock20.shp",
                      columns=["GEOID20", "COUNTYFP20", "POP20"])
    b = b[b.COUNTYFP20.isin(CORE)].to_crs(AREA_CRS)
    b["geometry"] = b.geometry.representative_point()
    b["tract"] = b.GEOID20.str[:11]
    log(f"Census blockok: {len(b)} (népesség: {int(b.POP20.sum()):,})")
    return b[["tract", "POP20", "geometry"]]


def pop_interpolate(prec: gpd.GeoDataFrame, tracts: gpd.GeoDataFrame, blocks: gpd.GeoDataFrame,
                    value_cols: list[str]) -> tuple[pd.DataFrame, dict]:
    j = gpd.sjoin(blocks, prec[["pid", "geometry"]], how="inner", predicate="within")
    pt = j.groupby(["pid", "tract"]).POP20.sum().reset_index()
    pt["w"] = pt.POP20 / pt.groupby("pid").POP20.transform("sum")
    pt = pt[pt.w.notna() & (pt.w > 0)]
    pop_pids = set(pt.pid)
    # tartalék: népesség nélküli szavazókörök → területarányos súly
    rest = prec[~prec.pid.isin(pop_pids)]
    parts = []
    if len(pt):
        m = pt.merge(prec[["pid"] + value_cols], on="pid")
        for c in value_cols:
            m[c] = m[c] * m.w
        parts.append(m.rename(columns={"tract": "GEOID"}).groupby("GEOID")[value_cols].sum())
    if len(rest):
        parts.append(areal_interpolate(rest, tracts, value_cols))
    alloc = pd.concat(parts).groupby(level=0).sum()
    stats = {"pop_weighted": len(pop_pids), "area_fallback": len(rest),
             "fallback_votes": float(rest[value_cols[-1]].sum())}
    return alloc, stats


def interpolate_all(tracts: gpd.GeoDataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    result = pd.DataFrame(index=tracts.GEOID)
    checks = []
    cache: dict[str, gpd.GeoDataFrame] = {}
    blocks = load_blocks()
    for tag, spec in RACES.items():
        if spec["file"] not in cache:
            cache[spec["file"]] = load_precincts(spec["file"])
        prec = race_columns(cache[spec["file"]], tag)
        vcols = [f"{tag}_{k}" for k in ("dem", "rep", "oth", "total")]
        if blocks is not None:
            alloc, st = pop_interpolate(prec, tracts, blocks, vcols)
            log(f"{tag}: népesség-súly {st['pop_weighted']} szavazókör, területi tartalék "
                f"{st['area_fallback']} ({st['fallback_votes']:.0f} szavazat)")
        else:
            alloc = areal_interpolate(prec, tracts, vcols)
        result = result.join(alloc)
        # Szavazatmegmaradás megyénként: eredeti szavazókörök vs. tractokra vetített
        orig = prec.groupby("cfips")[f"{tag}_total"].sum()
        tr_cty = tracts.set_index("GEOID").COUNTYFP
        new = alloc[f"{tag}_total"].groupby(tr_cty.reindex(alloc.index)).sum()
        for c in CORE:
            checks.append({"race": tag, "county": CORE[c], "precinct_total": orig.get(c, 0),
                           "tract_total": new.get(c, 0)})
        log(f"{tag}: {len(prec)} szavazókör → {alloc.shape[0]} tract")
    chk = pd.DataFrame(checks)
    chk["diff"] = chk.tract_total - chk.precinct_total
    chk["diff_pct"] = 100 * chk["diff"] / chk.precinct_total
    return result.fillna(0), chk


# --------------------------------------------------------------------------- #
# CVAP, ACS, mérőszámok
# --------------------------------------------------------------------------- #
CVAP_FILES = {2020: "CVAP_2016-2020_ACS_csv_files.zip",
              2022: "CVAP_2018-2022_ACS_csv_files.zip",
              2024: "CVAP_2020-2024_ACS_csv_files.zip"}
CVAP_GROUPS = {"Total": "tot", "White Alone": "white", "Black or African American Alone": "black",
               "Asian Alone": "asian", "Hispanic or Latino": "hisp"}


def load_cvap_tract() -> pd.DataFrame:
    out = None
    prefixes = tuple(f"1400000US{STATE}{c}" for c in CORE)
    for year, fname in CVAP_FILES.items():
        with zipfile.ZipFile(RAW / "cvap" / fname) as zf:
            c = pd.read_csv(zf.open("Tract.csv"), encoding="latin-1")
        c = c[c.geoid.str.startswith(prefixes) & c.lntitle.isin(CVAP_GROUPS)].copy()
        c["GEOID"] = c.geoid.str[-11:]
        w = c.pivot_table(index="GEOID", columns="lntitle", values="cvap_est", aggfunc="sum").rename(columns=CVAP_GROUPS)
        res = pd.DataFrame(index=w.index)
        res[f"cvap_{year}"] = w["tot"]
        for g in ("white", "black", "asian", "hisp"):
            res[f"cvap_{g}_share_{year}"] = 100 * w[g] / w["tot"].replace(0, np.nan)
        out = res if out is None else out.join(res, how="outer")
    log(f"CVAP (tract): {len(out)} tract, 3 időszak")
    return out


def add_measures(df: pd.DataFrame) -> pd.DataFrame:
    for tag in RACES:
        two = (df[f"{tag}_dem"] + df[f"{tag}_rep"]).replace(0, np.nan)
        df[f"{tag}_dem2p"] = 100 * df[f"{tag}_dem"] / two
        df[f"{tag}_margin"] = 100 * (df[f"{tag}_dem"] - df[f"{tag}_rep"]) / two
    df["swing_pres20_sen22"] = df.sen22_margin - df.pres20_margin
    df["swing_pres20_gov22"] = df.gov22_margin - df.pres20_margin
    df["swing_sen22_pres24"] = df.pres24_margin - df.sen22_margin
    df["swing_gov22_pres24"] = df.pres24_margin - df.gov22_margin
    df["swing_pres20_pres24"] = df.pres24_margin - df.pres20_margin
    df["split_sen_gov22"] = df.sen22_margin - df.gov22_margin
    df["turnout_2020"] = 100 * df.pres20_total / df.cvap_2020.replace(0, np.nan)
    df["turnout_2022"] = 100 * df.gov22_total / df.cvap_2022.replace(0, np.nan)
    df["turnout_2024"] = 100 * df.pres24_total / df.cvap_2024.replace(0, np.nan)
    df["turnout_drop_20_22"] = df.turnout_2022 - df.turnout_2020
    df["turnout_rebound_22_24"] = df.turnout_2024 - df.turnout_2022
    df["turnout_change_20_24"] = df.turnout_2024 - df.turnout_2020
    # Megbízhatósági jelző: kis CVAP-ú tractok (pl. repülőtér, ipari terület, kollégium)
    df["low_pop_flag"] = (df[["cvap_2020", "cvap_2022", "cvap_2024"]].min(axis=1) < MIN_CVAP) | (df.pres24_total < 50)
    # A 100% feletti "részvétel" az interpoláció / CVAP-becslés hibájára utal
    df["turnout_flag"] = df[["turnout_2020", "turnout_2022", "turnout_2024"]].max(axis=1) > 100
    return df


def validate(df: pd.DataFrame, chk: pd.DataFrame) -> None:
    print("\nEllenőrzés")
    print("  szavazatmegmaradás (szavazókör → tract), max. eltérés megyénként:")
    print("   ", chk.groupby("race")["diff_pct"].apply(lambda s: f"{s.abs().max():.4f}%").to_dict())
    county = pd.read_csv(PROCESSED / "county.csv", dtype={"fips": str}).set_index("fips")
    by_cty = df.groupby("COUNTYFP")[[f"{t}_total" for t in RACES]].sum()
    by_cty.index = STATE + by_cty.index
    comp = (by_cty / county.loc[by_cty.index, by_cty.columns] - 1) * 100
    print("  a megyei táblához képest (%, 2020-ban az újraszámlálás miatt kis eltérés várható):")
    print(comp.round(3).to_string())
    print(f"  tractok: {len(df)}, ebből kis népességű (jelölt): {int(df.low_pop_flag.sum())}, "
          f"100% feletti részvétel: {int(df.turnout_flag.sum())}")


def main() -> None:
    tracts = load_tracts()
    votes, chk = interpolate_all(tracts)
    chk.to_csv(INTERIM / "atl_interpolation_check.csv", index=False)

    df = tracts.set_index("GEOID").join(votes)
    df = df.join(load_cvap_tract())
    acs = pd.read_csv(INTERIM / "acs_tract_atl.csv", dtype={"geoid": str}).set_index("geoid")
    df = df.join(acs)
    df = add_measures(df)
    df = gpd.GeoDataFrame(df.reset_index(), geometry="geometry", crs=AREA_CRS)

    validate(df, chk)

    out = df.to_crs("EPSG:4326")
    # GeoParquet: gyors, tömör, és – a SQLite-alapú GeoPackage-dzsel ellentétben –
    # felhőben szinkronizált vagy csatolt mappában is megbízhatóan írható/olvasható.
    out.to_parquet(PROCESSED / "atlanta_tracts.parquet", index=False)
    out.drop(columns="geometry").to_csv(PROCESSED / "atlanta_tracts.csv", index=False)
    print(f"\nKész: data/processed/atlanta_tracts.parquet  ({len(out)} tract × {out.shape[1]} oszlop)")


if __name__ == "__main__":
    main()
