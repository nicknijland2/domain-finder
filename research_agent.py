#!/usr/bin/env python3
"""
research_agent.py — Brand naming research agent.

Analyzes naming patterns from 100+ successful SaaS/fintech companies,
extracts structural insights, and writes them to research_insights.md
for use by the generation prompt optimizer.

Run: python3 research_agent.py
"""

import json
import pathlib
import datetime
import anthropic
import re

TOOLS_DIR = pathlib.Path(__file__).parent.resolve()
INSIGHTS_FILE = TOOLS_DIR / "research_insights.md"
RESEARCH_LOG = TOOLS_DIR / "research_log.jsonl"
RUN_CYCLE = TOOLS_DIR / "run_cycle.py"

# Every company analyzed with name + 1-line descriptor for context
COMPANIES = {
    # Fintech / payments — the tier CatalogOS wants to be in
    "Brex": "corporate cards + expense management for startups",
    "Ramp": "finance automation platform",
    "Plaid": "bank data connectivity API",
    "Stripe": "payments infrastructure",
    "Mercury": "banking for startups",
    "Bolt": "one-click checkout",
    "Klarna": "buy now pay later",
    "Affirm": "installment payments",
    "Marqeta": "card issuing platform",
    "Adyen": "global payments platform",
    "Mollie": "European payment service provider",
    "Bunq": "Dutch neobank",
    "Pleo": "company spending platform",
    "Parafin": "embedded capital for platforms",
    "Pipe": "revenue-based financing",
    "Capchase": "non-dilutive financing",
    "Clearco": "ecommerce capital",
    "Privy": "email/SMS for ecommerce",

    # Commerce SaaS
    "Klaviyo": "email/SMS marketing for ecommerce",
    "Gorgias": "ecommerce customer support",
    "Recharge": "subscription billing",
    "Yotpo": "reviews and loyalty platform",
    "Attentive": "SMS marketing",
    "Northbeam": "multi-touch attribution",
    "Triple Whale": "ecommerce analytics",
    "Tapcart": "mobile app builder for Shopify",
    "Postscript": "Shopify SMS marketing",
    "Okendo": "customer reviews platform",
    "Skio": "subscription management",
    "Recharm": "abandoned cart recovery",
    "Cordial": "cross-channel messaging",
    "Drip": "ecommerce CRM",
    "Channable": "feed management",
    "Sendcloud": "shipping software",

    # Dev / infra SaaS (known for strong naming)
    "Vercel": "frontend cloud platform",
    "Linear": "issue tracking for software teams",
    "Notion": "all-in-one workspace",
    "Loom": "async video messaging",
    "Figma": "collaborative design tool",
    "Render": "cloud hosting platform",
    "Railway": "infrastructure platform",
    "PlanetScale": "MySQL-compatible database platform",
    "Neon": "serverless Postgres",
    "Turso": "edge SQLite database",
    "Convoy": "webhook gateway",
    "Trigger.dev": "background jobs platform",
    "Inngest": "event-driven functions",
    "Resend": "email API for developers",
    "Loops": "email for SaaS",
    "Plunk": "open-source email platform",
    "Retool": "internal tools builder",
    "Cortex": "developer portal",
    "Grafana": "observability platform",
    "Datadog": "cloud monitoring",
    "Crisp": "customer messaging platform",

    # AI companies
    "Anthropic": "AI safety company",
    "Cohere": "enterprise AI platform",
    "Mistral": "open-source AI models",
    "Groq": "fast AI inference chips",
    "Perplexity": "AI search engine",
    "Cursor": "AI code editor",
    "Codeium": "AI coding assistant",
    "Cognition": "AI software engineer",
    "Imbue": "reasoning-focused AI",
    "Portkey": "AI gateway",
    "Braintrust": "AI evaluation platform",

    # Other strong brand examples
    "Incident.io": "incident management",
    "Plain": "customer support platform",
    "Campsite": "design communication tool",
    "Height": "project management",
    "Cron": "calendar app",
    "Raycast": "productivity launcher",
    "Craft": "document editor",
    "Arc": "web browser",
    "Warp": "AI terminal",
    "Zed": "code editor",

    # Dutch / European tech
    "Exactonline": "accounting SaaS Netherlands",
    "Picnic": "Dutch online supermarket",
    "Coolblue": "Dutch electronics retailer",
    "Moneybird": "Dutch invoicing software",
    "Procurios": "Dutch association software",
}


def analyze_companies_with_claude(companies: dict) -> str:
    client = anthropic.Anthropic(
        api_key=os.environ.get("ANTHROPIC_API_KEY","openclaw-proxy"),
        base_url=os.environ.get("ANTHROPIC_BASE_URL","http://127.0.0.1:18801"),
    )

    companies_str = "\n".join(f"- **{name}**: {desc}" for name, desc in companies.items())

    prompt = f"""You are a specialist in brand naming for B2B SaaS and fintech. Analyze these {len(companies)} successful company names:

{companies_str}

The goal: extract naming insights to help find a name for **CatalogOS** — an autonomous AI commerce-OS for Shopify operators. Five AI agents run the full operation autonomously. Think governance body / orchestrator / always-on operating mind. Target aesthetic: Brex/Plaid/Stripe/Mercury tier.

Provide deep analysis across these dimensions:

## 1. Phonetic Fingerprints of Top-Tier Brands
Which specific phoneme clusters appear in the strongest brands?
- Opening clusters (top 10 most effective)
- Vowel nucleus patterns (which vowels dominate in memorable names)
- Ending patterns (what closings feel strong vs weak)
- Syllable cadence (which rhythm patterns are most common among the very best)

## 2. Morphological Construction Patterns
- Most common name construction method (coined, truncated, compound, foreign word, abstract)
- How long are names in each tier? (4L vs 5L vs 6L vs 7L)
- Which suffix families are STILL fresh vs completely saturated?

## 3. The Semantic Distance Sweet Spot
- How literally do the best names relate to their product?
- Among governance/orchestration/command concepts, which names hit best?
- What metaphor families (nautical, architectural, legal, natural) have the most untapped potential?

## 4. What Makes the Very Best Names Different
Pick the top 15 names from this list (your opinion) and explain what makes them elite. What do they share structurally?

## 5. Direct Recommendations for CatalogOS
Given the product (autonomous AI commerce-OS, Shopify, governance, orchestration), what naming strategy would you recommend?
- Which source languages/etymologies have untapped potential?
- What specific stems or roots would you explore first?
- What's the one structural insight that could unlock the breakthrough name?

## 6. Concrete Stem Candidates
List 30 specific stems/roots (not full names) that:
- Haven't been claimed by major brands
- Fit the phonetic profile of the top-tier names
- Have semantic resonance with autonomous governance/commerce

Format the final stem list as: STEMS: stem1, stem2, stem3... (all lowercase, comma-separated)"""

    message = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=5000,
        messages=[{"role": "user", "content": prompt}]
    )

    return message.content[0].text


def extract_generation_guidance(analysis: str) -> dict:
    """Pull actionable generation guidance from the research analysis."""
    client = anthropic.Anthropic(
        api_key="ocplatform-proxy",
        base_url=os.environ.get("ANTHROPIC_BASE_URL","http://127.0.0.1:18801"),
    )

    prompt = f"""From this brand naming research analysis:

---
{analysis[:3000]}
---

Extract ONLY the most actionable insights for improving a name generation prompt. Be hyper-specific.

Output exactly this format (one line each):

BEST_OPENING_CLUSTERS: [top 8 specific clusters, e.g. "tr, gr, pl, br, kr, dr, fl, sk"]
BEST_VOWEL_PATTERNS: [top 5 vowel nucleus patterns, e.g. "short-e + liquid, open-a + stop"]
DEAD_SUFFIX_FAMILIES: [suffix families to avoid, e.g. "-ify, -ly, -tion, -ix oversaturated"]
FRESH_STEMS_TO_TRY: [10 specific stems from the research worth generating around]
SEMANTIC_FRAME_WINNER: [single best semantic frame for autonomous governance/commerce AI]
ONE_BIG_INSIGHT: [the single most important structural insight, max 1 sentence]"""

    message = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}]
    )

    raw = message.content[0].text
    result = {}
    for key in ["BEST_OPENING_CLUSTERS", "BEST_VOWEL_PATTERNS", "DEAD_SUFFIX_FAMILIES",
                "FRESH_STEMS_TO_TRY", "SEMANTIC_FRAME_WINNER", "ONE_BIG_INSIGHT"]:
        match = re.search(rf'{key}:\s*(.+?)(?=\n[A-Z_]+:|$)', raw, re.DOTALL)
        if match:
            result[key.lower()] = match.group(1).strip()
    return result


def inject_research_into_cycle(guidance: dict):
    """Prepend research insights to the generation context in run_cycle.py."""
    if not RUN_CYCLE.exists():
        return

    # Build research addendum to inject into generation prompt
    addendum_lines = []
    if guidance.get("best_opening_clusters"):
        addendum_lines.append(f"PROVEN OPENING CLUSTERS (from top-tier brand research): {guidance['best_opening_clusters']}")
    if guidance.get("best_vowel_patterns"):
        addendum_lines.append(f"PROVEN VOWEL PATTERNS: {guidance['best_vowel_patterns']}")
    if guidance.get("dead_suffix_families"):
        addendum_lines.append(f"AVOID THESE DEAD SUFFIXES: {guidance['dead_suffix_families']}")
    if guidance.get("semantic_frame_winner"):
        addendum_lines.append(f"BEST SEMANTIC FRAME: {guidance['semantic_frame_winner']}")
    if guidance.get("one_big_insight"):
        addendum_lines.append(f"KEY INSIGHT: {guidance['one_big_insight']}")

    addendum = "\n".join(addendum_lines)

    # Write to a file that run_cycle.py can read and inject
    research_context_file = TOOLS_DIR / "research_context.txt"
    research_context_file.write_text(addendum, encoding="utf-8")
    print(f"✓ Research context written to research_context.txt", flush=True)
    print(f"  Will be injected into next generation cycles.", flush=True)


def run_research():
    ts = datetime.datetime.now()
    print(f"[{ts.isoformat()}] Research agent starting — analyzing {len(COMPANIES)} companies...", flush=True)

    analysis = analyze_companies_with_claude(COMPANIES)
    print("Analysis complete. Extracting guidance...", flush=True)

    guidance = extract_generation_guidance(analysis)
    inject_research_into_cycle(guidance)

    # Write full report
    with INSIGHTS_FILE.open("w", encoding="utf-8") as f:
        f.write(f"# Brand Naming Research Insights\n*{ts.isoformat()}*\n\n")
        f.write("## Full Analysis\n\n")
        f.write(analysis)
        f.write("\n\n---\n\n## Extracted Generation Guidance\n\n")
        for k, v in guidance.items():
            f.write(f"**{k.upper()}:** {v}\n\n")

    # Log
    with RESEARCH_LOG.open("a") as f:
        f.write(json.dumps({
            "ts": ts.isoformat(),
            "companies_analyzed": len(COMPANIES),
            "guidance_keys": list(guidance.keys()),
            "big_insight": guidance.get("one_big_insight", ""),
            "fresh_stems": guidance.get("fresh_stems_to_try", ""),
        }) + "\n")

    print(f"\n=== RESEARCH COMPLETE ===")
    print(f"Full report: research_insights.md")
    print(f"\nKey insight: {guidance.get('one_big_insight', 'N/A')}")
    print(f"Fresh stems: {guidance.get('fresh_stems_to_try', 'N/A')}")
    print(f"Best clusters: {guidance.get('best_opening_clusters', 'N/A')}")

    return guidance


if __name__ == "__main__":
    run_research()
