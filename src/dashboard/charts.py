"""Plotly-diagramok a dashboardhoz – egységes, letisztult megjelenéssel."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

import flows
import places
import theme as T

# --------------------------------------------------------------------------- #
# Közös megjelenés
# --------------------------------------------------------------------------- #
CONFIG = {"displaylogo": False, "modeBarButtonsToRemove": ["toImage", "autoScale2d"], "scrollZoom": True}


def label(m: str) -> str:
    return T.ALL_LABELS.get(m, m)


def style(fig: go.Figure, height: int, title: str | None = None) -> go.Figure:
    fig.update_layout(
        template="plotly_white", height=height, paper_bgcolor=T.SURFACE, plot_bgcolor=T.SURFACE,
        margin=dict(l=8, r=8, t=44 if title else 8, b=48),
        font=dict(family=T.FONT, size=12, color=T.INK),
        title=dict(text=f"<b>{title}</b>", x=0, xanchor="left", font=dict(size=13, color=T.INK)) if title else None,
        hoverlabel=dict(bgcolor="white", bordercolor=T.RULE, font=dict(family=T.FONT, size=12, color=T.INK)),
        legend=dict(orientation="h", yanchor="top", y=-0.14, x=0, title=None, font=dict(color=T.INK_2, size=11)),
        separators=". ",  # tizedespont, szóköz ezres elválasztó
    )
    # Szerkesztőségi stílus: csak vízszintes, halvány pontozott rács; függőleges rács nincs
    fig.update_xaxes(showgrid=False, zeroline=False, linecolor=T.RULE, ticks="outside", tickcolor=T.RULE,
                     title_font=dict(color=T.INK_2, size=11), tickfont=dict(color=T.INK_2, size=11))
    fig.update_yaxes(gridcolor=T.GRID, griddash="dot", zeroline=False, showline=False,
                     title_font=dict(color=T.INK_2, size=11), tickfont=dict(color=T.INK_2, size=11))
    return fig


def colorscale(colors: list[str]) -> list:
    n = len(colors) - 1
    return [[i / n, c] for i, c in enumerate(colors)]


def clim_for(values: pd.Series, measure: str) -> tuple[float, float]:
    v = pd.to_numeric(values, errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
    if v.empty:
        return (0.0, 1.0)
    if T.scale_for(measure) in ("partisan", "change"):
        lim = float(np.nanpercentile(np.abs(v), 98)) or 1.0
        return (-lim, lim)
    return (float(np.nanpercentile(v, 2)), float(np.nanpercentile(v, 98)))


def unit(m: str) -> str:
    """Rövid mértékegység a színskála címéhez (a felirat utolsó zárójeléből)."""
    found = re.findall(r"\(([^()]*)\)", label(m))
    return found[-1] if found else ""


def fmt(col: str) -> str:
    if col.endswith("_total"):
        return ",.0f"
    return "+.1f" if T.scale_for(col) in ("partisan", "change") else ".1f"


TEXT = {"county": "Megye", "county_type": "Megyetípus", "region": "Térség", "tract_label": "Tract"}


def hovertemplate(cols: list[str], title_idx: int = 1) -> str:
    """customdata[0] = azonosító, customdata[1] = név, utána a mutatók."""
    lines = [f"<b>%{{customdata[{title_idx}]}}</b>"]
    for i, c in enumerate(cols[2:], start=2):
        name = TEXT.get(c, label(c))
        lines.append(f"{name}: %{{customdata[{i}]}}" if c in TEXT else f"{name}: %{{customdata[{i}]:{fmt(c)}}}")
    return "<br>".join(lines) + "<extra></extra>"


# --------------------------------------------------------------------------- #
# Térkép
# --------------------------------------------------------------------------- #
def choropleth(df: pd.DataFrame, geo: dict, id_col: str, name_col: str, measure: str, hover: list[str], *,
               all_ids: list[str] | None = None, highlight: list[str] | None = None,
               clim: tuple[float, float] | None = None, height: int = 560, title: str | None = None,
               line_width: float = 0.5) -> go.Figure:
    fig = go.Figure()
    rest = sorted(set(all_ids or []) - set(df[id_col]))
    if rest:  # a szűrésből kimaradt egységek szürke alapként
        fig.add_trace(go.Choropleth(geojson=geo, locations=rest, z=[0] * len(rest),
                                    colorscale=[[0, "#e4e4e4"], [1, "#e4e4e4"]], showscale=False,
                                    marker_line_color="white", marker_line_width=line_width,
                                    hoverinfo="skip"))
    zmin, zmax = clim or clim_for(df[measure], measure)
    scale = T.cmap_for(measure)
    v = pd.to_numeric(df[measure], errors="coerce").dropna()
    if clim is None and T.scale_for(measure) == "change" and len(v) and max((v < 0).mean(), (v > 0).mean()) >= 0.9:
        # szinte minden érték azonos előjelű → egyszínű skála a tényleges tartományon
        lo, hi = float(np.nanpercentile(v, 2)), float(np.nanpercentile(v, 98))
        if (v < 0).mean() >= 0.9:
            scale, zmin, zmax = list(reversed(T.CHANGE[:4])), lo, min(hi, 0.0)
        else:
            scale, zmin, zmax = T.CHANGE[3:], max(lo, 0.0), hi
    cols = [id_col, name_col] + [c for c in dict.fromkeys(hover) if c not in (id_col, name_col)]
    fig.add_trace(go.Choropleth(
        geojson=geo, locations=df[id_col], z=df[measure], zmin=zmin, zmax=zmax,
        colorscale=colorscale(scale), marker_line_color="white", marker_line_width=line_width,
        customdata=df[cols].to_numpy(), hovertemplate=hovertemplate(cols),
        colorbar=dict(title=dict(text=unit(measure), side="top", font=dict(size=11, color=T.INK_2)),
                      thickness=10, len=0.55, x=0.98, outlinewidth=0, tickfont=dict(size=11, color=T.INK_2)),
        selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=0.35)),
    ))
    if highlight:
        fig.add_trace(go.Choropleth(geojson=geo, locations=highlight, z=[0] * len(highlight),
                                    colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
                                    marker_line_color=T.INK, marker_line_width=2.2, hoverinfo="skip"))
    if id_col == "fips":
        add_cities(fig)
    fig.update_geos(fitbounds="locations", visible=False, bgcolor=T.SURFACE, projection_type="mercator")
    fig.update_layout(clickmode="event+select", dragmode=False)
    fig = style(fig, height, title)
    fig.update_layout(margin=dict(l=0, r=0, t=36 if title else 0, b=0), geo=dict(domain=dict(x=[0, 0.92])))
    return fig


# --------------------------------------------------------------------------- #
# Sankey
# --------------------------------------------------------------------------- #
def sankey(row: pd.Series, race22: str, height: int = 430, title: str | None = None) -> go.Figure:
    d = flows.sankey_data(row, race22)
    n, l = d["nodes"], d["links"]
    fig = go.Figure(go.Sankey(
        arrangement="fixed",
        node=dict(label=n["label"], color=n["color"], x=n["x"], y=n["y"], pad=16, thickness=14,
                  line=dict(width=0), customdata=n["custom"], hovertemplate="%{customdata}<extra></extra>"),
        link=dict(source=l["source"], target=l["target"], value=l["value"], color=l["color"],
                  customdata=l["custom"], hovertemplate="%{customdata}<br>%{value:.1f} pp<extra></extra>"),
        textfont=dict(family=T.FONT, size=12, color=T.INK),
    ))
    for x, s in zip((0, 0.5, 1), d["stages"]):
        fig.add_annotation(x=x, y=1.06, xref="paper", yref="paper", text=f"<b>{s}</b>", showarrow=False,
                           xanchor={0: "left", 0.5: "center", 1: "right"}[x], font=dict(size=12, color=T.INK_2))
    fig = style(fig, height, title)
    fig.update_layout(margin=dict(l=8, r=8, t=(70 if title else 34), b=8))
    return fig


# --------------------------------------------------------------------------- #
# Szórásdiagram, boxplot, oszlop
# --------------------------------------------------------------------------- #
def scatter(df: pd.DataFrame, x: str, y: str, *, color: str | None = "region", id_col: str = "fips",
            name_col: str = "county", highlight: str | None = None, height: int = 460,
            title: str | None = None, diagonal: bool = False) -> go.Figure:
    hover_cols = [id_col, name_col] + (["county_type"] if "county_type" in df else []) + [x, y]
    if color:
        fig = px.scatter(df, x=x, y=y, color=color, color_discrete_map=T.REGION_COLORS,
                         category_orders={color: list(T.REGION_COLORS)}, custom_data=hover_cols)
    else:
        fig = px.scatter(df, x=x, y=y, custom_data=hover_cols, color_discrete_sequence=[T.SINGLE])
    fig.update_traces(marker=dict(size=9, line=dict(color="white", width=1), opacity=0.85),
                      hovertemplate=hovertemplate(hover_cols),
                      unselected=dict(marker=dict(opacity=0.15)))
    if diagonal:
        lim = float(np.nanmax(np.abs(df[[x, y]].to_numpy()))) + 5
        fig.add_trace(go.Scatter(x=[-lim, lim], y=[-lim, lim], mode="lines", hoverinfo="skip",
                                 line=dict(color="#c2c2c2", dash="dash", width=1.5), showlegend=False))
        fig.update_xaxes(range=[-lim, lim])
        fig.update_yaxes(range=[-lim, lim], scaleanchor="x")
    else:
        fig.add_hline(y=0, line_color="#c2c2c2", line_width=1)
    if highlight and (df[name_col] == highlight).any():
        s = df[df[name_col] == highlight]
        fig.add_trace(go.Scatter(x=s[x], y=s[y], mode="markers+text", text=s[name_col], textposition="top center",
                                 marker=dict(size=17, color="rgba(0,0,0,0)", line=dict(color=T.INK, width=2.5)),
                                 hoverinfo="skip", showlegend=False, textfont=dict(color=T.INK)))
    fig.update_layout(dragmode="lasso", xaxis_title=label(x), yaxis_title=label(y))
    return style(fig, height, title)


def box_by_type(df: pd.DataFrame, y: str, height: int = 330) -> go.Figure:
    order = sorted(df.county_type.unique())
    fig = px.box(df, x=y, y="county_type", orientation="h", category_orders={"county_type": order},
                 color_discrete_sequence=[T.SINGLE], points=False)
    fig.update_traces(fillcolor="rgba(37,125,224,0.25)", line=dict(width=1.5))
    fig.update_layout(xaxis_title=label(y), yaxis_title=None)
    fig.add_vline(x=0, line_color="#c2c2c2", line_width=1)
    return style(fig, height, "Elmozdulás megyetípusonként")


def ranking(df: pd.DataFrame, measure: str, height: int = 430) -> go.Figure:
    d = df[["county", "county_type", measure]].dropna().sort_values(measure)
    top = pd.concat([d.head(8), d.tail(8)]).drop_duplicates()
    fig = px.bar(top, x=measure, y="county", orientation="h", color_discrete_sequence=[T.SINGLE],
                 custom_data=["county", "county_type", measure])
    fig.update_traces(hovertemplate=f"<b>%{{customdata[0]}}</b><br>Megyetípus: %{{customdata[1]}}<br>"
                                    f"{label(measure)}: %{{customdata[2]:{fmt(measure)}}}<extra></extra>",
                      marker_line_width=0)
    fig.update_layout(xaxis_title=label(measure), yaxis_title=None, bargap=0.35)
    return style(fig, height, "A legnagyobb elmozdulás mindkét irányban")


def cpi_context(cpi: pd.DataFrame, height: int = 260) -> go.Figure:
    c = cpi.dropna(subset=["cpi_us_infl_pct"])
    fig = go.Figure()
    for col, name, color in (("cpi_atlanta_infl_pct", "Atlanta", "#257de0"), ("cpi_us_infl_pct", "USA", "#f47230")):
        fig.add_trace(go.Scatter(x=c.year, y=c[col], name=name, mode="lines+markers",
                                 line=dict(color=color, width=2), marker=dict(size=8),
                                 hovertemplate=f"{name} %{{x}}: %{{y:.1f}}%<extra></extra>"))
    for y in (2020, 2022, 2024):
        fig.add_vline(x=y, line_dash="dot", line_color="#c2c2c2")
    fig.update_layout(yaxis_title="Éves infláció (%)", xaxis=dict(dtick=1))
    return style(fig, height, "Kontextus: infláció (CPI-U) – a választási évek jelölve")


# --------------------------------------------------------------------------- #
# Részvétel és összetétel
# --------------------------------------------------------------------------- #
def turnout_slope(df: pd.DataFrame, search: str | None, height: int = 420) -> go.Figure:
    years = [2020, 2022, 2024]
    cols = ["turnout_2020", "turnout_2022", "turnout_2024"]
    xs, ys = [], []
    for _, r in df.iterrows():
        xs += years + [None]
        ys += list(r[cols]) + [None]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color="#d0d0d0", width=0.8),
                               hoverinfo="skip", showlegend=False))
    short = {"Atlanta-mag (5 megye)": "Atlanta-mag", "Atlanta-agglomeráció többi része": "Agglomeráció",
             "Georgia többi része": "Többi Georgia"}
    ends = []
    for reg, color in T.REGION_COLORS.items():
        sub = df[df.region == reg]
        if len(sub):
            med = sub[cols].median()
            fig.add_trace(go.Scatter(x=years, y=med, name=reg, mode="lines+markers", showlegend=False,
                                     line=dict(color=color, width=3), marker=dict(size=8),
                                     hovertemplate=f"{reg} – medián<br>%{{x}}: %{{y:.1f}}%<extra></extra>"))
            ends.append([float(med.iloc[-1]), short[reg], color])
    # közvetlen címkék a vonalak végén, egymásra csúszás nélkül (min. 3 pp távolság)
    ends.sort()
    for i in range(1, len(ends)):
        ends[i][0] = max(ends[i][0], ends[i - 1][0] + 3)
    for y, name, color in ends:
        fig.add_annotation(x=2024, y=y, text=f"<b>{name}</b>", showarrow=False, xanchor="left", xshift=10,
                           font=dict(color=color, size=12))
    if search and (df.county == search).any():
        r = df[df.county == search].iloc[0]
        fig.add_trace(go.Scatter(x=years, y=r[cols], name=search, mode="lines+markers",
                                 line=dict(color=T.INK, width=2.5, dash="dash"), marker=dict(size=8),
                                 hovertemplate=f"{search}<br>%{{x}}: %{{y:.1f}}%<extra></extra>"))
    fig.update_layout(yaxis_title="Részvétel (% CVAP)", xaxis=dict(tickvals=years, range=[2019.6, 2025.6]))
    fig = style(fig, height, "Részvétel 2020 → 2022 → 2024 · szürke: megyék, színes: térségi medián")
    fig.update_layout(margin=dict(b=16))
    return fig


def dumbbell(df: pd.DataFrame, group: str, height: int = 560) -> go.Figure:
    pop_col = {"black": "black_nh_share_2024", "white": "white_nh_share_2024",
               "hisp": "hisp_share_2024", "asian": "asian_nh_share_2024"}[group]
    cvap_col = f"cvap_{group}_share_2024"
    d = df.nlargest(25, "cvap_2024").sort_values(cvap_col)
    xs, ys = [], []
    for _, r in d.iterrows():
        xs += [r[pop_col], r[cvap_col], None]
        ys += [r.county, r.county, None]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color="#c2c2c2", width=3),
                               hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=d[pop_col], y=d.county, mode="markers", name="teljes népesség (ACS)",
                             marker=dict(color="#257de0", size=10), hovertemplate="%{y}: %{x:.1f}%<extra>népesség</extra>"))
    fig.add_trace(go.Scatter(x=d[cvap_col], y=d.county, mode="markers", name="szavazókorú állampolgárok (CVAP)",
                             marker=dict(color="#f47230", size=10), hovertemplate="%{y}: %{x:.1f}%<extra>CVAP</extra>"))
    fig.update_layout(xaxis_title="Arány (%)", yaxis_title=None)
    return style(fig, height, "Népesség vs. szavazókorú állampolgárok összetétele – a 25 legnagyobb megye")


# --------------------------------------------------------------------------- #
# Szerkesztőségi térképek: elmozdulás-nyilak és szavazat-buborékok
# --------------------------------------------------------------------------- #
D_BLUE, R_RED = "#2f6db5", "#d63a3a"


def _base_map(df: pd.DataFrame, geo: dict, all_ids: list[str], highlight: list[str] | None, height: int,
              hover_cols: list[str]) -> go.Figure:
    """Halványszürke megyetérkép – ez a kattintható réteg (a kijelöléshez)."""
    fig = go.Figure()
    rest = sorted(set(all_ids) - set(df.fips))
    if rest:
        fig.add_trace(go.Choropleth(geojson=geo, locations=rest, z=[0] * len(rest), showscale=False,
                                    colorscale=[[0, "#fafafa"], [1, "#fafafa"]], marker_line_color="#ececec",
                                    marker_line_width=0.5, hoverinfo="skip"))
    cols = ["fips", "county"] + hover_cols
    fig.add_trace(go.Choropleth(geojson=geo, locations=df.fips, z=[0] * len(df), showscale=False,
                                colorscale=[[0, "#f1f1f1"], [1, "#f1f1f1"]], marker_line_color="white",
                                marker_line_width=0.8, customdata=df[cols].to_numpy(),
                                hovertemplate=hovertemplate(cols),
                                selected=dict(marker=dict(opacity=1)), unselected=dict(marker=dict(opacity=1))))
    if highlight:
        fig.add_trace(go.Choropleth(geojson=geo, locations=highlight, z=[0] * len(highlight), showscale=False,
                                    colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                                    marker_line_color=T.INK, marker_line_width=2, hoverinfo="skip"))
    fig.update_geos(fitbounds="locations", visible=False, bgcolor=T.SURFACE, projection_type="mercator")
    fig.update_layout(clickmode="event+select", dragmode=False)
    fig = style(fig, height)
    fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), showlegend=False)
    return fig


def _finish(fig: go.Figure) -> go.Figure:
    return add_cities(fig)


def shift_arrows(df: pd.DataFrame, geo: dict, swing: str, all_ids: list[str], highlight: list[str] | None = None,
                 height: int = 520, scale: float = 0.036) -> go.Figure:
    """Elmozdulás-nyilak: balra (kék) = demokrata, jobbra (piros) = republikánus irányú elmozdulás.
    A nyíl hossza arányos az elmozdulás nagyságával; ferde, hogy a szomszédos nyilak ne fedjék egymást."""
    hover = ["county_type", "pres20_margin", "pres24_margin", swing, "pres24_total"]
    fig = _base_map(df, geo, all_ids, highlight, height, hover)
    d = df[df[swing].notna()]
    for sign, color in ((1, D_BLUE), (-1, R_RED)):
        sub = d[np.sign(d[swing]) == sign]
        if sub.empty:
            continue
        mag = sub[swing].abs() * scale
        dx = -sign * mag          # D → balra, R → jobbra
        dy = mag * 0.75           # ferdén felfelé
        lon_end, lat_end = sub.lon + dx, sub.lat + dy
        xs, ys = [], []
        for x0, y0, x1, y1 in zip(sub.lon, sub.lat, lon_end, lat_end):
            xs += [x0, x1, None]
            ys += [y0, y1, None]
        fig.add_trace(go.Scattergeo(lon=xs, lat=ys, mode="lines", line=dict(color=color, width=1.6),
                                    hoverinfo="skip"))
        ang = np.degrees(np.arctan2(dx, dy))
        fig.add_trace(go.Scattergeo(lon=lon_end, lat=lat_end, mode="markers", hoverinfo="skip",
                                    marker=dict(symbol="triangle-up", size=7, color=color, angle=ang,
                                                line=dict(width=0))))
    # jelmagyarázat szövegként (közvetlen címke, nem dobozos legenda)
    fig.add_annotation(x=0.01, y=0.02, xref="paper", yref="paper", showarrow=False, align="left",
                       text=f"<span style='color:{D_BLUE}'>◀ <b>Demokrata irányba</b></span>   "
                            f"<span style='color:{R_RED}'><b>Republikánus irányba</b> ▶</span>"
                            "<br><span style='color:#666'>A nyíl hossza az elmozdulás nagysága (pp)</span>",
                       font=dict(size=11, family=T.FONT))
    return _finish(fig)


def vote_bubbles(df: pd.DataFrame, geo: dict, all_ids: list[str], highlight: list[str] | None = None,
                 height: int = 520, tag: str = "pres24") -> go.Figure:
    """Buborék = leadott szavazatok száma, szín = győztes és különbség."""
    hover = ["county_type", f"{tag}_total", f"{tag}_margin"]
    fig = _base_map(df, geo, all_ids, highlight, height, hover)
    d = df.sort_values(f"{tag}_total", ascending=False)
    size = 4 + 46 * np.sqrt(d[f"{tag}_total"] / d[f"{tag}_total"].max())
    color = np.where(d[f"{tag}_margin"] > 0, D_BLUE, R_RED)
    fig.add_trace(go.Scattergeo(lon=d.lon, lat=d.lat, mode="markers", hoverinfo="skip",
                                marker=dict(size=size, color=color, opacity=0.55,
                                            line=dict(color="white", width=0.8))))
    fig.add_annotation(x=0.01, y=0.02, xref="paper", yref="paper", showarrow=False, align="left",
                       text=f"<span style='color:#666'>Kör mérete = leadott szavazatok · szín = győztes "
                            f"(<span style='color:{D_BLUE}'>D</span> / <span style='color:{R_RED}'>R</span>)</span>",
                       font=dict(size=11, family=T.FONT))
    return _finish(fig)


def add_cities(fig: go.Figure, rank: int = 1) -> go.Figure:
    """Nagyvárosok (pont + név) tájékozódásnak; nem fogja el az egeret."""
    cs = [c for c in places.CITIES if c[3] <= rank]
    fig.add_trace(go.Scattergeo(lon=[c[2] for c in cs], lat=[c[1] for c in cs], text=[c[0] for c in cs],
                                mode="markers+text", textposition="top right", hoverinfo="skip",
                                marker=dict(size=4, color=T.INK), showlegend=False,
                                textfont=dict(family=T.FONT, size=11, color=T.INK)))
    return fig
