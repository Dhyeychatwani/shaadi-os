import random

from sample_data import FIRST, build_wedding
from wedding import WEDDING_PK, _all_items, _resp, table

SURNAMES = ["Sharma", "Verma", "Gupta", "Khanna", "Mehta", "Iyer", "Reddy", "Bose",
            "Kapoor", "Singh", "Patel", "Joshi", "Nair", "Menon", "Chopra", "Agarwal",
            "Banerjee", "Desai", "Fernandes", "Ghosh", "Hegde", "Jain", "Kulkarni", "Lal",
            "Mishra", "Naidu", "Oberoi", "Pandey", "Rao", "Saxena", "Tiwari", "Uppal",
            "Vaidya", "Wadhwa", "Yadav", "Zaveri", "Bhatt", "Chawla", "Dutta", "Eswaran"]
WHEEL_GROUPS = {0, 9, 18, 27, 36, 45}


def build_large(n_guests=400, n_tables=52, seed=11):
    rng = random.Random(seed)
    base = [it for it in build_wedding()
            if it["sk"].split("#")[0] not in ("GUEST", "TABLE")]
    guests, n, k = [], 0, 0
    while n < n_guests:
        fam = SURNAMES[k % len(SURNAMES)]
        group = fam if k < len(SURNAMES) else f"{fam}-{k // len(SURNAMES) + 1}"
        size = min(rng.randint(3, 8), n_guests - n)
        for i in range(size):
            n += 1
            age = 74 if (i == 0 and k % 3 == 0) else 25 + (n * 7) % 30
            wheel = i == 1 and k in WHEEL_GROUPS
            if wheel:
                age = 60
            guests.append({
                "sk": f"GUEST#g{n:02d}", "id": f"g{n:02d}",
                "name": f"{FIRST[n % len(FIRST)]} {fam}",
                "group": group, "side": "groom" if k % 2 == 0 else "bride",
                "age": age, "wheelchair": wheel, "needs_warm": age >= 70,
            })
        k += 1
    tables = [{"sk": f"TABLE#t{i:02d}", "id": f"t{i:02d}", "name": f"Table {i}",
               "capacity": 8, "accessible": i <= 4, "draft_free": 5 <= i <= 10}
              for i in range(1, n_tables + 1)]
    return base + guests + tables


def large_handler(event, context):
    old = _all_items()
    with table.batch_writer() as b:
        for i in old:
            b.delete_item(Key={"pk": i["pk"], "sk": i["sk"]})
    items = build_large()
    with table.batch_writer() as batch:
        for it in items:
            batch.put_item(Item={"pk": WEDDING_PK, **it})
    return _resp(200, {"seeded": len(items), "guests": 400, "tables": 52})
