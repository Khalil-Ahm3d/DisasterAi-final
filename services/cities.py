"""Major Pakistani cities (name, province, latitude, longitude) for quick selection
and the national overview. Coordinates are approximate city centres."""

CITIES = [
    ("Karachi", "Sindh", 24.8607, 67.0011),
    ("Lahore", "Punjab", 31.5204, 74.3587),
    ("Islamabad", "Islamabad Capital Territory", 33.6844, 73.0479),
    ("Rawalpindi", "Punjab", 33.5651, 73.0169),
    ("Faisalabad", "Punjab", 31.4504, 73.1350),
    ("Multan", "Punjab", 30.1575, 71.5249),
    ("Hyderabad", "Sindh", 25.3960, 68.3578),
    ("Sukkur", "Sindh", 27.7052, 68.8574),
    ("Peshawar", "Khyber Pakhtunkhwa", 34.0151, 71.5249),
    ("Quetta", "Balochistan", 30.1798, 66.9750),
    ("Gwadar", "Balochistan", 25.1216, 62.3254),
    ("Turbat", "Balochistan", 26.0023, 63.0544),
    ("Gilgit", "Gilgit-Baltistan", 35.9208, 74.3080),
    ("Muzaffarabad", "Azad Kashmir", 34.3700, 73.4711),
]


def city_dicts():
    return [
        {"name": n, "admin1": p, "country": "Pakistan", "latitude": la, "longitude": lo,
         "timezone": "Asia/Karachi", "label": f"{n}, {p}"}
        for n, p, la, lo in CITIES
    ]


def find_city(name):
    for c in city_dicts():
        if c["name"].lower() == str(name).lower():
            return c
    return None
