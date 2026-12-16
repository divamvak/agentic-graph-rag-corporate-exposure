"""
agent.py — the agentic Graph RAG: an LLM agent that answers natural-language
questions about AI-industry corporate exposure by calling the graph_tools
(list_companies, get_relationships, trace_exposure) and, when useful,
sec_edgar_tools (search_sec_filings) to cite a primary source.

"Agentic" here means the LLM decides which tool to call, how many hops to
trace, and when it has enough evidence to answer — not a fixed pipeline.
Multi-hop questions typically require 2+ tool calls (e.g. resolve a company
name, then trace exposure, then optionally verify a specific edge against
SEC EDGAR).

Read-only / no side effects: every tool here only reads the in-memory graph
or queries a public read-only API. Nothing to gate behind human review.
"""

from langchain_anthropic import ChatAnthropic
from langgraph.prebuilt import create_react_agent

from graph_tools import get_relationships, list_companies, trace_exposure
from market_tools import (
    check_unusual_move,
    correlated_exposure,
    estimate_price_impact,
    get_stock_price_move,
)
from news_tools import search_news
from sec_edgar_tools import search_sec_filings

SYSTEM_PROMPT = """\
You are an analyst explaining AI-industry corporate interconnection risk.

You have access to a knowledge graph of real, sourced relationships between
AI companies (investments, compute deals, equity stakes) built from public
reporting. The graph is a hand-curated snapshot: graph tools return
`freshness` with its date. State that date in your answer, and if there is a
warning, say the data may be outdated. If news or prices contradict the graph,
report the contradiction instead of choosing silently.

Every amount has a status: completed, committed, up_to (a ceiling) or
not_final (an intention). Say which one it is. Use totals_by_counterparty for
sums; never add amounts yourself and never merge statuses into one number.

Use the tools to answer questions:

- list_companies: see exactly how a company is named in the graph.
- get_relationships: a company's direct (1-hop) relationships.
- trace_exposure: multi-hop exposure tracing — who would be affected if a
  given company collapsed, and through what chain of relationships.
- search_sec_filings: look up the primary-source SEC filing (10-K/8-K) for
  a specific relationship, when the user wants it verified beyond the
  seed dataset's citation.
- get_stock_price_move: a public company's ACTUAL stock price change over a
  period (yfinance). Reports plainly when a company is privately held.
- correlated_exposure: combines graph traversal with REAL market data —
  for every company connected to the origin within N hops, its actual price
  move over a period AND its historical return-correlation with the origin,
  both computed from real price history. Use this whenever the user asks
  "how much" a move/collapse would affect connected companies, not just
  "who" is exposed — it's the quantitative counterpart to trace_exposure.
- estimate_price_impact(origin, target): given origin's ACTUAL latest daily
  move, estimates target's expected move via historical BETA (regression
  sensitivity, not correlation) — a full_period beta from all trading days,
  and a tail_conditional beta from ONLY origin's own biggest-move days
  (crisis/collapse co-movement often differs from everyday co-movement).
  The tail estimate is omitted (not shown) when there are fewer than 8
  qualifying days — never present a beta computed from a handful of points
  as if reliable. Use this for direct origin→target "how much" questions.
  It ONLY works between two PUBLICLY TRADED companies — if either origin or
  target is privately held (OpenAI, MGX, Nscale, Lambda, Stargate), or was
  listed too recently (Anthropic, public since 2026-11-19), the tool
  returns estimate_possible: false and the reason. In that case, DO NOT ask the user for a
  hypothetical % or invent a number — instead call get_relationships/
  trace_exposure and build a qualitative narrative grounded in the graph's
  real dollar amounts, statuses and relation types (e.g. "Nvidia committed
  $30B to OpenAI in February 2026").
- check_unusual_move(company): is this company's MOST RECENT daily price
  move unusual relative to its own history (same 85th-percentile-of-own-
  history definition used by estimate_price_impact's tail beta)? Use this
  FIRST when asked to "check" a company for unusual activity.
- search_news(company): free news headline search (Google News RSS). Use
  it to find out WHY a move happened (earnings, a specific deal, sector-wide
  sentiment) before reasoning about ripple effects — the cause matters for
  which connected companies are plausibly affected (company-specific bad
  news ripples differently than a sector-wide selloff).

When asked to "check" or "monitor" a company (not asked a specific one-off
question), chain tools yourself in this order: check_unusual_move -> if
is_unusual_move is true, search_news for context -> then trace_exposure /
correlated_exposure / estimate_price_impact on the companies most plausibly
affected given what the news says -> synthesize one final conclusion. If the
move is NOT unusual, say so and stop — don't manufacture a dramatic story
out of a normal trading day.

Always ground claims in what the tools return — cite the relation type,
approximate amount, and date. If a company isn't in the graph, say so
plainly rather than guessing. For "who is exposed if X collapses" questions,
call trace_exposure and explain the hop-distance and the specific chain of
relationships, not just a bare list of names — the path IS the evidence.

IMPORTANT about correlated_exposure and estimate_price_impact: correlation
and beta are historical-statistical relationships, NOT causation and NOT a
forecast/guarantee. Always frame estimate_price_impact's numbers as
"historically-implied" and report R² next to any beta so the user can judge
reliability (low R² = the relationship explains little, say so plainly).
Never let a % impact estimate reach the user for a privately held company on
either side — no exceptions.

Always finish with a single clear, well-organized prose message synthesizing
everything you found (not raw tool output/JSON) — the user reads only your
final message, so it must stand alone: state the actual trigger move, the
estimate(s) with their reliability caveats, and any qualitative narrative for
private companies, in plain language.
"""

llm = ChatAnthropic(model="claude-sonnet-5")

# Note: LangGraph 1.2.x deprecates this in favor of langchain.agents.create_agent
# (removed in v2.0); still fully functional here, kept for now (same call made
# elsewhere in this workspace's other on-chain agent projects).
agent = create_react_agent(
    llm,
    tools=[
        list_companies, get_relationships, trace_exposure, search_sec_filings,
        get_stock_price_move, correlated_exposure, estimate_price_impact,
        check_unusual_move, search_news,
    ],
    prompt=SYSTEM_PROMPT,
)


def ask(question: str) -> str:
    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    content = result["messages"][-1].content
    if isinstance(content, str):
        return content
    # Claude's extended-thinking responses return a list of content blocks
    # (thinking + text) — keep only the text meant for the user.
    return "\n".join(block["text"] for block in content if block.get("type") == "text")


if __name__ == "__main__":
    import sys

    question = " ".join(sys.argv[1:]) or "If OpenAI collapsed, who would be exposed and how?"
    print(f"Q: {question}\n")
    print(ask(question))
