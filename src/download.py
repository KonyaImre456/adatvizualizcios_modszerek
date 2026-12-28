"""
Adatletöltő szkript – Georgia választási dashboard (projektfeladat)

Letölti a nem választási forrásokat a data/raw/ mappába:
  ACS 5 éves (2016–2020, 2020–2024) – megye (GA) + tract (5 atlantai megye)
  CVAP (2016–2020, 2018–2022, 2020–2024)
  BLS LAUS megyei munkanélküliségi ráta (API, havi, 2019–2024)
  BLS CPI-U: Atlanta, déli régió, országos (2019–2024)
  BEA: CAINC1 (megyei jövedelem), MARPP (agglomerációs RPP), SARPP (állami RPP)
  Census: megyei népességbecslés, CBSA-delineáció, megye- és tracthatárok

Használat (a projekt gyökeréből, aktív venv-vel):
    python src/download.py            # minden
    python src/download.py acs bls    # csak a megadott csoportok

A Census API-kulcsot a CENSUS_API_KEY környezeti változóból vagy a projekt
gyökerében lévő .env fájlból olvassa (CENSUS_API_KEY=...). A .env nincs gitben.

A már letöltött fájlokat nem tölti le újra (törlés után újrafut).
Ha egy URL nem működik, a szkript nem áll le: a végén kiírja a hibás tételeket.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

STATE_FIPS = "13"  # Georgia
ATLANTA_COUNTIES = {  # 5 központi megye
    "121": "Fulton",
    "089": "DeKalb",
    "067": "Cobb",
    "135": "Gwinnett",
    "063": "Clayton",
}

ACS_YEARS = [2020, 2024]  # 2016–2020 és 2020–2024 ötéves becslés
ACS_TABLES = {
    "B01003": "Teljes népesség",
    "B01002": "Medián életkor",
    "B03002": "Faj × hispán eredet",
    "B19013": "Medián háztartási jövedelem",
    "B17001": "Szegénységi státusz",
    "B15003": "Iskolai végzettség (25+)",
    "B23025": "Munkaerő-piaci státusz",
    "B25064": "Medián bérleti díj",
    "B25070": "Lakbérteher",
    "B25003": "Tulajdonos / bérlő",
    "B05002": "Születési hely",
}

# Egyes hivatalok (főleg a BLS) elutasítják a "robot" kéréseket fejléc nélkül.
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
}

FAILED: list[tuple[str, str, str]] = []  # (tétel, url, hiba)


# --------------------------------------------------------------------------- #
# Segédfüggvények
# --------------------------------------------------------------------------- #
def census_key() -> str:
    key = os.environ.get("CENSUS_API_KEY")
    env_file = ROOT / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.strip().startswith("CENSUS_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key:
        sys.exit(
            "Hiányzik a CENSUS_API_KEY. Hozz létre egy .env fájlt a projekt "
            "gyökerében ezzel a sorral:  CENSUS_API_KEY=a_te_kulcsod"
        )
    return key


def fetch(label: str, url: str, dest: Path, params: dict | None = None) -> bool:
    """Letölt egy fájlt, ha még nincs meg. Hibánál nem áll le."""
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  = megvan      {dest.relative_to(ROOT)}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with requests.get(url, params=params, headers=HEADERS, stream=True, timeout=120) as r:
            r.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(chunk_size=1 << 16):
                    f.write(chunk)
            tmp.rename(dest)
        print(f"  ✓ letöltve    {dest.relative_to(ROOT)}")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ HIBA        {label}: {e}")
        FAILED.append((label, url, str(e)))
        return False


def census_api(label: str, year: int, dataset: str, get: str, geo_for: str,
               geo_in: str | None, dest: Path, key: str) -> None:
    """Census API → CSV (az API JSON-tömböt ad, ezt alakítjuk át)."""
    if dest.exists() and dest.stat().st_size > 0:
        print(f"  = megvan      {dest.relative_to(ROOT)}")
        return
    url = f"https://api.census.gov/data/{year}/{dataset}"
    params = {"get": get, "for": geo_for, "key": key}
    if geo_in:
        params["in"] = geo_in
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=120)
        r.raise_for_status()
        rows = r.json()
        dest.parent.mkdir(parents=True, exist_ok=True)
        import csv
        with open(dest, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
        print(f"  ✓ letöltve    {dest.relative_to(ROOT)}  ({len(rows) - 1} sor)")
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ HIBA        {label}: {e}")
        FAILED.append((label, url, str(e)))
    time.sleep(0.2)  # kíméljük az API-t


# --------------------------------------------------------------------------- #
# Letöltő csoportok
# --------------------------------------------------------------------------- #
def download_acs() -> None:
    print("\n[ACS 5 éves becslések]")
    key = census_key()
    for year in ACS_YEARS:
        for table, desc in ACS_TABLES.items():
            # Megye: mind a 159 georgiai megye
            census_api(
                f"ACS {year} {table} megye", year, "acs/acs5",
                f"NAME,group({table})", "county:*", f"state:{STATE_FIPS}",
                RAW / "acs" / f"acs5_{year}_{table}_county.csv", key,
            )
            # Tract: az 5 atlantai megye
            counties = ",".join(ATLANTA_COUNTIES)
            census_api(
                f"ACS {year} {table} tract", year, "acs/acs5",
                f"NAME,group({table})", "tract:*",
                f"state:{STATE_FIPS} county:{counties}",
                RAW / "acs" / f"acs5_{year}_{table}_tract_atl.csv", key,
            )


def download_cvap() -> None:
    print("\n[CVAP – szavazókorú állampolgárok]")
    # ⚠ Az URL-minta a Census letöltési könyvtárának szokásos szerkezetét követi.
    #   Ha valamelyik nem működik: census.gov → CVAP oldal → az adott év füle.
    items = {
        2020: "https://www2.census.gov/programs-surveys/decennial/rdo/datasets/2020/2020-cvap/CVAP_2016-2020_ACS_csv_files.zip",
        2022: "https://www2.census.gov/programs-surveys/decennial/rdo/datasets/2022/2022-cvap/CVAP_2018-2022_ACS_csv_files.zip",
        2024: "https://www2.census.gov/programs-surveys/decennial/rdo/datasets/2024/2024-cvap/CVAP_2020-2024_ACS_csv_files.zip",
    }
    for year, url in items.items():
        fetch(f"CVAP {year}", url, RAW / "cvap" / Path(url).name)


def bls_api(series: list[str], start: int, end: int) -> list[dict]:
    """BLS Public API v2 (kulcs nélkül: max. 25 sorozat / kérés, 25 kérés / nap)."""
    url = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
    out = []
    for i in range(0, len(series), 25):
        payload = {"seriesid": series[i:i + 25], "startyear": str(start), "endyear": str(end)}
        r = requests.post(url, json=payload,
                          headers={**HEADERS, "Content-type": "application/json"}, timeout=60)
        r.raise_for_status()
        data = r.json()
        if data.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError(data.get("message"))
        out.extend(data["Results"]["series"])
        time.sleep(1)
    return out


def download_bls() -> None:
    # A bls.gov fájlszervere a szkriptből érkező kéréseket elutasítja (403),
    # ezért a LAUS-t is a BLS API-n keresztül kérjük le (havi adat → az éves
    # átlagot az előkészítés számolja).
    print("\n[BLS – megyei munkanélküliségi ráta (LAUS, havi, API)]")
    dest = RAW / "bls" / "laus_ga_county_rate_2019_2024.json"
    if dest.exists():
        print(f"  = megvan      {dest.relative_to(ROOT)}")
    else:
        try:
            import csv
            pop = RAW / "census" / "co-est2024-alldata.csv"
            if not pop.exists():
                raise RuntimeError("előbb futtasd a 'census' csoportot (megyelista kell)")
            with open(pop, encoding="latin-1") as f:
                counties = [row["COUNTY"] for row in csv.DictReader(f)
                            if row["STATE"] == STATE_FIPS and row["COUNTY"] != "000"]
            series = [f"LAUCN{STATE_FIPS}{c}0000000003" for c in counties]
            data = bls_api(series, 2019, 2024)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(data, indent=1))
            print(f"  ✓ letöltve    {dest.relative_to(ROOT)}  ({len(data)} megye)")
        except Exception as e:  # noqa: BLE001
            print(f"  ✗ HIBA        LAUS: {e}")
            FAILED.append(("BLS LAUS (API)", "api.bls.gov", str(e)))

    print("\n[BLS – CPI-U: Atlanta, déli régió, országos]")
    dest = RAW / "bls" / "cpi_2019_2024.json"
    if dest.exists():
        print(f"  = megvan      {dest.relative_to(ROOT)}")
        return
    try:
        # CUURS35CSA0 = Atlanta-Sandy Springs-Roswell, CUUR0300SA0 = déli régió,
        # CUUR0000SA0 = országos (ezzel deflálunk az évek között)
        data = bls_api(["CUURS35CSA0", "CUUR0300SA0", "CUUR0000SA0"], 2019, 2024)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(data, indent=1))
        print(f"  ✓ letöltve    {dest.relative_to(ROOT)}")
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ HIBA        CPI: {e}")
        FAILED.append(("BLS CPI", "api.bls.gov", str(e)))


def download_bea() -> None:
    print("\n[BEA – jövedelem és regionális árszint]")
    items = {
        "CAINC1 (megyei személyi jövedelem)": "https://apps.bea.gov/regional/zip/CAINC1.zip",
        "MARPP (agglomerációs RPP)": "https://apps.bea.gov/regional/zip/MARPP.zip",
        "SARPP (állami RPP)": "https://apps.bea.gov/regional/zip/SARPP.zip",
    }
    for label, url in items.items():
        fetch(label, url, RAW / "bea" / Path(url).name)



def download_census_misc() -> None:
    print("\n[Census – népességbecslés, CBSA-delineáció]")
    fetch("Megyei népességbecslés 2020–2024",
          "https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv",
          RAW / "census" / "co-est2024-alldata.csv")
    fetch("CBSA-delineáció 2023",
          "https://www2.census.gov/programs-surveys/metro-micro/geographies/reference-files/2023/delineation-files/list1_2023.xlsx",
          RAW / "census" / "cbsa_delineation_2023.xlsx")


def download_geo() -> None:
    print("\n[Census – határok (2020, cartographic boundary)]")
    fetch("Megyehatárok 2020",
          "https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_county_500k.zip",
          RAW / "geo" / "cb_2020_us_county_500k.zip")
    fetch("Tracthatárok 2020 – GA",
          f"https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_{STATE_FIPS}_tract_500k.zip",
          RAW / "geo" / f"cb_2020_{STATE_FIPS}_tract_500k.zip")
    # Fő utak (autópályák) – a térképi tájékozódáshoz (TIGER/Line 2023, elsődleges és másodlagos utak)
    fetch("Fő utak 2023 – GA",
          f"https://www2.census.gov/geo/tiger/TIGER2023/PRISECROADS/tl_2023_{STATE_FIPS}_prisecroads.zip",
          RAW / "geo" / f"tl_2023_{STATE_FIPS}_prisecroads.zip")
    # Census blockok 2020-as népességgel (POP20) – a népesség-súlyozott
    # interpolációhoz az Atlanta-nézetben (kb. 100+ MB)
    fetch("Census blockok 2020 – GA (POP20)",
          f"https://www2.census.gov/geo/tiger/TIGER2020/TABBLOCK20/tl_2020_{STATE_FIPS}_tabblock20.zip",
          RAW / "geo" / f"tl_2020_{STATE_FIPS}_tabblock20.zip")


GROUPS = {
    "acs": download_acs,
    "cvap": download_cvap,
    "bls": download_bls,
    "bea": download_bea,
    "census": download_census_misc,
    "geo": download_geo,
}

MANUAL = [
    "(opcionális, ha újra elérhető) NCHS 2023 Urban-Rural Classification – https://www.cdc.gov/nchs/data-analysis-tools/urban-rural.html "
    "→ mentsd ide: data/raw/nchs/",
]


def main(argv: list[str]) -> None:
    selected = argv or list(GROUPS)
    unknown = [g for g in selected if g not in GROUPS]
    if unknown:
        sys.exit(f"Ismeretlen csoport: {unknown}. Választható: {list(GROUPS)}")
    for g in selected:
        GROUPS[g]()

    print("\n" + "=" * 70)
    if FAILED:
        print(f"{len(FAILED)} tétel nem sikerült:")
        for label, url, err in FAILED:
            print(f"  - {label}\n      {url}\n      {err}")
        print("Ezeket töltsd le kézzel (böngészőből), és tedd a megfelelő data/raw/ almappába.")
    else:
        print("Minden kiválasztott tétel megvan.")
    print("\nKézzel letöltendő:")
    for m in MANUAL:
        print(f"  - {m}")


if __name__ == "__main__":
    main(sys.argv[1:])
