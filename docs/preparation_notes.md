# Adatelőkészítés – megyei tábla (`src/prepare_county.py`)

Kimenet: `data/processed/county.csv` – 159 megye × 129 oszlop. Infláció: `data/processed/cpi_context.csv`.

## Lépések és döntések

| # | Lépés | Döntés / megjegyzés |
|---|---|---|
| 1 | Megyelista | Census népességbecslés (2020–2024), 5 jegyű FIPS a közös kulcs |
| 2 | Választás 2020, 2022 | GA SOS megyei `summary.csv` (cp1252 kódolás). Megyenév → FIPS normalizált névillesztéssel (pl. „Ben_Hill”, „DeKalb”). Egyes megyék kétnyelvű versenyneveket használnak (pl. „Governor/Gobernador”) → megyénként pontosan egy illeszkedő versenyt ellenőrzünk |
| 2 | Választás 2024 | RDH szavazóköri shapefile megyére összegezve. 18 üres szavazókör (`COUNTYFP = 000`, 0 szavazat) kihagyva |
| 3 | Mérőszámok | Kétpárti arány és különbség (D−R, százalékpont). Swing = különbség változása (pozitív = demokrata irányú). Osztott szavazás = szenátusi − kormányzói különbség 2022-ben |
| 4 | Részvétel | Számláló: a legfelső verseny összes szavazata (2020/2024 elnök, 2022 kormányzó) – egységes mindhárom évre. Nevező: CVAP (2016–20 / 2018–22 / 2020–24) |
| 5 | ACS | 14 mutató, 2016–2020 és 2020–2024 (nem átfedő időszakok), változás = különbség. Negatív Census-kódok (pl. −666666666) → hiányzó |
| 6 | Munkanélküliség | BLS LAUS havi ráták (API) → éves átlag |
| 7 | Reáljövedelem | BEA egy főre jutó jövedelem / (RPP/100), 2024-es dollárra az országos CPI-U-val deflálva (a BEA PCE-t használ – a FRED-letöltés nem sikerült) |
| 7 | RPP agglomeráción kívül | A BEA nem közli → maradékként becsülve az állami RPP-ből népességsúlyozással (a BEA kiadás-súlyoz → közelítés) |
| 8 | Megyetípus | NCHS-logika saját megvalósításban a CBSA-delineációból (2023) és a CBSA-népességből. „Nagyvárosi mag” = Fulton, DeKalb (kézzel rögzítve) – az NCHS-fájllal ellenőrizendő |

## Ellenőrzések

- 159 egyedi megye, a kulcsoszlopokban nincs hiányzó érték.
- 2024 elnök: az állami összeg pontosan egyezik a hivatalos végeredménnyel.
- 2020 elnök: a GA SOS történeti fájlja D +874 / R −17 szavazattal tér el az újraszámlálás utáni végeredménytől (0,04%) – valószínűleg az első hitelesítést tartalmazza.

## Ismert torzítások (a védésen érdemes említeni)

- **Chattahoochee** (Fort Moore katonai bázis): a CVAP-ba beszámít sok, máshol regisztrált katona → nagyon alacsony részvétel (~23%).
- **Wheeler, Telfair**: nagy állami börtönök → a CVAP-ban szereplő fogvatartottak lefelé torzítják a részvételt.
- A 2020-as jövedelmet a Covid-kori támogatások megemelték → a 2020→2024 reáljövedelem-változás sok megyében negatív.
- Ökológiai tévkövetkeztetés: megyei mintázatokból nem következtetünk egyéni szavazói viselkedésre.

---

# Atlanta-nézet – tract szintű tábla (`src/prepare_atlanta.py`)

Kimenet: `data/processed/atlanta_tracts.parquet` (GeoParquet, geometriával, EPSG:4326) és `atlanta_tracts.csv` – 1006 tract × 101 oszlop (Fulton, DeKalb, Cobb, Gwinnett, Clayton).

## Módszer: szavazókör → 2020-as tract

| Lépés | Döntés |
|---|---|
| Források | 2020: VEST (a `C20` = újraszámlálás utáni oszlopok) · 2022: RDH `_st_` fájl (szenátus 1. forduló, kormányzó) · 2024: RDH `_all_` fájl (elnök) |
| Közös egység | 2020-as census tract (a szavazókörök évről évre változnak, a tractok nem) |
| 1. próbálkozás: területarányos súlyozás | 154 tractban 100% feletti részvétel → elvetve (a ritkán lakott, nagy területű tractok túl sok szavazatot kaptak) |
| Végleges: népesség-súlyozás | 2020-as census blockok (POP20, 36 250 block): a blockok reprezentatív pontja → szavazókör, GEOID → tract. Súly = a szavazókör népességének a tractba eső része |
| Tartalék | Lakott block nélküli szavazókörök (évente 7–11, összesen legfeljebb 229 szavazat) → területarányos súly |

## Ellenőrzések

- Szavazatmegmaradás: megyénként ≤ 0,003% eltérés.
- A megyei táblához képest 2022-ben és 2024-ben ≤ 0,002%; 2020-ban Fultonban −0,17% (újraszámlált vs. első hitelesítés).
- 100% feletti részvétel: 2020-ban 82, 2022-ben 6, 2024-ben 63 tract (többségük 100–120% között).

## Miért marad 100% feletti részvétel? (védésen érdemes elmondani)

1. **CVAP-becslési hiba**: a tract szintű CVAP ACS-mintavételből származik, nagy hibahatárral (MOE).
2. **Állampolgárság**: a súlyozás a teljes népességgel dolgozik, a nevező viszont csak az állampolgárokat tartalmazza. A sok nem állampolgárt tartalmazó tractok (pl. DeKalb, Clarkston környéke) ezért túl sok szavazatot kapnak – itt fordulnak elő a legnagyobb (130–210%) értékek.
3. **Népességváltozás**: a 2024-es súlyok is a 2020-as népszámlálási népességen alapulnak.
4. A 2022-es (félidős) választásnál alacsonyabb a részvétel, ezért ott alig van 100% feletti érték.

Kezelés: `turnout_flag` és `low_pop_flag` jelzi az érintett tractokat; a dashboardon ezek jelölve jelennek meg, a színskála 100%-nál vágva. A **swing- és arány-mutatókat** (D−R különbség) ez nem érinti, mert azok a szavazatok egymáshoz viszonyított arányán alapulnak.

Lehetséges továbbfejlesztés: súlyozás a block szintű szavazókorú népességgel (2020 PL 94-171, P3 tábla).

---

# Megyei Sankey-diagram (`src/dashboard/flows.py`)

A térképen egy megyére kattintva (vagy a keresővel) megjelenik a megye **választási eredményeinek**
alakulása – a leadott szavazatok megoszlása demokrata, republikánus és egyéb jelöltek között –
2020 (elnök) → 2022 (szenátus vagy kormányzó) → 2024 (elnök). Minden oszlop az adott verseny
leadott szavazatainak 100%-a; a csomópontok felirata a szavazatszámot is mutatja. (A félidős
választáson kevesebben szavaztak, ezért az arányokat kötjük össze, nem a nyers számokat.)

**Az áramlások becsültek.** A titkos szavazás miatt csak az évenkénti összesített megoszlás
ismert, az nem, hogy ki kire szavazott korábban. Ezért a „minimális átrendeződés” modellt
használjuk:

1. minden csoport megtartja a két év közös részét: `marad = min(arány_t, arány_t+1)`;
2. a csökkenő csoportok vesztesége a növekvő csoportokhoz kerül, azok növekedésének arányában.

Ez a két év megoszlását összekötő *legkisebb* átrendeződés; a valós átpártolás ennél nagyobb
lehet. A diagram tehát a **nettó változást** szemlélteti, nem egyéni szavazói mozgást.
(Pontosabb becsléshez ökológiai következtetési módszer, pl. King-féle EI kellene.)

A részvétel változását (ki maradt otthon) a 3. fül mutatja külön; a Sankey csak a leadott
szavazatok megoszlását veti össze.
