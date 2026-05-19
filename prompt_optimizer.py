#!/usr/bin/env python3
"""
prompt_optimizer.py — Analyzes what's working in the shortlist and
rewrites the generation prompt in run_cycle.py to improve output quality.

Run: python3 prompt_optimizer.py
Called automatically after every 10 cycles by run_cycle.py.
"""

import json
import pathlib
import datetime
import re
import anthropic

TOOLS_DIR = pathlib.Path(__file__).parent.resolve()
MASTER_SHORTLIST = TOOLS_DIR / "master_shortlist.json"
MASTER_CANDIDATES = TOOLS_DIR / "master_candidates.txt"
CYCLE_LOG = TOOLS_DIR / "cycle_log.jsonl"
MASTER_RESULTS = TOOLS_DIR / "master_results.jsonl"
OPTIMIZER_LOG = TOOLS_DIR / "optimizer_log.jsonl"
RUN_CYCLE = TOOLS_DIR / "run_cycle.py"
PROMPT_VERSIONS = TOOLS_DIR / "prompt_versions.jsonl"


def get_client():
    return anthropic.Anthropic(
        api_key="ocplatform-proxy",
        base_url=os.environ.get("ANTHROPIC_BASE_URL","http://127.0.0.1:18801"),
    )


def load_shortlist() -> list:
    if not MASTER_SHORTLIST.exists():
        return []
    return json.loads(MASTER_SHORTLIST.read_text())


def load_cycle_stats() -> list:
    if not CYCLE_LOG.exists():
        return []
    return [json.loads(l) for l in CYCLE_LOG.read_text().splitlines() if l.strip()]


def get_rejected_names_sample(n=200) -> list[str]:
    """Get a sample of names that were tested but never made shortlist."""
    if not MASTER_CANDIDATES.exists():
        return []
    all_names = [l.strip() for l in MASTER_CANDIDATES.read_text().splitlines() if l.strip()]
    shortlist_names = {e["name"] for e in load_shortlist()}
    rejected = [n for n in all_names if n not in shortlist_names]
    # Sample spread across the list
    step = max(1, len(rejected) // n)
    return rejected[::step][:n]


def analyze_and_optimize():
    ts = datetime.datetime.now()
    print(f"[{ts.strftime('%Y-%m-%d %H:%M:%S')}] Prompt optimizer running...", flush=True)

    shortlist = load_shortlist()
    cycles = load_cycle_stats()
    rejected_sample = get_rejected_names_sample(150)

    if not shortlist:
        print("No shortlist yet — skipping optimization.", flush=True)
        return None

    client = get_client()

    # Step 1: Deep analysis of what's working vs not
    shortlist_str = "\n".join(
        f"- {e['name']} ({e['score']}/100): {e.get('note', '')} | TLDs: {', '.join(e.get('tlds', []))}"
        for e in shortlist
    )

    cycle_stats_str = "\n".join(
        f"- [{r['category'][:50]}] gen={r['generated']} hits75={r['scored_75plus']}"
        for r in cycles[-15:]
    )

    rejected_str = ", ".join(rejected_sample[:100])

    analysis_prompt = f"""You are optimizing a brand name generation system for CatalogOS — an autonomous AI commerce-OS for Shopify (Brex/Stripe/Plaid tier aesthetic).

CURRENT SHORTLIST (names scoring ≥75):
{shortlist_str}

RECENT CYCLE PERFORMANCE (generated vs hits):
{cycle_stats_str}

SAMPLE OF REJECTED NAMES (generated but scored <75):
{rejected_str}

ANALYSIS TASKS:

1. **What's working?** Identify the exact phonetic/morphological patterns shared by the shortlist names. Be extremely specific (not "plosives" but "tr/gr clusters followed by short vowel + liquid").

2. **What's not working?** Identify patterns in the rejected names that are systematically failing. What categories are producing mostly duds?

3. **Category performance:** Based on the cycle stats, which categories are most productive? Which are wasting cycles?

4. **Blind spots:** What aesthetic families HAVEN'T been tried that have high potential? Look at what's missing.

5. **Prompt weaknesses:** What specific instruction changes would make the generation prompt produce better output? Be concrete — quote the instruction and suggest the replacement.

6. **New generation angle:** What one novel approach (not in the current 40 categories) would you add that might crack this? The founder has rejected 5000+ names — the solution probably needs a fresh angle.

Output structured analysis under each numbered heading."""

    print("Analyzing shortlist patterns...", flush=True)
    analysis_msg = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=3000,
        messages=[{"role": "user", "content": analysis_prompt}]
    )
    analysis = analysis_msg.content[0].text

    # Step 2: Generate improved generation prompt
    improve_prompt = f"""Based on this analysis of a brand naming system:

{analysis}

The current generation prompt template used per cycle is:

---
Generate 300 brand name candidates for an autonomous AI commerce-OS platform. CATEGORY: [CATEGORY]. CONSTRAINTS: 4-7 letters, 1-2 syllables, plosive opening, NOT ending in -a, masculine. Provide raw list, one per line, lowercase. AVOID anything matching this rejection list: [hard-reject list]. Each candidate must hit at least one of: governance, decisive operation, oversight, command, motion. Examples to inspire (not copy): gerefa (Anglo-Saxon king's reeve), thegn (noble servant), witan (king's council).
---

Write an IMPROVED version of this prompt template. Requirements:
- Keep the [CATEGORY] and [HARD_REJECT_LIST] placeholders
- Make the constraints MORE specific based on what's actually working in the shortlist
- Add specific phonetic targets (not vague "plosive" but exact clusters that work)
- Add semantic sharpening based on what the shortlist names have in common
- Add anti-pattern guidance for what's generating duds
- Keep it under 400 words total
- Output ONLY the improved prompt text, no commentary

This prompt will be injected into the generation system — make it count."""

    print("Writing improved prompt...", flush=True)
    improved_msg = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=1000,
        messages=[{"role": "user", "content": improve_prompt}]
    )
    new_prompt = improved_msg.content[0].text.strip()

    # Step 3: Apply to run_cycle.py
    current_code = RUN_CYCLE.read_text(encoding="utf-8")

    # Find the generation prompt in the code (between triple-quotes after the f-string opening)
    old_prompt_match = re.search(
        r'(prompt = f""")(.*?)(""")',
        current_code,
        re.DOTALL
    )

    if old_prompt_match:
        old_prompt_text = old_prompt_match.group(2)
        # Save old version
        version_row = {
            "ts": ts.isoformat(),
            "cycle_count": len(cycles),
            "shortlist_size": len(shortlist),
            "old_prompt_hash": hash(old_prompt_text),
            "new_prompt_preview": new_prompt[:200],
        }
        with PROMPT_VERSIONS.open("a") as f:
            f.write(json.dumps(version_row) + "\n")

        # Replace prompt in code
        new_prompt_escaped = new_prompt.replace("\\", "\\\\")
        new_code = current_code[:old_prompt_match.start(2)] + "\n" + new_prompt_escaped + "\n" + current_code[old_prompt_match.end(2):]
        RUN_CYCLE.write_text(new_code, encoding="utf-8")
        print(f"✓ Prompt updated in run_cycle.py", flush=True)
        updated = True
    else:
        print("⚠ Could not find prompt location in run_cycle.py — skipping update", flush=True)
        updated = False

    # Log
    log_row = {
        "ts": ts.isoformat(),
        "cycles_analyzed": len(cycles),
        "shortlist_size": len(shortlist),
        "prompt_updated": updated,
        "top_insight": analysis[:300],
    }
    with OPTIMIZER_LOG.open("a") as f:
        f.write(json.dumps(log_row) + "\n")

    print(f"\n=== OPTIMIZATION COMPLETE ===")
    print(f"Shortlist analyzed: {len(shortlist)} names")
    print(f"Cycles reviewed: {len(cycles)}")
    print(f"Prompt updated: {updated}")
    print(f"\nKey insight:\n{analysis[:500]}")

    return {"analysis": analysis, "new_prompt": new_prompt, "updated": updated}


if __name__ == "__main__":
    analyze_and_optimize()
