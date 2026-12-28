"""Színek és címkék – a dashboard egységes vizuális rendszere.

Színszerepek (a dataviz referencia-paletta alapján):
  • Pártos mutatók (különbség, swing):  divergáló kék (D) ↔ piros (R), szürke középpont
  • Nem pártos változások:              divergáló lila ↔ narancs, szürke középpont
    (szándékosan NEM kék–piros, hogy egy munkanélküliség-változás ne tűnjön
    "pártszínűnek")
  • Szintek (részvétel, arányok):        szekvenciális kék, világostól sötétig
  • Kategóriák (térség, max. 3):         1–3. kategória-slot (kék, narancs, aqua)
"""

# Szerkesztőségi (NYT-ihlette) alapok: papírfehér felület, közel fekete tinta,
# hajszálvékony elválasztók, takarékos színhasználat.
SURFACE = "#ffffff"
INK = "#121212"
INK_2 = "#666666"
RULE = "#dfdfdf"
GRID = "#ececec"
NEUTRAL_MID = "#efefef"

# Pártos divergáló skála: kék (D) – szürke – piros (R). Negatív = R, pozitív = D.
PARTISAN = ["#c62f30", "#ec4647", "#f5a3a3", NEUTRAL_MID, "#9dc8f7", "#338ced", "#1757ac"]
# Nem pártos divergáló skála: lila (csökkenés) – szürke – narancs (növekedés)
CHANGE = ["#4b32b8", "#6a4ce2", "#b7a8f2", NEUTRAL_MID, "#f9b48f", "#f47230", "#c4541b"]
# Szekvenciális kék (100 → 700)
SEQUENTIAL = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

# Térség – 3 kategória (a szórásdiagramokon legfeljebb 3 szín validál minden párra)
REGION_COLORS = {
    "Atlanta-mag (5 megye)": "#257de0",
    "Atlanta-agglomeráció többi része": "#f47230",
    "Georgia többi része": "#00b894",
}
SINGLE = "#257de0"

# Nyílt betűtípusok (a lap saját betűi nem szabad felhasználásúak):
#   címek – Georgia (rendszerbetű, Matthew Carter terve), szöveg és feliratok – Libre Franklin
FONT_SERIF = 'Georgia, "Times New Roman", serif'
FONT = '"Libre Franklin", "Franklin Gothic Medium", "Helvetica Neue", Arial, sans-serif'

# ------------------------------------------------------------------ mutatók
PARTISAN_MEASURES = {
    "pres20_margin": "2020 elnök – különbség (D−R, pp)",
    "sen22_margin": "2022 szenátus – különbség (D−R, pp)",
    "gov22_margin": "2022 kormányzó – különbség (D−R, pp)",
    "pres24_margin": "2024 elnök – különbség (D−R, pp)",
    "swing_pres20_sen22": "Swing 2020 elnök → 2022 szenátus (pp)",
    "swing_pres20_gov22": "Swing 2020 elnök → 2022 kormányzó (pp)",
    "swing_sen22_pres24": "Swing 2022 szenátus → 2024 elnök (pp)",
    "swing_gov22_pres24": "Swing 2022 kormányzó → 2024 elnök (pp)",
    "swing_pres20_pres24": "Swing 2020 → 2024 elnök (pp)",
    "split_sen_gov22": "Osztott szavazás 2022: szenátus − kormányzó (pp)",
}
SWING_MEASURES = {k: v for k, v in PARTISAN_MEASURES.items() if k.startswith("swing")}

TURNOUT_MEASURES = {
    "turnout_2020": "Részvétel 2020 (% CVAP)",
    "turnout_2022": "Részvétel 2022 (% CVAP)",
    "turnout_2024": "Részvétel 2024 (% CVAP)",
}
TURNOUT_CHANGE = {
    "turnout_drop_20_22": "Részvétel változása 2020 → 2022 (pp)",
    "turnout_rebound_22_24": "Részvétel változása 2022 → 2024 (pp)",
    "turnout_change_20_24": "Részvétel változása 2020 → 2024 (pp)",
}

SOCIO_CHANGE_COUNTY = {
    "unemp_chg_20_24": "Munkanélküliség változása 2020 → 2024 (pp, BLS)",
    "real_pc_income_chg_20_24_pct": "Egy főre jutó reáljövedelem változása 2020 → 2024 (%)",
    "median_hh_income_chg": "Medián háztartási jövedelem változása ($, nominális)",
    "poverty_rate_chg": "Szegénységi ráta változása (pp)",
    "bachelor_plus_share_chg": "Felsőfokú végzettség arányának változása (pp)",
    "white_nh_share_chg": "Nem hispán fehér arány változása (pp)",
    "black_nh_share_chg": "Nem hispán fekete arány változása (pp)",
    "hisp_share_chg": "Hispán arány változása (pp)",
    "foreign_born_share_chg": "Külföldi születésűek arányának változása (pp)",
    "median_rent_chg": "Medián bérleti díj változása ($)",
    "rent_burden_share_chg": "Lakbérteher (≥30%) arányának változása (pp)",
    "pop_change_20_24_pct": "Népességváltozás 2020 → 2024 (%)",
}
SOCIO_LEVEL_COUNTY = {
    "unemp_2024": "Munkanélküliség 2024 (%, BLS)",
    "real_pc_income_2024": "Egy főre jutó reáljövedelem 2024 ($, 2024-es áron)",
    "median_hh_income_2024": "Medián háztartási jövedelem 2020–24 ($)",
    "poverty_rate_2024": "Szegénységi ráta 2020–24 (%)",
    "bachelor_plus_share_2024": "Felsőfokú végzettség 2020–24 (%)",
    "white_nh_share_2024": "Nem hispán fehér arány 2020–24 (%)",
    "black_nh_share_2024": "Nem hispán fekete arány 2020–24 (%)",
    "hisp_share_2024": "Hispán arány 2020–24 (%)",
    "median_age_2024": "Medián életkor 2020–24 (év)",
}
# Tract szinten csak ACS van (BLS/BEA nincs)
SOCIO_CHANGE_TRACT = {k: v for k, v in SOCIO_CHANGE_COUNTY.items()
                      if k not in ("unemp_chg_20_24", "real_pc_income_chg_20_24_pct", "pop_change_20_24_pct")}
SOCIO_CHANGE_TRACT["acs_unemp_rate_chg"] = "Munkanélküliség változása (pp, ACS)"
SOCIO_LEVEL_TRACT = {k: v for k, v in SOCIO_LEVEL_COUNTY.items() if k not in ("unemp_2024", "real_pc_income_2024")}

VOTE_TOTALS = {
    "pres20_total": "Leadott szavazatok 2020 – elnök",
    "sen22_total": "Leadott szavazatok 2022 – szenátus",
    "gov22_total": "Leadott szavazatok 2022 – kormányzó",
    "pres24_total": "Leadott szavazatok 2024 – elnök (szavazat)",
}

ALL_LABELS = {**VOTE_TOTALS, **PARTISAN_MEASURES, **TURNOUT_MEASURES, **TURNOUT_CHANGE, **SOCIO_CHANGE_COUNTY,
              **SOCIO_LEVEL_COUNTY, **SOCIO_CHANGE_TRACT, **SOCIO_LEVEL_TRACT}


def scale_for(measure: str) -> str:
    """Melyik színskála illik a mutatóhoz: 'partisan' | 'change' | 'sequential'."""
    if measure in PARTISAN_MEASURES:
        return "sequential" if measure == "split_sen_gov22" else "partisan"
    if measure in TURNOUT_CHANGE or measure in SOCIO_CHANGE_COUNTY or measure in SOCIO_CHANGE_TRACT:
        return "change"
    return "sequential"


def cmap_for(measure: str) -> list[str]:
    return {"partisan": PARTISAN, "change": CHANGE, "sequential": SEQUENTIAL}[scale_for(measure)]
