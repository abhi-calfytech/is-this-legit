"""Is This Legit? (Research Triangle).  Run: streamlit run app.py
Flow: town -> paste text, an email or a screenshot -> warning signs appear -> preliminary verdict ->
checked verdict -> what to do -> evidence -> report, recover, share."""
import base64
import html
import email
import random
import re
import time
from email import policy
from urllib.parse import quote, urlparse

import streamlit as st

import community
import rtp
from agent import MISSING_KEYS, STATS, cached_brief, extract, investigate, problem_brief, read_screenshot, self_check
from evals import scorecard, show_scorecard

st.set_page_config(page_title="Is This Legit? · Research Triangle", page_icon="static/mark.svg", layout="centered",
                   initial_sidebar_state="collapsed", menu_items={"About": "Is This Legit? Scam checker for the Research Triangle, NC. Built with Claude and Tavily."})

# ----------------------------------------------------------------- look and feel
DARK = getattr(st.context.theme, "type", "light") == "dark"
P = {"scam": "#FF8A80" if DARK else "#B3261E", "warn": "#FFCC80" if DARK else "#8A5300",
     "legit": "#9BE0A8" if DARK else "#1E6B34", "ink": "#8DB4EA" if DARK else "#1D4E89",
     "muted": "#A7B0BC" if DARK else "#5A6472", "tint": 0.16 if DARK else 0.09}


def rgba(hex_, a):
    h = hex_.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


st.html(f"""<style>
.block-container {{ padding-top: 2.4rem; max-width: 860px; }}
.hero {{ display: flex; gap: .9rem; align-items: center; }}
.hero img {{ width: 54px; height: 54px; }}
.eyebrow {{ font-size: .72rem; letter-spacing: .16em; text-transform: uppercase; font-weight: 650; color: {P['ink']}; }}
.hero-title {{ font-family: "Fraunces", serif; font-weight: 700; font-size: clamp(2.1rem, 4.4vw, 3rem);
              line-height: 1; margin: .1rem 0 0; }}
.hero-title em {{ font-style: italic; color: {P['ink']}; }}
.hero-sub {{ color: {P['muted']}; margin: .6rem 0 1rem; font-size: 1.02rem; }}
.small-muted {{ color: {P['muted']}; font-size: .86rem; }}
.src {{ font-size: .85rem; }}
.built {{ display: flex; gap: .4rem; align-items: center; color: {P['muted']}; font-size: .82rem; margin-top: 1.5rem; }}
.built img {{ width: 16px; height: 16px; }}
.wait {{ border-left: 4px solid {P['ink']}; background: {rgba(P['ink'], P['tint'])}; padding: .75rem 1rem;
        border-radius: .5rem; animation: rise .4s ease-out both; }}
.wait b {{ color: {P['ink']}; letter-spacing: .08em; text-transform: uppercase; font-size: .72rem; }}
{''.join(f'''
.st-key-verdict-{k} {{ border-left: 7px solid {P[k]}; background: {rgba(P[k], P['tint'])}; border-radius: .6rem;
  padding: 1rem 1.3rem 1.1rem; animation: rise .45s ease-out both; }}
.st-key-verdict-{k} h2 {{ color: {P[k]}; font-size: 2.1rem; margin: .1rem 0 .3rem; }}''' for k in ("scam", "warn", "legit"))}
.verdict-meta {{ font-size: .72rem; letter-spacing: .14em; text-transform: uppercase; font-weight: 650; color: {P['muted']}; }}
@keyframes rise {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
</style>""")

# ----------------------------------------------------------------- content
EXAMPLES = {
    "Toll text": ("Durham", "NCDOT: You have an unpaid toll balance of $4.15. Pay today to avoid a $50 late fee: "
                            "ncquickpass-pay.com"),
    "Power shut-off": ("Cary", "Duke Energy: your power will be disconnected in 30 minutes for a past-due balance. "
                               "Call 1-888-555-0142 now and pay with a prepaid card to keep service on."),
    "Cheap rental": ("Chapel Hill", "2BR near UNC, $650/month, utilities included. I'm overseas so I can't show it. "
                                    "Send the $650 deposit by Zelle today and I'll mail you the keys."),
    "Boss wants gift cards": ("Raleigh", "Hi it's your CEO, I'm in a meeting. Buy 5 Apple gift cards for a client "
                                         "and text me the codes right away."),
    "Is this site real?": ("Raleigh", "Is the NC Quick Pass website at ncquickpass.com the real toll payment site?"),
}
TIPS = [
    "Real organizations don't need an answer in the next ten minutes.",
    "Contact the company yourself, using a number you already trust, never one in the message.",
    "Gift cards, crypto and wire transfers are how scammers ask to be paid.",
    "Never share passwords, one-time codes or your Social Security number.",
    "Caller ID and email display names can be faked.",
    "Talk it over with someone you trust before you act.",
]
ADVICE = {
    "text message": ["Don't tap links in unexpected texts. Type the real address yourself.",
                     "Don't reply, not even STOP. Forward scam texts to 7726 (SPAM)."],
    "email": ["Check the sender's full address, not just the name.", "Don't open unexpected attachments."],
    "phone call": ["Hang up and call back on the number on your bill or card."],
    "contractor": ["Check the license and get a written estimate before work starts."],
    "landlord/rental": ["See the home in person before paying anything."],
    "job offer": ["Real employers never ask you to pay for training or equipment."],
    "investment": ["Guaranteed high returns are a classic warning sign."],
}
REPORT = [("FTC: report fraud", "https://reportfraud.ftc.gov", ":material/campaign:"),
          ("NC Attorney General", "https://ncdoj.gov", ":material/account_balance:"),
          ("FBI IC3", "https://www.ic3.gov", ":material/local_police:")]
RECOVERY = ["**Paid by card or bank?** Call your bank now to stop or dispute it and replace the card.",
            "**Gave a password?** Change it everywhere you use it and turn on two-step sign-in.",
            "**Gave your SSN?** Freeze your credit with Equifax, Experian and TransUnion; see identitytheft.gov.",
            "**Paid with gift cards?** Contact the gift card company right away with the card numbers.",
            "Keep screenshots and receipts for your report."]
VERDICTS = {"Likely scam": ("scam", ":material/gpp_bad:"), "Suspicious, can't verify": ("warn", ":material/help:"),
            "Looks legitimate": ("legit", ":material/verified_user:")}
CONF = {"High": ":green-badge[:material/verified: High confidence]",
        "Medium": ":blue-badge[:material/adjust: Medium confidence]",
        "Low": ":orange-badge[:material/error_outline: Low confidence]"}
MODES = [":material/sms: Text", ":material/mail: Email", ":material/image: Screenshot"]


def host(url):
    h = urlparse(url or "").netloc.lower()
    return h[4:] if h.startswith("www.") else h


def source_line(url):
    if not url:
        return ""
    tag = " :blue-badge[:material/account_balance: Official]" if rtp.is_official(url) else ""
    return f"<span class='src'>[{host(url)} ↗]({url})</span>{tag}"


def confidence(f):
    official, v = rtp.is_official(f.get("source_url")), f.get("verdict")
    if v == "confirmed" and official:
        return "High"
    return "Medium" if v == "confirmed" or official else "Low"


def pct(a, b):
    return f"{round(100 * a / b)}%" if b else "n/a"


def email_text(raw):
    """Readable text from an .eml upload: sender, subject, body and attachment names (parsed locally)."""
    msg = email.message_from_bytes(raw, policy=policy.default)
    body = msg.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body else ""
    if body and body.get_content_type() == "text/html":
        text = re.sub(r"<[^>]+>", " ", text)
    files = [p.get_filename() for p in msg.iter_attachments() if p.get_filename()]
    return "\n".join(filter(None, [f"From: {msg.get('From', '')}", f"Subject: {msg.get('Subject', '')}",
                                   re.sub(r"[ \t]+", " ", text).strip()[:6000],
                                   f"Attachments: {', '.join(files)}" if files else ""]))


def wait_card(slot, place):
    """While you wait: a real, confirmed local figure from today's saved brief (no extra calls), or a tip."""
    brief = cached_brief(place) or cached_brief("Durham") or {}  # any saved Triangle brief works for a tip
    facts = [s for s in brief.get("checked_stats", []) if s.get("verdict") == "confirmed"]
    if facts and random.random() < 0.6:
        s = random.choice(facts)
        slot.markdown(f"<div class='wait'><b>Did you know</b><br/>{html.escape(str(s.get('stat', '')))} "
                      f"<span class='small-muted'>({html.escape(host(s.get('source_url')))})</span></div>",
                      unsafe_allow_html=True)
    else:
        slot.markdown(f"<div class='wait'><b>Quick tip</b><br/>{random.choice(TIPS)}</div>", unsafe_allow_html=True)


def use_example():
    if st.session_state.get("example"):
        st.session_state["place"], st.session_state["item"] = EXAMPLES[st.session_state["example"]]


def reset_check():
    for k in ("item", "example", "outcome"):
        st.session_state.pop(k, None)



# ----------------------------------------------------------------- hero
st.markdown("<div class='hero'><img src='app/static/mark.svg' alt=''/><div>"
            "<div class='eyebrow'>Durham · Raleigh · Cary · Chapel Hill</div>"
            "<h1 class='hero-title'>Is This <em>Legit?</em></h1></div></div>"
            "<p class='hero-sub'>Send the text, email or screenshot that feels off. We check it against official "
            "NC sources and tell you what to do.</p>", unsafe_allow_html=True)

if MISSING_KEYS:
    st.error(f"Setup needed: add {' and '.join(MISSING_KEYS)} to a `.env` file next to app.py "
             "(copy `.env.example`), then restart with `streamlit run app.py`.", icon=":material/key:")
    st.stop()

st.session_state.setdefault("place", rtp.DEFAULT_PLACE)
tab_check, tab_map = st.tabs([":material/policy: Check something", ":material/map: Across the Triangle"])

with tab_check:
    with st.container(border=True):
        c1, c2 = st.columns([1, 1.25])
        place = c1.selectbox("Your town", list(rtp.PLACES), format_func=rtp.label, key="place")
        with c2:
            mode = st.segmented_control("What do you have?", MODES, default=MODES[0], key="mode") or MODES[0]
        image = None
        if mode == MODES[0]:
            st.text_area("Paste it here", key="item", height=110, label_visibility="collapsed",
                         placeholder="Paste the text message, website, phone number or offer here.")
            st.pills("Or try an example", list(EXAMPLES), key="example", on_change=use_example)
        elif mode == MODES[1]:
            up = st.file_uploader("Attach the email (.eml or .txt), or paste it below", type=["eml", "txt"])
            if up:
                raw = up.getvalue()
                st.session_state["item"] = (email_text(raw) if up.name.lower().endswith(".eml")
                                            else raw.decode("utf-8", "replace")[:8000])
            st.text_area("Email", key="item", height=130, label_visibility="collapsed",
                         placeholder="Or paste the email here, including who it's from and the subject.")
        else:
            up = st.file_uploader("Upload a screenshot", type=["png", "jpg", "jpeg", "webp", "gif"])
            if up:
                if up.size > 4_500_000:
                    st.warning("That image is over 4.5 MB. Try a smaller screenshot.", icon=":material/warning:")
                else:
                    image = (base64.b64encode(up.getvalue()).decode(), up.type or "image/png")
                    st.image(up, width=240)
            st.caption("We read the text in it, then check it. Links in it are never opened.")
        go = st.button("Check it", type="primary", icon=":material/policy:", width="stretch")

    city = rtp.label(place)
    item = st.session_state.get("item", "") if mode != MODES[2] else ""

    # One slot for progress and results: a new check replaces the previous results immediately,
    # so nothing from the last check lingers (greyed out) while the new one runs.
    slot = st.empty()

    # ------------------------------------------------------------- run a check, showing results as they arrive
    if go and not (item.strip() or image):
        st.warning("Add something to check first, or pick an example.", icon=":material/edit_note:")
    elif go:
        st.session_state.pop("outcome", None)
        STATS.update(searches=0, extracts=0, claude_calls=0)
        t0 = time.time()
        live = slot.container()
        with live:
            status = st.status("Reading it...", expanded=False)
            tip = st.empty()
            early = st.container()
        wait_card(tip, place)
        if image:
            status.update(label="Reading your screenshot...")
            item = read_screenshot(*image)
        status.update(label="Pulling out the claims...")
        facts = extract(item, city)
        with early.container(border=True):
            st.markdown("**:material/flag: Warning signs so far**")
            signs = facts.get("pressure_tactics", []) or ["No obvious pressure tactics."]
            st.markdown("  \n".join(f"- {s}" for s in signs[:4]))
        status.update(label="Searching official NC and local sources...")
        wait_card(tip, place)
        result = investigate(item, facts, city)
        v0 = result.get("verdict") if result.get("verdict") in VERDICTS else "Suspicious, can't verify"
        early.markdown(f"**Preliminary: {v0}.** <span class='small-muted'>Fact-checking every source now...</span>",
                       unsafe_allow_html=True)
        status.update(label="Fact-checking every source...")
        wait_card(tip, place)
        check = self_check(st.session_state.get("brief") or {}, result)
        community.log_check(place, (check.get("final") or {}).get("verdict") or v0, facts.get("item_type"))
        out = {"brief": st.session_state.get("brief") or {}, "draft": result, "check": check}
        st.session_state["outcome"] = {"facts": facts, "result": result, "check": check, "place": place,
                                       "card": scorecard(out, time.time() - t0, dict(STATS))}

    # ------------------------------------------------------------- results (kept across reruns)
    o = st.session_state.get("outcome")
    if o:
        with slot.container():
            result, check, facts = o["result"], o["check"], o["facts"]
            final = check.get("final") or {}
            verdict = next((v for v in (final.get("verdict"), result.get("verdict")) if v in VERDICTS),
                           "Suspicious, can't verify")
            kind, icon = VERDICTS.get(verdict, VERDICTS["Suspicious, can't verify"])

            with st.container(key=f"verdict-{kind}"):
                conf = str(final.get("confidence") or result.get("confidence") or "").lower()
                conf = conf if conf in ("high", "medium", "low") else "unknown"
                st.markdown(f"<div class='verdict-meta'>{conf} confidence · {html.escape(rtp.label(o['place']))}</div>",
                            unsafe_allow_html=True)
                st.markdown(f"## {icon} {verdict}")
                st.markdown(final.get("one_line") or result.get("one_line", ""))

            found = sorted(check.get("findings", []), key=lambda f: ["High", "Medium", "Low"].index(confidence(f)))
            n, n_all = len(found), len(found) + len(check.get("dropped", []))
            confirmed = sum(f.get("verdict") == "confirmed" for f in found)
            official = sum(rtp.is_official(f.get("source_url")) for f in found)
            to_scam = sum(f.get("supports") == "scam" for f in found)
            sites = {host(f.get("source_url")) for f in found if f.get("source_url")}
            t = st.columns(4)
            t[0].metric("Confirmed", f"{confirmed} of {n_all}", pct(confirmed, n_all), delta_color="off",
                        delta_arrow="off", border=True, help="Findings matched word for word on the page they cite.")
            t[1].metric("Official sources", pct(official, n), f"{official} of {n}", delta_color="off",
                        delta_arrow="off", border=True, help="Government, nonprofit or the agency's own site.")
            t[2].metric("Point to a scam", pct(to_scam, n), f"{to_scam} of {n}", delta_color="off",
                        delta_arrow="off", border=True, help="Share of kept findings that point to a scam.")
            t[3].metric("Sources", len(sites), "re-checked", delta_color="off", delta_arrow="off", border=True)

            with st.container(border=True):
                st.markdown("#### :material/directions_run: What to do now")
                for i, s in enumerate(result.get("what_to_do", [])[:5], 1):
                    st.markdown(f"**{i}.** {s}")
                if result.get("official_contact"):
                    st.markdown(f":material/call: {result['official_contact']}")

            st.markdown("#### :material/fact_check: The evidence")
            for col, f in zip(st.columns(2) * ((n + 1) // 2), found):
                with col.container(border=True):
                    st.markdown(CONF[confidence(f)])
                    st.markdown(f.get("corrected") or f.get("finding", ""))
                    st.markdown(source_line(f.get("source_url")), unsafe_allow_html=True)

            with st.expander(":material/flag: Red flags we spotted"):
                for r in result.get("red_flags", [])[:6] or ["None found."]:
                    st.markdown(f"- {r}")
            with st.expander(":material/lightbulb: Stay safe next time"):
                for tip_ in ADVICE.get((facts.get("item_type") or "").lower(), []) + TIPS[:4]:
                    st.markdown(f"- {tip_}")
            with st.expander(":material/campaign: Report it, or if you already paid"):
                cols = st.columns(3)
                for col, (label, url, ic) in zip(cols, REPORT):
                    col.link_button(label, url, icon=ic, width="stretch")
                for step in RECOVERY:
                    st.markdown(f"- {step}")
            with st.expander(":material/share: Share a warning and report it", expanded=kind == "scam"):
                warning = (f"Heads up: I checked this with Is This Legit? and it came back \"{verdict}\". "
                           f"{final.get('one_line') or result.get('one_line', '')} Don't click links or pay anyone "
                           "from a message like this.")
                body = quote(warning)
                st.markdown("**Send this warning to family or friends**")
                s1, s2, s3 = st.columns(3)
                s1.link_button("Text message", f"sms:?&body={body}", icon=":material/sms:", width="stretch")
                s2.link_button("Email", f"mailto:?subject={quote('Scam warning: ' + verdict)}&body={body}",
                               icon=":material/mail:", width="stretch")
                s3.link_button("WhatsApp", f"https://wa.me/?text={body}", icon=":material/chat:", width="stretch")
                st.code(warning, language=None, wrap_lines=True)
                st.markdown("**Got this as a text? Report it to your phone carrier**")
                r1, r2 = st.columns([1, 2], vertical_alignment="center")
                r1.link_button("Forward to 7726", "sms:7726", icon=":material/forward_to_inbox:", width="stretch")
                r2.caption("Forward the original scam text to **7726** (it spells SPAM). AT&T, Verizon, T-Mobile and "
                           "other US carriers use it to block the sender. It's free. Then delete the text.")
            with st.expander(":material/source: Sources and quality score"):
                rows = {}
                for f in found:
                    h = host(f.get("source_url")) or "unknown"
                    r = rows.setdefault(h, {"Source": h, "Official": rtp.is_official(f.get("source_url")), "Findings": 0,
                                            "Link": f.get("source_url")})
                    r["Findings"] += 1
                for r in rows.values():
                    r["Share"] = r["Findings"] / n if n else 0
                st.dataframe(sorted(rows.values(), key=lambda r: -r["Findings"]), hide_index=True, width="stretch",
                             column_order=["Source", "Official", "Findings", "Share", "Link"],
                             column_config={"Share": st.column_config.ProgressColumn("Share of findings", format="percent",
                                                                                     min_value=0, max_value=1),
                                            "Link": st.column_config.LinkColumn("Page", display_text="Open ↗")})
                st.caption("High confidence: confirmed on an official page. Medium: confirmed elsewhere, or partly on an "
                           "official page. Low: only partly confirmed elsewhere.")
                show_scorecard(st, o["card"])

            f1, f2 = st.columns(2)
            with f1:
                st.feedback("thumbs", key="helpful")
            f2.button("Check something else", icon=":material/restart_alt:", on_click=reset_check, width="stretch")

    with st.expander(f":material/insights: Scams in {place}: the numbers"):
        if st.button("Load the local numbers", icon=":material/query_stats:"):
            with st.spinner("Pulling current figures..."):
                st.session_state["brief"] = problem_brief(place)
        brief = st.session_state.get("brief") or cached_brief(place)
        if brief:
            st.markdown(f"**{brief.get('problem', '')}**")
            stats = sorted(brief.get("checked_stats") or brief.get("stats", []),
                           key=lambda s: s.get("verdict") != "confirmed")[:4]
            for col, s in zip(st.columns(2) * 2, stats):
                with col.container(border=True):
                    st.markdown(f":gray-badge[{s.get('year', '')}] {s.get('stat', '')}")
                    st.markdown(source_line(s.get("source_url")), unsafe_allow_html=True)

with tab_map:
    _o = st.session_state.get("outcome") or {}
    _kind = (_o.get("facts") or {}).get("item_type") or st.query_params.get("kind")
    community.render(st, P, DARK, focus=st.session_state.get("place", rtp.DEFAULT_PLACE),
                     kind=(_kind or "").lower() or None)

st.markdown("<div class='built'>Built with <img src='app/static/claude.svg' alt='Claude logo'/> <b>Claude</b> + "
            "<b>Tavily</b> · We never open the link you send · General information, not legal advice.</div>",
            unsafe_allow_html=True)
