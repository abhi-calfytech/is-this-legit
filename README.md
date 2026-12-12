# Is This Legit? · Research Triangle

**One line:** For people in Durham, Raleigh, Cary, Chapel Hill and the rest of the Research Triangle: paste anything that feels off, like a text, email, website, phone call, contractor, landlord, charity or deal, and Is This Legit? checks it against the live web and official North Carolina and local sources (NC Attorney General, NC Quick Pass, the contractor licensing board, the Secretary of State, city and county sites), then tells you in plain words whether it's a scam and exactly what to do.

## Why it matters
Scams touch everyone: fake toll and delivery texts, rental listings that don't exist, unlicensed contractors, fake charities after a storm. Most people can't tell in the moment, and the checks they'd need (scam reports, official warnings, license lookups) are spread across many sites. This is information from the web that changes what a person does next: don't pay, call the real number, report it.

## How it works (Claude + Tavily)
1. **Prove the problem:** Tavily finds current fraud statistics (FTC, state Attorney General, BBB) and Claude reads the pages.
2. **Size the impact:** Claude writes one cited line on how many people and how much money are affected.
3. **Pull out what to check:** Claude lists every claim, link domain, phone number, business name and pressure tactic in the item.
4. **Investigate:** Tavily searches scam reports about each domain and number, what the claimed sender really does and any official warnings, plus license, registration and BBB records for contractors, landlords and charities.
5. **Decide:** Claude gives a verdict (Likely scam, Suspicious, can't verify, or Looks legitimate), the red flags, safe next steps and how to reach the real organization.
6. **Self-check:** every finding and stat is re-opened and checked by a strict second Claude pass. Unsupported findings are dropped, and the verdict is decided again from confirmed findings only. A score is shown.
7. **Safety:** the agent never opens the pasted link. It only searches the web about it.

## Run it
1. Unzip, then in a terminal: `cd is-this-legit`
2. `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` (`cp .env.example .env`) and paste your Anthropic Console key and Tavily key after the = signs.
4. `streamlit run app.py` and open http://localhost:8501

Command line instead: `python agent.py --city "Chapel Hill" "your text here"`. `.env` is in `.gitignore`, so your keys stay off GitHub.

## Where it works
Durham, Raleigh, Cary, Chapel Hill, Carrboro, Hillsborough, Morrisville, Apex, Holly Springs, Wake Forest,
Garner, Fuquay-Varina, Knightdale and Research Triangle Park (see `rtp.py`). Anything else is politely refused.

## Saving Claude calls
The local problem brief and its fact-checked statistics are saved once per town per day in `.cache/`
(git-ignored). Later checks reuse them, so a check costs about 9 Claude calls instead of about 22.
Delete `.cache/` or call `problem_brief(place, refresh=True)` to rebuild.

## Good demo inputs
- **Durham:** the fake NC Quick Pass toll text: `NCDOT: You have an unpaid toll balance of $4.15. Pay today to avoid a $50 late fee: ncquickpass-pay.com`
- **Cary:** a fake Duke Energy disconnection threat asking for a prepaid card.
- **Chapel Hill:** a too-cheap rental near UNC that wants a Zelle deposit before a viewing.
- **Raleigh:** "Is ncquickpass.com the real toll site?" to show it can also say "Looks legitimate".

## 2-minute demo script
- **0:00 to 0:20:** Pick **Durham**, click **Show the problem**: "North Carolinians reported over $340 million in scam losses last year." (Read the real figure from the brief.)
- **0:20 to 1:15:** Paste the fake toll text, click **Check it**. Show the red verdict, NC Quick Pass's own rule (it never asks for payment by text, only short code 696277), and the steps.
- **1:15 to 1:40:** Point at the **Quality scorecard** and the self-check: "Every finding was re-opened and checked against its source page."
- **1:40 to 2:00:** Switch the dropdown to **Chapel Hill** or **Cary**: "Built for the whole Triangle, checked against our own state and local agencies."

## Evals (built in)
Every run is graded live, and the app shows a **Quality scorecard** right above the answer:
- **Grounded in source:** share of claims the self-check confirmed word for word against the page it cites.
- **Official sources:** share of cited links on .gov, .us, .org, .edu or official agenda sites.
- **Items cited:** share of answer items that carry a source link.
- **Caught by self-check:** items that would have been shown without the self-check and were dropped.
- Plus stats confirmed, seconds, Tavily searches, page reads and Claude calls.

Test suite: `cases.json` holds test cases with expectations (enough items, key facts mentioned, the right verdict, and minimum grounding and official-source rates).
- In the app: click **Run eval suite** in the sidebar.
- In a terminal: `python evals.py` writes `evals_report.md` and `evals_report.json`.

Demo line: "We don't just claim it's factual, we measure it. This run: X% of claims grounded in official pages, Y items caught and removed."
