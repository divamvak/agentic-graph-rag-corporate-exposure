"""
seed_data.py — the ground truth of the graph: hand-curated AI-industry
corporate relationships (investments, compute deals, equity stakes).

Why hand-curated instead of scraped: the real graph of major AI deals is
small (~60 edges) and heavily reported. A scraping pipeline would add noise
and unverifiable claims to a project whose entire point is trustworthy
multi-hop reasoning.

Hand-curated data has its own failure mode: it goes stale silently. The first
version (2026-07-30) still called Anthropic private a month after its IPO.
Hence DATA_AS_OF below: every graph tool returns it, so the agent always knows
how old its facts are.

`status` says how real a dollar amount is. Amounts with different statuses must
never be added into one headline number:

  completed  money invested, or a stake that is held
  committed  firm amount announced or signed (full payment not verified)
  up_to      a ceiling: conditional, milestone-based or cancellable
  not_final  announced as an intention only; never counted in totals

`amount_usd_b` is what THIS source does for THIS target. If only the size of a
whole round or project is known, the amount is None and the size goes in the
description. When a newer figure replaces an older one, keep only the newer.

Sources are company announcements and press reports. Figures from Anthropic's
S-1 are quoted through press coverage, not read from the filing itself; use
`sec_edgar_tools.search_sec_filings()` to find the primary document.

Adding a relationship: append an edge with a real, checkable `source_url`, and
update DATA_AS_OF only after re-checking the WHOLE list.
"""

DATA_AS_OF = "2026-12-16"

STATUSES = ("completed", "committed", "up_to", "not_final")

NAMES = {
    "akamai": "Akamai",
    "amazon": "Amazon",
    "amd": "AMD",
    "anthropic": "Anthropic",
    "broadcom": "Broadcom",
    "coreweave": "CoreWeave",
    "google": "Google",
    "lambda": "Lambda",
    "mgx": "MGX",
    "microsoft": "Microsoft",
    "nscale": "Nscale",
    "nvidia": "Nvidia",
    "openai": "OpenAI",
    "oracle": "Oracle",
    "softbank": "SoftBank",
    "spacex": "SpaceX (incl. xAI)",
    "stargate": "Stargate (AI infrastructure JV)",
}

WIKI_OPENAI = ("https://en.wikipedia.org/wiki/OpenAI", "Wikipedia (OpenAI)")
WIKI_ANTHROPIC = ("https://en.wikipedia.org/wiki/Anthropic", "Wikipedia (Anthropic)")
MSFT_2025 = ("https://blogs.microsoft.com/blog/2025/11/18/microsoft-nvidia-and-anthropic-announce-strategic-partnerships/", "Microsoft")
MSFT_2026 = ("https://blogs.microsoft.com/blog/2026/04/27/the-next-phase-of-the-microsoft-openai-partnership/", "Microsoft")
AMZN_OPENAI = ("https://press.aboutamazon.com/2026/2/openai-and-amazon-announce-strategic-partnership", "Amazon")
ROUND_2026 = ("https://www.tomshardware.com/tech-industry/amazon-invests-50-billion-in-openai", "Tom's Hardware")
NVDA_LOI = ("https://nvidianews.nvidia.com/news/openai-and-nvidia-announce-strategic-partnership-to-deploy-10gw-of-nvidia-systems", "Nvidia")
CRWV_OPENAI = ("https://investors.coreweave.com/news/news-details/2025/CoreWeave-Expands-Agreement-with-OpenAI-by-up-to-6-5B/default.aspx", "CoreWeave")
CRWV_ANTHROPIC = ("https://finance.yahoo.com/sectors/technology/articles/coreweave-becomes-ais-landlord-meta-043617835.html", "Yahoo Finance")
AMZN_ANTHROPIC = ("https://finance.yahoo.com/sectors/technology/articles/amazon-investing-25-billion-more-113801183.html", "Yahoo Finance")
GOOG_ANTHROPIC = ("https://axios.com/2026/04/24/google-amazon-anthropic-investment", "Axios")
S1_FOOL = ("https://www.fool.com/investing/2026/10/26/5-key-numbers-from-anthropic-s-s-1-filing/", "Motley Fool, citing Anthropic's S-1")
S1_PPC = ("https://ppc.land/anthropic-files-for-nasdaq-ipo-with-16-3bn-in-first-half-revenue/", "PPC Land, citing coverage of Anthropic's S-1")


def _edge(source, relation, target, amount_usd_b, status, date, description, cite):
    return {
        "source": source, "source_name": NAMES[source],
        "relation": relation,
        "target": target, "target_name": NAMES[target],
        "amount_usd_b": amount_usd_b, "status": status, "date": date,
        "description": description,
        "source_url": cite[0], "reported_by": cite[1],
    }


RELATIONSHIPS = [
    # --- Microsoft <-> OpenAI ---
    _edge("microsoft", "investor_in", "openai", 13, "completed", "2019-2023",
          "Over $13B in total across several rounds.", WIKI_OPENAI),
    _edge("microsoft", "equity_stake", "openai", None, "completed", "2025-10",
          "27% after the October 2025 restructuring; later listed as 23.3%.", WIKI_OPENAI),
    _edge("microsoft", "compute_supplier", "openai", 250, "committed", "2025-10",
          "OpenAI agreed to purchase $250B of Azure services.", WIKI_OPENAI),
    _edge("openai", "revenue_share", "microsoft", None, "committed", "2026-04",
          "OpenAI pays Microsoft a revenue share through 2030, subject to a total cap. "
          "The earlier AGI condition was dropped.", MSFT_2026),

    # --- Nvidia <-> OpenAI ---
    _edge("nvidia", "investor_in", "openai", None, "completed", "2024-10",
          "Took part in a $6.6B round (Nvidia's own share not stated).", WIKI_OPENAI),
    _edge("nvidia", "investor_in", "openai", 30, "committed", "2026-02",
          "Part of the round at a $730B pre-money valuation.", ROUND_2026),
    _edge("nvidia", "investor_in", "openai", 100, "not_final", "2025-09",
          "Letter of intent for up to $100B tied to 10 GW of systems; the plan was later "
          "scaled back. Do not count it as an investment.", NVDA_LOI),
    _edge("nvidia", "chip_supplier", "openai", None, "committed", "2025-09",
          "Supplies the systems OpenAI trains and runs its models on.", NVDA_LOI),

    # --- Amazon <-> OpenAI ---
    _edge("amazon", "investor_in", "openai", 15, "committed", "2026-02",
          "Initial part of a $50B investment.", AMZN_OPENAI),
    _edge("amazon", "investor_in", "openai", 35, "up_to", "2026-02",
          "Rest of the $50B, only when certain conditions are met.", AMZN_OPENAI),
    _edge("amazon", "compute_supplier", "openai", 138, "committed", "2026-02",
          "AWS agreement: $38B, expanded by $100B over 8 years.", AMZN_OPENAI),

    # --- SoftBank / Stargate / OpenAI ---
    _edge("softbank", "investor_in", "openai", None, "completed", "2025-04",
          "Led a $40B round (SoftBank's own share not stated).", WIKI_OPENAI),
    _edge("softbank", "investor_in", "openai", 30, "committed", "2026-02",
          "Part of the round at a $730B pre-money valuation.", ROUND_2026),
    _edge("softbank", "joint_venture_partner", "stargate", None, "committed", "2025-01",
          "Partner in the joint venture. $500B is the target for the whole project.", WIKI_OPENAI),
    _edge("openai", "joint_venture_partner", "stargate", None, "committed", "2025-01",
          "Partner in the joint venture for AI data centers.", WIKI_OPENAI),
    _edge("oracle", "joint_venture_partner", "stargate", None, "committed", "2025-01",
          "Partner in the joint venture for AI data centers.", WIKI_OPENAI),
    _edge("mgx", "joint_venture_partner", "stargate", None, "committed", "2025-01",
          "Partner in the joint venture for AI data centers.", WIKI_OPENAI),

    # --- Other OpenAI suppliers ---
    _edge("oracle", "compute_supplier", "openai", 300, "committed", "2025-09",
          "Computing power over about 5 years.", WIKI_OPENAI),
    _edge("coreweave", "compute_supplier", "openai", 22.4, "up_to", "2025-09",
          "Total contract value up to about $22.4B after two expansions.", CRWV_OPENAI),
    _edge("openai", "equity_stake", "coreweave", 0.35, "completed", "2025-03",
          "Received about $350M of CoreWeave shares with the first contract.", WIKI_OPENAI),
    _edge("google", "compute_supplier", "openai", None, "committed", "2025-06",
          "OpenAI rents Google TPUs (amount not stated).", WIKI_OPENAI),
    _edge("broadcom", "chip_supplier", "openai", None, "committed", "2026-06",
          "Custom AI chip ('Jalapeño'), rollout planned by the end of 2026.", WIKI_OPENAI),
    _edge("amd", "chip_supplier", "openai", None, "committed", "2025-10",
          "Five-year deal for 6 GW of chips, starting with MI450.", WIKI_OPENAI),
    _edge("openai", "equity_option", "amd", None, "up_to", "2025-10",
          "Option on up to 160M AMD shares (about 10%), subject to conditions.", WIKI_OPENAI),

    # --- Amazon <-> Anthropic ---
    _edge("amazon", "investor_in", "anthropic", 8, "completed", "2023-09/2024-11",
          "Three tranches: $1.25B + $2.75B + $4B.", WIKI_ANTHROPIC),
    _edge("amazon", "investor_in", "anthropic", 5, "committed", "2026-04",
          "New investment announced together with the cloud deal.", AMZN_ANTHROPIC),
    _edge("amazon", "investor_in", "anthropic", 20, "up_to", "2026-04",
          "Further investment tied to milestones; a later report puts $15B of it undrawn.", AMZN_ANTHROPIC),
    _edge("amazon", "compute_supplier", "anthropic", 110, "committed", "2026-04",
          "Minimum cloud spend, 2026 to 2036.", S1_FOOL),

    # --- Google <-> Anthropic ---
    _edge("google", "investor_in", "anthropic", 3, "completed", "2023-10/2025-03",
          "Several early tranches.", WIKI_ANTHROPIC),
    _edge("google", "investor_in", "anthropic", 10, "committed", "2026-04",
          "Cash part of an 'up to $40B' deal.", GOOG_ANTHROPIC),
    _edge("google", "investor_in", "anthropic", 10, "completed", "2026-11",
          "Private placement alongside the IPO.", WIKI_ANTHROPIC),
    _edge("google", "investor_in", "anthropic", 20, "up_to", "2026-10",
          "Undrawn capacity reported in October. The April deal named $30B more; the placement "
          "may have used the rest, so $30B is not listed to avoid double counting.", S1_PPC),
    _edge("google", "compute_supplier", "anthropic", 114.5, "committed", "2026-04",
          "Minimum cloud spend, 2026 to 2033, regardless of usage.", S1_FOOL),

    # --- Microsoft / Nvidia / Broadcom / AMD <-> Anthropic ---
    _edge("microsoft", "investor_in", "anthropic", 5, "up_to", "2025-11",
          "Up to $5B.", MSFT_2025),
    _edge("microsoft", "compute_supplier", "anthropic", 44.9, "committed", "2026-10",
          "Azure spend, 2026 to 2033. Replaces the $30B announced in November 2025.", S1_FOOL),
    _edge("nvidia", "investor_in", "anthropic", 10, "up_to", "2025-11",
          "Up to $10B.", MSFT_2025),
    _edge("nvidia", "chip_supplier", "anthropic", None, "committed", "2025-11",
          "Up to 1 GW of Nvidia systems, rented through cloud providers.", MSFT_2025),
    _edge("broadcom", "chip_supplier", "anthropic", 161.2, "committed", "2026-10",
          "Five-year leases of TPU hardware.", S1_FOOL),
    _edge("amd", "investor_in", "anthropic", 5, "up_to", "2026-07",
          "Up to $5B.", WIKI_ANTHROPIC),
    _edge("amd", "chip_supplier", "anthropic", None, "committed", "2026-07",
          "2 GW of MI450 GPUs; press coverage of the S-1 says more than $20B from 2027.", WIKI_ANTHROPIC),

    # --- Other Anthropic suppliers ---
    _edge("spacex", "compute_supplier", "anthropic", 120.5, "up_to", "2026-10",
          "Colossus capacity into 2029. Can be cancelled with 90 days' notice.", S1_PPC),
    _edge("nscale", "compute_supplier", "anthropic", 44.6, "up_to", "2026-08",
          "Nvidia capacity into 2033.", S1_PPC),
    _edge("lambda", "compute_supplier", "anthropic", 41.3, "committed", "2026-10",
          "Nvidia capacity, 2026 to 2034.", S1_FOOL),
    _edge("coreweave", "compute_supplier", "anthropic", None, "committed", "2026-04",
          "Multi-year deal, terms undisclosed.", CRWV_ANTHROPIC),
    _edge("akamai", "compute_supplier", "anthropic", 1.8, "committed", "2026-05",
          "Cloud computing contract.", WIKI_ANTHROPIC),

    # --- Deals between the other companies ---
    _edge("nvidia", "investor_in", "coreweave", 2, "completed", "2026-01",
          "Bought $2B of CoreWeave shares.",
          ("https://nvidianews.nvidia.com/news/nvidia-and-coreweave-strengthen-collaboration-to-accelerate-buildout-of-ai-factories", "Nvidia")),
    _edge("nvidia", "investor_in", "nscale", None, "completed", "2026-03",
          "Took part in a $2B round (Nvidia's own share not stated).",
          ("https://tech.eu/2026/03/09/nvidia-backed-nscale-raises-2bn-appoints-sheryl-sandberg-nick-clegg-to-board/", "Tech.eu")),
    _edge("nvidia", "investor_in", "lambda", None, "completed", "2025-02",
          "Took part in a $480M round (Nvidia's own share not stated).",
          ("https://www.aol.com/ai-cloud-startup-lambda-raises-160943473.html", "Reuters, via AOL")),
    _edge("lambda", "compute_supplier", "nvidia", 1.5, "committed", "2025-09",
          "Nvidia rents its own GPUs back from Lambda.",
          ("https://rcrwireless.com/20250908/ai-infrastructure/nvidia-lambda", "RCR Wireless")),
    _edge("nvidia", "equity_stake", "spacex", None, "completed", "2026-06",
          "Shares worth about $21B at the end of June 2026 (market value, not money invested); "
          "comes from its earlier xAI investment.",
          ("https://fortune.com/2026/08/15/nvidia-21-billion-spacex-stake-30-billion-intel-shares/", "Fortune")),
    _edge("nvidia", "chip_supplier", "oracle", 40, "committed", "2025-05",
          "Reported order of about 400,000 chips for OpenAI's Texas data center.",
          ("https://www.tomshardware.com/pc-components/gpus/oracle-has-reportedly-placed-an-order-for-usd40-billion-in-nvidia-ai-gpus-for-a-new-openai-data-center", "Tom's Hardware, citing the FT")),
    _edge("nvidia", "chip_supplier", "amazon", None, "committed", "2026-08",
          "AWS adds 2 million Nvidia GPUs to an earlier plan for 1 million.",
          ("https://nvidianews.nvidia.com/news/aws-and-nvidia-to-deliver-2-million-additional-gpus-and-next-generation-infrastructure-for-agentic-and-physical-ai", "Nvidia")),
    _edge("broadcom", "chip_supplier", "google", None, "committed", "2026-04",
          "Develops and supplies Google's custom AI chips through 2031.",
          ("https://www.thestar.com.my/tech/tech-news/2026/04/07/broadcom-signs-long-term-deal-to-develop-googles-custom-ai-chips", "Reuters, via The Star")),
    _edge("amd", "chip_supplier", "oracle", None, "committed", "2025-10",
          "50,000 MI450 GPUs planned from the third quarter of 2026.",
          ("https://www.amd.com/en/newsroom/press-releases/oracle-and-amd-expand-partnership-to-help-customers-ach.html", "AMD")),
    _edge("google", "equity_stake", "spacex", None, "completed", "2026-06",
          "Long-time investor; exact percentage not verified.",
          ("https://www.fierce-network.com/cloud/nvidia-and-alphabet-hold-115b-worth-spacex-stock", "Fierce Network")),
    _edge("spacex", "compute_supplier", "google", 30, "up_to", "2026-06",
          "$920M a month from October 2026 to June 2029, about $30B in total; Google can "
          "terminate if delivery targets are missed.",
          ("https://thenextweb.com/news/google-spacex-920-million-month-compute-deal", "The Next Web")),
    _edge("nscale", "compute_supplier", "microsoft", 23, "committed", "2025-11",
          "Nvidia GPU capacity in the UK, Norway, Portugal and Texas.",
          ("https://news.bloomberglaw.com/artificial-intelligence/microsoft-neocloud-deals-cross-60-billion-in-ai-spending-frenzy", "Bloomberg")),
    _edge("lambda", "compute_supplier", "microsoft", None, "committed", "2025-11",
          "Multi-billion-dollar agreement, exact value not disclosed.",
          ("https://techcrunch.com/2025/11/18/ai-data-center-provider-lambda-raises-whopping-1-5b-after-multibillion-dollar-microsoft-deal", "TechCrunch")),
    _edge("coreweave", "compute_supplier", "microsoft", None, "committed", "2025-10",
          "One of several GPU capacity agreements Microsoft has signed.",
          ("https://www.datacenterdynamics.com/en/news/microsoft-to-get-100000-nvidia-gb300s-under-nebius-deal-has-signed-more-than-33bn-in-capacity-agreements-with-neoclouds/", "Data Center Dynamics")),
]
