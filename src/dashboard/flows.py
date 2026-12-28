"""
Megyei Sankey-diagram: a választási eredmények (a leadott szavazatok megoszlása)
2020 → 2022 → 2024 között (demokrata / republikánus / egyéb).

FONTOS – modellezett áramlás
  A választási eredményekből csak az egyes évek *összesített* megoszlása ismert;
  hogy ki kire szavazott korábban, az nem figyelhető meg (titkos szavazás).
  Az áramlásokat ezért egy egyszerű, dokumentált feltevéssel becsüljük:

  "minimális átrendeződés" modell
    1. Minden csoport megtartja a két év közös részét:  marad_k = min(arány_k(t), arány_k(t+1))
    2. A csökkenő csoportok vesztesége a növekvő csoportokhoz kerül,
       a növekedésük arányában:  áramlás(k→j) = veszteség_k × nyereség_j / Σ nyereség

  Ez a legkisebb olyan átrendeződés, amely a két év megoszlását összeköti – a valós
  átpártolás ennél nagyobb is lehet. A diagram tehát a *nettó* változást szemlélteti.

  Minden oszlopban az adott verseny leadott szavazatainak 100%-a az alap (a félidős
  2022-es választáson kevesebben szavaztak, ezért az arányokat kötjük össze; a
  csomópontok felirata a szavazatszámot is mutatja).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

GROUPS = ["Demokrata", "Republikánus", "Egyéb"]
COLORS = {"Demokrata": "#257de0", "Republikánus": "#ec4647", "Egyéb": "#9c9c9c"}
STAGES = {
    "sen22": [("pres20", "2020 elnök"), ("sen22", "2022 szenátus"), ("pres24", "2024 elnök")],
    "gov22": [("pres20", "2020 elnök"), ("gov22", "2022 kormányzó"), ("pres24", "2024 elnök")],
}


def votes(row: pd.Series, tag: str) -> np.ndarray:
    return np.array([float(row[f"{tag}_{k}"]) for k in ("dem", "rep", "oth")])


def shares(row: pd.Series, tag: str) -> np.ndarray:
    v = votes(row, tag)
    return 100 * v / v.sum()


def minimal_flows(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Áramlási mátrix (forrás × cél) a 'minimális átrendeződés' modell szerint."""
    stay = np.minimum(a, b)
    loss, gain = a - stay, b - stay
    flows = np.diag(stay)
    if gain.sum() > 1e-9:
        flows = flows + np.outer(loss, gain / gain.sum())
    return flows


def sankey_data(row: pd.Series, race22: str = "sen22") -> dict:
    """Csomópontok és szálak a Plotly Sankey-hez."""
    stages = STAGES[race22]
    n = len(GROUPS)
    nodes = {"label": [], "color": [], "x": [], "y": [], "custom": []}
    sh = [shares(row, t) for t, _ in stages]
    vo = [votes(row, t) for t, _ in stages]
    for si, (_, name) in enumerate(stages):
        cum = 0.0
        for gi, g in enumerate(GROUPS):
            cnt = f"{int(vo[si][gi]):,}".replace(",", " ")
            nodes["label"].append(f"{g} {sh[si][gi]:.1f}%")
            nodes["custom"].append(f"{name} · {g}: {sh[si][gi]:.1f}% ({cnt} szavazat)")
            nodes["color"].append(COLORS[g])
            nodes["x"].append(0.001 + si * 0.499)
            nodes["y"].append(min(max((cum + sh[si][gi] / 2) / 100, 0.001), 0.999))
            cum += sh[si][gi]
    links = {"source": [], "target": [], "value": [], "color": [], "custom": []}
    for si in range(len(stages) - 1):
        f = minimal_flows(sh[si], sh[si + 1])
        for i in range(n):
            for j in range(n):
                if f[i, j] >= 0.05:
                    links["source"].append(si * n + i)
                    links["target"].append((si + 1) * n + j)
                    links["value"].append(round(float(f[i, j]), 2))
                    c = COLORS[GROUPS[i]].lstrip("#")
                    links["color"].append(f"rgba({int(c[:2], 16)},{int(c[2:4], 16)},{int(c[4:], 16)},0.35)")
                    links["custom"].append(f"{stages[si][1]} {GROUPS[i]} → {stages[si + 1][1]} {GROUPS[j]}")
    return {"nodes": nodes, "links": links, "stages": [s[1] for s in stages]}
