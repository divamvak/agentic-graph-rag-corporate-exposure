# AI Bubble Exposure Graph RAG

An **agentic Graph RAG** system that answers a question flat vector search
cannot: *"if AI company X collapsed, who would be exposed, and how directly?"*

It builds a knowledge graph of real, sourced corporate relationships between
major AI companies — investments, compute-supply deals, equity stakes (e.g.
Microsoft↔OpenAI, Nvidia↔OpenAI, Amazon↔Anthropic, Google↔Anthropic) — and
lets an LLM agent traverse it to trace multi-hop contagion/exposure risk.

## Why Graph RAG, specifically

A vector store retrieves documents *similar* to a query. It has no concept
of "2 hops away" or "shared investor" — those are properties of graph
**structure**, not text similarity. No single document says "Anthropic is
exposed to an OpenAI collapse" — that fact only exists once you connect
"Amazon invests in OpenAI" with "Amazon invests in and supplies Anthropic."
This project is small on purpose: it's built to make that distinction
concrete and testable, not to be exhaustive.

## Data: hand-curated, not scraped — and why

Two "already-built" graph sources were considered and rejected first:

- **Wikidata** — live-checked before building this: OpenAI's Wikidata entity
  has *zero* claims connecting it to Microsoft, Nvidia, Oracle, CoreWeave, or
  SoftBank. Wikidata is strong on old, stable corporate facts and weak on
  fast-moving 2024-2026 AI deals.
- **A scraped news pipeline** — rejected: unverifiable, noisy, and this
  project's entire value proposition is trustworthy multi-hop claims.

Instead, `seed_data.py` hand-curates the ~60 relationships that make up the
real, heavily-reported deal web of this era — each one with a `source_url`
(company announcements, press coverage, Wikipedia) and a `status`. For a
stronger, primary-source citation, `sec_edgar_tools.py` looks up the actual
SEC 10-K/8-K filing behind any relationship where one side is a public
company (Microsoft, Nvidia, Oracle, Amazon, Google, AMD, Broadcom, Akamai —
a private company like OpenAI has no public filings yet, but its major deals
are visible through the public counterparty's disclosures).

## Architecture

```
seed_data.py       — the ground truth: hand-curated relationships (company,
                      relation, target, amount, date, source_url)
graph_tools.py      — builds a networkx graph from seed_data.py, exposes
                      @tool functions: list_companies, get_relationships,
                      trace_exposure (multi-hop traversal)
sec_edgar_tools.py  — search_sec_filings: free SEC EDGAR full-text search,
                      to cite/verify a relationship against a primary filing
market_tools.py     — grounds traversal in REAL stock data (yfinance):
                      get_stock_price_move (actual price change),
                      correlated_exposure (trace_exposure + historical
                      return-correlation for every publicly traded company
                      in the path), estimate_price_impact (historical BETA
                      — full-period and tail-conditional — applied to
                      origin's actual move, public-to-public pairs only),
                      and check_unusual_move (is today's move a stress day
                      relative to the company's own history?)
news_tools.py       — search_news: free Google News RSS lookup, so the
                      agent can find out WHY a move happened before
                      reasoning about ripple effects
agent.py            — LangGraph ReAct agent wired to all nine tools; when
                      asked to "check" a company, chains check_unusual_move
                      -> search_news -> trace_exposure/correlated_exposure/
                      estimate_price_impact on its own, end to end
```

The agent is **agentic**, not a fixed pipeline: it decides on its own how
many tool calls a question needs (e.g. resolve a name → trace 2 hops →
optionally verify one edge against SEC EDGAR), based on what it sees.

## Setup

```bash
uv sync
cp .env.example .env   # fill in ANTHROPIC_API_KEY and SEC_EDGAR_USER_AGENT
```

`SEC_EDGAR_USER_AGENT` is required by SEC EDGAR's "Fair Access" policy —
every request must self-identify with a real name + contact
(`"Your Name your@email.com"`), or the API returns `403`. No API key or
registration needed otherwise.

## Usage

```bash
.venv/bin/python agent.py "If OpenAI collapsed, who would be exposed and how?"
.venv/bin/python agent.py "How is Anthropic connected to OpenAI, if at all?"
.venv/bin/python agent.py "Verify the Microsoft-OpenAI relationship against an SEC filing."
.venv/bin/python agent.py "Which companies connected to Nvidia are most correlated with it, and how have their stocks actually moved over 6 months?"
.venv/bin/python agent.py "If Nvidia crashed hard, how would AMD be affected? And how would OpenAI be affected?"
.venv/bin/python agent.py "Check CoreWeave for any unusual price activity, explain why if so, and what it means for connected companies."
```

## Tests

Offline, with no API keys:

```bash
.venv/bin/python -m unittest discover tests
```

## Example

`trace_exposure("OpenAI", max_hops=3)` on the 2026-12-16 data:

| Distance | Companies |
|---|---|
| 1 hop | Microsoft, Nvidia, Amazon, SoftBank, Oracle, CoreWeave, Google, Broadcom, AMD, Stargate JV |
| 2 hops | Anthropic, SpaceX (incl. xAI), Nscale, Lambda, MGX |
| 3 hops | Akamai |

No edge links OpenAI to Anthropic. Anthropic appears at 2 hops because they
share seven direct partners: AMD, Amazon, Broadcom, CoreWeave, Google, Microsoft and Nvidia. That is the answer a vector search cannot give, because
no single document states it.

Amounts are summed in code and kept apart by status. For Amazon and OpenAI:
investment $15B `committed` and $35B `up_to`; cloud contract $138B `committed`.

## What changed in December 2026

The first version of the data (2026-07-30) was less than five months old and
already wrong. Reviewing it turned up two kinds of problems:

**The world moved.** Anthropic went public (Nasdaq: ANT, 2026-11-19) and xAI
became part of SpaceX (SPCX), but the tools still answered "privately held, no
stock price". Large compute contracts were missing.

**Some edges were wrong from the start:**

- "Up to $15B from Microsoft and Nvidia together" was stored as $15B each.
- Amazon's $50B in OpenAI was counted twice: once as talks, once as the deal.
- A $100B Nvidia letter of intent was added to real investments ("~$137B").
- Whole funding rounds were credited to a single investor.
- A $30B Azure purchase was stored as an Nvidia contract.

**Two tools had bugs:** `estimate_price_impact` applied a daily beta to a
six-month move, and `trace_exposure` kept only the first route it found to each
company.

**What prevents a repeat:** every amount has a `status` (`completed`,
`committed`, `up_to`, `not_final`), totals are computed in code per status, every
graph tool returns the age of the data and warns after 60 days, and offline
tests cover the double counting, the split investment and both tool bugs.

## Limitations (by design)

- **Exposure model is deliberately simple**: every relationship is treated
  as a symmetric "exposure link" for traversal, regardless of whether it's
  an investment, a supply contract, or an equity stake. The *type* is
  preserved on each edge so the agent can explain the mechanism, not just
  the fact of exposure — but this is not a financial risk model with real
  loss-given-default math.
- **A hand-curated snapshot, not a live feed.** Last full review: 2026-12-16
  (`DATA_AS_OF`). Amounts are approximate, and some sources disagree (for
  example on Microsoft's and Amazon's exact stakes). Figures from Anthropic's
  S-1 come from press coverage, not from the filing itself; use
  `search_sec_filings` to find the primary document.
- **Answer quality has not been measured.** The tests cover the data rules and
  the calculations, not the agent's written answers.
- **Selection bias.** The deals were collected around OpenAI and Anthropic, so
  those two sit at the center by design. That is not evidence about the market.
- Adding a new relationship means hand-editing `seed_data.py` with a real,
  checkable `source_url` — intentionally not an automated scrape, to keep
  every edge verifiable.
- **Correlation/beta are historical statistics, not forecasts.**
  `estimate_price_impact` uses beta (regression sensitivity), not raw
  correlation — including a *tail-conditional* beta computed only from the
  origin's own biggest-move days, since everyday co-movement and
  crisis-day co-movement often differ. It's omitted (not shown as an
  unreliable number) when fewer than 8 such days exist in the window. R² is
  always reported alongside so reliability is visible, not hidden.
  **It only works between two publicly traded companies with at least 60
  shared trading days.** If either side is privately held (OpenAI, MGX) or the
  Stargate JV, or listed too recently (Anthropic), the tool returns
  `estimate_possible: false` rather than inventing a number —
  the agent falls back to a qualitative, dollar-amount-grounded narrative
  from the graph itself instead.

## Disclaimer

Educational project. Not financial advice, not a systemic-risk model used
by any real institution, and not a substitute for actual due diligence.
