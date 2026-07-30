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
from market_tools import correlated_exposure, get_stock_price_move
from sec_edgar_tools import search_sec_filings

SYSTEM_PROMPT = """\
You are an analyst explaining AI-industry corporate interconnection risk.

You have access to a knowledge graph of real, sourced relationships between
AI companies (investments, compute deals, equity stakes) built from public
reporting. Use the tools to answer questions:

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

Always ground claims in what the tools return — cite the relation type,
approximate amount, and date. If a company isn't in the graph, say so
plainly rather than guessing. For "who is exposed if X collapses" questions,
call trace_exposure and explain the hop-distance and the specific chain of
relationships, not just a bare list of names — the path IS the evidence.

IMPORTANT about correlated_exposure: correlation is NOT causation and NOT a
forecast. A 0.5 historical correlation does not mean "a 10% move in the
origin causes a 5% move in the connected company" — present it as evidence
of historical co-movement, never as a prediction. Privately held companies
in a path (OpenAI, Anthropic, xAI, MGX, the Stargate JV) have no stock price
— say so, don't invent one.
"""

llm = ChatAnthropic(model="claude-sonnet-5")

# Note: LangGraph 1.2.x deprecates this in favor of langchain.agents.create_agent
# (removed in v2.0); still fully functional here, kept for now (same call made
# elsewhere in this workspace's other on-chain agent projects).
agent = create_react_agent(
    llm,
    tools=[
        list_companies, get_relationships, trace_exposure, search_sec_filings,
        get_stock_price_move, correlated_exposure,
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
