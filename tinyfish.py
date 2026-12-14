
"""All calls to TinyFish live here."""
import json
from urllib.parse import urlparse
import requests

RETAILERS = {
    "Amazon": "amazon.in",
    "Flipkart": "flipkart.com",
    "Croma": "croma.com",
    "Reliance Digital": "reliancedigital.in",
}

PROMPT = """You are checking one product on {retailer}.
TARGET: {brand} {model}, RAM {ram}, storage {storage}, colour {colour}, NEW condition.
DELIVERY PINCODE: {pincode}

STEPS
1. Close any login or cookie popups.
2. If this is not the target's product page, search "{brand} {model} {storage}".
3. Reject accessories, cases, renewed/refurbished/open-box units, bundles and any different
   model, RAM, storage or colour. Suffixes (Pro, Plus, Ultra, FE) must match exactly.
4. Select the target variant and enter the pincode.
5. Record selling price, MRP, shown discount, seller, stock status, delivery estimate.
6. Open every bank offer panel, "View all" link or modal. Record each offer separately.

RULES
- Do not log in, add to cart or buy.
- Never guess. Use null for anything not visible.
- Do not calculate an effective price.
- Copy exact on-screen text as evidence.
- status is "OK", "NO_EXACT_MATCH", or "BLOCKED" (CAPTCHA or block page).

Return only JSON shaped like this (values show the format only, do not copy them):
{{"status":"OK","url":"https://...","title":"full title",
"variant":{{"ram":"8 GB","storage":"256 GB","colour":"Black"}},
"selling_price":54999,"selling_price_text":"exact text","mrp":59999,"mrp_text":"exact text",
"discount_percent":8,"seller":"name","in_stock":true,"delivery_estimate":"text",
"pincode_applied":true,
"offers":[{{"bank":"name","instrument":"credit card","type":"instant | cashback | emi",
"amount":3000,"percent":null,"cap":null,"min_order":40000,"validity":null,
"terms_url":null,"raw_text":"exact offer text"}}]}}
"""


def find_url(key, retailer, spec):
    """Free Search API: find a likely product page. Falls back to the home page."""
    domain = RETAILERS[retailer]
    query = " ".join(spec[k] for k in ("brand", "model", "ram", "storage", "colour"))
    try:
        r = requests.get("https://api.search.tinyfish.ai",
                         headers={"X-API-Key": key},
                         params={"query": f"{query} price {domain}", "location": "IN", "language": "en"},
                         timeout=30)
        r.raise_for_status()
        for item in r.json().get("results", []):
            host = urlparse(item.get("url", "")).netloc
            if host == domain or host.endswith("." + domain):
                return item["url"]
    except (requests.RequestException, ValueError):
        pass
    return f"https://www.{domain}"


def parse_result(raw):
    """The agent may return a dict, or JSON inside a string."""
    if isinstance(raw, dict) and "status" in raw:
        return raw
    text = raw if isinstance(raw, str) else json.dumps(raw or {})
    if isinstance(raw, dict) and isinstance(raw.get("result"), str):
        text = raw["result"]
    try:
        return json.loads(text[text.index("{"): text.rindex("}") + 1])
    except ValueError:
        return {"status": "ERROR", "error": "Could not read the agent's answer"}


def run_agent(key, retailer, spec, pincode, events):
    """Runs one agent and puts progress into the `events` queue."""
    out = {"status": "ERROR", "error": "No result returned"}
    run_id = None
    try:
        body = {
            "url": find_url(key, retailer, spec),
            "goal": PROMPT.format(retailer=retailer, pincode=pincode, **spec),
            "browser_profile": "stealth",
            "proxy_config": {"enabled": True, "country_code": "IN"},
            "agent_config": {"max_duration_seconds": 300},
        }
        with requests.post("https://agent.tinyfish.ai/v1/automation/run-sse",
                           headers={"X-API-Key": key}, json=body,
                           stream=True, timeout=(30, 120)) as r:
            r.raise_for_status()
            for line in r.iter_lines(decode_unicode=False):
                if not line.startswith(b"data: "):
                    continue
                ev = json.loads(line[6:].decode("utf-8"))
                run_id = ev.get("run_id", run_id)
                if ev["type"] == "STREAMING_URL":
                    events.put(("live", retailer, ev["streaming_url"]))
                elif ev["type"] == "PROGRESS":
                    events.put(("step", retailer, ev.get("purpose", "")))
                elif ev["type"] == "COMPLETE":
                    if ev.get("status") == "COMPLETED":
                        out = parse_result(ev.get("result"))
                    else:
                        out = {"status": "ERROR", "error": str(ev.get("error"))}
                    break
    except Exception as e:  # one failed shop must not stop the others
        out = {"status": "ERROR", "error": str(e)}
    out.update(retailer=retailer, run_id=run_id)
    events.put(("done", retailer, out))
