"""
Animált, nagyítható térkép D3.js-szel: Georgia megyéi → ráközelítés Atlantára,
ahol a megyék helyét a census tractok veszik át ("szemantikus nagyítás").

A Streamlit egy önálló HTML-komponensként jeleníti meg (st.components.v1.html);
az adatokat (GeoJSON, előre kiszámolt színek) a Python adja át.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

import places
import theme as T

ROOT = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- #
# Színek Pythonban (ugyanaz a skála, mint a Plotly-térképeken)
# --------------------------------------------------------------------------- #
def _hex(c: str) -> np.ndarray:
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def colorize(values: pd.Series, palette: list[str], vmin: float, vmax: float) -> list[str]:
    stops = np.array([_hex(c) for c in palette])
    t = ((pd.to_numeric(values, errors="coerce") - vmin) / (vmax - vmin)).clip(0, 1).to_numpy()
    out = []
    for x in t:
        if np.isnan(x):
            out.append("#e6e6e6")
            continue
        pos = x * (len(stops) - 1)
        i = min(int(pos), len(stops) - 2)
        rgb = stops[i] + (stops[i + 1] - stops[i]) * (pos - i)
        out.append("#%02x%02x%02x" % tuple(int(round(v)) for v in rgb))
    return out


def _round(coords, nd=4):
    if isinstance(coords, (list, tuple)):
        return [_round(c, nd) for c in coords]
    return round(coords, nd)


def _features(geo: dict, df: pd.DataFrame, id_col: str, name_col: str, value_col: str, colors: list[str],
              extra: dict[str, str]) -> dict:
    lookup = df.set_index(id_col)
    col_by_id = dict(zip(df[id_col], colors))
    feats = []
    for f in geo["features"]:
        fid = str(f.get("id"))
        if fid not in lookup.index:
            continue
        r = lookup.loc[fid]
        props = {"id": fid, "name": str(r[name_col]), "fill": col_by_id.get(fid, "#e6e6e6"),
                 "v": None if pd.isna(r[value_col]) else round(float(r[value_col]), 1)}
        for k, c in extra.items():
            props[k] = None if pd.isna(r[c]) else (round(float(r[c]), 1) if isinstance(r[c], (int, float, np.floating, np.integer)) else str(r[c]))
        feats.append({"type": "Feature", "id": fid, "properties": props,
                      "geometry": {"type": f["geometry"]["type"], "coordinates": _round(f["geometry"]["coordinates"])}})
    return {"type": "FeatureCollection", "features": feats}


def roads_geojson() -> dict | None:
    """Autópályák (Interstate, MTFCC S1100) a TIGER-fájlból – ha le van töltve."""
    z = ROOT / "data" / "raw" / "geo" / "tl_2023_13_prisecroads.zip"
    if not z.exists():
        return None
    import geopandas as gpd
    r = gpd.read_file(f"zip://{z}!tl_2023_13_prisecroads.shp")
    r = r[(r.MTFCC == "S1100") & r.FULLNAME.fillna("").str.startswith("I-")].to_crs("EPSG:4326")
    r = r.dissolve(by="FULLNAME").reset_index()
    r["geometry"] = r.geometry.simplify(0.002)
    gj = json.loads(r[["FULLNAME", "geometry"]].to_json())
    for f in gj["features"]:
        f["geometry"]["coordinates"] = _round(f["geometry"]["coordinates"])
    return gj


# --------------------------------------------------------------------------- #
# HTML + D3
# --------------------------------------------------------------------------- #
def render(county_df: pd.DataFrame, cgeo: dict, tract_df: pd.DataFrame, tgeo: dict, county_col: str,
           tract_col: str, title: str, unit: str, palette: list[str], domain: tuple[float, float],
           highlight: list[str] | None = None, start: str = "georgia", autoplay: bool = True,
           roads: dict | None = None, height: int = 640) -> str:
    vmin, vmax = domain
    cfc = _features(cgeo, county_df, "fips", "county", county_col,
                    colorize(county_df[county_col], palette, vmin, vmax),
                    {"p24": "pres24_margin", "tot": "pres24_total", "typ": "county_type"})
    tfc = _features(tgeo, tract_df, "GEOID", "tract_label", tract_col,
                    colorize(tract_df[tract_col], palette, vmin, vmax),
                    {"p24": "pres24_margin", "tot": "pres24_total"})
    payload = {
        "counties": cfc, "tracts": tfc, "roads": roads,
        "core": ["13121", "13089", "13067", "13135", "13063"],
        "cities": [{"n": n, "lat": la, "lon": lo, "r": r} for n, la, lo, r in places.CITIES],
        "atl": [{"n": n, "lat": la, "lon": lo} for n, la, lo in places.ATLANTA_PLACES],
        "marks": [{"n": n, "lat": la, "lon": lo, "i": i, "d": d} for n, la, lo, i, d in places.LANDMARKS],
        "highlight": highlight or [], "start": start, "autoplay": autoplay,
        "title": title, "unit": unit, "palette": palette, "domain": [vmin, vmax],
    }
    data_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return TEMPLATE.replace("__DATA__", data_json).replace("__H__", str(height)) \
                   .replace("__FONT__", T.FONT).replace("__SERIF__", T.FONT_SERIF)


TEMPLATE = r"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Libre+Franklin:wght@400;600;700&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/d3@7"></script>
<style>
  body { margin:0; font-family: __FONT__; color:#121212; background:#fff; }
  #wrap { position:relative; width:100%; height:__H__px; }
  svg { width:100%; height:100%; display:block; }
  .bar { display:flex; gap:6px; align-items:center; margin:0 0 6px 0; flex-wrap:wrap; }
  .bar button { font-family: __FONT__; font-size:13px; border:1px solid #cfcfcf; background:#fff; color:#121212;
                padding:5px 12px; border-radius:4px; cursor:pointer; }
  .bar button.on { background:#121212; color:#fff; border-color:#121212; }
  .bar .hint { color:#777; font-size:12px; margin-left:8px; }
  .tip { position:absolute; pointer-events:none; background:#fff; border:1px solid #dfdfdf; padding:7px 10px;
         font-size:12px; line-height:1.45; box-shadow:0 2px 6px rgba(0,0,0,.08); opacity:0; max-width:260px; }
  .tip b { font-size:13px; }
  .lbl { font-family: __FONT__; paint-order: stroke; stroke:#fff; stroke-linejoin:round; pointer-events:none; }
  .city { font-weight:700; fill:#121212; }
  .atlp { font-weight:600; fill:#444; font-style:italic; }
  .mark { fill:#5a5a5a; }
  .legend text { font-size:11px; fill:#666; font-family: __FONT__; }
  .ttl { font-family: __FONT__; font-size:12px; font-weight:700; fill:#121212; }
</style></head>
<body>
<div class="bar">
  <button id="bGa">Georgia</button><button id="bAtl">Atlanta ▸</button>
  <span class="hint">Görgetéssel nagyít · húzással mozgat · megyére kattintva ráközelít</span>
</div>
<div id="wrap"><svg id="map"></svg><div class="tip" id="tip"></div></div>
<script>
const D = __DATA__;
const svg = d3.select("#map"), wrap = document.getElementById("wrap");
const W = wrap.clientWidth, H = wrap.clientHeight;
const proj = d3.geoMercator().fitExtent([[10, 30], [W - 10, H - 40]], D.counties);
const path = d3.geoPath(proj);
const root = svg.append("g");
const gC = root.append("g"), gT = root.append("g").style("opacity", 0), gCore = root.append("g"),
      gR = root.append("g"), gL = root.append("g");
const tip = d3.select("#tip");
const fmt = v => v == null ? "–" : (v > 0 ? "+" : "") + v.toFixed(1);
const fmtN = v => v == null ? "–" : d3.format(",.0f")(v).replace(/,/g, " ");
const marg = v => v == null ? "–" : (v > 0 ? "D +" : "R +") + Math.abs(v).toFixed(1) + " pp";
const hl = new Set(D.highlight);

function showTip(ev, p, kind) {
  const r = wrap.getBoundingClientRect();
  tip.html(`<b>${p.name}${kind === "c" ? " megye" : ""}</b><br>${D.title}: <b>${fmt(p.v)} ${D.unit}</b>` +
           `<br>2024 elnök: ${marg(p.p24)}<br>Leadott szavazat 2024: ${fmtN(p.tot)}` +
           (p.typ ? `<br><span style="color:#777">${p.typ.slice(2)}</span>` : ""))
     .style("left", Math.min(ev.clientX - r.left + 14, W - 270) + "px")
     .style("top", (ev.clientY - r.top + 14) + "px").style("opacity", 1);
}
const hideTip = () => tip.style("opacity", 0);

// megyék
gC.selectAll("path").data(D.counties.features).join("path")
  .attr("d", path).attr("fill", d => d.properties.fill).attr("stroke", "#fff").attr("stroke-width", 0.6)
  .on("mousemove", (e, d) => showTip(e, d.properties, "c")).on("mouseleave", hideTip)
  .on("click", (e, d) => { e.stopPropagation(); D.core.includes(d.id) ? toAtlanta() : zoomTo(d); });
// tractok (ráközelítve jelennek meg)
gT.selectAll("path").data(D.tracts.features).join("path")
  .attr("d", path).attr("fill", d => d.properties.fill)
  .attr("stroke", d => hl.has(d.id) ? "#121212" : "#fff")
  .attr("stroke-width", d => hl.has(d.id) ? 1.4 : 0.25)
  .on("mousemove", (e, d) => showTip(e, d.properties, "t")).on("mouseleave", hideTip);
// az 5 központi megye körvonala
gCore.selectAll("path").data(D.counties.features.filter(f => D.core.includes(f.id))).join("path")
  .attr("d", path).attr("fill", "none").attr("stroke", "#121212").attr("stroke-width", 1.1)
  .attr("pointer-events", "none");
// autópályák
if (D.roads) {
  gR.selectAll("path").data(D.roads.features).join("path").attr("d", path).attr("fill", "none")
    .attr("stroke", "#9a9a9a").attr("stroke-width", 1).attr("stroke-opacity", .55).attr("pointer-events", "none");
}
// feliratok
const pt = d => proj([d.lon, d.lat]);
const cities = gL.selectAll("g.c").data(D.cities).join("g").attr("class", "c");
cities.append("circle").attr("r", 2.6).attr("fill", "#121212");
cities.append("text").attr("class", "lbl city").attr("x", 5).attr("y", -4).text(d => d.n);
const atl = gL.selectAll("g.a").data(D.atl).join("g").attr("class", "a").style("opacity", 0);
atl.append("text").attr("class", "lbl atlp").attr("text-anchor", "middle").text(d => d.n);
const marks = gL.selectAll("g.m").data(D.marks).join("g").attr("class", "m").style("cursor", "help")
  .on("mousemove", (e, d) => { const r = wrap.getBoundingClientRect();
      tip.html(`<b>${d.n}</b>${d.d ? "<br>" + d.d : ""}`).style("left", (e.clientX - r.left + 14) + "px")
         .style("top", (e.clientY - r.top + 14) + "px").style("opacity", 1); })
  .on("mouseleave", hideTip);
marks.append("text").attr("class", "lbl mark").attr("text-anchor", "middle").text(d => d.i);
marks.append("text").attr("class", "lbl mark mname").attr("x", 7).attr("y", 0).text(d => d.n);

function place(k) {
  const s = 1 / k;
  cities.attr("transform", d => `translate(${pt(d)}) scale(${s})`)
        .style("opacity", d => (d.r === 1 || k > 2) && !(k > 3 && d.n !== "Atlanta" && false) ? 1 : 0)
        .selectAll("text").style("font-size", d => (d.n === "Atlanta" ? 14 : 12) + "px").attr("stroke-width", 3);
  atl.attr("transform", d => `translate(${pt(d)}) scale(${s})`).style("opacity", k > 3.5 ? 1 : 0)
     .selectAll("text").style("font-size", "11px").attr("stroke-width", 3);
  marks.attr("transform", d => `translate(${pt(d)}) scale(${s})`)
       .selectAll("text").style("font-size", "11px").attr("stroke-width", 3);
  marks.selectAll(".mname").style("opacity", k > 2.5 ? 1 : 0);
  gC.selectAll("path").attr("stroke-width", 0.6 / k);
  gT.selectAll("path").attr("stroke-width", d => (hl.has(d.id) ? 1.4 : 0.25) / k);
  gCore.selectAll("path").attr("stroke-width", 1.1 / k);
  gR.selectAll("path").attr("stroke-width", 1 / k);
  // szemantikus nagyítás: kb. 2,5× felett a tractok átveszik a megyék helyét
  const t = Math.max(0, Math.min(1, (k - 2) / 1.2));
  gT.style("opacity", t).style("pointer-events", t > .5 ? "all" : "none");
  gC.selectAll("path").style("opacity", d => D.core.includes(d.id) ? 1 - t : 1 - 0.45 * t);
}

const zoom = d3.zoom().scaleExtent([1, 40]).on("zoom", e => { root.attr("transform", e.transform); place(e.transform.k); });
svg.call(zoom).on("dblclick.zoom", null);
svg.on("click", () => {});

function boundsOf(features) {
  const fc = {type: "FeatureCollection", features};
  return path.bounds(fc);
}
function transformFor(b, pad = 0.9) {
  const [[x0, y0], [x1, y1]] = b;
  const k = Math.min(40, pad / Math.max((x1 - x0) / W, (y1 - y0) / H));
  return d3.zoomIdentity.translate(W / 2, H / 2).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2);
}
const coreF = D.counties.features.filter(f => D.core.includes(f.id));
function setBtn(which) { d3.select("#bGa").classed("on", which === "ga"); d3.select("#bAtl").classed("on", which === "atl"); }
function toGeorgia() { setBtn("ga"); svg.transition().duration(1600).ease(d3.easeCubicInOut).call(zoom.transform, d3.zoomIdentity); }
function toAtlanta(dur = 2200) { setBtn("atl"); svg.transition().duration(dur).ease(d3.easeCubicInOut).call(zoom.transform, transformFor(boundsOf(coreF), 0.92)); }
function zoomTo(d) { setBtn(null); svg.transition().duration(1400).ease(d3.easeCubicInOut).call(zoom.transform, transformFor(path.bounds(d), 0.6)); }
d3.select("#bGa").on("click", toGeorgia);
d3.select("#bAtl").on("click", () => toAtlanta());

// jelmagyarázat (folytonos skála)
const lw = 180, lx = 14, ly = H - 34;
const defs = svg.append("defs"), gr = defs.append("linearGradient").attr("id", "lg");
D.palette.forEach((c, i) => gr.append("stop").attr("offset", i / (D.palette.length - 1)).attr("stop-color", c));
const leg = svg.append("g").attr("class", "legend").attr("transform", `translate(${lx},${ly})`);
leg.append("text").attr("class", "ttl").attr("y", -6).text(`${D.title} (${D.unit})`);
leg.append("rect").attr("width", lw).attr("height", 8).attr("fill", "url(#lg)");
const ls = d3.scaleLinear().domain(D.domain).range([0, lw]);
leg.append("g").attr("transform", "translate(0,8)").call(d3.axisBottom(ls).ticks(4).tickSize(3))
   .call(g => g.select(".domain").remove());

place(1);
if (D.start === "atlanta") { svg.call(zoom.transform, transformFor(boundsOf(coreF), 0.92)); setBtn("atl"); }
else { setBtn("ga"); if (D.autoplay) setTimeout(() => toAtlanta(), 900); }
</script></body></html>"""
