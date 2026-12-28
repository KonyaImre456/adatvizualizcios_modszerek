# Adatforrások és letöltési lista

Állapot: ☐ = még nincs letöltve · ☑ = letöltve · ⚠ = elérhetőséget ellenőrizni kell

Minden nyers fájl ide kerül: `data/raw/<forrás>/…` (pl. `data/raw/ga_sos/`, `data/raw/acs/`).
Letöltéskor jegyezd fel a dátumot az utolsó oszlopba – a forrásmegjelöléshez kell.

---

## 1. Választási eredmények

| ☐ | Mi | Melyik kérdéshez | Hol | Formátum / megjegyzés | Letöltve |
|---|---|---|---|---|---|
| ☐ | **GA SOS – megyei és szavazóköri eredmények** 2020. nov. 3., 2022. nov. 8., 2022. dec. 6. (2. forduló), 2024. nov. 5. | K1, K2, K5 | https://sos.ga.gov/page/historical-elections-results | ZIP, választásonként; precinct + summary szint. **Ez a hivatalos elsődleges forrás.** | |
| ☐ | **VEST – 2020 szavazóköri határok + eredmények (GA)** | Atlanta-nézet | UFL Election Lab: https://election.lab.ufl.edu/precinct-data/ (vagy Harvard Dataverse, VEST 2020) | Shapefile. ⚠ Lehet, hogy ingyenes regisztráció kell. | |
| ☐ | **VEST – 2022 szavazóköri határok + eredmények (GA)** | Atlanta-nézet | https://election.lab.ufl.edu/dataset/ga-2022-precinct-level-election-results | Shapefile (V1.0). ⚠ Regisztráció lehet szükséges. | |
| ☐ | **RDH – 2024 szavazóköri határok + eredmények (GA)** | Atlanta-nézet | https://redistrictingdatahub.org/ → Georgia → „2024 General Election Precinct-Level Results and Boundaries” | Shapefile + readme. Ingyenes fiók kell. | |
| ☐ | MEDSL – megyei elnökválasztási eredmények 2000–2024 | Ellenőrzés (keresztvalidálás) | Harvard Dataverse, DOI: 10.7910/DVN/VOQCHQ | CSV. Csak az elnöki évekre; a GA SOS-szal való egyezés ellenőrzéséhez. | |

## 2. Részvétel és választók összetétele

| ☐ | Mi | Melyik kérdéshez | Hol | Formátum / megjegyzés | Letöltve |
|---|---|---|---|---|---|
| ☐ | **CVAP 2016–2020** (2020-as választáshoz) | K2, K4 | https://www.census.gov/programs-surveys/decennial-census/about/voting-rights/cvap.html → „2020” fül | CSV, megye + tract + block group, faji bontással | |
| ☐ | **CVAP 2018–2022** (2022-es választáshoz) | K2, K4 | ugyanott → „2022” fül | CSV | |
| ☐ | **CVAP 2020–2024** (2024-es választáshoz) | K2, K4 | ugyanott → „2024” fül | CSV | |
| ☐ | **GA SOS – regisztrált választók faji bontásban** | K4 | https://sos.ga.gov/ → Election Data Hub / Voter Registration Stats | ⚠ Ellenőrizni: választásonkénti, megyei, faji bontású **részvételi** adat letölthető-e ingyenesen mindhárom évre (2020-ra biztosan létezett megyei bontás). Ha nem, csak a regisztrációs statisztika marad. | |

## 3. Társadalmi-gazdasági adatok (ACS – Census API)

Census API-kulcs (ingyenes): https://api.census.gov/data/key_signup.html
Két letöltés kell mindenből: **ACS 5 éves 2016–2020** és **ACS 5 éves 2020–2024**, **megyei** (Georgia, 159 megye) és **tract** szinten (5 Atlanta-megye: Fulton 121, DeKalb 089, Cobb 067, Gwinnett 135, Clayton 063).

| ☐ | Tábla | Tartalom | Kérdés |
|---|---|---|---|
| ☐ | B01003 | Teljes népesség | mind |
| ☐ | B01002 | Medián életkor | K3 |
| ☐ | B03002 | Faj × hispán eredet | K4 |
| ☐ | B19013 | Medián háztartási jövedelem | K3 |
| ☐ | B17001 | Szegénységi státusz | K3 |
| ☐ | B15003 | Iskolai végzettség (25+) | K3 |
| ☐ | B23025 | Munkaerő-piaci státusz (→ tract szintű munkanélküliség) | K3 |
| ☐ | B25064 | Medián bérleti díj | K3 |
| ☐ | B25070 | Lakbérteher (a jövedelem %-ában) | K3 |
| ☐ | B25003 | Tulajdonos / bérlő | K3 |
| ☐ | B05002 | Születési hely (külföldi születésűek) | K3 |

Megjegyzés: az ACS-becslések **hibahatárral (MOE)** jönnek – a tract szintű adatoknál ezt a dokumentációban jelezni kell.

## 4. Gazdasági adatok (éves, megyei)

| ☐ | Mi | Kérdés | Hol | Megjegyzés | Letöltve |
|---|---|---|---|---|---|
| ☐ | **BLS LAUS – megyei munkanélküliség, éves átlag** 2019–2024 | K3 | https://www.bls.gov/lau/tables.htm → „County data – Labor force data by county, annual averages” | Évenként egy fájl (laucntyYY) | |
| ☐ | **BEA CAINC1 – megyei személyi jövedelem, egy főre** 2019–2024 | K3 | https://apps.bea.gov/regional/downloadzip.htm → CAINC1 | ZIP/CSV, összes megye | |
| ☐ | **BEA RPP – regionális árszint**, agglomerációk + Georgia agglomeráción kívüli része, 2019–2024 | K3 (reáljövedelem) | https://www.bea.gov/data/prices-inflation/regional-price-parities-state-and-metro-area (letöltés: apps.bea.gov/regional/downloadzip.htm → MARPP, ill. a nem-agglomerációs részekhez tartozó tábla) | Megye → agglomeráció hozzárendelés kell (OMB CBSA-delineáció) | |
| ☐ | BEA – országos PCE árindex 2019–2024 | K3 (évek közötti deflálás) | https://www.bea.gov/ (NIPA, PCE price index) | Az RPP csak egy éven belüli összevetésre jó; az évek között ezzel deflálunk | |
| ☐ | **BLS CPI-U – Atlanta-Sandy Springs-Roswell** (sorozat: CUURS35CSA0) és **déli régió** (CUUR0300SA0) | Kontextus-idősor | https://data.bls.gov/ (Series ID alapján) | Kéthavi (Atlanta). Csak kontextus, nem magyarázó változó. | |
| ☐ | Census – megyei népességbecslés (legfrissebb vintage) | K3 | https://www.census.gov/programs-surveys/popest.html → County Population Totals | CSV | |
| ☐ | OMB CBSA-delineáció (megye → agglomeráció) | RPP-hozzárendelés, térség-kategória | https://www.census.gov/geographies/reference-files/time-series/demo/metro-micro/delineation-files.html | XLSX | |

## 5. Kategóriák és térképek

| ☐ | Mi | Hol | Megjegyzés | Letöltve |
|---|---|---|---|---|
| ☐ | **NCHS 2023 Urban-Rural Classification** (6 kategória) | https://www.cdc.gov/nchs/data-analysis-tools/urban-rural.html | A 2023-as séma frissített (2026. szept.) kiadását használd | |
| ☐ | **Megyehatárok 2020** (cartographic boundary) | https://www.census.gov/geographies/mapping-files/time-series/geo/cartographic-boundary.html → `cb_2020_us_county_500k` | Georgia szűrése: STATEFP = 13 | |
| ☐ | **Tracthatárok 2020 – Georgia** | ugyanott → `cb_2020_13_tract_500k` | A közös egység az Atlanta-nézetben | |

---

## Előkészítési jegyzetek (ide gyűjtsd a döntéseket)

- Közös azonosító: **5 jegyű FIPS** (megye), **11 jegyű GEOID** (tract).
- Választási versenyek: 2020 elnök · 2022 szenátus (1. forduló, nov. 8.) · 2022 kormányzó · 2024 elnök. A dec. 6-i 2. forduló opcionális.
- ACS-változások: 2016–2020 vs. 2020–2024 (nem átfedő időszakok).
- CVAP-párosítás: 2020 ↔ 2016–20, 2022 ↔ 2018–22, 2024 ↔ 2020–24.
- Atlanta: szavazókör → 2020-as tract, területarányos interpolációval (geopandas), mindhárom évre.
