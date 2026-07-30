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

import networkx as nx
from langchain_core.tools import tool

from seed_data import RELATIONSHIPS


def build_graph() -> nx.MultiDiGraph:
    g = nx.MultiDiGraph()
    for rel in RELATIONSHIPS:
        g.add_node(rel["source"], name=rel["source_name"])
        g.add_node(rel["target"], name=rel["target_name"])
        g.add_edge(
            rel["source"], rel["target"],
            relation=rel["relation"],
            amount_usd_b=rel["amount_usd_b"],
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
        "amount_usd_b": data["amount_usd_b"],
        "date": data["date"],
        "description": data["description"],
        "source_url": data["source_url"],
    }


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
        )
    }


@tool
def get_relationships(company: str) -> dict:
    """
    Get every direct (1-hop) relationship a company has in the graph — both
    what it does TO other companies (investor in, supplies compute to...)
    and what other companies do TO it. Each relationship includes the dollar
    amount (if reported), date, and a source_url for verification.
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
    }


@tool
def trace_exposure(company: str, max_hops: int = 2) -> dict:
    """
    Trace who is exposed to `company` within `max_hops` steps of the graph —
    answers "if this company collapsed, who would be affected, and how
    directly (how many hops away)". Treats every relationship as a symmetric
    exposure link (an investor loses value, a compute customer loses supply,
    a supplier loses a customer — all are "exposure", just different kinds).

    Returns companies grouped by hop-distance, each with the specific chain
    of relationships connecting them back to `company` (so the reasoning is
    checkable, not just a bare list of names).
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
        next_frontier = []
        hop_entries = []
        for current in frontier:
            for neighbor in undirected.neighbors(current):
                if neighbor in visited:
                    continue
                visited.add(neighbor)
                next_frontier.append(neighbor)
                # collect the actual relation(s) connecting current -> neighbor
                edge_data = []
                if GRAPH.has_edge(current, neighbor):
                    edge_data += [
                        f"{GRAPH.nodes[current]['name']} --{d['relation']}--> {GRAPH.nodes[neighbor]['name']}"
                        for d in GRAPH.get_edge_data(current, neighbor).values()
                    ]
                if GRAPH.has_edge(neighbor, current):
                    edge_data += [
                        f"{GRAPH.nodes[neighbor]['name']} --{d['relation']}--> {GRAPH.nodes[current]['name']}"
                        for d in GRAPH.get_edge_data(neighbor, current).values()
                    ]
                hop_entries.append({
                    "company": GRAPH.nodes[neighbor]["name"],
                    "connected_via": edge_data,
                })
        if hop_entries:
            hops_result[hop] = hop_entries
        frontier = next_frontier
        if not frontier:
            break

    return {
        "origin": GRAPH.nodes[node]["name"],
        "max_hops_requested": max_hops,
        "exposure_by_hop": hops_result,
    }
