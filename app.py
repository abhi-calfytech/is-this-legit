"""Web UI for Is This Legit?  Run: streamlit run app.py"""
import time

import streamlit as st

from evals import scorecard, show_scorecard, suite_sidebar

import rtp
from agent import STATS, extract, investigate, problem_brief, self_check

st.set_page_config(page_title="Is This Legit? · Research Triangle", page_icon=":shield:", layout="wide")
st.title("Is This Legit?")
st.caption("For Durham, Raleigh, Cary, Chapel Hill and the Research Triangle. Paste a text, email, website, "
           "contractor, landlord, charity or deal. We check it against the live web and official NC and local "
           "sources, then fact-check our own answer. We never open the link you paste.")
suite_sidebar(st)

place = st.selectbox("Where are you in the Triangle?", list(rtp.PLACES), format_func=rtp.label,
                     index=list(rtp.PLACES).index(rtp.DEFAULT_PLACE))
city = rtp.label(place)
if st.session_state.get("brief_place") != place:  # new town: its brief is built (or loaded) on request
    st.session_state.pop("brief", None)
    st.session_state["brief_place"] = place

if st.button("Show the problem"):
    with st.spinner("Pulling current fraud statistics for the Triangle..."):
        st.session_state["brief"] = problem_brief(place)
brief = st.session_state.get("brief")
if brief:
    st.subheader(f"The problem in {place}")
    st.write(brief.get("problem", brief.get("raw", "")))
    stats = brief.get("stats", [])
    for col, s in zip(st.columns(max(1, min(4, len(stats)))), stats):
        col.metric(s.get("year", ""), s.get("stat", ""))
        col.caption(s.get("source_url", ""))
    st.info(f"**Impact:** {brief.get('people_impacted')}\n\n**Why it matters:** {brief.get('why_it_matters')}"
            f"\n\n**Our solution:** {brief.get('solution')}")

st.divider()
item = st.text_area("What do you want checked?", height=140,
                    placeholder="NCDOT: You have an unpaid toll of $4.15. Pay today to avoid a $50 fee: ncquickpass-pay.com")
if st.button("Check it", type="primary") and item:
    STATS.update(searches=0, extracts=0, claude_calls=0)
    t0 = time.time()
    with st.status("Working...", expanded=True) as status:
        st.write("Pulling out every claim, link, phone number and name...")
        facts = extract(item, city)
        st.write(f"Checking: {', '.join(facts.get('claims', [])[:4])}")
        st.write("Searching scam reports, official warnings and license records...")
        result = investigate(item, facts, city)
        st.write("Fact-checking our own findings...")
        check = self_check(st.session_state.get("brief") or {}, result)
        status.update(label=check["score"], state="complete")

    show_scorecard(st, scorecard({"brief": st.session_state.get("brief") or {}, "draft": result, "check": check}, time.time() - t0, dict(STATS)))

    final = check.get("final") or {}
    verdict = final.get("verdict", result.get("verdict", ""))
    line = f"**{verdict}** ({final.get('confidence', result.get('confidence', ''))} confidence). " \
           f"{final.get('one_line', result.get('one_line', ''))}"
    {"Likely scam": st.error, "Looks legitimate": st.success}.get(verdict, st.warning)(line)

    left, right = st.columns(2)
    with left:
        st.markdown("**Red flags**")
        for r in result.get("red_flags", []):
            st.write(f"- {r}")
        st.markdown("**What to do**")
        for i, s in enumerate(result.get("what_to_do", []), 1):
            st.write(f"{i}. {s}")
        if result.get("official_contact"):
            st.write(f"Real organization: {result['official_contact']}")
    with right:
        st.markdown("**What we found (checked against the source)**")
        for f in check["findings"]:
            st.write(f"- {f.get('finding')} · {f.get('verdict')}")
            st.caption(f.get("source_url"))
    with st.expander(f"Self-check: {check['score']}, {len(check['dropped'])} dropped"):
        for s in check["stats"]:
            st.write(f"Stat · {s.get('verdict')}: {s.get('stat')} ({s.get('reason')})")
        for d in check["dropped"]:
            st.write(f"Dropped · {d.get('finding')}: {d.get('reason')}")
    with st.expander("Draft before self-check"):
        st.json(result)
