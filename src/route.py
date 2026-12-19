"""The one route Kohra covers: Delhi (Greater Noida) to Agra on the Yamuna Expressway.

Each stretch is about 20 km. The weather point is the stretch's midpoint, sampled from an
OSRM driving route (165.3 km end to end). Landmark names are approximate.
"""

ROUTE_ID = "DEL-AGR"
ROUTE_NAME = "Delhi → Agra (Yamuna Expressway)"
ROUTE_KM = 165

STRETCHES = [
    {"id": "S1", "from_km": 0, "to_km": 20, "name": "Greater Noida", "lat": 28.3256, "lon": 77.5518},
    {"id": "S2", "from_km": 20, "to_km": 40, "name": "Jewar", "lat": 28.1695, "lon": 77.5682},
    {"id": "S3", "from_km": 40, "to_km": 60, "name": "Tappal", "lat": 27.9979, "lon": 77.6037},
    {"id": "S4", "from_km": 60, "to_km": 80, "name": "Tappal–Mant", "lat": 27.8555, "lon": 77.7115},
    {"id": "S5", "from_km": 80, "to_km": 100, "name": "Mant", "lat": 27.6806, "lon": 77.7344},
    {"id": "S6", "from_km": 100, "to_km": 120, "name": "Mathura", "lat": 27.5122, "lon": 77.7747},
    {"id": "S7", "from_km": 120, "to_km": 140, "name": "Baldev", "lat": 27.3941, "lon": 77.8169},
    {"id": "S8", "from_km": 140, "to_km": 165, "name": "Agra", "lat": 27.3007, "lon": 78.0260},
]

# Assumed fog-free cruising speed, used only to time when a bus reaches each stretch.
CRUISE_KMPH = 60


def midpoint_km(stretch):
    return (stretch["from_km"] + stretch["to_km"]) / 2
