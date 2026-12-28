"""
Megyei elemzési tábla előállítása – Georgia, 159 megye.

Bemenet:  data/raw/…   (lásd docs/sources.md)
Kimenet:  data/processed/county.csv   (+ .parquet, ha a pyarrow elérhető)
          data/processed/cpi_context.csv   (infláció – kontextus-idősor)
          data/interim/…  (köztes táblák, ellenőrzéshez)

Futtatás a projekt gyökeréből:
    python src/prepare_county.py

Lépések
  1. Megyelista és FIPS-kódok (Census népességbecslés)
  2. Választási eredmények
       2020 elnök, 2022 szenátus (1. forduló), 2022 kormányzó → GA SOS megyei összesítők
       2024 elnök → RDH szavazóköri fájl, megyére összegezve
  3. Kétpárti arány, különbség, swing, osztott szavazás
  4. Részvétel = a legfelső verseny összes szavazata / CVAP
  5. ACS-mutatók 2016–2020 és 2020–2024, valamint a változásuk
  6. Munkanélküliség (BLS LAUS, havi → éves átlag)
  7. Jövedelem (BEA), regionális árszint (RPP), reáljövedelem
  8. Megyetípus (NCHS-logika szerint, CBSA-delineációból) és térség
  9. Ellenőrzések
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
INTERIM.mkdir(parents=True, exist_ok=True)
PROCESSED.mkdir(parents=True, exist_ok=True)

STATE = "13"
ATLANTA_CORE = {"13121", "13089", "13067", "13135", "13063"}  # Fulton, DeKalb, Cobb, Gwinnett, Clayton
ATLANTA_MSA = 12060
# Az NCHS "nagyvárosi mag" (large central metro) szabálya a legnagyobb központi
# várost tartalmazó megyéket emeli ki. Atlanta városa Fulton és DeKalb megyében
# fekszik → ezt kézzel rögzítjük (az NCHS-fájllal ellenőrizendő, ha elérhető).
LARGE_CENTRAL = {"13121", "13089"}

ELECTION_YEARS = {"pres20": 2020, "sen22": 2022, "gov22": 2022, "pres24": 2024}


def log(msg: str) -> None:
    print(f"• {msg}")


def norm_name(s: str) -> str:
    """Megyenév normalizálása az illesztéshez ('DeKalb County' → 'dekalb')."""
    s = re.sub(r"\s+County$", "", str(s).strip(), flags=re.I)
    return re.sub(r"[^a-z]", "", s.lower())


# --------------------------------------------------------------------------- #
# 1. Megyelista
# --------------------------------------------------------------------------- #
def load_counties() -> pd.DataFrame:
    pop = pd.read_csv(RAW / "census" / "co-est2024-alldata.csv", encoding="latin-1",
                      dtype={"STATE": str, "COUNTY": str})
    pop = pop[(pop.STATE == STATE) & (pop.COUNTY != "000")].copy()
    pop["fips"] = pop.STATE + pop.COUNTY
    pop["county"] = pop.CTYNAME.str.replace(r"\s+County$", "", regex=True)
    pop["key"] = pop.CTYNAME.map(norm_name)
    out = pop[["fips", "county", "key", "POPESTIMATE2020", "POPESTIMATE2022", "POPESTIMATE2024"]]
    out = out.rename(columns={f"POPESTIMATE{y}": f"pop_{y}" for y in (2020, 2022, 2024)})
    out["pop_change_20_24_pct"] = 100 * (out.pop_2024 / out.pop_2020 - 1)
    assert len(out) == 159, f"159 megye kellene, {len(out)} van"
    log(f"Megyelista: {len(out)} megye")
    return out.reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 2. Választási eredmények
# --------------------------------------------------------------------------- #
def find_summary_dir(folder_prefix: str) -> Path:
    cands = [p for p in RAW.glob(f"{folder_prefix}*/**/summary") if p.is_dir()]
    if not cands:
        raise FileNotFoundError(f"Nincs 'summary' mappa ehhez: {folder_prefix}")
    return cands[0]


def read_sos_summaries(folder_prefix: str) -> pd.DataFrame:
    """A GA SOS megyénkénti summary.csv fájljait egy táblába fűzi."""
    d = find_summary_dir(folder_prefix)
    frames = []
    for z in sorted(d.glob("*-summary.zip")):
        county_name = re.split(r"_\d+_", z.name)[0]  # pl. "Ben_Hill_105380_..." → "Ben_Hill"
        with zipfile.ZipFile(z) as zf:
            df = pd.read_csv(zf.open("summary.csv"), encoding="cp1252")
        df["key"] = norm_name(county_name)
        frames.append(df)
    out = pd.concat(frames, ignore_index=True)
    out.columns = [c.strip().lower() for c in out.columns]
    return out


def party_of(choice: str) -> str:
    if "(Dem)" in choice:
        return "D"
    if "(Rep)" in choice:
        return "R"
    return "O"


def race_from_sos(df: pd.DataFrame, contest_regex: str, tag: str) -> pd.DataFrame:
    sub = df[df["contest name"].str.contains(contest_regex, regex=True, na=False)].copy()
    if sub.empty:
        raise ValueError(f"Nincs találat: {contest_regex}")
    contests = sub["contest name"].unique()
    # Egyes megyék (pl. Gwinnett) kétnyelvű versenyneveket használnak → megyénként
    # pontosan egy illeszkedő versenynek kell lennie.
    per_county = sub.groupby("key")["contest name"].nunique()
    assert (per_county == 1).all(), f"Több verseny illeszkedik ({tag}): {per_county[per_county > 1]}"
    sub["party"] = sub["choice name"].map(party_of)
    piv = sub.pivot_table(index="key", columns="party", values="total votes", aggfunc="sum", fill_value=0)
    piv = piv.reindex(columns=["D", "R", "O"], fill_value=0)
    piv[f"{tag}_total"] = piv[["D", "R", "O"]].sum(axis=1)
    piv = piv.rename(columns={"D": f"{tag}_dem", "R": f"{tag}_rep", "O": f"{tag}_oth"})
    log(f"{tag}: {len(piv)} megye – versenynevek: {list(contests)}")
    return piv.reset_index()


def race_2024_from_rdh(counties: pd.DataFrame) -> pd.DataFrame:
    import geopandas as gpd
    shp = next(RAW.glob("**/ga_2024_gen_all_prec.shp"))
    df = gpd.read_file(shp, ignore_geometry=True)
    pres = [c for c in df.columns if c.startswith("G24PRE")]
    dem = [c for c in pres if c[6] == "D"]
    rep = [c for c in pres if c[6] == "R"]
    oth = [c for c in pres if c not in dem + rep]
    # 18 szavazókör COUNTYFP='000' kóddal, 0 szavazattal (üres körzetek) → kihagyjuk
    df = df[df["COUNTYFP"].astype(str) != "000"]
    df["fips"] = STATE + df["COUNTYFP"].astype(str).str.zfill(3)
    agg = df.groupby("fips").agg(**{
        "pres24_dem": (dem[0], "sum"),
        "pres24_rep": (rep[0], "sum"),
    })
    agg["pres24_oth"] = df.groupby("fips")[oth].sum().sum(axis=1)
    agg["pres24_total"] = agg[["pres24_dem", "pres24_rep", "pres24_oth"]].sum(axis=1)
    log(f"pres24: RDH szavazóköri fájl ({len(df)} szavazókör) → {len(agg)} megye "
        f"[D={dem}, R={rep}]")
    return agg.reset_index()


def load_elections(counties: pd.DataFrame) -> pd.DataFrame:
    s20 = read_sos_summaries("November 3,2020")
    s22 = read_sos_summaries("November 8, 2022")
    r = counties[["fips", "key"]].copy()
    for part in (
        race_from_sos(s20, r"^President of the United States", "pres20"),
        race_from_sos(s22, r"^US Senate", "sen22"),
        race_from_sos(s22, r"^Governor", "gov22"),
    ):
        missing = set(r.key) - set(part.key)
        assert not missing, f"Nem illeszthető megyenevek: {missing}"
        r = r.merge(part, on="key", how="left")
    r = r.merge(race_2024_from_rdh(counties), on="fips", how="left")
    # Regisztrált választók (SOS) – kiegészítő mutató 2020-ra és 2022-re
    for tag, s in (("2020", s20), ("2022", s22)):
        reg = s.groupby("key")[["registered voters", "ballots cast"]].max()
        reg.columns = [f"registered_{tag}", f"ballots_cast_{tag}"]
        r = r.merge(reg.reset_index(), on="key", how="left")
    return r.drop(columns="key")


def add_election_measures(df: pd.DataFrame) -> pd.DataFrame:
    for tag in ELECTION_YEARS:
        two = df[f"{tag}_dem"] + df[f"{tag}_rep"]
        df[f"{tag}_dem2p"] = 100 * df[f"{tag}_dem"] / two            # demokrata kétpárti arány, %
        df[f"{tag}_margin"] = 100 * (df[f"{tag}_dem"] - df[f"{tag}_rep"]) / two  # D−R, százalékpont
    # Swing (pozitív = demokrata irányú elmozdulás), százalékpont
    df["swing_pres20_sen22"] = df.sen22_margin - df.pres20_margin
    df["swing_pres20_gov22"] = df.gov22_margin - df.pres20_margin
    df["swing_sen22_pres24"] = df.pres24_margin - df.sen22_margin
    df["swing_gov22_pres24"] = df.pres24_margin - df.gov22_margin
    df["swing_pres20_pres24"] = df.pres24_margin - df.pres20_margin
    # Osztott szavazás 2022: szenátusi − kormányzói különbség (pozitív = a szenátusi D jobb)
    df["split_sen_gov22"] = df.sen22_margin - df.gov22_margin
    return df


# --------------------------------------------------------------------------- #
# 4. CVAP és részvétel
# --------------------------------------------------------------------------- #
CVAP_FILES = {2020: "CVAP_2016-2020_ACS_csv_files.zip",
              2022: "CVAP_2018-2022_ACS_csv_files.zip",
              2024: "CVAP_2020-2024_ACS_csv_files.zip"}
CVAP_GROUPS = {"Total": "tot", "White Alone": "white", "Black or African American Alone": "black",
               "Asian Alone": "asian", "Hispanic or Latino": "hisp"}


def load_cvap() -> pd.DataFrame:
    out = None
    for year, fname in CVAP_FILES.items():
        with zipfile.ZipFile(RAW / "cvap" / fname) as zf:
            c = pd.read_csv(zf.open("County.csv"), encoding="latin-1")
        c = c[c.geoid.str.startswith(f"0500000US{STATE}")].copy()
        c["fips"] = c.geoid.str[-5:]
        c = c[c.lntitle.isin(CVAP_GROUPS)]
        w = c.pivot_table(index="fips", columns="lntitle", values="cvap_est", aggfunc="sum")
        w = w.rename(columns=CVAP_GROUPS)
        res = pd.DataFrame(index=w.index)
        res[f"cvap_{year}"] = w["tot"]
        for g in ("white", "black", "asian", "hisp"):
            res[f"cvap_{g}_share_{year}"] = 100 * w[g] / w["tot"]
        out = res if out is None else out.join(res)
    log(f"CVAP: {len(out)} megye, 3 időszak")
    return out.reset_index()


def add_turnout(df: pd.DataFrame) -> pd.DataFrame:
    # Számláló: a legfelső verseny összes szavazata (2020/2024 elnök, 2022 kormányzó),
    # hogy a három év egységesen mérhető legyen (2024-re nincs 'ballots cast' adatunk).
    df["turnout_2020"] = 100 * df.pres20_total / df.cvap_2020
    df["turnout_2022"] = 100 * df.gov22_total / df.cvap_2022
    df["turnout_2024"] = 100 * df.pres24_total / df.cvap_2024
    df["turnout_drop_20_22"] = df.turnout_2022 - df.turnout_2020
    df["turnout_rebound_22_24"] = df.turnout_2024 - df.turnout_2022
    df["turnout_change_20_24"] = df.turnout_2024 - df.turnout_2020
    return df


# --------------------------------------------------------------------------- #
# 5. ACS
# --------------------------------------------------------------------------- #
def acs_table(year: int, table: str, level: str = "county") -> pd.DataFrame:
    suffix = "county" if level == "county" else "tract_atl"
    df = pd.read_csv(RAW / "acs" / f"acs5_{year}_{table}_{suffix}.csv", dtype={"state": str, "county": str, "tract": str})
    if level == "county":
        df["geoid"] = df.state.str.zfill(2) + df.county.str.zfill(3)
    else:
        df["geoid"] = df.state.str.zfill(2) + df.county.str.zfill(3) + df.tract.str.zfill(6)
    est = [c for c in df.columns if re.fullmatch(rf"{table}_\d{{3}}E", c)]
    df = df[["geoid"] + est].set_index("geoid").apply(pd.to_numeric, errors="coerce")
    # A Census a hiányzó / nem számítható mediánokat negatív kóddal jelöli (pl. -666666666)
    return df.mask(df < 0)


def acs_indicators(year: int, level: str = "county") -> pd.DataFrame:
    t = lambda name: acs_table(year, name, level)  # noqa: E731
    r = pd.DataFrame(index=t("B01003").index)
    r["acs_pop"] = t("B01003")["B01003_001E"]
    r["median_age"] = t("B01002")["B01002_001E"]
    b = t("B03002")
    r["white_nh_share"] = 100 * b.B03002_003E / b.B03002_001E
    r["black_nh_share"] = 100 * b.B03002_004E / b.B03002_001E
    r["asian_nh_share"] = 100 * b.B03002_006E / b.B03002_001E
    r["hisp_share"] = 100 * b.B03002_012E / b.B03002_001E
    r["median_hh_income"] = t("B19013")["B19013_001E"]
    p = t("B17001")
    r["poverty_rate"] = 100 * p.B17001_002E / p.B17001_001E
    e = t("B15003")
    r["bachelor_plus_share"] = 100 * e[["B15003_022E", "B15003_023E", "B15003_024E", "B15003_025E"]].sum(axis=1) / e.B15003_001E
    l = t("B23025")
    r["acs_unemp_rate"] = 100 * l.B23025_005E / l.B23025_003E
    r["median_rent"] = t("B25064")["B25064_001E"]
    rb = t("B25070")
    r["rent_burden_share"] = 100 * rb[["B25070_007E", "B25070_008E", "B25070_009E", "B25070_010E"]].sum(axis=1) / (rb.B25070_001E - rb.B25070_011E)
    o = t("B25003")
    r["owner_share"] = 100 * o.B25003_002E / o.B25003_001E
    f = t("B05002")
    r["foreign_born_share"] = 100 * f.B05002_013E / f.B05002_001E
    return r


def load_acs(level: str = "county") -> pd.DataFrame:
    a20 = acs_indicators(2020, level).add_suffix("_2020")
    a24 = acs_indicators(2024, level).add_suffix("_2024")
    out = a20.join(a24, how="outer")
    base = [c[:-5] for c in a20.columns]
    for c in base:
        out[f"{c}_chg"] = out[f"{c}_2024"] - out[f"{c}_2020"]
    log(f"ACS ({level}): {len(out)} egység, {len(base)} mutató × 2 időszak + változás")
    return out


# --------------------------------------------------------------------------- #
# 6. Munkanélküliség (BLS LAUS)
# --------------------------------------------------------------------------- #
def load_laus() -> pd.DataFrame:
    data = json.loads((RAW / "bls" / "laus_ga_county_rate_2019_2024.json").read_text())
    rows = []
    for s in data:
        fips = s["seriesID"][5:10]
        for d in s["data"]:
            if d["period"].startswith("M") and d["period"] != "M13":
                rows.append((fips, int(d["year"]), float(d["value"])))
    m = pd.DataFrame(rows, columns=["fips", "year", "rate"])
    n_months = m.groupby(["fips", "year"]).size()
    incomplete = n_months[n_months < 12]
    if len(incomplete):
        log(f"  figyelem: {len(incomplete)} megye-év hiányos havi adattal")
    ann = m.groupby(["fips", "year"]).rate.mean().unstack()
    out = pd.DataFrame(index=ann.index)
    for y in (2020, 2022, 2024):
        out[f"unemp_{y}"] = ann[y]
    out["unemp_chg_20_24"] = out.unemp_2024 - out.unemp_2020
    out["unemp_chg_22_24"] = out.unemp_2024 - out.unemp_2022
    log(f"LAUS: {len(out)} megye, éves átlag a havi rátákból")
    return out.reset_index()


# --------------------------------------------------------------------------- #
# 7. Jövedelem, RPP, reáljövedelem; 8. megyetípus
# --------------------------------------------------------------------------- #
def bea_csv(zipname: str, member: str) -> pd.DataFrame:
    with zipfile.ZipFile(RAW / "bea" / zipname) as zf:
        df = pd.read_csv(zf.open(member), encoding="latin-1", dtype={"GeoFIPS": str})
    df["GeoFIPS"] = df.GeoFIPS.str.replace('"', "").str.strip()
    return df


def load_cbsa() -> pd.DataFrame:
    x = pd.read_excel(RAW / "census" / "cbsa_delineation_2023.xlsx", header=2, dtype=str)
    x = x[x["FIPS State Code"] == STATE].copy()
    x["fips"] = x["FIPS State Code"] + x["FIPS County Code"].str.zfill(3)
    x = x.rename(columns={"CBSA Code": "cbsa", "CBSA Title": "cbsa_title",
                          "Metropolitan/Micropolitan Statistical Area": "cbsa_type",
                          "Central/Outlying County": "central_outlying"})
    return x[["fips", "cbsa", "cbsa_title", "cbsa_type", "central_outlying"]]


def county_type(df: pd.DataFrame, pop_all: pd.DataFrame) -> pd.DataFrame:
    """NCHS-logika: 1 M+ agglomeráció mag/külváros, 250 ezer–1 M közepes, <250 ezer kis,
    micropolitan = kisváros, egyéb = vidék. A CBSA-népesség az összes (állam-
    határon átnyúló) megye 2023-as becsléséből számolva."""
    x = pd.read_excel(RAW / "census" / "cbsa_delineation_2023.xlsx", header=2, dtype=str)
    x = x.dropna(subset=["FIPS State Code"])
    x["fips"] = x["FIPS State Code"].str.zfill(2) + x["FIPS County Code"].str.zfill(3)
    x = x.merge(pop_all, on="fips", how="left")
    cbsa_pop = x.groupby("CBSA Code").pop_2023.sum()
    df["cbsa_pop_2023"] = df.cbsa.map(cbsa_pop)

    def classify(r):
        if r.cbsa_type == "Metropolitan Statistical Area":
            if r.cbsa_pop_2023 >= 1_000_000:
                return "1 Nagyvárosi mag" if r.fips in LARGE_CENTRAL else "2 Nagyvárosi külváros"
            if r.cbsa_pop_2023 >= 250_000:
                return "3 Közepes metropolisz"
            return "4 Kis metropolisz"
        if r.cbsa_type == "Micropolitan Statistical Area":
            return "5 Kisváros (micropolitan)"
        return "6 Vidék (noncore)"

    df["county_type"] = df.apply(classify, axis=1)
    df["region"] = np.select(
        [df.fips.isin(ATLANTA_CORE), df.cbsa == str(ATLANTA_MSA)],
        ["Atlanta-mag (5 megye)", "Atlanta-agglomeráció többi része"],
        default="Georgia többi része",
    )
    return df


def load_income_rpp(df: pd.DataFrame) -> pd.DataFrame:
    years = ["2020", "2022", "2024"]
    # Egy főre jutó személyi jövedelem (CAINC1, 3. sor)
    c = bea_csv("CAINC1.zip", "CAINC1_GA_1969_2024.csv")
    c = c[(c.LineCode == 3) & (c.GeoFIPS != "13000")].set_index("GeoFIPS")[years].apply(pd.to_numeric, errors="coerce")
    c.columns = [f"pc_income_{y}" for y in years]
    df = df.merge(c, left_on="fips", right_index=True, how="left")

    # RPP: agglomeráció (MARPP) és állam (SARPP), 1. sor = összes tétel
    m = bea_csv("MARPP.zip", "MARPP_MSA_2008_2024.csv")
    m = m[m.LineCode == 1].set_index("GeoFIPS")[years].apply(pd.to_numeric, errors="coerce")
    s = bea_csv("SARPP.zip", "SARPP_STATE_2008_2024.csv")
    s = s[(s.LineCode == 1) & (s.GeoFIPS == "13000")][years].apply(pd.to_numeric, errors="coerce").iloc[0]

    for y in years:
        rpp_msa = df.cbsa.map(m[y]) if "cbsa" in df else np.nan
        df[f"rpp_{y}"] = rpp_msa
        # Georgia agglomeráción kívüli része: a BEA nem közli külön → maradékként becsüljük
        # (állami RPP × állami népesség − Σ agglomerációs megyék RPP × népesség) / maradék népesség.
        # Közelítés: a BEA kiadás-súlyozott, mi népesség-súlyozunk → a módszertanban jelezni kell.
        pop = df[f"pop_{y}"]
        metro = df[f"rpp_{y}"].notna()
        rest_rpp = (s[y] * pop.sum() - (df.loc[metro, f"rpp_{y}"] * pop[metro]).sum()) / pop[~metro].sum()
        df.loc[~metro, f"rpp_{y}"] = rest_rpp
        df[f"rpp_source_{y}"] = np.where(metro, "agglomeráció (BEA)", "nem-agglomerációs maradék (becsült)")
        log(f"RPP {y}: agglomeráción kívüli becsült érték = {rest_rpp:.1f}")

    # Évek közötti deflálás: országos CPI-U éves átlaga, 2024-es dollárra
    cpi = load_cpi()
    us = cpi.set_index("year")["cpi_us"]
    for y in years:
        df[f"real_pc_income_{y}"] = df[f"pc_income_{y}"] / (df[f"rpp_{y}"] / 100) * (us[2024] / us[int(y)])
    df["real_pc_income_chg_20_24_pct"] = 100 * (df.real_pc_income_2024 / df.real_pc_income_2020 - 1)
    df["pc_income_chg_20_24_pct"] = 100 * (df.pc_income_2024 / df.pc_income_2020 - 1)
    return df


def load_cpi() -> pd.DataFrame:
    data = json.loads((RAW / "bls" / "cpi_2019_2024.json").read_text())
    names = {"CUURS35CSA0": "cpi_atlanta", "CUUR0300SA0": "cpi_south", "CUUR0000SA0": "cpi_us"}
    rows = []
    for s in data:
        for d in s["data"]:
            if d["period"].startswith("M") and d["period"] != "M13":
                rows.append((names[s["seriesID"]], int(d["year"]), int(d["period"][1:]), float(d["value"])))
    m = pd.DataFrame(rows, columns=["series", "year", "month", "value"])
    m.sort_values(["series", "year", "month"]).to_csv(INTERIM / "cpi_monthly.csv", index=False)
    ann = m.groupby(["year", "series"]).value.mean().unstack().reset_index()
    for col in names.values():
        ann[f"{col}_infl_pct"] = 100 * ann[col].pct_change()
    return ann


# --------------------------------------------------------------------------- #
# 9. Összeállítás és ellenőrzés
# --------------------------------------------------------------------------- #
# Ellenőrzéshez: hivatalos állami végeredmények. 2020-ban az újraszámlálás utáni
# (dec. 7.) végeredmény szerepel; a GA SOS történeti fájlja kb. 900 szavazattal
# eltérhet, ha az első (nov. 20-i) hitelesítést tartalmazza → 0,05% tűréssel vetjük össze.
OFFICIAL_STATEWIDE = {
    "pres20": (2_473_633, 2_461_854),
    "pres24": (2_548_017, 2_663_117),
}


def validate(df: pd.DataFrame) -> None:
    print("\nEllenőrzés")
    assert len(df) == 159 and df.fips.is_unique, "159 egyedi megye kell"
    for tag in ELECTION_YEARS:
        d, r = int(df[f"{tag}_dem"].sum()), int(df[f"{tag}_rep"].sum())
        msg = f"  {tag}: D={d:,}  R={r:,}  állami különbség={100*(d-r)/(d+r):+.2f} pp"
        if tag in OFFICIAL_STATEWIDE:
            od, orr = OFFICIAL_STATEWIDE[tag]
            ok = abs(d - od) / od <= 0.0005 and abs(r - orr) / orr <= 0.0005
            msg += (f"  ✓ egyezik a hivatalossal (eltérés: D {d - od:+,}, R {r - orr:+,})" if ok
                    else f"  ✗ ELTÉR (hiv.: {od:,} / {orr:,})")
        print(msg)
    key_cols = [c for c in df.columns if c.startswith(("pres", "sen22", "gov22", "turnout", "cvap_", "unemp", "rpp_", "real_pc"))]
    na = df[key_cols].isna().sum()
    na = na[na > 0]
    print("  hiányzó értékek a kulcsoszlopokban:", "nincs" if na.empty else dict(na))
    bad = df[(df.turnout_2020 > 100) | (df.turnout_2024 > 100)]
    if len(bad):
        print(f"  figyelem: {len(bad)} megyében 100% feletti részvétel (CVAP-becslési hiba): {list(bad.county)}")
    print("  megyetípusok:", df.county_type.value_counts().sort_index().to_dict())


def main() -> None:
    counties = load_counties()

    elections = load_elections(counties)
    df = counties.drop(columns="key").merge(elections, on="fips", how="left")
    df = add_election_measures(df)

    df = df.merge(load_cvap(), on="fips", how="left")
    df = add_turnout(df)

    acs = load_acs("county").reset_index().rename(columns={"geoid": "fips"})
    df = df.merge(acs, on="fips", how="left")

    df = df.merge(load_laus(), on="fips", how="left")

    df = df.merge(load_cbsa(), on="fips", how="left")
    pop_all = pd.read_csv(RAW / "census" / "co-est2024-alldata.csv", encoding="latin-1",
                          dtype={"STATE": str, "COUNTY": str})
    pop_all = pop_all[pop_all.COUNTY != "000"].assign(fips=lambda d: d.STATE + d.COUNTY)[["fips", "POPESTIMATE2023"]]
    pop_all = pop_all.rename(columns={"POPESTIMATE2023": "pop_2023"})
    df = county_type(df, pop_all)
    df = load_income_rpp(df)

    validate(df)

    cpi = load_cpi()
    cpi.to_csv(PROCESSED / "cpi_context.csv", index=False)
    df.to_csv(PROCESSED / "county.csv", index=False)
    try:
        df.to_parquet(PROCESSED / "county.parquet", index=False)
    except Exception:  # noqa: BLE001
        pass
    acs_tract = load_acs("tract")
    acs_tract.to_csv(INTERIM / "acs_tract_atl.csv")
    print(f"\nKész: data/processed/county.csv  ({df.shape[0]} sor × {df.shape[1]} oszlop)")


if __name__ == "__main__":
    main()
