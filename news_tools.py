"""
news_tools.py — search_news: free, keyless news lookup via Google News RSS,
so the agent can explain WHY a stock moved before reasoning about ripple
effects through the graph (a large move alone doesn't say if it's
company-specific or sector-wide sentiment — that distinction matters for
which connected companies are actually likely to be affected).

No API key, no signup — same "no cost beyond ANTHROPIC_API_KEY" ethos as the
rest of this project. Read-only, no side effects.
"""

import xml.etree.ElementTree as ET
from urllib.parse import quote

import httpx
from langchain_core.tools import tool

GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"


@tool
def search_news(company: str, max_results: int = 5) -> dict:
    """
    Search recent news headlines about `company` (free, via Google News RSS
    — no API key). Use this to find out WHY a stock had an unusual move
    (earnings, a deal, a regulatory event, sector-wide sentiment...) before
    reasoning about which connected companies in the graph would plausibly
    be affected and how.
    """
    params = {"q": company, "hl": "en-US", "gl": "US", "ceid": "US:en"}
    try:
        resp = httpx.get(GOOGLE_NEWS_RSS, params=params, timeout=15)
    except httpx.HTTPError as e:
        return {"error": f"News search request failed: {e}"}

    if resp.status_code != 200:
        return {"error": f"Google News RSS returned HTTP {resp.status_code}"}

    try:
        root = ET.fromstring(resp.text)
    except ET.ParseError as e:
        return {"error": f"Could not parse RSS response: {e}"}

    items = []
    for item in root.findall("./channel/item")[:max_results]:
        title = item.findtext("title") or ""
        source_el = item.find("source")
        items.append({
            "title": title,
            "link": item.findtext("link"),
            "published": item.findtext("pubDate"),
            "source": source_el.text if source_el is not None else None,
        })

    if not items:
        return {"found": False, "note": f"No recent news found for '{company}'."}
    return {"found": True, "company": company, "articles": items}
