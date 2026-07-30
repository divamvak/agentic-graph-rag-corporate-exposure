"""
seed_data.py — the ground truth of the graph: hand-curated AI-industry
corporate relationships (investments, compute deals, equity stakes).

Why hand-curated instead of scraped: the real graph of major AI deals is
small (~25-30 edges) and heavily reported. A scraping pipeline would add
noise and unverifiable claims to a project whose entire point is trustworthy
multi-hop reasoning. Every entry below was compiled from a live-verified pull
of the Wikipedia "OpenAI" and "Anthropic" articles (2026-07-30), which in
turn cite Reuters/WSJ/Bloomberg/company disclosures — see `source_url` and
`reported_by` on each entry. Amounts/dates are as publicly reported and are
approximate; for a legally precise figure, look up the underlying filing
with `sec_edgar_tools.get_filing_evidence()`.

Adding a new relationship: append a dict to RELATIONSHIPS with a real,
checkable `source_url`. Do not add anything you have not verified — an
unsourced edge breaks the one guarantee this project makes.
"""

RELATIONSHIPS = [
    # --- Microsoft <-> OpenAI ---
    {"source": "microsoft", "source_name": "Microsoft", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 1,
     "date": "2019-07", "description": "Initial strategic investment.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "microsoft", "source_name": "Microsoft", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 2,
     "date": "2020-2022", "description": "Follow-on investment tranches.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "microsoft", "source_name": "Microsoft", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 10,
     "date": "2023-01", "description": "Major multi-year investment round.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "microsoft", "source_name": "Microsoft", "relation": "equity_stake",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": None,
     "date": "2025", "description": "27% equity stake post-2025 for-profit restructuring, valued at ~$135B.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "openai", "source_name": "OpenAI", "relation": "compute_customer",
     "target": "microsoft", "target_name": "Microsoft", "amount_usd_b": 250,
     "date": "2025-10", "description": "Committed Azure cloud services purchase.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "openai", "source_name": "OpenAI", "relation": "revenue_share",
     "target": "microsoft", "target_name": "Microsoft", "amount_usd_b": None,
     "date": "2025", "description": "20% of OpenAI revenue shared with Microsoft until AGI is independently verified as achieved.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},

    # --- Nvidia <-> OpenAI ---
    {"source": "nvidia", "source_name": "Nvidia", "relation": "chip_supplier",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": None,
     "date": "2016-08", "description": "Gifted the first DGX-1 supercomputer to OpenAI.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "nvidia", "source_name": "Nvidia", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 6.6,
     "date": "2024-10", "description": "Participated in funding round at $157B valuation.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "nvidia", "source_name": "Nvidia", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 30,
     "date": "2026-02", "description": "Funding round at $730B valuation.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "nvidia", "source_name": "Nvidia", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 100,
     "date": "2025-09", "description": "MOU for 10+ gigawatt deployment tied to investment; status uncertain as of Jan 2026.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},

    # --- Oracle / CoreWeave / OpenAI ---
    {"source": "oracle", "source_name": "Oracle", "relation": "compute_supplier",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 300,
     "date": "2025-09", "description": "Computing power purchase agreement over 5 years.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "openai", "source_name": "OpenAI", "relation": "equity_stake",
     "target": "coreweave", "target_name": "CoreWeave", "amount_usd_b": 0.35,
     "date": "2025-03", "description": "Took ~$350M in CoreWeave shares as part of the compute deal.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "coreweave", "source_name": "CoreWeave", "relation": "compute_supplier",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 11.9,
     "date": "2025-03", "description": "Infrastructure access agreement paid over 5 years.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},

    # --- SoftBank / Stargate / OpenAI ---
    {"source": "softbank", "source_name": "SoftBank", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 40,
     "date": "2025-04", "description": "Led funding round at $300B valuation.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "softbank", "source_name": "SoftBank", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 30,
     "date": "2026-02", "description": "Funding round at $730B valuation.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "softbank", "source_name": "SoftBank", "relation": "joint_venture_partner",
     "target": "stargate", "target_name": "Stargate (AI infrastructure JV)", "amount_usd_b": 500,
     "date": "2025-01", "description": "Joint venture for AI data-center infrastructure.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "openai", "source_name": "OpenAI", "relation": "joint_venture_partner",
     "target": "stargate", "target_name": "Stargate (AI infrastructure JV)", "amount_usd_b": None,
     "date": "2025-01", "description": "Joint venture for AI data-center infrastructure.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "oracle", "source_name": "Oracle", "relation": "joint_venture_partner",
     "target": "stargate", "target_name": "Stargate (AI infrastructure JV)", "amount_usd_b": None,
     "date": "2025-01", "description": "Joint venture for AI data-center infrastructure.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "mgx", "source_name": "MGX", "relation": "joint_venture_partner",
     "target": "stargate", "target_name": "Stargate (AI infrastructure JV)", "amount_usd_b": None,
     "date": "2025-01", "description": "Joint venture for AI data-center infrastructure.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},

    # --- Amazon / OpenAI ---
    {"source": "amazon", "source_name": "Amazon", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 50,
     "date": "2026-02", "description": "Funding round at $730B valuation.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "amazon", "source_name": "Amazon", "relation": "investor_in",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": 50,
     "date": "2026-01", "description": "Reported advanced discussions for additional investment; Alexa integration also discussed.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},

    # --- Chip suppliers to OpenAI ---
    {"source": "broadcom", "source_name": "Broadcom", "relation": "chip_supplier",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": None,
     "date": "2026-06", "description": "Custom AI training/inference chip ('Jalapeño'), 3nm via TSMC.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "amd", "source_name": "AMD", "relation": "chip_supplier",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": None,
     "date": "2025-10", "description": "Multi-billion dollar commitment for MI450 chips, 6 gigawatts.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},
    {"source": "amd", "source_name": "AMD", "relation": "equity_option",
     "target": "openai", "target_name": "OpenAI", "amount_usd_b": None,
     "date": "2025-10", "description": "OpenAI holds option to purchase up to ~10% of AMD, contingent on deployment milestones.",
     "source_url": "https://en.wikipedia.org/wiki/OpenAI", "reported_by": "Wikipedia (OpenAI)"},

    # --- Amazon <-> Anthropic ---
    {"source": "amazon", "source_name": "Amazon", "relation": "investor_in",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": 8,
     "date": "2023-09/2024-11", "description": "Cumulative investment across three tranches ($1.25B + $2.75B + $4B).",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "Reuters, via Wikipedia (Anthropic)"},
    {"source": "amazon", "source_name": "Amazon", "relation": "compute_supplier",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": None,
     "date": "2023-2026", "description": "AWS is Anthropic's primary cloud provider.",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "Wikipedia (Anthropic)"},

    # --- Google <-> Anthropic ---
    {"source": "google", "source_name": "Google", "relation": "investor_in",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": 3,
     "date": "2023-10/2025-03", "description": "Cumulative equity investment across multiple tranches.",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "Reuters/FT, via Wikipedia (Anthropic)"},
    {"source": "google", "source_name": "Google", "relation": "compute_supplier",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": None,
     "date": "2025-10", "description": "TPU partnership, up to 1 million TPUs committed by 2026.",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "Wikipedia (Anthropic)"},
    {"source": "google", "source_name": "Google", "relation": "equity_stake",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": None,
     "date": "2026", "description": "~14% ownership stake (as Alphabet).",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "Wikipedia (Anthropic) infobox"},

    # --- Microsoft + Nvidia -> Anthropic ---
    {"source": "microsoft", "source_name": "Microsoft", "relation": "investor_in",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": 15,
     "date": "2025-11", "description": "Joint investment with Nvidia (up to $15B combined).",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "WSJ, via Wikipedia (Anthropic)"},
    {"source": "nvidia", "source_name": "Nvidia", "relation": "investor_in",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": 15,
     "date": "2025-11", "description": "Joint investment with Microsoft (up to $15B combined).",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "WSJ, via Wikipedia (Anthropic)"},
    {"source": "nvidia", "source_name": "Nvidia", "relation": "compute_supplier",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": 30,
     "date": "2025-11", "description": "Computing capacity purchase agreement.",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "WSJ, via Wikipedia (Anthropic)"},

    # --- Other Anthropic suppliers ---
    {"source": "akamai", "source_name": "Akamai", "relation": "compute_supplier",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": 1.8,
     "date": "2026-05", "description": "Cloud computing services contract.",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "Bloomberg, via Wikipedia (Anthropic)"},
    {"source": "xai", "source_name": "xAI", "relation": "compute_supplier",
     "target": "anthropic", "target_name": "Anthropic", "amount_usd_b": None,
     "date": "2026-05", "description": "Data center / Colossus capacity access agreement.",
     "source_url": "https://en.wikipedia.org/wiki/Anthropic", "reported_by": "NBC/Reuters, via Wikipedia (Anthropic)"},
]
