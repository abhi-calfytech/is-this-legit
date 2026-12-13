# Is This Legit? · Research Triangle

**Got a text, email or screenshot that feels off? Paste it in and find out if it's a scam, with evidence from official North Carolina sources and clear next steps.**

Built for Durham, Raleigh, Cary, Chapel Hill and nearby towns, for Claude Build Day 2026, with **Claude** and **Tavily**.

## Demo (1:36)
**[Watch the demo video](demo/Is-This-Legit-demo.mp4)** (narrated, recorded from a real live check). Script: [DEMO.md](DEMO.md).

| Check | Verdict | Share and report | Across the Triangle |
|---|---|---|---|
| ![Home](demo/01-home.png) | ![Verdict](demo/05-verdict.png) | ![Share](demo/09-share-and-report.png) | ![Map](demo/10-map.png) |

> Built first for North Carolina's Research Triangle as a pilot. The approach is region-agnostic: point it at another area's official sources (`rtp.py`) and it works for any city.

## Why it matters
Fake toll texts, rentals that don't exist, unlicensed contractors and "your power will be cut off" calls hit Triangle families every day. The checks that would expose them (agency warnings, license lookups, scam reports) are scattered across dozens of sites. Is This Legit? does those checks in about a minute and tells you, in plain words, what to do next.

## What you get
- **Three ways to submit:** paste text, attach or paste an email (`.eml` is parsed locally), or upload a screenshot (read by Claude).
- **A clear verdict:** Likely scam, Suspicious, can't verify, or Looks legitimate.
- **Evidence you can trust:** every finding has a confidence badge (High, Medium or Low), a link to its source, and an *Official* tag when it comes from a government, nonprofit or the agency's own site.
- **What to do now:** concrete steps, how to reach the real organization, where to report it, what to do if you already paid, and a warning you can send to family.
- **Across the Triangle:** a map and charts of the checks people have made, by town (we store only town, verdict and kind of message, never what you pasted).

## How it works
1. **Pull it apart (Claude):** every claim, link, phone number, name and pressure tactic.
2. **Investigate (Claude + Tavily Search and Extract):** NC Attorney General, NC Quick Pass, the contractor licensing board, the Secretary of State, city and county sites, BBB and scam reports.
3. **Check ourselves (Claude + Tavily Extract):** a second pass re-opens every cited page in parallel and drops anything it can't confirm. The verdict is decided again from confirmed findings only.

**Safety:** the app never opens the link you send; it only searches *about* it. Disguised links (`[.]`, look-alike characters, hidden characters) are caught too, and pasted content is treated as untrusted data, never as instructions.

## Run it
Requires Python 3.10+ and your own API keys.

```bash
git clone https://github.com/abhi-calfytech/is-this-legit.git
cd is-this-legit
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                     # then paste your keys into .env
streamlit run app.py                                     # opens http://localhost:8501
```

| Setting in `.env` | Where to get it |
|---|---|
| `ANTHROPIC_API_KEY` | https://console.anthropic.com |
| `TAVILY_API_KEY` | https://app.tavily.com |
| `CLAUDE_MODEL` (optional) | defaults to `claude-sonnet-5-5`; use `claude-opus-5-5` for top quality |

`.env` is git-ignored, so your keys stay on your machine. Command line instead of the web app:
`python agent.py --city "Chapel Hill" "your text here"`

## Where it works
Durham, Raleigh, Cary, Chapel Hill, Carrboro, Hillsborough, Morrisville, Apex, Holly Springs, Wake Forest, Garner, Fuquay-Varina, Knightdale and Research Triangle Park (see `rtp.py`).

## Quality and cost
- **Evals:** `python evals.py` runs the Triangle test cases in `cases.json` and writes `evals_report.md` (grounding, official-source share, citation coverage, right verdict). It makes real API calls, about 20 Claude calls per case.
- **Saving calls:** each town's background brief and its fact-checked figures are saved once per day in `.cache/` and reused.

## Files
| File | What it does |
|---|---|
| `app.py` | The website (Streamlit) |
| `agent.py` | Claude + Tavily investigation and self-check |
| `rtp.py` | Triangle towns and what counts as an official source |
| `community.py` | The "Across the Triangle" map and charts |
| `evals.py`, `cases.json` | Scorecard and test suite |
| `static/` | Fonts (Fraunces, Public Sans; SIL Open Font License), logo mark, Claude logo (Simple Icons) |

*Is This Legit? is an independent project and isn't affiliated with, or endorsed by, any government agency or company it mentions. It gives general information, not legal advice.*
