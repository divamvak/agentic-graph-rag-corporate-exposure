"""
market_tools.py — grounds graph traversal in REAL stock price data (yfinance),
so "how much would company Y be affected" has an actual number behind it
instead of a qualitative guess.

Two things, kept deliberately separate:
  1. ACTUAL price move — what really happened to a stock over a period.
  2. HISTORICAL correlation — how tightly two stocks' daily returns have
     moved together historically (Pearson correlation of daily returns,
     same deterministic approach as `btc_correlation` in this workspace's
     crypto-signal-agent project: stdlib `statistics.correlation`, no
     numpy/scipy needed, returns None on a zero-variance/insufficient-data
     series instead of crashing).

This is NOT a predictive model. Correlation describes how two stocks have
historically co-moved — it is not a causal estimate of "if X drops 8%, Y
will drop 0.6*8%". The agent is instructed to present it as evidence, not
a forecast.

Coverage gap (real, not hidden): private companies in the graph (OpenAI, MGX,
Nscale, Lambda, the Stargate JV) have no public stock — TICKERS simply omits
them, and tools report that plainly rather than guessing a proxy.

Recently listed companies are a second gap: Anthropic (ANT) has traded since
2026-11-19. With fewer than MIN_HISTORY_DAYS shared daily returns, correlation
and beta are omitted, not shown as if they were reliable.
"""

import statistics
from functools import lru_cache

import yfinance as yf
from langchain_core.tools import tool

from graph_tools import GRAPH, _resolve, trace_exposure

MIN_HISTORY_DAYS = 60

# Only nodes with a real, tradable public stock. Private companies (openai,
# mgx, nscale, lambda) and the stargate joint venture are deliberately absent.
TICKERS = {
    "anthropic": "ANT",   # Nasdaq, since 2026-11-19
    "spacex": "SPCX",     # Nasdaq; includes xAI since the 2026 merger
    "microsoft": "MSFT",
    "nvidia": "NVDA",
    "oracle": "ORCL",
    "amazon": "AMZN",
    "google": "GOOGL",
    "amd": "AMD",
    "broadcom": "AVGO",
    "akamai": "AKAM",
    "coreweave": "CRWV",
    "softbank": "9984.T",  # Tokyo Stock Exchange
}


@lru_cache(maxsize=64)
def _daily_closes(ticker: str, period: str) -> dict[str, float]:
    """
    Cached per (ticker, period) for the lifetime of one agent run/process —
    multiple tools (correlated_exposure, estimate_price_impact,
    check_unusual_move) commonly re-fetch the SAME origin ticker's history
    within a single question; this avoids redundant yfinance HTTP round
    trips (the actual latency bottleneck here, per cost-latency review —
    much bigger than the LLM call overhead). No cross-run persistence/TTL
    needed: each `agent.py` invocation is a fresh process, so "latest price"
    staleness across runs is a non-issue.
    """
    hist = yf.Ticker(ticker).history(period=period)
    if hist.empty:
        return {}
    return {
        idx.strftime("%Y-%m-%d"): float(close)
        for idx, close in hist["Close"].items()
        if close == close  # skip NaN rows (e.g. market holidays)
    }


def _pct_change(closes: dict[str, float]) -> float | None:
    if len(closes) < 2:
        return None
    dates = sorted(closes)
    first, last = closes[dates[0]], closes[dates[-1]]
    if first == 0:
        return None
    return round((last - first) / first * 100, 2)


def _daily_returns(closes: dict[str, float]) -> list[float]:
    dates = sorted(closes)
    values = [closes[d] for d in dates]
    return [
        (values[i] - values[i - 1]) / values[i - 1]
        for i in range(1, len(values))
        if values[i - 1] != 0
    ]


def _correlation(closes_a: dict[str, float], closes_b: dict[str, float]) -> float | None:
    common = sorted(set(closes_a) & set(closes_b))
    if len(common) < 4:
        return None
    a = [closes_a[d] for d in common]
    b = [closes_b[d] for d in common]
    ra = [(a[i] - a[i - 1]) / a[i - 1] for i in range(1, len(a)) if a[i - 1] != 0]
    rb = [(b[i] - b[i - 1]) / b[i - 1] for i in range(1, len(b)) if b[i - 1] != 0]
    if len(ra) < 3 or len(rb) < 3 or len(ra) != len(rb):
        return None
    try:
        return round(statistics.correlation(ra, rb), 3)
    except statistics.StatisticsError:
        return None  # zero-variance series (flat price)


def _aligned_returns(closes_origin: dict[str, float], closes_target: dict[str, float]) -> tuple[list[float], list[float]]:
    """Daily returns for both series, aligned on shared dates only."""
    common = sorted(set(closes_origin) & set(closes_target))
    if len(common) < 5:
        return [], []
    o = [closes_origin[d] for d in common]
    t = [closes_target[d] for d in common]
    ro = [(o[i] - o[i - 1]) / o[i - 1] for i in range(1, len(o)) if o[i - 1] != 0]
    rt = [(t[i] - t[i - 1]) / t[i - 1] for i in range(1, len(t)) if t[i - 1] != 0]
    n = min(len(ro), len(rt))
    return ro[:n], rt[:n]


def _beta(target_returns: list[float], origin_returns: list[float]) -> float | None:
    """beta of target on origin = Cov(target, origin) / Var(origin)."""
    if len(origin_returns) < 3 or len(origin_returns) != len(target_returns):
        return None
    try:
        var_o = statistics.variance(origin_returns)
        if var_o == 0:
            return None
        mean_o = statistics.fmean(origin_returns)
        mean_t = statistics.fmean(target_returns)
        cov = sum((o - mean_o) * (t - mean_t) for o, t in zip(origin_returns, target_returns)) / (len(origin_returns) - 1)
        return round(cov / var_o, 3)
    except statistics.StatisticsError:
        return None


def _percentile_threshold(values: list[float], percentile: float) -> float | None:
    """Value at `percentile` (0-1) of the sorted absolute values — the same
    definition of "unusual move" used both for tail-conditional beta and for
    check_unusual_move, so the two stay consistent with each other."""
    if not values:
        return None
    abs_sorted = sorted(abs(v) for v in values)
    return abs_sorted[min(int(len(abs_sorted) * percentile), len(abs_sorted) - 1)]


def _tail_subset(origin_returns: list[float], target_returns: list[float], percentile: float = 0.85) -> tuple[list[float], list[float]]:
    """Only the days where the origin itself moved more than usual (tail/stress days)."""
    threshold = _percentile_threshold(origin_returns, percentile)
    if threshold is None:
        return [], []
    idx = [i for i, r in enumerate(origin_returns) if abs(r) >= threshold]
    return [origin_returns[i] for i in idx], [target_returns[i] for i in idx]


def _short_history_note(days: int) -> str:
    return (
        f"Only {days} shared daily returns (need >={MIN_HISTORY_DAYS}), e.g. because of a recent "
        "listing: correlation/beta omitted. Any price change covers only the days available."
    )


@tool
def get_stock_price_move(company: str, period: str = "5d") -> dict:
    """
    Get a public company's ACTUAL stock price change over `period` (yfinance
    period string, e.g. "1d", "5d", "1mo", "3mo", "6mo", "1y"). If the
    company is privately held (e.g. OpenAI, MGX) or is the
    Stargate joint venture, reports that plainly — there is no stock price.
    """
    node = _resolve(company)
    if node is None:
        return {"error": f"'{company}' not found in the graph."}
    ticker = TICKERS.get(node)
    if ticker is None:
        return {
            "company": GRAPH.nodes[node]["name"],
            "publicly_traded": False,
            "note": "Privately held (or a joint venture) — no public stock price exists.",
        }
    closes = _daily_closes(ticker, period)
    if not closes:
        return {"error": f"No price data returned for {ticker} (yfinance)."}
    return {
        "company": GRAPH.nodes[node]["name"],
        "ticker": ticker,
        "publicly_traded": True,
        "period": period,
        "pct_change": _pct_change(closes),
        "latest_close": closes[max(closes)],
        "latest_date": max(closes),
    }


@tool
def correlated_exposure(company: str, max_hops: int = 2, period: str = "6mo") -> dict:
    """
    Combine graph traversal with REAL market data: for `company` and every
    other company reachable within `max_hops` in the exposure graph, report
    (a) that company's actual stock price change over `period`, and (b) the
    historical correlation of its daily returns with `company`'s daily
    returns over the same period — both computed from real yfinance price
    history, not estimated. Only covers companies that are publicly traded;
    privately held companies in the path are listed but marked as having no
    price data. Use this when the user asks "how much" a collapse/move would
    affect connected companies, not just "who" is exposed.
    """
    node = _resolve(company)
    if node is None:
        return {"error": f"'{company}' not found in the graph."}
    origin_ticker = TICKERS.get(node)
    if origin_ticker is None:
        return {
            "error": f"{GRAPH.nodes[node]['name']} is not publicly traded — "
                     "no price history exists to correlate against."
        }

    exposure = trace_exposure.invoke({"company": company, "max_hops": max_hops})
    origin_closes = _daily_closes(origin_ticker, period)
    origin_move = _pct_change(origin_closes)

    results = []
    for hop, entries in exposure.get("exposure_by_hop", {}).items():
        for entry in entries:
            neighbor_node = _resolve(entry["company"])
            neighbor_ticker = TICKERS.get(neighbor_node) if neighbor_node else None
            if neighbor_ticker is None:
                results.append({
                    "company": entry["company"],
                    "hops": hop,
                    "connected_via": entry["connected_via"],
                    "publicly_traded": False,
                })
                continue
            neighbor_closes = _daily_closes(neighbor_ticker, period)
            shared_days = len(_aligned_returns(origin_closes, neighbor_closes)[0])
            enough = shared_days >= MIN_HISTORY_DAYS
            results.append({
                "company": entry["company"],
                "ticker": neighbor_ticker,
                "hops": hop,
                "connected_via": entry["connected_via"],
                "publicly_traded": True,
                "pct_change_same_period": _pct_change(neighbor_closes),
                "shared_history_days": shared_days,
                "historical_return_correlation": (
                    _correlation(origin_closes, neighbor_closes) if enough else None
                ),
                **({} if enough else {"note": _short_history_note(shared_days)}),
            })

    return {
        "origin": GRAPH.nodes[node]["name"],
        "origin_ticker": origin_ticker,
        "origin_pct_change": origin_move,
        "period": period,
        "connected_companies": results,
    }


@tool
def check_unusual_move(company: str, period: str = "6mo") -> dict:
    """
    Check whether `company`'s MOST RECENT single-day price move is unusual
    relative to its own trading history over `period` — i.e. whether today
    is a "stress day" for this stock (same 85th-percentile-of-own-history
    definition used by estimate_price_impact's tail-conditional beta, so the
    two stay consistent). Use this FIRST when asked to "check" a company for
    unusual activity: if is_unusual is true, follow up with search_news to
    find out why, then trace_exposure/correlated_exposure/estimate_price_impact
    to reason about which connected companies would plausibly be affected.
    Privately held companies have no price — reports that plainly.
    """
    node = _resolve(company)
    if node is None:
        return {"error": f"'{company}' not found in the graph."}
    ticker = TICKERS.get(node)
    if ticker is None:
        return {
            "company": GRAPH.nodes[node]["name"],
            "publicly_traded": False,
            "note": "Privately held (or a joint venture) — no stock price exists to check.",
        }

    closes = _daily_closes(ticker, period)
    returns = _daily_returns(closes)
    if len(returns) < 6:
        return {"error": f"Not enough price history for {ticker} to establish a baseline."}

    latest_return = returns[-1]
    history = returns[:-1]  # threshold from prior days only, not including today
    threshold = _percentile_threshold(history, 0.85)
    is_unusual = threshold is not None and abs(latest_return) >= threshold
    percentile_rank = round(
        sum(1 for r in history if abs(r) <= abs(latest_return)) / len(history) * 100
    )

    result = {
        "company": GRAPH.nodes[node]["name"],
        "ticker": ticker,
        "baseline_days": len(history),
        "latest_date": max(closes),
        "latest_daily_pct_change": round(latest_return * 100, 2),
        "is_unusual_move": is_unusual,
        "percentile_vs_own_history": percentile_rank,
        "note": (
            f"Today's move is larger than {percentile_rank}% of this company's daily moves "
            f"over the last {period}." if is_unusual else
            f"Within normal range — larger than only {percentile_rank}% of recent daily moves."
        ),
    }
    if len(history) < MIN_HISTORY_DAYS:
        result["baseline_warning"] = (
            f"Baseline is only {len(history)} trading days: treat 'unusual' as a weak signal."
        )
    return result


@tool
def estimate_price_impact(origin: str, target: str, period: str = "6mo") -> dict:
    """
    Estimate how much `target`'s stock would move given `origin`'s ACTUAL
    latest DAILY price move, using historical beta of daily returns (regression sensitivity) —
    NOT correlation. Two estimates are returned when possible:

    - full_period: beta computed from ALL trading days in `period`.
    - tail_conditional: beta computed ONLY from days where `origin` itself
      had an unusually large move (its own ~85th percentile) — because
      everyday co-movement and crisis/collapse co-movement are often
      different (correlations tend to rise in stress). Only returned if
      at least 8 such days exist in the window; otherwise omitted with a
      note, rather than showing a beta computed from a handful of points.

    `period` is only the window beta is measured on. Beta comes from daily
    returns, so it is applied to a one-day move, never to the change over the
    whole period. If the two stocks share too little history (recent IPO),
    no beta is returned.

    If `origin` OR `target` is a privately held company (e.g. OpenAI,
    MGX) or the Stargate joint venture, NO price-based
    estimate is possible — there is no stock to compute a beta against.
    This tool returns that fact plainly instead of guessing. In that case,
    call get_relationships or trace_exposure instead and build a
    qualitative, dollar-amount-grounded narrative from the graph data
    (use totals_by_counterparty, and keep the statuses apart).

    Always report R² (= correlation²) alongside beta: it measures how much
    of the DAILY co-movement is explained — not a guarantee, and it says
    nothing about tail/crisis behavior (that's what tail_conditional is for).
    Present both estimates as historically-implied, never as a forecast.
    """
    origin_node, target_node = _resolve(origin), _resolve(target)
    if origin_node is None:
        return {"error": f"'{origin}' not found in the graph."}
    if target_node is None:
        return {"error": f"'{target}' not found in the graph."}

    origin_ticker = TICKERS.get(origin_node)
    target_ticker = TICKERS.get(target_node)
    if origin_ticker is None or target_ticker is None:
        private = GRAPH.nodes[origin_node]["name"] if origin_ticker is None else GRAPH.nodes[target_node]["name"]
        return {
            "estimate_possible": False,
            "reason": f"{private} is privately held (or a joint venture) — no stock price exists, "
                      "so no beta/price-impact estimate can be computed in either direction. "
                      "Use get_relationships/trace_exposure for a qualitative, dollar-grounded exposure narrative instead.",
        }

    origin_closes = _daily_closes(origin_ticker, period)
    target_closes = _daily_closes(target_ticker, period)
    if not origin_closes or not target_closes:
        return {"error": "No price data returned from yfinance for one or both tickers."}

    origin_returns = _daily_returns(origin_closes)
    if not origin_returns:
        return {"error": f"Not enough price history for {origin_ticker}."}
    origin_move = round(origin_returns[-1] * 100, 2)
    ro, rt = _aligned_returns(origin_closes, target_closes)
    if len(ro) < MIN_HISTORY_DAYS:
        return {
            "origin": GRAPH.nodes[origin_node]["name"],
            "target": GRAPH.nodes[target_node]["name"],
            "estimate_possible": False,
            "origin_latest_daily_pct_change": origin_move,
            "origin_latest_date": max(origin_closes),
            "reason": _short_history_note(len(ro)),
        }

    full_beta = _beta(rt, ro)
    full_r2 = None
    corr = _correlation(origin_closes, target_closes)
    if corr is not None:
        full_r2 = round(corr ** 2, 3)

    tail_ro, tail_rt = _tail_subset(ro, rt)
    tail_beta = _beta(tail_rt, tail_ro) if len(tail_ro) >= 8 else None
    tail_n = len(tail_ro)

    result = {
        "origin": GRAPH.nodes[origin_node]["name"],
        "target": GRAPH.nodes[target_node]["name"],
        "estimate_possible": True,
        "beta_window": period,
        "origin_latest_daily_pct_change": origin_move,
        "origin_latest_date": max(origin_closes),
        "sample_size_days": len(ro),
        "full_period_beta": full_beta,
        "full_period_r_squared": full_r2,
        "full_period_estimated_target_daily_pct_change": (
            round(full_beta * origin_move, 2) if full_beta is not None and origin_move is not None else None
        ),
        "tail_conditional_beta": tail_beta,
        "tail_conditional_sample_size": tail_n,
        "tail_conditional_estimated_target_daily_pct_change": (
            round(tail_beta * origin_move, 2) if tail_beta is not None and origin_move is not None else None
        ),
    }
    if tail_beta is None:
        result["tail_conditional_note"] = (
            f"Only {tail_n} stress-day observations in this window (need >=8) — tail estimate omitted, not shown as unreliable number."
        )
    return result
