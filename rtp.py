"""Research Triangle (RTP) scope for Is This Legit?: the places we serve and which
sources count as official. Shared by agent.py, app.py and evals.py so they agree."""
from urllib.parse import urlparse

# Place -> county. Durham, Raleigh, Cary and Chapel Hill first (the demo's core cities).
PLACES = {
    "All of the Triangle": "Durham, Wake and Orange counties",
    "Durham": "Durham County",
    "Raleigh": "Wake County",
    "Cary": "Wake County",
    "Chapel Hill": "Orange County",
    "Carrboro": "Orange County",
    "Hillsborough": "Orange County",
    "Morrisville": "Wake County",
    "Apex": "Wake County",
    "Holly Springs": "Wake County",
    "Wake Forest": "Wake County",
    "Garner": "Wake County",
    "Fuquay-Varina": "Wake County",
    "Knightdale": "Wake County",
    "Research Triangle Park": "Durham County",
}
DEFAULT_PLACE = "All of the Triangle"


def label(place):
    """'Durham' -> 'Durham, NC (Durham County)'."""
    if place == "All of the Triangle":
        return "Research Triangle, NC (Durham, Wake and Orange counties)"
    return f"{place}, NC ({PLACES[place]})"


def resolve(city):
    """Accept 'Durham', 'Durham, NC' or 'chapel hill'; return the canonical place or raise ValueError."""
    key = (city or "").split(",")[0].split("(")[0].strip().lower()
    if key in ("research triangle", "the triangle", "triangle", "rtp area"):
        return "All of the Triangle"
    for p in PLACES:
        if p.lower() == key:
            return p
    raise ValueError(f"Is This Legit? covers the Research Triangle only: {', '.join(PLACES)}. Got {city!r}.")


# Official sources: government suffixes, plus agencies whose real site is not on .gov.
OFFICIAL_SUFFIXES = (".gov", ".us", ".org", ".edu")
OFFICIAL_DOMAINS = (
    "ncquickpass.com",      # NC Quick Pass, run by the NC Turnpike Authority (NCDOT)
    "wakegov.com",          # Wake County government
    "townofcary.org", "townofchapelhill.org", "townofmorrisville.org",
    "duke-energy.com",      # the real utility's own scam-warning pages (it is often impersonated)
)

# Searched alongside every open web search, so official warnings are never crowded out by news.
TRUSTED_SEARCH_DOMAINS = [
    "consumer.ftc.gov", "ftc.gov", "reportfraud.ftc.gov", "fcc.gov", "ic3.gov", "fbi.gov", "consumerfinance.gov",
    "usa.gov", "identitytheft.gov", "ncdoj.gov", "ncdot.gov", "ncquickpass.com", "ncrec.gov", "nclbgc.org",
    "sosnc.gov", "ncdmv.gov", "nc.gov", "raleighnc.gov", "durhamnc.gov", "dconc.gov", "wake.gov", "wakegov.com",
    "townofcary.org", "townofchapelhill.org", "orangecountync.gov", "bbb.org", "duke-energy.com",
]
NOT_OFFICIAL = ("wikipedia.org", "wikimedia.org")
AGENDA_HOSTS = ("legistar.com", "granicus.com", "civicclerk.com", "civicplus.com", "arcgis.com",
                "boarddocs.com", "primegov.com", "iqm2.com", "novusagenda.com", "municode.com")


def _host(url):
    host = urlparse(url or "").netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _under(host, domains):
    return any(host == d or host.endswith("." + d) for d in domains)


def is_official(url):
    host = _host(url)
    if not host or _under(host, NOT_OFFICIAL):
        return False
    return host.endswith(OFFICIAL_SUFFIXES) or _under(host, OFFICIAL_DOMAINS) or _under(host, AGENDA_HOSTS)


# Where to look. These are search hints only; every fact must still come from a page read.
LOCAL_SOURCES = """Official places to check for the Research Triangle (search them; never quote from memory):
- NC Attorney General consumer protection and scam alerts (ncdoj.gov)
- NC Licensing Board for General Contractors license lookup (nclbgc.org) for contractors
- NC Secretary of State business registry and charitable solicitation licensing (sosnc.gov)
- NC Quick Pass and NC Turnpike Authority (ncquickpass.com, ncdot.gov) for toll texts
- NC Real Estate Commission (ncrec.gov) for landlords and property managers
- City, town and county sites: durhamnc.gov, dconc.gov, raleighnc.gov, wake.gov, townofcary.org,
  townofchapelhill.org, orangecountync.gov, and police department scam alerts
- BBB serving Eastern Carolinas (bbb.org), FTC (ftc.gov, consumer.ftc.gov), FBI IC3 (ic3.gov)"""
