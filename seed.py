"""Fictional sample data for the demo.

Dates are always relative to the demo day, so the demo has visits no matter
when it is opened. All names and details are made up.
"""
from datetime import date, timedelta

AREAS = ["Kallio", "Pasila", "Munkkiniemi", "Tapiola", "Leppävaara", "Tikkurila"]

# Fictional travel times in minutes (symmetric).
_TRAVEL = {
    ("Kallio", "Pasila"): 12, ("Kallio", "Munkkiniemi"): 22, ("Kallio", "Tapiola"): 30,
    ("Kallio", "Leppävaara"): 30, ("Kallio", "Tikkurila"): 28,
    ("Pasila", "Munkkiniemi"): 15, ("Pasila", "Tapiola"): 25, ("Pasila", "Leppävaara"): 20,
    ("Pasila", "Tikkurila"): 22,
    ("Munkkiniemi", "Tapiola"): 15, ("Munkkiniemi", "Leppävaara"): 18, ("Munkkiniemi", "Tikkurila"): 35,
    ("Tapiola", "Leppävaara"): 15, ("Tapiola", "Tikkurila"): 40,
    ("Leppävaara", "Tikkurila"): 35,
}
SAME_AREA_MINUTES = 10

# (id, name, area, max_minutes_per_day, no_pet_homes, skills, languages)
CLEANERS = [
    (1, "Sara K.",  "Kallio",      480, 0, ["home_cleaning", "window_cleaning"],   ["fi", "en"]),
    (2, "Leena M.", "Pasila",      480, 0, ["home_cleaning"],                      ["fi"]),
    (3, "Aino R.",  "Kallio",      420, 0, ["home_cleaning", "move_out_cleaning"], ["fi", "ru"]),
    (4, "Mikko T.", "Munkkiniemi", 480, 0, ["home_cleaning", "move_out_cleaning"], ["fi", "en"]),
    (5, "Noora P.", "Tapiola",     480, 1, ["home_cleaning", "window_cleaning"],   ["fi", "sv"]),
    (6, "Jari H.",  "Leppävaara",  360, 0, ["home_cleaning"],                      ["fi", "ar"]),
]

# (id, name, area, pets, language, access, regular_cleaner_id)
CUSTOMERS = [
    (1, "Mäkinen",  "Kallio",      "none", "fi", "door_code",                1),
    (2, "Nieminen", "Pasila",      "none", "fi", "key_with_regular_cleaner", 1),
    (3, "Lindholm", "Tapiola",     "cat",  "sv", "customer_home",            1),
    (4, "Korhonen", "Munkkiniemi", "dog",  "fi", "door_code",                2),
    (5, "Salo",     "Leppävaara",  "none", "en", "customer_home",            None),
    (6, "Heikkilä", "Pasila",      "none", "fi", "key_at_office",            3),
    (7, "Laine",    "Kallio",      "cat",  "fi", "door_code",                3),
    (8, "Rantanen", "Leppävaara",  "none", "fi", "door_code",                6),
]

# Customer Mäkinen has asked that Mikko is not sent to them.
CUSTOMER_BLOCKS = [(1, 4)]


def demo_day(today: date) -> date:
    """Weekdays are used as is; a weekend moves to the next Monday."""
    if today.weekday() >= 5:
        return today + timedelta(days=7 - today.weekday())
    return today


def _visits(day: date):
    d = day.isoformat()
    # (customer_id, cleaner_id, date, start_time, duration_min, service, status)
    today = [
        (1, 1, d, "08:00", 180, "home_cleaning", "planned"),
        (2, 1, d, "12:00", 150, "home_cleaning", "planned"),
        (3, 1, d, "15:00", 105, "window_cleaning", "planned"),  # Sara's day: 7 h 52 min with travel
        (4, 2, d, "13:00", 150, "home_cleaning", "planned"),
        (5, None, d, "10:00", 180, "move_out_cleaning", "planned"),  # new customer, not assigned
        (6, 3, d, "08:00", 210, "home_cleaning", "planned"),
        (7, 3, d, "15:00", 120, "home_cleaning", "planned"),
        (8, 6, d, "08:00", 180, "home_cleaning", "planned"),
    ]
    history = [
        (1, 2, (day - timedelta(weeks=w)).isoformat(), "08:00", 180, "home_cleaning", "done")
        for w in (1, 2, 3)
    ]
    history.append((2, 6, (day - timedelta(weeks=2)).isoformat(), "12:00", 150, "home_cleaning", "done"))
    history.append((3, 1, (day - timedelta(weeks=4)).isoformat(), "15:00", 105, "window_cleaning", "done"))
    return today + history


def seed(con, today: date) -> date:
    day = demo_day(today)
    for area in AREAS:
        con.execute("INSERT INTO area_travel VALUES (?, ?, ?)", (area, area, SAME_AREA_MINUTES))
    for (a, b), minutes in _TRAVEL.items():
        con.execute("INSERT INTO area_travel VALUES (?, ?, ?)", (a, b, minutes))
        con.execute("INSERT INTO area_travel VALUES (?, ?, ?)", (b, a, minutes))
    for cid, name, area, max_min, no_pets, skills, languages in CLEANERS:
        con.execute("INSERT INTO cleaners VALUES (?, ?, ?, ?, ?)", (cid, name, area, max_min, no_pets))
        con.executemany("INSERT INTO cleaner_skills VALUES (?, ?)", [(cid, s) for s in skills])
        con.executemany("INSERT INTO cleaner_languages VALUES (?, ?)", [(cid, lang) for lang in languages])
    con.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?)", CUSTOMERS)
    con.executemany("INSERT INTO customer_blocks VALUES (?, ?)", CUSTOMER_BLOCKS)
    con.executemany(
        "INSERT INTO visits (customer_id, cleaner_id, date, start_time, duration_min, service, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        _visits(day),
    )
    con.commit()
    return day
