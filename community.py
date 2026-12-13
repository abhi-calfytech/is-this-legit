"""'Across the Triangle': what people have checked with Is This Legit?, by town.
Only real checks made in this app are shown. We log town, verdict and kind of item,
never the pasted text."""
import datetime as dt
import json
from collections import Counter
from html import escape
from pathlib import Path

import altair as alt
import pydeck as pdk

LOG = Path(__file__).with_name(".cache") / "checks.jsonl"

# Approximate town centres (lat, lon), used only to place map bubbles.
COORDS = {
    "Durham": (35.9940, -78.8986), "Raleigh": (35.7796, -78.6382), "Cary": (35.7915, -78.7811),
    "Chapel Hill": (35.9132, -79.0558), "Carrboro": (35.9101, -79.0753), "Hillsborough": (36.0754, -79.0997),
    "Morrisville": (35.8235, -78.8256), "Apex": (35.7327, -78.8503), "Holly Springs": (35.6513, -78.8336),
    "Wake Forest": (35.9799, -78.5097), "Garner": (35.7113, -78.6142), "Fuquay-Varina": (35.5843, -78.8000),
    "Knightdale": (35.7877, -78.4806), "Research Triangle Park": (35.8992, -78.8636),
    "All of the Triangle": (35.8600, -78.8000),  # checks made without picking a town
}
REGION = "All of the Triangle"
WINDOW_DAYS = 90  # "last 3 months"
VERDICT_ORDER = ["Likely scam", "Suspicious, can't verify", "Looks legitimate"]
# The kinds EXTRACT_SYSTEM may return. item_type comes from Claude reading attacker-written text,
# so only these exact values are ever stored or shown; anything else becomes "other".
KINDS = ("text message", "email", "website", "phone call", "contractor", "landlord/rental", "charity",
         "job offer", "online seller", "investment", "other")


def _clean(row):
    """Allowlist every field that reaches the map, charts or tooltip HTML."""
    kind = str(row.get("item_type") or "").strip().lower()
    return {"ts": str(row.get("ts", ""))[:19],
            "place": row.get("place") if row.get("place") in COORDS else None,
            "verdict": row.get("verdict") if row.get("verdict") in VERDICT_ORDER else "Suspicious, can't verify",
            "item_type": kind if kind in KINDS else "other"}


def log_check(place, verdict, item_type):
    LOG.parent.mkdir(exist_ok=True)
    row = _clean({"ts": dt.datetime.now().isoformat(timespec="seconds"), "place": place, "verdict": verdict,
                  "item_type": item_type})
    with LOG.open("a") as fh:
        fh.write(json.dumps(row) + "\n")


def load_checks():
    if not LOG.exists():
        return []
    rows = []
    for line in LOG.read_text().splitlines():
        try:
            rows.append(_clean(json.loads(line)))  # re-clean on read, in case the file was edited
        except (json.JSONDecodeError, AttributeError):
            continue
    return rows


def _hex_rgb(hex_, a=200):
    h = hex_.lstrip("#")
    return [int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a]


KIND_LABEL = {"text message": "scam texts", "phone call": "scam calls", "email": "scam emails",
              "website": "scam websites", "landlord/rental": "rental scams", "contractor": "contractor scams",
              "charity": "charity scams", "job offer": "job scams", "online seller": "online-seller scams",
              "investment": "investment scams"}


def render(st, P, dark, focus=REGION, kind=None):
    """kind: the type of the scam just checked. When set, show only checks of that same type."""
    since = (dt.datetime.now() - dt.timedelta(days=WINDOW_DAYS)).isoformat(timespec="seconds")
    rows = [r for r in load_checks() if r.get("ts", "") >= since]
    kind = kind if kind in KIND_LABEL else None
    if kind and st.toggle(f"Only {KIND_LABEL[kind]}, like the one you checked", value=True, key="same_kind"):
        rows = [r for r in rows if r.get("item_type") == kind]
    else:
        kind = None
    if focus != REGION:
        rows_here = [r for r in rows if r.get("place") == focus]
    else:
        rows_here = rows
    where = "across the Triangle" if focus == REGION else f"in {focus}"
    what = f"Similar {KIND_LABEL[kind]}" if kind else "Scams"
    st.markdown(f"### :material/map: {what} checked {where}, last 3 months")
    st.caption("Built from real checks made with Is This Legit?: town, verdict and kind of message only, never what "
               "you pasted. Pick a town on the Check tab to zoom in.")
    if not rows_here:
        st.info(f"No checks {where} in the last 3 months yet. Run one on the **Check something** tab.",
                icon=":material/travel_explore:")
        if not rows:
            return

    by_place = {}
    for r in rows:
        if r.get("place") in COORDS:
            by_place.setdefault(r["place"], []).append(r)
    scope = rows_here or rows  # tiles and charts: the selected area, or the whole Triangle if it has none yet
    total = len(scope)
    scams = sum(r.get("verdict") == "Likely scam" for r in scope)
    a, b, c = st.columns(3)
    a.metric("Checks so far", total, border=True)
    b.metric("Came back as likely scams", f"{round(100 * scams / total)}%", f"{scams} of {total}",
             delta_color="off", delta_arrow="off", border=True)
    c.metric("Towns with checks", len(by_place), f"of {len(COORDS) - 1} we cover", delta_color="off", delta_arrow="off", border=True)

    colour = {"Likely scam": P["scam"], "Suspicious, can't verify": P["warn"], "Looks legitimate": P["legit"]}
    points = []
    for place, rs in by_place.items():
        top, _ = Counter(r.get("verdict") for r in rs).most_common(1)[0]
        # Escaped as well as allowlisted: the tooltip template renders HTML.
        kinds = escape(", ".join(f"{k} ({v})" for k, v in Counter(r.get("item_type") for r in rs).most_common(3)))
        lat, lon = COORDS[place]
        points.append({"place": escape(place), "lat": lat, "lon": lon, "n": len(rs), "top": escape(top), "kinds": kinds,
                       "radius": 900 + 650 * len(rs) ** 0.5, "fill": _hex_rgb(colour.get(top, P["ink"]), 170),
                       "line": _hex_rgb("#10151C" if not dark else "#E9E4DA", 230)})

    st.pydeck_chart(pdk.Deck(
        map_style=None,  # Streamlit's own basemap; follows the app's light or dark theme
        initial_view_state=pdk.ViewState(
            latitude=COORDS[focus][0] if focus != REGION else 35.85,
            longitude=COORDS[focus][1] if focus != REGION else -78.82,
            zoom=10.3 if focus != REGION else 9.1, pitch=0),
        layers=[
            pdk.Layer("ScatterplotLayer", points, get_position="[lon, lat]", get_radius="radius",
                      get_fill_color="fill", get_line_color="line", stroked=True, line_width_min_pixels=2,
                      pickable=True),
        ],
        tooltip={"html": "<b>{place}</b><br/>{n} checks · mostly <b>{top}</b><br/>{kinds}",
                 "style": {"fontFamily": "Public Sans, sans-serif", "fontSize": "13px"}},
    ), height=470)
    st.markdown(" ".join(f":{c}-badge[{icon} {v}]" for v, c, icon in [
        ("Likely scam", "red", ":material/gpp_bad:"), ("Suspicious, can't verify", "orange", ":material/help:"),
        ("Looks legitimate", "green", ":material/verified_user:")]) +
        "  \n<span class='small-muted'>Bubble size = number of checks; colour = the most common verdict there.</span>",
        unsafe_allow_html=True)

    left, right = st.columns(2, gap="large")
    axis = {"labelColor": P["muted"], "titleColor": P["muted"], "gridColor": "#2C3848" if dark else "#E2DBCD",
            "domain": False, "ticks": False, "labelFont": "Public Sans", "titleFont": "Public Sans"}
    with left:
        st.markdown("##### What people checked")
        kinds = Counter(r.get("item_type", "other") for r in scope)
        data = [{"Kind": k.capitalize(), "Checks": v} for k, v in kinds.most_common()]
        chart = alt.Chart(alt.Data(values=data)).mark_bar(cornerRadiusEnd=4, height=18, color=P["ink"]).encode(
            x=alt.X("Checks:Q", axis=alt.Axis(tickMinStep=1, **axis), title="Checks"),
            y=alt.Y("Kind:N", sort="-x", title=None, axis=alt.Axis(**axis)),
            tooltip=["Kind:N", "Checks:Q"])
        st.altair_chart(chart.properties(height=max(90, 34 * len(data))).configure_view(stroke=None),
                        width="stretch")
    with right:
        st.markdown("##### What we found")
        counts = Counter(r.get("verdict") for r in scope)
        data = [{"Verdict": v, "Checks": counts.get(v, 0)} for v in VERDICT_ORDER]
        chart = alt.Chart(alt.Data(values=data)).mark_bar(cornerRadiusEnd=4, height=18).encode(
            x=alt.X("Checks:Q", axis=alt.Axis(tickMinStep=1, **axis), title="Checks"),
            y=alt.Y("Verdict:N", sort=VERDICT_ORDER, title=None, axis=alt.Axis(**axis)),
            color=alt.Color("Verdict:N", scale=alt.Scale(domain=VERDICT_ORDER,
                                                        range=[colour[v] for v in VERDICT_ORDER]), legend=None),
            tooltip=["Verdict:N", "Checks:Q"])
        st.altair_chart(chart.properties(height=120).configure_view(stroke=None), width="stretch")

    with st.expander(":material/table: See the data"):
        st.dataframe([{"Town": p, "Checks": len(rs),
                       "Likely scam": sum(r.get("verdict") == "Likely scam" for r in rs),
                       "Most common kind": Counter(r.get("item_type") for r in rs).most_common(1)[0][0]}
                      for p, rs in sorted(by_place.items(), key=lambda kv: -len(kv[1]))],
                     hide_index=True, width="stretch")
