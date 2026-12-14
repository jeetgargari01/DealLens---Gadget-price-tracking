"""Plain Python rules: query reading, matching, price maths. No AI guessing."""
import re

BAD_WORDS = r"\b(case|cover|protector|tempered|refurbished|renewed|open[- ]box|pre[- ]owned|combo)\b"
SUFFIXES = {"pro", "plus", "ultra", "fe", "max", "mini", "lite"}
COLOURS = ["black", "white", "blue", "green", "silver", "grey", "gray", "gold",
           "violet", "purple", "pink", "red", "yellow", "titanium"]


def norm(text):
    return re.sub(r"\s+", "", str(text or "").lower())


def parse_query(q):
    """'Samsung Galaxy S24 8GB 256GB Black' -> parts. Blank parts are asked for."""
    sizes = re.findall(r"\b\d+\s?(?:GB|TB)\b", q, re.I)
    sizes.sort(key=lambda s: int(re.match(r"\d+", s).group()) * (1024 if "tb" in s.lower() else 1))
    ram = sizes[0] if len(sizes) > 1 else ""
    storage = sizes[-1] if sizes else ""
    colour = next((c for c in COLOURS if re.search(rf"\b{c}\b", q, re.I)), "")
    rest = q
    for part in sizes + [colour, "RAM", "SSD", "storage"]:
        if part:
            rest = re.sub(rf"\b{re.escape(part)}\b", " ", rest, flags=re.I)
    words = re.sub(r"[,()/|+]", " ", rest).split()
    return {"brand": words[0] if words else "", "model": " ".join(words[1:]),
            "ram": ram, "storage": storage, "colour": colour.title()}


def confidence(spec, data):
    """Returns a score from 0 to 1 and the reasons for lost points."""
    title = str(data.get("title") or "").lower()
    title_words = set(re.findall(r"[a-z0-9]+", title))
    model_words = set(re.findall(r"[a-z0-9]+", spec["model"].lower()))
    if re.search(BAD_WORDS, title):
        return 0.0, ["accessory or non-new unit"]
    if not model_words <= title_words:
        return 0.0, ["model name not in title"]
    if (title_words & SUFFIXES) - model_words:
        return 0.0, ["different model suffix"]
    score, why = 1.0, []
    variant = data.get("variant") or {}
    for field, penalty in (("ram", 0.5), ("storage", 0.5), ("colour", 0.25)):
        want = norm(spec[field])
        seen = norm(variant.get(field)) or norm(title)
        if want not in seen:
            score -= penalty
            why.append(f"{field} not confirmed")
    return max(score, 0.0), why


def num(value):
    try:
        return float(re.sub(r"[^\d.]", "", str(value)))
    except ValueError:
        return None


def effective_price(price, offers, my_banks):
    """Subtract only the single largest eligible instant discount."""
    best, used, notes = 0, None, []
    for o in offers or []:
        label = f"{o.get('bank')} {o.get('instrument')}"
        if str(o.get("type")).lower() != "instant" or "emi" in str(o.get("instrument")).lower():
            notes.append(f"{label}: cashback/EMI, shown separately")
            continue
        if my_banks and not any(b in str(o.get("bank")).lower() for b in my_banks):
            notes.append(f"{label}: you don't have this card")
            continue
        minimum, cap = num(o.get("min_order")), num(o.get("cap"))
        amount, percent = num(o.get("amount")), num(o.get("percent"))
        if minimum and price < minimum:
            notes.append(f"{label}: price is below the minimum order")
            continue
        if percent:
            value = price * percent / 100
        elif amount:
            value = amount
        else:
            notes.append(f"{label}: discount value unclear, not applied")
            continue
        if cap:
            value = min(value, cap)
        elif percent:
            notes.append(f"{label}: no cap was shown")
        if minimum is None:
            notes.append(f"{label}: no minimum order was shown, assumed none")
        if value > best:
            best, used = value, o
    return round(price - best), round(best), used, notes
