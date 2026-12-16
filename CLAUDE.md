# CLAUDE.md

Guidance for working in this repository.

> Educational **agentic Graph RAG** project — standalone, not connected to any
> other project in this workspace. Comments/docs in English (GitHub-bound).

## What this is

A knowledge graph of AI-industry corporate relationships (investments,
compute-supply deals, equity stakes — e.g. Microsoft↔OpenAI, Nvidia↔OpenAI,
OpenAI↔Oracle, OpenAI↔CoreWeave, Amazon/Google↔Anthropic) queried by an LLM
agent that does multi-hop reasoning over it. The point of the project: this
is a case where Graph RAG is genuinely necessary — flat vector search over
news text cannot answer "if company X collapsed, who is exposed and by how
many hops", because that answer depends on graph structure (paths, degree,
centrality), not semantic similarity to any single document.

## Data: why hand-curated + SEC EDGAR, not a scraped pipeline

Two candidate "ready-made" graph sources were evaluated and rejected first:

- **Wikidata** — live-checked: OpenAI's entity has *zero* claims connecting
  it to Microsoft/Nvidia/Oracle/CoreWeave/SoftBank. Wikidata covers stable,
  old corporate facts well; it lags badly on fast-moving 2024-2026 AI deals.
- A fully automated scrape-the-news pipeline was rejected as unreliable
  (unverifiable, noisy) for a project whose entire point is trustworthy
  multi-hop claims.

**What we do instead:** the real graph of major AI deals is small (~60
edges) and well documented. `seed_data.py` hand-curates it, but every edge is
**grounded in a citable source** — preferably an SEC filing (10-K/8-K) from
whichever side of the deal is a public company (Microsoft, Nvidia, Oracle,
Amazon, Google, SoftBank, CoreWeave). OpenAI has no public filings yet, but its
major deals are visible through the public counterparty's disclosures.
Anthropic (ANT) and SpaceX incl. xAI (SPCX) are listed since 2026. `sec_edgar_tools.py` provides
a full-text search helper to look up and cite the underlying filing.

**SEC EDGAR access:** free, no API key, but the SEC's "Fair Access" policy
*requires* every request to carry a descriptive `User-Agent` header (a real
name/contact) — untagged requests get a `403`. Set `SEC_EDGAR_USER_AGENT` in
`.env` (see `.env.example`). This is a hard requirement, not optional.

## Architecture

```
seed_data.py       — hand-curated relationships (company, relation, target,
                      amount, status, date, source_url) + DATA_AS_OF, the
                      ground truth of the graph
sec_edgar_tools.py — SEC EDGAR full-text search, for citing/verifying edges
graph_tools.py      — networkx graph built from seed_data.py + @tool functions
                      (list_companies, get_relationships, trace_exposure) for the agent
market_tools.py     — yfinance-backed tools (get_stock_price_move,
                      correlated_exposure, estimate_price_impact): grounds
                      "how much" questions in real price history. TICKERS
                      only covers publicly traded nodes on purpose — never
                      invent a proxy price for a private company.
                      estimate_price_impact uses BETA (regression), not raw
                      correlation, with a full-period AND a tail-conditional
                      variant (only origin's own biggest-move days — everyday
                      and crisis co-movement differ). Reviewed via a Fable
                      second-opinion pass (30 Jul 2026) before implementing —
                      rejected relationship-type/hop-decay multipliers as
                      unfounded invented constants; beta is always computed
                      DIRECTLY origin→target regardless of hop count, with
                      the graph path kept separate as the "why", not folded
                      into the number.
                      check_unusual_move flags whether the LATEST daily move
                      is a stress day relative to the company's own history
                      (same 85th-percentile definition as the tail beta,
                      shared via `_percentile_threshold`).
                      Beta is daily, so it is applied to the latest DAILY
                      move only. Below MIN_HISTORY_DAYS (60) shared returns,
                      beta/correlation are omitted (recent IPOs).
news_tools.py       — search_news: free Google News RSS (no key), used to
                      explain WHY a move happened before reasoning about
                      ripple effects.
agent.py            — LangGraph agent (create_react_agent) wired to all
                      nine tools, answers natural-language multi-hop
                      exposure questions, both qualitative (who) and
                      quantitative (how much, public-to-public pairs only).
                      Also handles "check company X" prompts by chaining
                      check_unusual_move -> search_news -> exposure tools on
                      its own (agentic, not a hardcoded pipeline) — live
                      test caught a real CoreWeave-Anthropic loan missing
                      from seed_data.py and reported the gap plainly.
```

## Conventions

- Amounts carry a `status`. Never add different statuses together, never store
  a whole round as one investor's amount, and keep only the newest figure of a
  contract. Totals are computed in `graph_tools.py`, not by the LLM.
- Update `DATA_AS_OF` only after re-checking the whole list.
- Run `.venv/bin/python -m unittest discover tests` after any change.
- `.venv/bin/python` always (bare `python` not on PATH).
- `load_dotenv()` — `.env` is gitignored, `.env.example` documents the shape.
- LLM: `claude-sonnet-5` via `langchain-anthropic`, no `temperature=` kwarg
  (removed on Opus 4.7+/Sonnet 5 — sending it 400s).
- This is a **read-only / analysis** agent — no side effects, no writes to
  any external system. Nothing here should ever need a "careful" flag.
- Not a scraping pipeline: `seed_data.py` is edited by hand when new deals
  are added, each entry must carry a `source_url`. Do not auto-scrape news
  into it — that would silently break the "grounded claim" guarantee that is
  the entire point of this project.
