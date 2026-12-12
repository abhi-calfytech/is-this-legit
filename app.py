"""Web UI for Is This Legit? (Research Triangle).  Run: streamlit run app.py
Flow: pick your town -> paste or pick an example -> verdict -> what to do now -> general advice
-> report it -> already paid? -> share a warning -> check something else."""
import time
from urllib.parse import urlparse

import streamlit as st

import community
import rtp
from agent import STATS, extract, investigate, problem_brief, self_check
from evals import scorecard, show_scorecard, suite_sidebar

st.set_page_config(page_title="Is This Legit? · Research Triangle", page_icon=":material/shield_person:",
                   layout="wide")

# ----------------------------------------------------------------- look and feel
DARK = getattr(st.context.theme, "type", "light") == "dark"
P = {  # verdict colours, tuned per theme for contrast
    "scam": "#FF8A80" if DARK else "#B3261E",
    "warn": "#FFCC80" if DARK else "#8A5300",
    "legit": "#9BE0A8" if DARK else "#1E6B34",
    "ink": "#8DB4EA" if DARK else "#1D4E89",
    "muted": "#A7B0BC" if DARK else "#5A6472",
    "tint": 0.16 if DARK else 0.09,
}


def rgba(hex_, a):
    h = hex_.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


st.html(f"""<style>
.block-container {{ padding-top: 2.2rem; max-width: 1180px; }}
.eyebrow {{ font-size: .78rem; letter-spacing: .16em; text-transform: uppercase; font-weight: 650;
           color: {P['ink']}; margin-bottom: .2rem; }}
.hero-title {{ font-family: "Fraunces", serif; font-weight: 700; font-size: clamp(2.4rem, 5vw, 3.6rem);
              line-height: 1.02; margin: 0 0 .5rem 0; letter-spacing: -.01em; }}
.hero-title em {{ font-style: italic; color: {P['ink']}; }}
.hero-sub {{ font-size: 1.08rem; color: {P['muted']}; max-width: 46rem; margin: 0; }}
.rule {{ height: 3px; border: 0; margin: 1.2rem 0 1.4rem;
        background: repeating-linear-gradient(90deg, {P['ink']} 0 14px, transparent 14px 20px); opacity: .55; }}
.step-num {{ font-family: "Fraunces", serif; font-size: 1.5rem; color: {P['ink']}; font-weight: 700; }}
.small-muted {{ color: {P['muted']}; font-size: .86rem; }}
.src {{ font-size: .85rem; }}
{''.join(f'''
.st-key-verdict-{k} {{ border-left: 7px solid {P[k]}; background: {rgba(P[k], P['tint'])};
  border-radius: .6rem; padding: 1.1rem 1.4rem 1.2rem; animation: rise .45s ease-out both; }}
.st-key-verdict-{k} h2 {{ color: {P[k]}; font-size: 2.3rem; margin: .1rem 0 .3rem; }}
''' for k in ("scam", "warn", "legit"))}
.verdict-meta {{ font-size: .78rem; letter-spacing: .14em; text-transform: uppercase; font-weight: 650;
                color: {P['muted']}; }}
.st-key-results [data-testid="stVerticalBlockBorderWrapper"] {{ animation: rise .5s ease-out both; }}
@keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
</style>""")

# ----------------------------------------------------------------- content
EXAMPLES = {  # label -> (town, text)
    "Toll text": ("Durham", "NCDOT: You have an unpaid toll balance of $4.15. Pay today to avoid a $50 late fee: "
                            "ncquickpass-pay.com"),
    "Power shut-off": ("Cary", "Duke Energy: your power will be disconnected in 30 minutes for a past-due balance. "
                               "Call 1-888-555-0142 now and pay with a prepaid card to keep service on."),
    "Cheap rental": ("Chapel Hill", "2BR near UNC campus, $650/month, all utilities included. I'm overseas so I "
                                    "can't show it. Send the $650 deposit by Zelle today to hold it and I'll mail "
                                    "you the keys."),
    "Boss wants gift cards": ("Raleigh", "Hi it's your CEO, I'm in a meeting. I need you to buy 5 Apple gift "
                                         "cards for a client and text me the codes right away."),
    "Is this site real?": ("Raleigh", "Is the NC Quick Pass website at ncquickpass.com the real toll payment site?"),
}

# General advice (not facts about this item): safe habits, by kind of item.
ADVICE = {
    "default": [
        "Slow down. Real organizations don't need an answer in the next ten minutes.",
        "Contact the organization yourself, using a number or website you already trust, never one in the message.",
        "Never pay with gift cards, crypto, wire transfers or payment apps because someone asked you to.",
        "Don't share passwords, one-time codes, your Social Security number or bank details.",
        "Talk it over with someone you trust before you act. Scammers count on you deciding alone.",
    ],
    "text message": ["Don't tap links in unexpected texts. Type the real website address yourself.",
                     "Don't reply, not even STOP. A reply tells scammers your number is active.",
                     "Forward scam texts to 7726 (SPAM) so your carrier can block them."],
    "email": ["Check the sender's full address, not just the display name.",
              "Don't open unexpected attachments or sign in through an email link."],
    "phone call": ["Hang up and call back on the number printed on your bill or card.",
                   "Caller ID can be faked. A local number or an agency name proves nothing."],
    "contractor": ["Check the contractor's license and get a written estimate before work starts.",
                   "Be wary of large cash deposits or door-to-door offers right after a storm."],
    "landlord/rental": ["See the place in person, or have someone you trust do it, before paying anything.",
                        "Never wire a deposit or pay by payment app for a home you haven't seen."],
    "charity": ["Give through the charity's own website, not a link in a message.",
                "Be wary of pressure to give right now, especially after a disaster."],
    "job offer": ["Real employers don't ask you to pay for training, equipment or a background check.",
                  "Don't deposit a check and send part of the money back."],
    "online seller": ["Pay with a credit card or the marketplace's own checkout, never off-platform.",
                      "Prices far below everyone else's are a warning sign."],
    "investment": ["Guaranteed high returns and pressure to act fast are classic warning signs.",
                   "Check that the person and firm are registered before investing."],
}

REPORT = [  # official places to report (static links to agencies' own sites)
    ("FTC: report fraud", "https://reportfraud.ftc.gov", ":material/campaign:"),
    ("NC Attorney General: consumer complaint", "https://ncdoj.gov", ":material/account_balance:"),
    ("FBI Internet Crime Complaint Center", "https://www.ic3.gov", ":material/local_police:"),
]

RECOVERY = [
    "**Paid by card or bank?** Call the number on the back of your card or on your bank's site now. Ask to stop "
    "or dispute the payment and to replace the card.",
    "**Gave a password?** Change it, plus anywhere you reuse it, and turn on two-step sign-in.",
    "**Gave your Social Security number?** Place a free credit freeze with Equifax, Experian and TransUnion, "
    "and follow the recovery plan at identitytheft.gov.",
    "**Paid with gift cards?** Contact the gift card company right away with the card numbers and receipt.",
    "**Installed an app or gave remote access?** Disconnect from the internet and have the device checked.",
    "Keep screenshots of the message, numbers and receipts. You'll need them when you report it.",
]

VERDICTS = {
    "Likely scam": ("scam", ":material/gpp_bad:"),
    "Suspicious, can't verify": ("warn", ":material/help:"),
    "Looks legitimate": ("legit", ":material/verified_user:"),
}


def host(url):
    h = urlparse(url or "").netloc.lower()
    return h[4:] if h.startswith("www.") else h


def source_line(url):
    if not url:
        return ""
    tag = " · :blue-badge[:material/account_balance: Official]" if rtp.is_official(url) else ""
    return f"<span class='src'>[{host(url)} ↗]({url})</span>{tag}"


CONF = {  # per-finding confidence: icon + word + colour, never colour alone
    "High": ":green-badge[:material/verified: High confidence]",
    "Medium": ":blue-badge[:material/adjust: Medium confidence]",
    "Low": ":orange-badge[:material/error_outline: Low confidence]",
}
CONF_RULE = ("**High:** confirmed word for word on an official page. **Medium:** confirmed on another "
             "page, or partly confirmed on an official one. **Low:** only partly confirmed on a non-official page.")


def finding_confidence(f):
    official, verdict = rtp.is_official(f.get("source_url")), f.get("verdict")
    if verdict == "confirmed" and official:
        return "High"
    if verdict == "confirmed" or (verdict == "partly" and official):
        return "Medium"
    return "Low"


def pct(a, b):
    return f"{round(100 * a / b)}%" if b else "n/a"


def use_example():
    choice = st.session_state.get("example")
    if choice:
        st.session_state["place"], st.session_state["item"] = EXAMPLES[choice]


def reset_check():
    for k in ("item", "example", "outcome"):
        st.session_state.pop(k, None)


# ----------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### :material/shield_person: Is This Legit?")
    st.caption("Built for Durham, Raleigh, Cary, Chapel Hill and the Research Triangle, for Claude Build Day 2026.")
    st.markdown(":material/visibility_off: **We never open the link you paste.** We only search *about* it.")
    st.markdown(":material/fact_check: **Every finding is re-checked** against the page it came from. "
                "Anything unsupported is dropped.")
    st.divider()
    suite_sidebar(st)

# ----------------------------------------------------------------- hero
st.markdown("<div class='eyebrow'>Research Triangle · North Carolina</div>"
            "<h1 class='hero-title'>Is This <em>Legit?</em></h1>"
            "<p class='hero-sub'>Got a text, call, email, listing or offer that feels off? Paste it here. We check it "
            "against official North Carolina and local sources, then tell you in plain words what it is and "
            "exactly what to do.</p><hr class='rule'/>", unsafe_allow_html=True)

tab_check, tab_map = st.tabs([":material/policy: Check something", ":material/map: Across the Triangle"])

with tab_check:
    st.session_state.setdefault("place", rtp.DEFAULT_PLACE)
    left, right = st.columns([1.55, 1], gap="large")

    with left:
        with st.container(border=True):
            place = st.selectbox("Where are you?", list(rtp.PLACES), format_func=rtp.label, key="place")
            st.pills("Try an example", list(EXAMPLES), key="example", on_change=use_example)
            st.text_area("What do you want checked?", key="item", height=150,
                         placeholder="Paste the text, email, website, phone number, contractor or listing here.")
            go = st.button("Check it", type="primary", icon=":material/policy:", width="stretch")

    with right:
        st.markdown("##### How it works")
        for n, (title, body) in enumerate([
            ("We pull it apart", "Every claim, link, phone number, name and pressure tactic."),
            ("We investigate", "Live search of NC agencies, city and county sites, licensing boards, BBB and scam reports."),
            ("We check ourselves", "A second pass re-opens every source and drops anything it can't confirm."),
        ], 1):
            st.markdown(f"<span class='step-num'>{n}</span>&nbsp; **{title}**  \n"
                        f"<span class='small-muted'>{body}</span>", unsafe_allow_html=True)

    city = rtp.label(place)
    if st.session_state.get("brief_place") != place:  # new town: its brief is built (or loaded) on request
        st.session_state.pop("brief", None)
        st.session_state["brief_place"] = place

    # ----------------------------------------------------------------- the local problem
    with st.expander(f":material/insights: The scam problem in {place}", expanded=bool(st.session_state.get("brief"))):
        if st.button("Show the local numbers", icon=":material/query_stats:"):
            with st.spinner(f"Pulling current scam statistics for {place} and North Carolina..."):
                st.session_state["brief"] = problem_brief(place)
        brief = st.session_state.get("brief")
        if brief:
            st.markdown(f"**{brief.get('problem', brief.get('raw', ''))}**")
            stats = brief.get("checked_stats") or brief.get("stats", [])
            stats = sorted(stats, key=lambda s: s.get("verdict") != "confirmed")[:4]
            for col, s in zip(st.columns(max(1, len(stats))), stats):
                with col.container(border=True):
                    badge = {"confirmed": ":green-badge[:material/check: Confirmed]",
                             "partly": ":orange-badge[Partly confirmed]"}.get(s.get("verdict"), "")
                    st.markdown(f":gray-badge[{s.get('year', '')}] {badge}")
                    st.markdown(s.get("stat", ""))
                    st.markdown(source_line(s.get("source_url")), unsafe_allow_html=True)
            st.info(f"**Who it affects:** {brief.get('people_impacted')}  \n**Why it matters:** "
                    f"{brief.get('why_it_matters')}", icon=":material/groups:")

    # ----------------------------------------------------------------- run a check
    item = st.session_state.get("item", "")
    if go and not item.strip():
        st.warning("Paste something to check first, or pick an example.", icon=":material/edit_note:")
    elif go:
        STATS.update(searches=0, extracts=0, claude_calls=0)
        t0 = time.time()
        with st.status("Checking it...", expanded=True) as status:
            st.write(":material/content_cut: Pulling out every claim, link, phone number and name...")
            facts = extract(item, city)
            if facts.get("claims"):
                st.write(":material/checklist: Checking: " + "; ".join(facts["claims"][:3]))
            st.write(":material/travel_explore: Searching official NC and local sources, scam reports and records...")
            result = investigate(item, facts, city)
            st.write(":material/fact_check: Re-checking every finding against its source...")
            check = self_check(st.session_state.get("brief") or {}, result)
            status.update(label="Done. " + check["score"], state="complete", expanded=False)
        out = {"brief": st.session_state.get("brief") or {}, "draft": result, "check": check}
        community.log_check(place, (check.get("final") or {}).get("verdict") or result.get("verdict"),
                            facts.get("item_type"))
        st.session_state["outcome"] = {"facts": facts, "result": result, "check": check, "place": place, "item": item,
                                       "card": scorecard(out, time.time() - t0, dict(STATS))}

    # ----------------------------------------------------------------- results (kept across reruns)
    o = st.session_state.get("outcome")
    if o:
        result, check, facts = o["result"], o["check"], o["facts"]
        final = check.get("final") or {}
        verdict = final.get("verdict") or result.get("verdict") or "Suspicious, can't verify"
        kind, icon = VERDICTS.get(verdict, VERDICTS["Suspicious, can't verify"])
        confidence = final.get("confidence") or result.get("confidence") or ""

        with st.container(key="results"):
            with st.container(key=f"verdict-{kind}"):
                st.markdown(f"<div class='verdict-meta'>Our verdict · {confidence} confidence · {o['place']}</div>",
                            unsafe_allow_html=True)
                st.markdown(f"## {icon} {verdict}")
                st.markdown(final.get("one_line") or result.get("one_line", ""))

            # ---- How sure are we? Evidence summary from the self-checked findings
            found = sorted(check.get("findings", []), key=lambda f: ["High", "Medium", "Low"].index(finding_confidence(f)))
            considered = found + check.get("dropped", [])
            n, n_all = len(found), len(considered)
            confirmed = sum(f.get("verdict") == "confirmed" for f in found)
            official = sum(rtp.is_official(f.get("source_url")) for f in found)
            to_scam = sum(f.get("supports") == "scam" for f in found)
            to_legit = sum(f.get("supports") == "legit" for f in found)
            sites = {host(f.get("source_url")) for f in found if f.get("source_url")}
            st.markdown("#### :material/speed: How sure are we?")
            t1, t2, t3, t4 = st.columns(4)
            t1.metric("Findings confirmed", f"{confirmed} of {n_all}", pct(confirmed, n_all) + " word for word",
                      delta_color="off", delta_arrow="off", border=True,
                      help="Findings the self-check confirmed against the exact page they cite. Partly confirmed "
                           "findings are kept but count as not confirmed. Dropped findings count against us.")
            t2.metric("From official sources", pct(official, n), f"{official} of {n} findings", delta_color="off", delta_arrow="off",
                      border=True, help="Government (.gov, .us), nonprofit and education sites, and agencies' own sites "
                                        "such as ncquickpass.com. Wikipedia never counts.")
            lean_label, lean_n = ("Point to a scam", to_scam) if to_scam >= to_legit else ("Point to legitimate", to_legit)
            t3.metric(lean_label, pct(lean_n, n), f"{lean_n} of {n} findings", delta_color="off", delta_arrow="off", border=True,
                      help="What the kept findings say. The rest are neutral background.")
            t4.metric("Sources checked", len(sites), f"{len(sites)} different sites", delta_color="off", delta_arrow="off", border=True,
                      help="Distinct websites behind the kept findings. Each was re-opened by the self-check.")

            st.write("")
            a, b = st.columns([1.2, 1], gap="large")
            with a, st.container(border=True):
                st.markdown("#### :material/directions_run: What to do now")
                for i, s in enumerate(result.get("what_to_do", []), 1):
                    st.markdown(f"**{i}.** {s}")
                if result.get("official_contact"):
                    st.markdown(f":material/call: **Reach the real organization:** {result['official_contact']}")
            with b, st.container(border=True):
                st.markdown("#### :material/flag: Red flags we spotted")
                flags = result.get("red_flags", []) + [f"Pressure tactic: {p}" for p in facts.get("pressure_tactics", [])
                                                       if p and p.lower() not in " ".join(result.get("red_flags", [])).lower()]
                for r in flags[:8] or ["No red flags found."]:
                    st.markdown(f"- {r}")

            st.markdown("#### :material/fact_check: What we found, strongest evidence first")
            st.caption(CONF_RULE)
            if not found:
                st.caption("Nothing could be confirmed from official pages, so the verdict leans on the red flags above.")
            for col, f in zip(st.columns(2) * ((len(found) + 1) // 2), found):
                with col.container(border=True):
                    lean = {"scam": ":gray-badge[:material/gpp_bad: Points to scam]",
                            "legit": ":gray-badge[:material/verified_user: Points to legitimate]"}.get(f.get("supports"), "")
                    st.markdown(f"{CONF[finding_confidence(f)]} {lean}")
                    st.markdown(f.get("corrected") or f.get("finding", ""))
                    st.markdown(source_line(f.get("source_url")), unsafe_allow_html=True)

            if found:
                st.markdown("#### :material/source: Where the evidence came from")
                rows = {}
                for f in found:
                    h = host(f.get("source_url")) or "unknown"
                    r = rows.setdefault(h, {"Source": h, "Official": rtp.is_official(f.get("source_url")),
                                            "Findings": 0, "Confirmed": 0, "Link": f.get("source_url")})
                    r["Findings"] += 1
                    r["Confirmed"] += f.get("verdict") == "confirmed"
                table = sorted(rows.values(), key=lambda r: (-r["Findings"], not r["Official"]))
                for r in table:
                    r["Share of findings"] = r["Findings"] / n
                st.dataframe(
                    table, hide_index=True, width="stretch",
                    column_order=["Source", "Official", "Findings", "Confirmed", "Share of findings", "Link"],
                    column_config={
                        "Official": st.column_config.CheckboxColumn("Official", help="Government, nonprofit or the agency's own site"),
                        "Findings": st.column_config.NumberColumn("Findings", help="How many findings cite this source"),
                        "Confirmed": st.column_config.NumberColumn("Confirmed", help="Of those, confirmed word for word"),
                        "Share of findings": st.column_config.ProgressColumn(
                            "Share of findings", format="percent", min_value=0, max_value=1,
                            help="How often this source was cited, as a share of all kept findings"),
                        "Link": st.column_config.LinkColumn("Page", display_text="Open ↗"),
                    })

            # General advice, by kind of item
            kind_of = (facts.get("item_type") or "").lower()
            tips = ADVICE.get(kind_of, []) + ADVICE["default"]
            g, r = st.columns([1.2, 1], gap="large")
            with g, st.container(border=True):
                st.markdown("#### :material/lightbulb: Good habits for next time")
                for t in tips[:7]:
                    st.markdown(f"- {t}")
            with r, st.container(border=True):
                st.markdown("#### :material/campaign: Report it")
                st.caption("Reports help agencies warn your neighbors and track scammers down.")
                for label, url, ic in REPORT:
                    st.link_button(label, url, icon=ic, width="stretch")
                with st.expander(":material/healing: Already paid or shared information?"):
                    for step in RECOVERY:
                        st.markdown(f"- {step}")

            with st.container(border=True):
                st.markdown("#### :material/share: Warn someone you care about")
                st.caption("Copy this and send it to a parent, friend or neighbor. Scams spread fastest within families.")
                warning = (f"Heads up: I checked this with Is This Legit? and it came back \"{verdict}\". "
                           f"{final.get('one_line') or result.get('one_line', '')} "
                           "Don't click links or pay anyone from a message like this. Contact the real organization "
                           "using a number or website you already trust.")
                st.code(warning, language=None, wrap_lines=True)

            c1, c2 = st.columns([1, 1])
            with c1:
                st.markdown("**Was this helpful?**")
                st.feedback("thumbs", key="helpful")
            with c2:
                st.button("Check something else", icon=":material/restart_alt:", on_click=reset_check,
                          width="stretch")

            st.divider()
            show_scorecard(st, o["card"])
            with st.expander(f":material/rule: Self-check: {check['score']}, {len(check['dropped'])} dropped"):
                for s in check.get("stats", []):
                    st.write(f"Stat · {s.get('verdict')}: {s.get('stat')} ({s.get('reason')})")
                for d in check.get("dropped", []):
                    st.write(f"Dropped · {d.get('finding')}: {d.get('reason')}")
                if not check.get("dropped"):
                    st.caption("Nothing had to be dropped this time.")
            with st.expander(":material/description: Draft before self-check"):
                st.json(result)

with tab_map:
    community.render(st, P, DARK)

st.caption("Is This Legit? gives general information, not legal advice. Built with Claude and Tavily for "
           "Claude Build Day 2026, Research Triangle.")
