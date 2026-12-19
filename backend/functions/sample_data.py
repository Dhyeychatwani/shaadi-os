FIRST = ["Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Meera", "Arjun", "Kavya",
         "Rahul", "Neha", "Siddharth", "Isha", "Karan", "Pooja", "Aditya", "Sneha",
         "Nikhil", "Riya", "Varun", "Divya"]

FAMILIES = [
    ("Sharma", "groom", 7), ("Verma", "groom", 6), ("Gupta", "groom", 6), ("Khanna", "groom", 5),
    ("Mehta", "bride", 7), ("Iyer", "bride", 6), ("Reddy", "bride", 6), ("Bose", "bride", 5),
    ("Friends-Groom", "groom", 6), ("Friends-Bride", "bride", 6),
    ("Colleagues", "groom", 6), ("Kapoor", "bride", 5),
]
SURNAME = {"Friends-Groom": "Batra", "Friends-Bride": "Nair", "Colleagues": "Pillai"}
ELDER = {"Sharma", "Mehta", "Iyer", "Verma"}
KIDS = {"Gupta", "Reddy"}
WHEELCHAIR = {("Sharma", 0), ("Mehta", 1)}


def build_guests():
    guests, n = [], 0
    for fam, side, size in FAMILIES:
        for i in range(size):
            n += 1
            if fam in ELDER and i == 0:
                age = 75
            elif fam in ELDER and i == 1:
                age = 72
            elif fam in KIDS and i == size - 1:
                age = 9
            else:
                age = 28 + (n * 3) % 25
            guests.append({
                "sk": f"GUEST#g{n:02d}", "id": f"g{n:02d}",
                "name": f"{FIRST[n % len(FIRST)]} {SURNAME.get(fam, fam)}",
                "group": fam, "side": side, "age": age,
                "wheelchair": (fam, i) in WHEELCHAIR,
                "needs_warm": age >= 70,
            })
    return guests


def build_tables():
    tables = []
    for i in range(1, 11):
        tables.append({
            "sk": f"TABLE#t{i:02d}", "id": f"t{i:02d}", "name": f"Table {i}",
            "capacity": 8,
            "accessible": i == 1,   # near entrance, wide aisle
            "draft_free": i == 2,   # away from the AC and doors
        })
    return tables


def build_events():
    def ev(id, name, start, dur, vendor, deps, fixed_start=False, flex=0, deadline_end=None, anchor=None):
        return {"sk": f"EVENT#{id}", "id": id, "name": name, "start": start,
                "duration_min": dur, "vendor": vendor, "depends_on": deps,
                "fixed_start": fixed_start, "min_flexible_shrink": flex,
                "deadline_end": deadline_end, "anchor": anchor}
    return [
        ev("decor", "Venue and decor ready", "14:00", 120, "decorator", []),
        ev("sound", "Sound check", "16:30", 30, "dj", ["decor"]),
        ev("baraat", "Baraat arrival", "18:00", 60, "band", []),
        ev("photo_baraat", "Baraat photography", "18:00", 60, "photographer", [], anchor="baraat"),
        ev("milni", "Milni and welcome", "19:00", 30, "venue_mgr", ["baraat"]),
        ev("jaimala", "Jaimala", "19:30", 30, "photographer", ["milni"]),
        ev("dinner", "Dinner service", "19:30", 90, "caterer", ["milni"], flex=20),
        ev("dj_set", "DJ and dance floor", "20:00", 150, "dj", ["sound", "milni"], flex=60, deadline_end="23:00"),
        ev("pheras", "Pheras (muhurat)", "21:30", 90, "pandit", ["jaimala"], fixed_start=True),
        ev("photo_pheras", "Ceremony photography", "21:30", 90, "photographer", [], anchor="pheras"),
        ev("vidaai", "Vidaai", "23:00", 30, "venue_mgr", ["pheras"]),
        ev("cleanup", "Cleanup and handover", "23:30", 60, "decorator", ["vidaai"], deadline_end="00:30"),
    ]


def build_vendors():
    names = {"decorator": "Royal Decor", "dj": "DJ Beats", "band": "Dhol Wale Band",
             "photographer": "Frames Studio", "venue_mgr": "Venue Manager",
             "caterer": "Spice Caterers", "pandit": "Pandit Ji"}
    backup = {"decorator": "Floral Fables", "dj": "Beatbox Events", "band": "Dhol Brothers",
              "photographer": "Lens and Light", "venue_mgr": "Assistant Manager",
              "caterer": "Annapurna Catering", "pandit": "Pandit Sharma"}
    return [{"sk": f"VENDOR#{k}", "id": k, "name": v, "email": "", "backup": backup[k]}
            for k, v in names.items()]


def build_constraints():
    return [
        {"sk": "CONSTRAINT#c1", "id": "c1", "type": "must_not_sit_together",
         "a": "family:Verma", "b": "family:Reddy", "reason": "family dispute"},
        {"sk": "CONSTRAINT#c2", "id": "c2", "type": "must_not_sit_together",
         "a": "guest:g10", "b": "guest:g40", "reason": "personal conflict"},
    ]


def build_wedding():
    return (build_guests() + build_tables() + build_events()
            + build_vendors() + build_constraints())