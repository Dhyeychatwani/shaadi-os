import json
import re

ALIASES = {
    "ceremony photo": "photo_pheras", "pheras photo": "photo_pheras",
    "baraat": "baraat", "barat": "baraat", "band": "baraat", "dhol": "baraat",
    "photographer": "photo_baraat", "photography": "photo_baraat", "photo": "photo_baraat",
    "milni": "milni", "welcome": "milni",
    "jaimala": "jaimala", "jaimaala": "jaimala", "varmala": "jaimala",
    "dinner": "dinner", "caterer": "dinner", "catering": "dinner",
    "khana": "dinner", "food": "dinner",
    "dj": "dj_set", "dance": "dj_set", "music": "dj_set",
    "pheras": "pheras", "phera": "pheras", "pandit": "pheras", "muhurat": "pheras",
    "vidaai": "vidaai", "vidai": "vidaai",
    "cleanup": "cleanup", "decorator": "decor", "decor": "decor", "sound": "sound",
}

SPLIT = re.compile(r"\.(?!\d)|[;\n,]|\b(?:but|lekin|par|and|aur|toh)\b", re.I)
LESS = re.compile(r"\b(shorter|less|kam|reduce|cut|trim|shrink)\b")
EXTRA = re.compile(r"\b(extra|more|longer|zyada|ziada|additional|chahiye|chahie|increase|extend)\b")
EARLY = re.compile(r"\b(early|earlier|jaldi|pehle|advance|prepone|preponed)\b")
LATE = re.compile(r"\b(late|delay|delayed|der|deri|postpone|postponed|pushed|push)\b")
DEADLINE = re.compile(r"\b(by|tak|before|till|until|finish|khatam|end)\b")

MODEL = "apac.amazon.nova-micro-v1:0"


def _minutes(c):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|ghante|ghanta)\b", c)
    if m:
        return round(float(m.group(1)) * 60)
    m = re.search(r"(\d+)\s*(?:minutes?|mins?|m)\b", c)
    if m:
        return int(m.group(1))
    if re.search(r"half an hour|aadha ghanta|adha ghanta", c):
        return 30
    if re.search(r"\b(?:an|ek) (?:hour|ghanta)\b", c):
        return 60
    return None


def _clock(c):
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", c)
    if m:
        h, mi, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
        if ap == "pm" and h < 12:
            h += 12
        if ap == "am" and h == 12:
            h = 0
        return f"{h:02d}:{mi:02d}"
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", c)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    return None


def validate(changes, ids):
    out = []
    if not isinstance(changes, list):
        return out
    for c in changes:
        if not isinstance(c, dict) or c.get("event") not in ids:
            continue
        clean = {"event": c["event"]}
        for k in ("delay_min", "extra_min"):
            if c.get(k) is not None:
                try:
                    v = int(c[k])
                except (TypeError, ValueError):
                    continue
                if abs(v) <= 720:
                    clean[k] = v
        d = c.get("deadline_end")
        if isinstance(d, str) and re.fullmatch(r"\d{1,2}:\d{2}", d):
            clean["deadline_end"] = d
        if len(clean) > 1:
            out.append(clean)
    return out


def keyword_parse(text, events):
    ids = {e["id"] for e in events}
    aliases = sorted(((a, i) for a, i in ALIASES.items() if i in ids),
                     key=lambda x: -len(x[0]))
    changes, unmatched = [], []
    for raw in SPLIT.split(text or ""):
        c = raw.strip().lower()
        if not c:
            continue
        ev = next((i for a, i in aliases if re.search(r"\b" + re.escape(a), c)), None)
        clock, mins = _clock(c), _minutes(c)
        ch = None
        if ev:
            if clock and DEADLINE.search(c):
                ch = {"deadline_end": clock}
            elif mins:
                if LESS.search(c):
                    ch = {"extra_min": -mins}
                elif EXTRA.search(c):
                    ch = {"extra_min": mins}
                elif EARLY.search(c):
                    ch = {"delay_min": -mins}
                elif LATE.search(c):
                    ch = {"delay_min": mins}
        if ch:
            changes.append({"event": ev, **ch})
        else:
            unmatched.append(raw.strip())
    return {"changes": validate(changes, ids), "unmatched": unmatched}


def _bedrock(text, events, model_id):
    import boto3
    from botocore.config import Config
    client = boto3.client("bedrock-runtime", region_name="ap-southeast-2",
                          config=Config(read_timeout=10, retries={"max_attempts": 1}))
    listing = "\n".join(f'- {e["id"]}: {e["name"]} (vendor: {e.get("vendor")})' for e in events)
    system = (
        "You convert a wedding planner's message (English or Hinglish) into JSON. "
        "Reply with JSON only, no prose, no markdown. Format: "
        '{"changes":[{"event":"<id>","delay_min":int,"extra_min":int,"deadline_end":"HH:MM"}]}. '
        "Use only the keys that apply. delay_min shifts the start (negative = earlier). "
        "extra_min changes the duration (negative = shorter). deadline_end is a 24h time. "
        "A photographer request means photo_baraat unless the ceremony is named. "
        "Event ids:\n" + listing)
    resp = client.converse(modelId=model_id, system=[{"text": system}],
                           messages=[{"role": "user", "content": [{"text": text}]}],
                           inferenceConfig={"maxTokens": 400, "temperature": 0})
    out = resp["output"]["message"]["content"][0]["text"]
    out = re.sub(r"```(?:json)?", "", out).strip()
    return json.loads(out).get("changes", [])


def parse(text, events, use_bedrock=False, model_id=MODEL):
    ids = {e["id"] for e in events}
    reason = None
    if use_bedrock:
        try:
            ch = validate(_bedrock(text, events, model_id), ids)
            if ch:
                return {"parser": "bedrock", "changes": ch,
                        "unmatched": [], "fallback_reason": None}
            reason = "Bedrock returned no usable changes"
        except Exception as e:
            reason = f"{type(e).__name__}: {e}"[:200]
    r = keyword_parse(text, events)
    r["parser"] = "keyword"
    r["fallback_reason"] = reason
    return r
