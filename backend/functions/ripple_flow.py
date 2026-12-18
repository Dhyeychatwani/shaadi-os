def event_updates(option, changes):
    dl = {c["event"]: c["deadline_end"] for c in changes if c.get("deadline_end")}
    ups = []
    for r in option["schedule"]:
        u = {"id": r["id"], "start": r["start"],
             "duration_min": r["end_min"] - r["start_min"]}
        if r["id"] in dl:
            u["deadline_end"] = dl[r["id"]]
        ups.append(u)
    return ups


def vendor_lines(changed, vendor):
    return [f"{c['name']}: {c['old_start']}-{c['old_end']} -> {c['start']}-{c['end']}"
            for c in changed if c.get("vendor") == vendor]


def vendor_message(vendor_name, changed, vendor, link):
    lines = "\n".join("- " + x for x in vendor_lines(changed, vendor))
    return (f"Hello {vendor_name},\n\n"
            f"The wedding schedule has changed. Your updated timings:\n{lines}\n\n"
            f"Please confirm you can make this: {link}\n\n- Shaadi OS")
