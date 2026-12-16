"""
graph_tools.py — builds the in-memory graph from seed_data.py and exposes it
to the agent as @tool functions.

This is the reason a graph (not a flat vector index) is necessary here: the
interesting question — "if company X collapsed, who is exposed and how
directly" — is a property of graph STRUCTURE (paths, hop-distance, how many
distinct routes connect two companies), not of text similarity to any single
document. No single seed_data.py entry contains that answer; it only emerges
by traversing several of them together.

Exposure model (deliberately simple): every relationship in seed_data.py —
regardless of direction (investor_in, compute_supplier, chip_supplier...) —
is treated as a symmetric "exposure link" for traversal purposes. If A
invests in B, A loses value if B collapses; if B supplies compute to A, A
loses a critical dependency if B collapses. Both are "exposure", just of
different kinds — the direction/relation type is preserved as edge data so
the agent can explain *how*, not just *that*.
"""

from datetime import date

import networkx as nx
from langchain_core.tools import tool

from seed_data import DATA_AS_OF, RELATIONSHIPS

STALE_AFTER_DAYS = 60
INVESTMENT_RELATIONS = {"investor_in", "equity_stake", "equity_option"}


def _data_freshness(today: date | None = None) -> dict:
    """How old the curated data is. Returned by every tool, so the agent can
    say "as of ..." and never presents an old snapshot as today's facts."""
    age = ((today or date.today()) - date.fromisoformat(DATA_AS_OF)).days
    info = {"data_as_of": DATA_AS_OF, "age_days": age}
    if age > STALE_AFTER_DAYS:
        info["warning"] = (
            f"The graph data is {age} days old. Deals, stakes and listings may have "
            "changed: tell the user, and check search_news before relying on it."
        )
    return info


def _totals_by_counterparty(node: str) -> dict:
    """Dollar totals per counterparty, kept apart by kind and by status. Summed
    here, in code, so the LLM never adds a firm amount to a ceiling. Amounts
    with status not_final are left out."""
    totals: dict = {}
    for rel in RELATIONSHIPS:
        if node not in (rel["source"], rel["target"]):
            continue
        if rel["amount_usd_b"] is None or rel["status"] == "not_final":
            continue
        other = rel["target_name"] if rel["source"] == node else rel["source_name"]
        kind = "investment" if rel["relation"] in INVESTMENT_RELATIONS else "commercial"
        bucket = totals.setdefault(other, {}).setdefault(f"{kind}_usd_b", {})
        bucket[rel["status"]] = round(bucket.get(rel["status"], 0) + rel["amount_usd_b"], 2)
    return totals


def build_graph() -> nx.MultiDiGraph:
    g = nx.MultiDiGraph()
    for rel in RELATIONSHIPS:
        g.add_node(rel["source"], name=rel["source_name"])
        g.add_node(rel["target"], name=rel["target_name"])
        g.add_edge(
            rel["source"], rel["target"],
            relation=rel["relation"],
            amount_usd_b=rel["amount_usd_b"],
            status=rel["status"],
            date=rel["date"],
            description=rel["description"],
            source_url=rel["source_url"],
            reported_by=rel["reported_by"],
        )
    return g


GRAPH = build_graph()


def _resolve(name_or_id: str) -> str | None:
    """Case-insensitive match against node id or display name."""
    needle = name_or_id.strip().lower()
    for node_id, data in GRAPH.nodes(data=True):
        if node_id.lower() == needle or data.get("name", "").lower() == needle:
            return node_id
    # fall back to substring match
    for node_id, data in GRAPH.nodes(data=True):
        if needle in node_id.lower() or needle in data.get("name", "").lower():
            return node_id
    return None


def _edge_summary(a: str, b: str, data: dict) -> dict:
    return {
        "from": GRAPH.nodes[a]["name"],
        "to": GRAPH.nodes[b]["name"],
        "relation": data["relation"],
        "meaning": _sentence(a, b, data),
        "amount_usd_b": data["amount_usd_b"],
        "status": data["status"],
        "date": data["date"],
        "description": data["description"],
        "source_url": data["source_url"],
    }


# Full sentences, not arrows: a live run read "OpenAI --equity_option--> AMD"
# backwards and told the user that AMD holds an option on OpenAI.
RELATION_SENTENCES = {
    "investor_in": "{a} invested in {b}",
    "equity_stake": "{a} owns shares of {b}",
    "equity_option": "{a} holds an option to buy shares of {b}",
    "revenue_share": "{a} pays a share of its revenue to {b}",
    "compute_supplier": "{a} sells computing capacity to {b}",
    "chip_supplier": "{a} supplies chips to {b}",
    "joint_venture_partner": "{a} is a partner in {b}",
}

# Only completed money was "invested".
INVESTMENT_BY_STATUS = {
    "completed": "{a} invested in {b}",
    "committed": "{a} agreed to invest in {b}",
    "up_to": "{a} may invest more in {b}, up to a limit",
    "not_final": "{a} announced an intention to invest in {b}, never finalized",
}


def _sentence(u: str, v: str, data: dict) -> str:
    template = RELATION_SENTENCES[data["relation"]]
    if data["relation"] == "investor_in":
        template = INVESTMENT_BY_STATUS[data["status"]]
    text = template.format(a=GRAPH.nodes[u]["name"], b=GRAPH.nodes[v]["name"])
    amount = data["amount_usd_b"]
    detail = data["status"] if amount is None else f"{data['status']}, ${amount:g}B"
    return f"{text} ({detail})"


def _links(a: str, b: str) -> list[str]:
    """Every relationship between two companies, in both directions."""
    return [
        _sentence(u, v, d)
        for u, v in ((a, b), (b, a))
        if GRAPH.has_edge(u, v)
        for d in GRAPH.get_edge_data(u, v).values()
    ]


@tool
def list_companies() -> dict:
    """
    List every company/entity known to the graph, with its canonical id and
    display name. Call this first if unsure how a company is named in the
    graph before calling get_relationships or trace_exposure.
    """
    return {
        "companies": sorted(
            {data["name"] for _, data in GRAPH.nodes(data=True)}
        ),
        "freshness": _data_freshness(),
    }


@tool
def get_relationships(company: str) -> dict:
    """
    Get every direct (1-hop) relationship a company has in the graph — both
    what it does TO other companies (investor in, supplies compute to...)
    and what other companies do TO it. Each relationship includes the dollar
    amount (if reported), its status, date, and a source_url for verification.

    status: completed (invested/held), committed (firm, signed or announced),
    up_to (a ceiling: conditional or cancellable), not_final (intention only).
    totals_by_counterparty is already summed per status: quote those numbers,
    never add amounts yourself and never merge two statuses into one figure.
    """
    node = _resolve(company)
    if node is None:
        return {"error": f"'{company}' not found in the graph. Call list_companies to see valid names."}

    outgoing = [_edge_summary(node, v, d) for _, v, d in GRAPH.out_edges(node, data=True)]
    incoming = [_edge_summary(u, node, d) for u, _, d in GRAPH.in_edges(node, data=True)]
    return {
        "company": GRAPH.nodes[node]["name"],
        "relationships_from_this_company": outgoing,
        "relationships_to_this_company": incoming,
        "totals_by_counterparty": _totals_by_counterparty(node),
        "freshness": _data_freshness(),
    }


@tool
def trace_exposure(company: str, max_hops: int = 2) -> dict:
    """
    Trace who is exposed to `company` within `max_hops` steps of the graph —
    answers "if this company collapsed, who would be affected, and how
    directly (how many hops away)". Treats every relationship as a symmetric
    exposure link (an investor loses value, a compute customer loses supply,
    a supplier loses a customer — all are "exposure", just different kinds).

    Returns companies grouped by hop-distance. `reached_through` lists every
    company one step closer that links to it, and `connected_via` the
    relationships themselves, so the reasoning is checkable.
    """
    node = _resolve(company)
    if node is None:
        return {"error": f"'{company}' not found in the graph. Call list_companies to see valid names."}
    if max_hops < 1:
        max_hops = 1
    if max_hops > 4:
        max_hops = 4

    undirected = GRAPH.to_undirected(as_view=True)
    visited = {node}
    frontier = [node]
    hops_result: dict[int, list[dict]] = {}

    for hop in range(1, max_hops + 1):
        # Collect EVERY route into each company found at this distance, not only
        # the first one: how many separate links lead to it is part of the answer.
        routes: dict[str, dict[str, list[str]]] = {}
        for current in frontier:
            for neighbor in undirected.neighbors(current):
                if neighbor not in visited:
                    routes.setdefault(neighbor, {})[current] = _links(current, neighbor)
        visited.update(routes)
        frontier = list(routes)
        hop_entries = [
            {
                "company": GRAPH.nodes[company]["name"],
                "reached_through": [GRAPH.nodes[c]["name"] for c in via],
                "connected_via": [link for links in via.values() for link in links],
            }
            for company, via in routes.items()
        ]
        if hop_entries:
            hops_result[hop] = hop_entries
        if not frontier:
            break

    return {
        "origin": GRAPH.nodes[node]["name"],
        "max_hops_requested": max_hops,
        "exposure_by_hop": hops_result,
        "freshness": _data_freshness(),
    }
