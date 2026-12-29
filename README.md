# Georgia választási változásai 2020–2024 között és a társadalmi-gazdasági mutatók

Interaktív adatvizualizációs dashboard az *Adatvizualizációs módszerek* tárgy projektfeladatához.

## Fő kérdés

Hogyan változott Georgia megyéinek választási viselkedése 2020 és 2024 között, és milyen
összefüggést mutat ez a változás a megyék társadalmi-gazdasági és demográfiai változásaival?

- **K1** – Elmozdulás (swing): 2020 elnök → 2022 szenátus / kormányzó → 2024 elnök
- **K2** – Részvétel (leadott szavazat / CVAP) és változása
- **K3** – Társadalmi-gazdasági változások és az elmozdulás kapcsolata
- **K4** – A népesség és a szavazók faji összetételének eltérése
- **K5** – Osztott szavazás 2022-ben (szenátus vs. kormányzó)

Szintek: állami nézet (159 megye) és részletes Atlanta-nézet (Fulton, DeKalb, Cobb,
Gwinnett, Clayton; census tract szinten).

## Mappaszerkezet

```
data/raw/         letöltött, érintetlen forrásfájlok (a repóban csak a két térképfájl: data/raw/geo/)
data/interim/     tisztított, félkész táblák (nincs verziókezelésben)
data/processed/   a dashboard által betöltött végleges adatok
src/              letöltő és előkészítő szkriptek
src/dashboard/    Streamlit + Plotly alkalmazás
docs/             módszertan, forráslista, védési anyag
```

## Környezet

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Python 3.12 ajánlott (3.14 alatt a pandas natív moduljai összeomlottak).

## Futtatás

A dashboard a repóban lévő adatokkal azonnal indul, letöltés és API-kulcs nélkül:

```bash
streamlit run src/dashboard/app.py
```

## Az adatok újraelőállítása (nem kötelező)

```bash
python src/download.py          # nem választási források letöltése (Census API-kulcs: .env)
python src/prepare_county.py    # megyei tábla → data/processed/county.csv
python src/prepare_atlanta.py   # Atlanta tract tábla → data/processed/atlanta_tracts.parquet
```

A választási nyers fájlokat (GA SOS, VEST, RDH) kézzel kell letölteni – lásd `docs/sources.md`.

## Adatforrások

*(a `docs/sources.md` tartalmazza a teljes listát)*
