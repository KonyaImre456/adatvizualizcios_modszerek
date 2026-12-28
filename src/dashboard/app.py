"""
Georgia 2020–2024: választási változások és társadalmi-gazdasági mutatók
Interaktív dashboard – Streamlit + Plotly

Indítás a projekt gyökeréből:
    streamlit run src/dashboard/app.py

Nézetek (felső választó):
  Áttekintés        – K1: térkép; megyére kattintva szavazatszámok + Sankey (alapból a szűrt megyék összesen)
  Összefüggések     – K3: társadalmi-gazdasági változások ↔ elmozdulás (kijelölés → térkép, táblázat)
  Részvétel         – K2, K4
  Osztott szavazás  – K5: 2022 szenátus vs. kormányzó
  Atlanta           – tract szintű részletes nézet (5 központi megye)
  Módszertan        – források, előkészítés, korlátok
"""

from __future__ import annotations

from itertools import count

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Georgia 2020–2024 · választási dashboard", page_icon="🗳️", layout="wide")

import charts  # noqa: E402
import data  # noqa: E402
import theme as T  # noqa: E402
import zoom_map  # noqa: E402

COUNTY, CGEO = data.counties()
TRACT, TGEO = data.tracts()
ALL_FIPS = COUNTY.fips.tolist()
ALL_TRACTS = TRACT.GEOID.tolist()
CFG = charts.CONFIG

# --------------------------------------------------------------------------- #
# Megjelenés
# --------------------------------------------------------------------------- #
st.markdown(f"""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;500;600;700&display=swap');
  html, body, [class*="css"], .stMarkdown, .stCaption, button, input, label, p, li {{
      font-family: {T.FONT}; color: {T.INK}; }}
  .block-container {{ padding-top: 1.4rem; padding-bottom: 2.5rem; max-width: 1400px; }}
  /* címek: talpas, szerkesztőségi */
  h1 {{ font-family: {T.FONT_SERIF} !important; font-size: 2.1rem !important; font-weight: 700 !important;
        letter-spacing: -.01em; line-height: 1.15; margin-bottom: .2rem; }}
  h3 {{ font-family: {T.FONT_SERIF} !important; font-size: 1.45rem !important; font-weight: 700 !important;
        letter-spacing: -.005em; margin: .2rem 0 .1rem 0; }}
  h5 {{ font-family: {T.FONT} !important; font-size: .82rem !important; font-weight: 700 !important;
        margin: .1rem 0; }}
  .dek {{ font-family: {T.FONT_SERIF}; color: #363636; font-size: 1.05rem; line-height: 1.45;
          max-width: 760px; margin-bottom: .4rem; }}
  .eyebrow {{ font-family: {T.FONT}; text-transform: uppercase; letter-spacing: .09em; font-size: .68rem;
              font-weight: 700; color: {T.INK_2}; margin-top: .8rem; }}
  .src {{ font-family: {T.FONT}; color: #8a8a8a; font-size: .72rem; margin-top: .2rem; }}
  /* szakaszok: kártyák helyett hajszálvékony felső vonal */
  [class*="st-key-card"] {{ border: none !important; border-top: 1px solid {T.RULE} !important;
      border-radius: 0 !important; padding: 10px 0 0 0 !important; background: transparent; }}
  /* mutatók: keret nélkül, bal oldali vonallal elválasztva */
  [data-testid="stMetric"] {{ border-left: 1px solid {T.RULE}; padding: 2px 14px; }}
  [data-testid="stMetricValue"] {{ font-family: {T.FONT}; font-size: 1.55rem; font-weight: 700; }}
  [data-testid="stMetricLabel"] p {{ text-transform: uppercase; letter-spacing: .08em; font-size: .66rem;
      font-weight: 700; color: {T.INK_2}; }}
  [data-testid="stSidebar"] {{ background: #fafafa; border-right: 1px solid {T.RULE}; }}
  hr {{ border-color: {T.RULE}; }}
  /* a Streamlit saját fejléce, „Deploy” gombja és színes csíkja nélkül */
  [data-testid="stDecoration"], [data-testid="stToolbar"], #MainMenu, footer {{ display: none !important; }}
  [data-testid="stHeader"] {{ background: transparent; height: 0; }}
</style>""", unsafe_allow_html=True)

_cards = count()


def card():
    """Fehér, lekerekített kártya (a kulcs sorrendje futásonként azonos)."""
    return st.container(border=True, key=f"card{next(_cards)}")


def heading(text: str, q: str | None = None, sub: str | None = None):
    """Szerkesztőségi fejléc: nagybetűs „szemöldök” (kérdés), talpas cím, bevezető (dek)."""
    if q:
        st.markdown(f"<div class='eyebrow'>{q}</div>", unsafe_allow_html=True)
    st.markdown(f"### {text}")
    if sub:
        st.markdown(f"<div class='dek'>{sub}</div>", unsafe_allow_html=True)


def source(text: str = "Georgia Secretary of State; VEST; Redistricting Data Hub; U.S. Census Bureau (ACS, CVAP)"):
    st.markdown(f"<div class='src'>Forrás: {text}</div>", unsafe_allow_html=True)


def choice(label_: str, opts: dict, default: str, key: str) -> str:
    """Kevés opció → gombsor (segmented control) a legördülő lista helyett."""
    v = st.segmented_control(label_, list(opts), default=default, format_func=opts.get, key=key,
                             label_visibility="collapsed")
    return v or default


def fmt_pp(v: float) -> str:
    return "–" if pd.isna(v) else f"{'D' if v > 0 else 'R'} +{abs(v):.1f} pp"


def num(v: float) -> str:
    return f"{int(round(v)):,}".replace(",", " ")


def selected_ids(event, idx: int = 0) -> list[str]:
    try:
        pts = event.selection.points
    except AttributeError:
        return []
    out = []
    for p in pts:
        if p.get("location"):
            out.append(str(p["location"]))
        elif p.get("customdata"):
            out.append(str(p["customdata"][idx]))
    return list(dict.fromkeys(out))


def margin(df: pd.DataFrame, tag: str) -> float:
    dem, rep = df[f"{tag}_dem"].sum(), df[f"{tag}_rep"].sum()
    return 100 * (dem - rep) / (dem + rep)


# --------------------------------------------------------------------------- #
# Oldalsáv – szűrők
# --------------------------------------------------------------------------- #
REGION_SHORT = {"Atlanta-mag (5 megye)": "Atlanta-mag", "Atlanta-agglomeráció többi része": "Atlanta-agglomeráció",
                "Georgia többi része": "Georgia többi része"}
with st.sidebar:
    st.markdown("#### Szűrők")
    type_opts = sorted(COUNTY.county_type.unique())
    types = st.pills("Megyetípus", type_opts, selection_mode="multi", default=type_opts,
                     format_func=lambda s: s[2:])
    regions = st.pills("Térség", list(T.REGION_COLORS), selection_mode="multi",
                       default=list(T.REGION_COLORS), format_func=REGION_SHORT.get)
    search = st.selectbox("Megye keresése", sorted(COUNTY.county), index=None, placeholder="pl. Gwinnett")
    st.divider()
    st.caption("Források: GA SOS, VEST, RDH, U.S. Census Bureau (ACS, CVAP), BLS, BEA. "
               "Részletek a Módszertan nézetben.")

D = COUNTY[COUNTY.county_type.isin(types) & COUNTY.region.isin(regions)].reset_index(drop=True)
search_fips = COUNTY.loc[COUNTY.county == search, "fips"].tolist() if search else []

st.markdown("# Merre mozdult Georgia 2020 és 2024 között?")
st.markdown("<div class='dek'>Választási eredmények, részvétel és társadalmi-gazdasági változások a 159 "
            "megyében és Atlanta census tractjaiban.</div>", unsafe_allow_html=True)
VIEWS = ["Áttekintés", "Összefüggések", "Részvétel", "Osztott szavazás", "Atlanta", "Módszertan"]
view = st.segmented_control("Nézet", VIEWS, default="Áttekintés", label_visibility="collapsed") or "Áttekintés"

if D.empty and view not in ("Atlanta", "Módszertan"):
    st.warning("A szűrésnek egy megye sem felel meg – kapcsoljon be legalább egy megyetípust és térséget.")
    st.stop()

# --------------------------------------------------------------------------- #
# Áttekintés – K1
# --------------------------------------------------------------------------- #
if view == "Áttekintés":
    heading("Hol és mekkora volt az elmozdulás?", "K1 · Elmozdulás",
            "A legtöbb megye 2024-ben jobbra mozdult 2020-hoz képest – a változás azonban nem egyenletes.")
    m20, m24 = margin(D, "pres20"), margin(D, "pres24")
    k = st.columns(5)
    k[0].metric("Megyék", f"{len(D)} / 159")
    k[1].metric("2020 elnök", fmt_pp(m20))
    k[2].metric("2024 elnök", fmt_pp(m24))
    k[3].metric("Elmozdulás 2020 → 2024", fmt_pp(m24 - m20).replace(" +", " felé "))
    k[4].metric("Leadott szavazat 2024", num(D.pres24_total.sum()),
                f"{100 * (D.pres24_total.sum() / D.pres20_total.sum() - 1):+.1f}% 2020-hoz képest",
                delta_color="off")

    left, right = st.columns([1, 1], gap="medium")
    with left, card():
        OV = {"arrows": "Elmozdulás 2020 → 2024", "result": "Eredmény 2024", "bubbles": "Leadott szavazatok"}
        mode = choice("Térképen", OV, "arrows", "ov_measure")
        if mode == "arrows":
            fig = charts.shift_arrows(D, CGEO, "swing_pres20_pres24", ALL_FIPS, search_fips, height=520)
        elif mode == "bubbles":
            fig = charts.vote_bubbles(D, CGEO, ALL_FIPS, search_fips, height=520)
        else:
            fig = charts.choropleth(D, CGEO, "fips", "county", "pres24_margin",
                                    ["county_type", "pres24_margin", "pres24_total"],
                                    all_ids=ALL_FIPS, highlight=search_fips, height=520)
        ev = st.plotly_chart(fig, on_select="rerun", selection_mode="points", key="ov_map", config=CFG)
        st.caption("Kattintson egy megyére a részletekért · görgetéssel nagyít")
        source()

    clicked = [f for f in selected_ids(ev) if f in set(D.fips)]
    focus = clicked[0] if clicked else (search_fips[0] if search_fips else None)
    with right, card():
        if focus:
            row = COUNTY[COUNTY.fips == focus].iloc[0]
            title, sub = f"{row.county} megye", f"{row.county_type[2:]} · {REGION_SHORT[row.region]}"
        else:
            num_cols = [c for c in COUNTY.columns if c.endswith(("_dem", "_rep", "_oth", "_total"))]
            row = D[num_cols].sum()
            title, sub = "A kiválasztott megyék összesen", "Kattintson egy megyére a térképen a részletekért"
        st.markdown(f"##### {title}")
        st.caption(sub)
        race22 = choice("2022-es verseny", {"sen22": "2022: szenátus", "gov22": "2022: kormányzó"}, "sen22",
                        "race22")
        v = [("2020 elnök", row.pres20_total), (f"2022 {'szenátus' if race22 == 'sen22' else 'kormányzó'}",
              row[f"{race22}_total"]), ("2024 elnök", row.pres24_total)]
        st.markdown("<div class='eyebrow' style='margin-top:.2rem'>Leadott szavazatok</div>",
                    unsafe_allow_html=True)
        mc = st.columns(3)
        for i, (lab, val) in enumerate(v):
            delta = None if i == 0 else f"{100 * (val / v[i - 1][1] - 1):+.1f}% az előzőhöz"
            mc[i].metric(lab, num(val), delta, delta_color="off")
        st.plotly_chart(charts.sankey(row, race22, height=380), key="sankey", config=CFG)
        st.caption("Oszloponként a leadott szavazatok 100%-a. Az áramlások **becsültek** "
                   "(„minimális átrendeződés” modell) – nettó változást mutatnak, nem egyéni átpártolást.")
        source("Georgia Secretary of State; Redistricting Data Hub; saját becslés")

    with st.expander("Rangsor és adattábla"):
        a, b = st.columns([2, 3])
        a.plotly_chart(charts.ranking(D, "swing_pres20_pres24"), key="ranking", config=CFG)
        cols = ["county", "county_type", "pres20_total", "gov22_total", "pres24_total", "pres20_margin",
                "sen22_margin", "gov22_margin", "pres24_margin", "swing_pres20_pres24", "turnout_2024"]
        tbl = D[cols].copy()
        tbl["county_type"] = tbl.county_type.str[2:]
        b.dataframe(tbl.round(1).rename(columns=lambda c: charts.TEXT.get(c, charts.label(c))),
                    hide_index=True, height=430)

# --------------------------------------------------------------------------- #
# Összefüggések – K3
# --------------------------------------------------------------------------- #
elif view == "Összefüggések":
    heading("Milyen változások járnak együtt az elmozdulással?", "K3 · Társadalmi-gazdasági háttér",
            "Megyei szintű együttjárás – nem ok-okozat, és nem egyéni szavazói viselkedés.")
    X = {"unemp_chg_20_24": "Munkanélküliség", "real_pc_income_chg_20_24_pct": "Reáljövedelem",
         "bachelor_plus_share_chg": "Diplomások aránya", "black_nh_share_chg": "Fekete népesség aránya",
         "hisp_share_chg": "Hispán népesség aránya", "pop_change_20_24_pct": "Népesség"}
    Y = {"swing_pres20_pres24": "2020 → 2024 elnök", "swing_pres20_sen22": "2020 → 2022 szenátus"}
    c1, c2 = st.columns([3, 2])
    with c1:
        st.caption("Változás 2020 → 2024 (vízszintes tengely)")
        x = choice("x", X, "bachelor_plus_share_chg", "rel_x")
    with c2:
        st.caption("Elmozdulás (függőleges tengely)")
        y = choice("y", Y, "swing_pres20_pres24", "rel_y")
    d = D[D[x].notna() & D[y].notna()].reset_index(drop=True)
    r = d[[x, y]].corr().iloc[0, 1]
    rho = d[[x, y]].corr(method="spearman").iloc[0, 1]

    left, right = st.columns(2, gap="medium")
    with left, card():
        st.markdown(f"##### Pearson r = {r:+.2f} · Spearman ρ = {rho:+.2f} · {len(d)} megye")
        ev = st.plotly_chart(charts.scatter(d, x, y, highlight=search, height=460),
                             on_select="rerun", selection_mode=("box", "lasso"), key="rel_scatter", config=CFG)
        st.caption("Jelöljön ki pontokat lasszóval vagy dobozzal – a térkép és a táblázat a kijelöltekre szűkül.")
    sel = selected_ids(ev)
    with right, card():
        st.markdown("##### " + ("Kijelölt megyék" if sel else "Elmozdulás a térképen"))
        st.plotly_chart(charts.choropleth(D, CGEO, "fips", "county", y, ["county_type", x, y, "pres24_total"],
                                          all_ids=ALL_FIPS, highlight=sel or search_fips, height=470),
                        key="rel_map", config=CFG)
    a, b = st.columns(2, gap="medium")
    with a, card():
        st.plotly_chart(charts.box_by_type(D, y), key="rel_box", config=CFG)
    with b, card():
        shown = d[d.fips.isin(sel)] if sel else d
        st.markdown(f"##### {'Kijelölt' if sel else 'Összes'} megye ({len(shown)})")
        st.dataframe(shown[["county", "pres24_total", x, y]].round(2)
                     .rename(columns=lambda c: charts.TEXT.get(c, charts.label(c))), hide_index=True, height=290)
    with card():
        st.plotly_chart(charts.cpi_context(data.cpi()), key="cpi", config=CFG)
        st.caption("Az infláció megyénként nem mérhető (csak Atlanta és országos szinten), ezért kontextusként "
                   "szerepel, nem magyarázó változóként.")
        source("GA SOS; U.S. Census Bureau (ACS 2016–20, 2020–24); BLS (LAUS, CPI-U); BEA (CAINC1, RPP)")

# --------------------------------------------------------------------------- #
# Részvétel – K2, K4
# --------------------------------------------------------------------------- #
elif view == "Részvétel":
    heading("Hogyan változott a részvétel?", "K2 · K4 · Részvétel és összetétel",
            "Részvétel = a legfelső verseny leadott szavazatai / szavazókorú állampolgárok (CVAP).")
    left, right = st.columns(2, gap="medium")
    with left, card():
        st.plotly_chart(charts.turnout_slope(D, search), key="slope", config=CFG)
    with right, card():
        TM = {"turnout_2024": "Részvétel 2024", "turnout_drop_20_22": "Változás 2020 → 2022",
              "turnout_rebound_22_24": "Változás 2022 → 2024"}
        tm = choice("Térképen", TM, "turnout_drop_20_22", "turn_measure")
        st.plotly_chart(charts.choropleth(D, CGEO, "fips", "county", tm,
                                          ["turnout_2020", "turnout_2022", "turnout_2024", "pres20_total",
                                           "gov22_total", "pres24_total"],
                                          all_ids=ALL_FIPS, highlight=search_fips, height=420,
                                          title=charts.label(tm)),
                        key="turn_map", config=CFG)
    with card():
        groups = {"black": "Fekete", "white": "Fehér", "hisp": "Hispán", "asian": "Ázsiai"}
        g = choice("Csoport", groups, "black", "group")
        st.plotly_chart(charts.dumbbell(D, g), key="dumbbell", config=CFG)
        st.caption("A különbséget az életkor (gyerekek) és az állampolgárság okozza.")
        source("GA SOS; U.S. Census Bureau (ACS 2020–24, CVAP 2016–20 / 2018–22 / 2020–24)")

# --------------------------------------------------------------------------- #
# Osztott szavazás – K5
# --------------------------------------------------------------------------- #
elif view == "Osztott szavazás":
    heading("Hol tért el leginkább a szenátusi és a kormányzói eredmény 2022-ben?", "K5 · Osztott szavazás",
            "Ugyanaz a szavazólap, ugyanazok a választók – az átló felett a szenátusi demokrata jelölt "
            "szerepelt jobban.")
    left, right = st.columns(2, gap="medium")
    with left, card():
        st.plotly_chart(charts.scatter(D, "gov22_margin", "sen22_margin", highlight=search, diagonal=True,
                                       height=500), key="split_scatter", config=CFG)
    with right, card():
        st.plotly_chart(charts.choropleth(D, CGEO, "fips", "county", "split_sen_gov22",
                                          ["sen22_margin", "gov22_margin", "sen22_total", "gov22_total"],
                                          all_ids=ALL_FIPS, highlight=search_fips, height=500),
                        key="split_map", config=CFG)
    source("Georgia Secretary of State, 2022. november 8. (szenátus 1. forduló, kormányzó)")

# --------------------------------------------------------------------------- #
# Atlanta – tract szint
# --------------------------------------------------------------------------- #
elif view == "Atlanta":
    heading("Atlanta közelről: az 5 központi megye census tractjai", "Atlanta",
            "A szavazóköri eredmények népesség-súlyozott interpolációval kerültek a 2020-as tractokra. "
            "A tract szintű részvétel bizonytalan, ezért a színskála 100%-nál vágva.")
    AM = {"pres24_margin": "2024 eredmény", "swing_pres20_pres24": "Elmozdulás 2020 → 2024",
          "turnout_2024_clip": "Részvétel 2024", "bachelor_plus_share_2024": "Diplomások aránya",
          "median_hh_income_2024": "Medián jövedelem"}
    T.ALL_LABELS["turnout_2024_clip"] = "Részvétel 2024 (% CVAP, 100%-nál vágva)"
    c1, c2, c3 = st.columns([3, 2, 1], vertical_alignment="bottom")
    with c1:
        m = choice("Térképen", AM, "swing_pres20_pres24", "atl_measure")
    with c2:
        cty = st.pills("Megyék", sorted(TRACT.county.unique()), selection_mode="multi",
                       default=sorted(TRACT.county.unique()), label_visibility="collapsed")
    with c3:
        hide = st.toggle("Bizonytalanok elrejtése", value=False,
                         help="100% feletti részvételű vagy kis népességű tractok")
    A = TRACT[TRACT.county.isin(cty)]
    if hide:
        A = A[~(A.turnout_flag | A.low_pop_flag)]
    A = A.reset_index(drop=True)
    if A.empty:
        st.warning("Nincs megjeleníthető tract – válasszon legalább egy megyét.")
        st.stop()

    # Szórásdiagram (kijelölés → kiemelés a térképen)
    with st.container():
        AX = {"bachelor_plus_share_2024": "Diplomások", "median_hh_income_2024": "Jövedelem",
              "black_nh_share_2024": "Fekete arány", "hisp_share_2024": "Hispán arány"}
        sel = st.session_state.get("atl_sel", [])

    # ---- Animált, nagyítható térkép (D3): Georgia → Atlanta
    with card():
        cmap_col = {"turnout_2024_clip": "turnout_2024"}.get(m, m)
        cdf = COUNTY.copy()
        if m == "turnout_2024_clip":
            cdf["turnout_2024"] = cdf.turnout_2024.clip(upper=100)
        vals = pd.to_numeric(A[m], errors="coerce").dropna()
        if T.scale_for(cmap_col) == "partisan":
            lim = float(vals.abs().quantile(0.98)) or 1.0
            domain, palette = (-lim, lim), T.PARTISAN
        else:
            domain = (float(vals.quantile(0.02)), float(vals.quantile(0.98)))
            if m == "turnout_2024_clip":
                domain = (domain[0], 100.0)
            palette = T.SEQUENTIAL
        first = not st.session_state.get("atl_seen", False)
        html = zoom_map.render(cdf, CGEO, A, TGEO, cmap_col, m, AM[m], charts.unit(m) or "",
                               palette, domain, highlight=sel,
                               start="georgia" if first and not sel else "atlanta",
                               autoplay=first and not sel, roads=data.roads(), height=620)
        if hasattr(st, "iframe"):   # újabb Streamlit
            st.iframe(html, height=670)
        else:                       # régebbi Streamlit
            import streamlit.components.v1 as components
            components.html(html, height=670, scrolling=False)
        st.session_state["atl_seen"] = True
        st.caption("A térkép Georgia egészéről indul, majd ráközelít Atlantára; nagyítva a megyék helyét a "
                   "census tractok veszik át. Fekete körvonal: az 5 központi megye.")

    with card():
        ax = choice("x", AX, "bachelor_plus_share_2024", "atl_x")
        ay = "swing_pres20_pres24"
        s = A[A[ax].notna() & A[ay].notna()].reset_index(drop=True)
        rho = s[[ax, ay]].corr(method="spearman").iloc[0, 1]
        ev = st.plotly_chart(charts.scatter(s, ax, ay, color=None, id_col="GEOID", name_col="tract_label",
                                            height=420, title=f"Spearman ρ = {rho:+.2f} · {len(s)} tract"),
                             on_select="rerun", selection_mode=("box", "lasso"), key="atl_scatter", config=CFG)
        new_sel = selected_ids(ev)
        if new_sel != sel:
            st.session_state["atl_sel"] = new_sel
            st.rerun()
        st.caption("Kijelöléssel kiemelhetők a tractok a fenti térképen (fekete körvonal).")
    with card():
        g = A.groupby("county")[["pres20_dem", "pres20_rep", "pres20_total", "pres24_dem", "pres24_rep",
                                 "pres24_total"]].sum()
        out = pd.DataFrame({
            "Leadott szavazat 2020": g.pres20_total.round(0),
            "Leadott szavazat 2024": g.pres24_total.round(0),
            "2020 (D−R, pp)": 100 * (g.pres20_dem - g.pres20_rep) / (g.pres20_dem + g.pres20_rep),
            "2024 (D−R, pp)": 100 * (g.pres24_dem - g.pres24_rep) / (g.pres24_dem + g.pres24_rep),
        })
        out["Elmozdulás (pp)"] = out["2024 (D−R, pp)"] - out["2020 (D−R, pp)"]
        st.markdown("##### Megyei összesítés a megjelenített tractokra")
        st.dataframe(out.round(1), height=230)
        source("VEST (2020); Redistricting Data Hub (2022, 2024); U.S. Census Bureau (2020 blockok, ACS, CVAP); "
               "saját interpoláció")

# --------------------------------------------------------------------------- #
# Módszertan
# --------------------------------------------------------------------------- #
else:
    heading("Elemzési kérdések és módszertan")
    st.markdown(
        "**Fő kérdés:** Hogyan változott Georgia megyéinek választási viselkedése 2020 és 2024 között, és milyen "
        "összefüggést mutat ez a megyék társadalmi-gazdasági és demográfiai változásaival?\n\n"
        "- **K1** elmozdulás · **K2** részvétel · **K3** társadalmi-gazdasági változások · "
        "**K4** népesség és választók összetétele · **K5** osztott szavazás 2022-ben\n\n"
        "**Fontos korlát (ökológiai tévkövetkeztetés):** a megyei és tract szintű együttjárásokból nem "
        "következtetünk egyéni szavazói viselkedésre.")
    with st.expander("Adatelőkészítés", expanded=True):
        st.markdown(data.docs("preparation_notes.md"))
    with st.expander("Adatforrások"):
        st.markdown(data.docs("sources.md"))
