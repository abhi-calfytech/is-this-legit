"""Evals for this Build Day agent.

Two uses:
1. Live scorecard: `scorecard(out)` grades any single run (shown in the web app).
2. Test suite: `python evals.py` runs every case in cases.json, grades each run
   against expectations, and writes evals_report.json and evals_report.md.

Metrics (all from the run's own output, no extra API calls):
- grounding_rate: share of all claims the self-check CONFIRMED against the source page
- supported_rate: confirmed + partly confirmed
- official_source_rate: share of cited URLs on official/nonprofit domains (.gov .us .org .edu or agenda platforms)
- citation_coverage: share of answer items that carry a source URL
- caught_by_self_check: items the self-check dropped (would have been shown without it)
- stats_grounded: share of problem statistics confirmed against their source
- latency_s, searches, page_reads, claude_calls: cost and speed
"""
import json
import sys
import time

import agent
import rtp

ITEM_KEYS = ("resources", "findings", "answers", "projects", "decisions")

# Thresholds a run must meet to "pass" (tune for your demo).
DEFAULT_EXPECT = {"min_grounding": 0.6, "min_official": 0.7, "min_citation": 1.0}


def _official(url):
    # Same definition the agent uses (rtp.py): .gov/.us/.org/.edu, agency sites like
    # ncquickpass.com, agenda hosts; never Wikipedia.
    return rtp.is_official(url)


def _items(d):
    for k in ITEM_KEYS:
        if isinstance(d, dict) and isinstance(d.get(k), list):
            return k, d[k]
    return None, []


def _ratio(a, b):
    return round(a / b, 2) if b else None


def scorecard(out, latency_s=None, usage=None):
    check = out.get("check") or {}
    draft = out.get("draft") or {}
    brief = out.get("brief") or {}
    _, draft_items = _items(draft)
    key, kept = _items({k: v for k, v in check.items() if k in ITEM_KEYS})
    stats = check.get("stats", [])
    dropped = check.get("dropped", [])
    claims = stats + kept + dropped
    confirmed = sum(1 for c in claims if c.get("verdict") == "confirmed")
    partly = sum(1 for c in claims if c.get("verdict") == "partly")
    urls = [s.get("source_url") for s in brief.get("stats", [])] + [i.get("source_url") for i in draft_items]
    urls = [u for u in urls if u]
    usage = usage or out.get("usage") or {}
    return {
        "grounding_rate": _ratio(confirmed, len(claims)),
        "supported_rate": _ratio(confirmed + partly, len(claims)),
        "official_source_rate": _ratio(sum(_official(u) for u in urls), len(urls)),
        "citation_coverage": _ratio(sum(1 for i in draft_items if i.get("source_url")), len(draft_items)),
        "caught_by_self_check": len(dropped),
        "stats_grounded": _ratio(sum(1 for s in stats if s.get("verdict") == "confirmed"), len(stats)),
        "items_shown": len(kept),
        "latency_s": round(latency_s, 1) if latency_s else None,
        "searches": usage.get("searches"),
        "page_reads": usage.get("extracts"),
        "claude_calls": usage.get("claude_calls"),
    }


def grade(card, out, expect):
    e = {**DEFAULT_EXPECT, **(expect or {})}
    checks = []

    def add(name, ok, detail):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    g = card["grounding_rate"] or 0
    add("grounded", g >= e["min_grounding"], f"{g} >= {e['min_grounding']}")
    o = card["official_source_rate"] or 0
    add("official sources", o >= e["min_official"], f"{o} >= {e['min_official']}")
    c = card["citation_coverage"]
    add("every item cited", c is None or c >= e["min_citation"], f"{c}")
    if "min_items" in e:
        add("found enough", card["items_shown"] >= e["min_items"], f"{card['items_shown']} >= {e['min_items']}")
    if "verdict_in" in e:
        final = (out.get("check") or {}).get("final") or {}
        v = final.get("verdict") or (out.get("draft") or {}).get("verdict")
        add("right verdict", v in e["verdict_in"], f"{v} in {e['verdict_in']}")
    if "must_mention_any" in e:
        blob = json.dumps(out.get("check") or {}).lower()
        hit = [w for w in e["must_mention_any"] if w.lower() in blob]
        add("mentions key fact", bool(hit), f"found {hit or 'none'} of {e['must_mention_any']}")
    return checks


def run_suite(path="cases.json"):
    cases = json.load(open(path))
    rows = []
    for case in cases:
        print(f"\n>>> {case['name']}", file=sys.stderr)
        t0 = time.time()
        try:
            out = agent.run(case.get("city", rtp.DEFAULT_PLACE), case["input"], **case.get("extra", {}))
            card = scorecard(out, time.time() - t0, out.get("usage"))
            checks = grade(card, out, case.get("expect"))
        except Exception as e:
            card, checks = {}, [{"check": "ran", "pass": False, "detail": str(e)}]
        rows.append({"case": case["name"], "pass": all(c["pass"] for c in checks), "scorecard": card, "checks": checks})

    json.dump(rows, open("evals_report.json", "w"), indent=2)
    lines = ["# Eval report", "", f"{sum(r['pass'] for r in rows)} of {len(rows)} cases passed", "",
             "| Case | Pass | Grounded | Official | Cited | Caught | Secs |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        s = r["scorecard"]
        lines.append(f"| {r['case']} | {'yes' if r['pass'] else 'no'} | {s.get('grounding_rate')} | "
                     f"{s.get('official_source_rate')} | {s.get('citation_coverage')} | "
                     f"{s.get('caught_by_self_check')} | {s.get('latency_s')} |")
    lines += ["", "## Failed checks"] + [f"- {r['case']}: {c['check']} ({c['detail']})"
                                          for r in rows for c in r["checks"] if not c["pass"]]
    open("evals_report.md", "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return rows


def show_scorecard(st, card):
    """Render the scorecard in Streamlit."""
    st.subheader("Quality scorecard (evals)")
    cols = st.columns(4)
    pct = lambda v: "n/a" if v is None else f"{int(v * 100)}%"
    cols[0].metric("Grounded in source", pct(card["grounding_rate"]))
    cols[1].metric("Official sources", pct(card["official_source_rate"]))
    cols[2].metric("Items cited", pct(card["citation_coverage"]))
    cols[3].metric("Caught by self-check", card["caught_by_self_check"])
    st.caption(f"Stats confirmed: {pct(card['stats_grounded'])} · {card.get('latency_s') or '?'}s · "
               f"{card.get('searches') or '?'} searches · {card.get('page_reads') or '?'} page reads · "
               f"{card.get('claude_calls') or '?'} Claude calls")


def suite_sidebar(st):
    """Sidebar button that runs the whole eval suite live in the demo."""
    with st.sidebar:
        st.header("Evals")
        st.caption("Runs every test case in cases.json and grades it. Takes several minutes and about 20 Claude calls per case, so use it sparingly.")
        if st.button("Run eval suite"):
            with st.spinner("Running test cases..."):
                rows = run_suite()
            st.metric("Cases passed", f"{sum(r['pass'] for r in rows)} of {len(rows)}")
            for r in rows:
                s = r["scorecard"]
                st.write(f"{'PASS' if r['pass'] else 'FAIL'} · {r['case']}")
                st.caption(f"grounded {s.get('grounding_rate')} · official {s.get('official_source_rate')} · "
                           f"caught {s.get('caught_by_self_check')}")
                for c in r["checks"]:
                    if not c["pass"]:
                        st.caption(f"failed: {c['check']} ({c['detail']})")


if __name__ == "__main__":
    run_suite(sys.argv[1] if len(sys.argv) > 1 else "cases.json")
