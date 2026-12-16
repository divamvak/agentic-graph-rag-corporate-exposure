"""
sec_edgar_tools.py — cite/verify a seed_data.py edge against the underlying
SEC filing, using SEC EDGAR's free full-text search API.

Why this exists: seed_data.py is hand-curated from public reporting
(Wikipedia/Reuters/WSJ/Bloomberg). For the public-company side of any deal
(Microsoft, Nvidia, Oracle, Amazon, Google, AMD, Broadcom, Akamai...), the
underlying disclosure is a 10-K/8-K filing — an official, legally-binding
document, stronger evidence than a news article. This tool finds it.

SEC "Fair Access" requirement: every request MUST carry a descriptive
`User-Agent` (a real name + contact) or the API returns 403. Set
SEC_EDGAR_USER_AGENT in .env.
"""

import os

import httpx
from dotenv import load_dotenv
from langchain_core.tools import tool

load_dotenv()

EDGAR_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"


def _headers() -> dict:
    ua = os.getenv("SEC_EDGAR_USER_AGENT")
    if not ua:
        raise RuntimeError(
            "SEC_EDGAR_USER_AGENT is not set in .env — SEC EDGAR rejects "
            "requests without a descriptive User-Agent (name + contact)."
        )
    return {"User-Agent": ua}


def _filing_index_url(cik: str, accession_no: str) -> str:
    cik_no_leading_zeros = str(int(cik))
    accession_no_dashes = accession_no.replace("-", "")
    return (
        f"https://www.sec.gov/Archives/edgar/data/{cik_no_leading_zeros}/"
        f"{accession_no_dashes}/{accession_no}-index.htm"
    )


@tool
def search_sec_filings(company_name: str, mentioned_entity: str, forms: str = "10-K,10-Q,8-K,S-1,S-1/A") -> dict:
    """
    Search SEC EDGAR full-text search for filings by/about `company_name`
    that mention `mentioned_entity` (e.g. company_name="Microsoft",
    mentioned_entity="OpenAI") — used to find the primary-source filing that
    backs up a claimed corporate relationship.

    forms: comma-separated form types to restrict to. The default covers
    annual/quarterly reports, material events and IPO prospectuses.

    Returns up to 5 matching filings with issuer name, form type, filing
    date, and a direct URL to the filing index on sec.gov.
    """
    params = {
        "q": f'"{company_name}" "{mentioned_entity}"',
        "forms": forms,
    }
    try:
        resp = httpx.get(EDGAR_SEARCH_URL, params=params, headers=_headers(), timeout=15)
    except httpx.HTTPError as e:
        return {"error": f"Request to SEC EDGAR failed: {e}"}

    if resp.status_code != 200:
        return {"error": f"SEC EDGAR returned HTTP {resp.status_code}"}

    hits = resp.json().get("hits", {}).get("hits", [])
    if not hits:
        return {
            "found": False,
            "note": f"No {forms} filings found mentioning both '{company_name}' and '{mentioned_entity}'.",
        }

    results = []
    for hit in hits[:5]:
        src = hit.get("_source", {})
        ciks = src.get("ciks") or []
        adsh = src.get("adsh")
        if not ciks or not adsh:
            continue
        results.append({
            "filer": (src.get("display_names") or ["unknown"])[0],
            "form": src.get("form"),
            "file_date": src.get("file_date"),
            "filing_url": _filing_index_url(ciks[0], adsh),
        })

    return {"found": bool(results), "filings": results}
