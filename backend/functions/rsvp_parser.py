import json
import re

NUMS = {"ek": 1, "one": 1, "do": 2, "two": 2, "teen": 3, "three": 3,
        "char": 4, "chaar": 4, "four": 4, "paanch": 5, "panch": 5, "five": 5,
        "chhe": 6, "che": 6, "chah": 6, "six": 6, "saat": 7, "seven": 7,
        "aath": 8, "eight": 8, "nau": 9, "nine": 9, "das": 10, "ten": 10}
NUM = r"(\d+|" + "|".join(sorted(NUMS, key=len, reverse=True)) + r")\b"
WHEEL = r"wheel\s*chairs?"
ELDER = (r"elders?|elderly|seniors?|senior\s+citizens?|buzurg|bujurg|bade\s+log|"
         r"grandparents?|dada|dadi|nana|nani")
COUNT_WORDS = (r"log|logon|guests?|people|persons?|members?|mehmaan|mehman|jan|aadmi")
STOP = {"the", "a", "an", "ek", "ki", "ka", "ke", "new", "ye", "wo", "hamari",
        "meri", "our", "my", "is", "ya", "aur", "and", "one", "another"}


def _n(tok):
    tok = tok.lower()
    return int(tok) if tok.isdigit() else NUMS[tok]


def _family(text):
    for m in re.finditer(r"\b([A-Za-z][A-Za-z'-]+)\s+(?:family|parivar|pariwar)\b", text, re.I):
        if m.group(1).lower() not in STOP:
            return m.group(1).capitalize()
    m = re.search(r"\b(?:family|parivar|pariwar)\s+([A-Z][a-zA-Z]+)", text)
    if m:
        return m.group(1).capitalize()
    for w in re.findall(r"\b[A-Z][a-z]+\b", text):
        if w.lower() not in STOP:
            return w
    return None


def parse_rsvp(text):
    text = " ".join(str(text or "").split())[:300]
    size = None
    m = re.search(NUM + r"\s*(?:" + COUNT_WORDS + r")\b", text, re.I)
    if m:
        size = _n(m.group(1))
    else:
        m = re.search(r"(?:party\s+of|total)\s+" + NUM, text, re.I)
        if m:
            size = _n(m.group(1))

    m = re.search(NUM + r"\s*(?:" + WHEEL + ")", text, re.I)
    if m:
        wheel = _n(m.group(1))
    else:
        wheel = 1 if re.search(WHEEL, text, re.I) else 0

    m = re.search(NUM + r"\s*(?:" + ELDER + r")\b", text, re.I)
    if m:
        elders = _n(m.group(1))
    else:
        words = {w.lower() for w in re.findall(r"\b(?:" + ELDER + r")\b", text, re.I)}
        elders = sum(2 if w.startswith("grandparent") else 1 for w in words)

    family = _family(text)
    missing = [k for k, v in (("family", family), ("size", size)) if not v]
    return {"family": family, "size": size, "wheelchairs": wheel,
            "elders": elders, "missing": missing, "parser": "keyword"}


def parse_handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except ValueError:
        body = {}
    text = str(body.get("text", "")).strip()
    if not text:
        return {"statusCode": 400, "headers": {"Content-Type": "application/json"},
                "body": json.dumps({"error": "Type a sentence first."})}
    return {"statusCode": 200, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(parse_rsvp(text))}
