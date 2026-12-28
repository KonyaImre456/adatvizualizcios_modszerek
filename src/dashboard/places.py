"""Térképi tájékozódási pontok: nagyvárosok, Atlanta-környéki helyek és jellegzetességek.
(Koordináták: WGS84, kerekítve – csak megjelenítéshez.)"""

# Nagyvárosok – az állami nézetben (rank: 1 = mindig látszik, 2 = nagyításkor)
CITIES = [
    ("Atlanta", 33.749, -84.388, 1),
    ("Savannah", 32.081, -81.091, 1),
    ("Augusta", 33.474, -82.011, 1),
    ("Columbus", 32.461, -84.988, 1),
    ("Macon", 32.841, -83.632, 1),
    ("Athens", 33.952, -83.358, 1),
    ("Albany", 31.579, -84.156, 1),
    ("Valdosta", 30.833, -83.279, 1),
    ("Rome", 34.257, -85.165, 2),
    ("Dalton", 34.770, -84.970, 2),
    ("Gainesville", 34.298, -83.824, 2),
    ("Warner Robins", 32.613, -83.624, 2),
    ("Brunswick", 31.150, -81.492, 2),
]

# Atlanta-környéki helyek – csak ráközelítve látszanak
ATLANTA_PLACES = [
    ("Downtown", 33.755, -84.390),
    ("Midtown", 33.784, -84.383),
    ("Buckhead", 33.839, -84.380),
    ("Decatur", 33.775, -84.296),
    ("Marietta", 33.953, -84.550),
    ("Sandy Springs", 33.930, -84.373),
    ("Lawrenceville", 33.956, -83.988),
    ("Jonesboro", 33.522, -84.354),
    ("Clarkston", 33.810, -84.240),
    ("Smyrna", 33.884, -84.514),
    ("Duluth", 34.003, -84.145),
]

# Jellegzetességek: (név, szélesség, hosszúság, ikon, megjegyzés)
LANDMARKS = [
    ("Hartsfield–Jackson repülőtér", 33.641, -84.428, "✈", "A világ egyik legforgalmasabb repülőtere"),
    ("Stone Mountain", 33.805, -84.146, "▲", "Gránitmonolit Atlanta keleti szélén"),
    ("Lake Lanier", 34.200, -83.950, "≈", "Víztározó a Chattahoochee folyón"),
    ("Brasstown Bald", 34.874, -83.811, "▲", "Georgia legmagasabb pontja (1458 m), Blue Ridge"),
    ("Okefenokee-mocsár", 30.750, -82.300, "≈", "Észak-Amerika egyik legnagyobb feketevizes mocsara"),
    ("Fort Moore", 32.360, -84.950, "■", "Katonai bázis – ezért alacsony a részvétel Chattahoochee megyében"),
    ("Savannah kikötője", 32.120, -81.140, "⚓", "Az USA egyik legforgalmasabb konténerkikötője"),
    ("Emory Egyetem", 33.792, -84.324, "■", ""),
    ("Georgia Tech", 33.776, -84.396, "■", ""),
]
