import json, os, queue, threading
from datetime import datetime, timedelta, timezone
from html import escape
import pandas as pd
import streamlit as st
from logic import parse_query, confidence, effective_price, num
from tinyfish import RETAILERS, run_agent

st.set_page_config(page_title="DealLens", page_icon="🔍", layout="wide")

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@600;800&family=Manrope:wght@400;600;700&display=swap');
.stApp{background:#f4f5fb;color:#141a3a;}
[data-testid="stHeader"]{background:transparent;}
.block-container{max-width:1160px;padding:2.5rem 1.5rem 4rem;}
.stApp p,.stApp label,.stApp input,.stApp button{font-family:'Manrope',sans-serif;}
.stApp h2,.stApp h3{font-family:'Sora',sans-serif;color:#141a3a;}
.hero{background:#141a3a;border-radius:24px;padding:3rem 2rem;text-align:center;margin-bottom:1.5rem;}
.brand{font-family:'Sora',sans-serif;font-size:clamp(2.8rem,7vw,4.8rem);font-weight:800;color:#ffffff;line-height:1.1;}
.tagline{font-family:'Sora',sans-serif;font-size:1.5rem;font-weight:600;color:#c8f560;margin-top:.6rem;}
.sub{color:#d5d9f2;font-size:1.05rem;margin-top:.9rem;}
.pills{display:flex;gap:.6rem;justify-content:center;flex-wrap:wrap;margin-top:1.4rem;}
.pills span{color:#ffffff;border:1px solid #5b6396;border-radius:99px;padding:.35rem 1rem;font-weight:600;}
[class*="st-key-card"],[class*="st-key-best"]{background:#ffffff;border:1px solid #d9dcef;border-radius:20px;
  padding:1.4rem;box-shadow:0 10px 30px #141a3a14;}
[class*="st-key-best"]{border:3px solid #15803d;background:#f0fdf4;}
.stApp label p{font-weight:700;color:#141a3a;}
[data-baseweb="input"],[data-baseweb="select"]>div{border:1.5px solid #aab0d0 !important;border-radius:12px !important;background:#fff !important;}
.stButton button{width:100%;border-radius:12px;font-weight:700;}
.stButton button[kind="primary"]{background:#4338ca;border:0;min-height:3.3rem;}
.stButton button[kind="primary"] p{color:#ffffff;font-size:1.15rem;font-weight:700;}
.stButton button[kind="primary"]:hover{background:#312e81;}
.shop{font-family:'Sora',sans-serif;font-size:1.15rem;font-weight:800;color:#141a3a;}
.price{font-family:'Sora',sans-serif;font-size:2rem;font-weight:800;color:#141a3a;margin:.5rem 0 0;}
.muted{color:#4b5275;font-size:.95rem;margin-bottom:.5rem;}
.win{display:inline-block;background:#15803d;color:#fff;border-radius:99px;padding:.15rem .8rem;font-size:.85rem;font-weight:700;}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1rem;margin-top:1.5rem;}
.steps div{background:#fff;border:1px solid #d9dcef;border-radius:18px;padding:1.3rem;color:#4b5275;}
.steps b{display:block;font-family:'Sora',sans-serif;color:#141a3a;font-size:1.1rem;margin-bottom:.4rem;}
</style>
<div class="hero"><div class="brand">DealLens</div>
<div class="tagline">Look past the sticker price.</div>
<div class="sub">Compare the price you would really pay, with bank offers included.</div>
<div class="pills"><span>Amazon</span><span>Flipkart</span><span>Croma</span><span>Reliance Digital</span></div></div>""",
            unsafe_allow_html=True)

with st.container(key="card_search"):
    query = st.text_input("Which phone or laptop?", placeholder="Samsung Galaxy S24 8GB 256GB Black")
    spec = parse_query(query)
    if query:
        st.caption("Check these details and fix anything wrong.")
        for col, field in zip(st.columns(5), spec):
            label = "RAM" if field == "ram" else field.title()
            spec[field] = col.text_input(label, spec[field], key=f"{field}-{query}").strip()
    a, b, c = st.columns([2, 1, 2])
    key = a.text_input("TinyFish API key", os.getenv("TINYFISH_API_KEY", ""), type="password")
    pincode = b.text_input("Pincode", "632014", max_chars=6)
    banks = c.multiselect("Your bank cards", ["HDFC", "ICICI", "SBI", "Axis", "Kotak", "HSBC", "IDFC"],
                          placeholder="All banks")
    go = st.button("Compare prices", type="primary")
my_banks = [x.lower() for x in banks]

if go:
    if not key or not query or not pincode or not all(spec.values()):
        st.error("Fill in the gadget, all five details, your API key and pincode.")
        st.stop()
    events = queue.Queue()
    for name in RETAILERS:
        threading.Thread(target=run_agent, args=(key, name, spec, pincode, events), daemon=True).start()
    total = len(RETAILERS)
    bar = st.progress(0, "Checking the shops. This can take a few minutes.")
    boxes, live, results = {}, {}, {}
    for col, name in zip(st.columns(total), RETAILERS):
        boxes[name] = col.empty()
        boxes[name].info(f"**{name}**\n\nStarting")
    while len(results) < total:
        kind, name, value = events.get()
        if kind == "live":
            live[name] = value
        elif kind == "step":
            link = f"\n\n[Watch live]({live[name]})" if name in live else ""
            boxes[name].info(f"**{name}**\n\n{value}{link}")
        else:
            now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
            value["retrieved_at"] = now.strftime("%d %b %Y, %I:%M %p IST")
            results[name] = value
            boxes[name].success(f"**{name}**\n\nFinished")
            bar.progress(len(results) / total, f"{len(results)} of {total} shops checked")
    st.session_state.saved = {"spec": spec, "pincode": pincode, "banks": my_banks, "results": results}

saved = st.session_state.get("saved")
if not saved:
    st.markdown("""<div class="steps">
<div><b>1. Name your gadget</b>Add the RAM, storage and colour so we match the right one.</div>
<div><b>2. We check the shops</b>Agents open each page, set your pincode and read the offers.</div>
<div><b>3. See what you pay</b>Get the best deal, with links and proof for each price.</div></div>""",
                unsafe_allow_html=True)
    st.stop()

rows, good = [], {}
for name, d in saved["results"].items():
    row = {"Retailer": name, "Status": d.get("status"), "Retrieved": d["retrieved_at"]}
    price = num(d.get("selling_price"))
    if d.get("status") == "OK" and price:
        score, why = confidence(saved["spec"], d)
        final, saving, offer, notes = effective_price(price, d.get("offers"), saved["banks"])
        d["computed"] = {"confidence": score, "match_issues": why, "effective_price": final,
                         "instant_saving": saving, "offer_used": offer, "assumptions": notes}
        row.update({"Listed ₹": price, "MRP ₹": num(d.get("mrp")), "Effective ₹": final,
                    "Seller": d.get("seller"), "In stock": d.get("in_stock"),
                    "Delivery": d.get("delivery_estimate"), "Match": f"{score:.0%}",
                    "Flag": "; ".join(why)})
        if score >= 0.8 and d.get("in_stock") is True:
            good[name] = final
    else:
        row["Flag"] = d.get("error", "")
    rows.append(row)

best = min(good, key=good.get) if good else None
st.subheader("Your results")
st.caption(f"For pincode {saved['pincode']}. Prices change, so confirm on the shop page.")
if not best:
    st.warning("No in-stock exact match was confirmed, so there is no recommendation.")
elif not saved["results"][best].get("pincode_applied"):
    st.warning(f"The pincode was not confirmed on {best}'s page.")

items = list(saved["results"].items())
for i, (col, (name, d)) in enumerate(zip(st.columns(len(items)), items)):
    with col.container(key=f"{'best' if name == best else 'card'}_{i}"):
        c = d.get("computed")
        head = f'<div class="shop">{escape(name)}</div>'
        if name == best:
            head += '<span class="win">Best deal</span>'
        if c:
            head += (f'<div class="price">₹{c["effective_price"]:,}</div>'
                     f'<div class="muted">Listed ₹{num(d["selling_price"]):,.0f}<br>'
                     f'Bank saving ₹{c["instant_saving"]:,}<br>'
                     f'Seller: {escape(str(d.get("seller") or "not shown"))}<br>'
                     f'Delivery: {escape(str(d.get("delivery_estimate") or "not shown"))}</div>')
        st.markdown(head, unsafe_allow_html=True)
        if not c:
            st.error({"BLOCKED": "The shop blocked the check.",
                      "NO_EXACT_MATCH": "Exact variant not found."}.get(d.get("status"), "Check failed."))
        else:
            if d.get("in_stock") is not True:
                st.error("Stock not confirmed")
            if c["match_issues"]:
                st.warning("; ".join(c["match_issues"]))
        if str(d.get("url", "")).startswith("http"):
            st.link_button("Open shop page", d["url"])
        with st.expander("Offers and proof"):
            st.caption(f"Retrieved {d['retrieved_at']}")
            for o in d.get("offers") or []:
                st.text(f"• {o.get('raw_text')}")
            st.json(d, expanded=False)

table = pd.DataFrame(rows)
st.subheader("Side by side")
st.dataframe(table, hide_index=True)
left, right = st.columns(2)
left.download_button("Download table (CSV)", table.to_csv(index=False), "prices.csv")
right.download_button("Download proof (JSON)", json.dumps(saved, indent=2, ensure_ascii=False), "audit.json")
