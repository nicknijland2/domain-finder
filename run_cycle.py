#!/usr/bin/env python3
"""
run_cycle.py — Autonomous domain name discovery cycle runner.

Part of domain-finder: a 24/7 brand naming automation tool.
Generates candidates, checks domain availability, scores, surfaces top hits.

Usage:
    python3 run_cycle.py

Configuration:
    Edit the CONFIG section below to adapt to your project.
"""

import json
import os
import pathlib
import subprocess
import sys
import time
import datetime
import re
import anthropic

TOOLS_DIR = pathlib.Path(__file__).parent.resolve()

# ============================================================
# CONFIG — edit this section for your project
# ============================================================

# Anthropic API — set ANTHROPIC_API_KEY env var, or use OpenClaw proxy:
# ANTHROPIC_BASE_URL = "http://127.0.0.1:18801"
ANTHROPIC_BASE_URL = os.environ.get("ANTHROPIC_BASE_URL", None)
ANTHROPIC_API_KEY  = os.environ.get("ANTHROPIC_API_KEY", "openclaw-proxy")

# Models
MODEL_GENERATION = "claude-haiku-4-5"   # fast + cheap, good for list gen
MODEL_SCORING    = "claude-sonnet-4-5"  # more nuanced scoring
MODEL_ANALYSIS   = "claude-opus-4-5"    # deep analysis (optimizer/research)

# Domain check settings
TLDS_TO_CHECK = ["com", "io", "ai"]     # TLDs to check per name
DOMAIN_WORKERS = 80                      # parallel workers

# Names per generation cycle
NAMES_PER_CYCLE = 500

# Scoring thresholds
SHORTLIST_THRESHOLD = 75   # minimum score to enter shortlist
ALERT_THRESHOLD     = 85   # triggers master_alerts.txt entry + notification
URGENT_THRESHOLD    = 90   # triggers URGENT_REVIEW.txt + immediate ping

# --- Rejection filters (customize for your project) ---
HARD_REJECT_NAMES = {
    # Add specific names you've already tested and rejected
    "magistry","decreta","vendova","merchio","pilora","stelva","helmex","velix",
    "kratex","comor","maestor","quorel","eorl","glyph","freyr","whorl","bragi","idlex",
}

REJECT_STEMS = [
    # Stem families to block entirely
    "pilot","steward","helm","decret","magistr","vendov","merch","krat","maestr",
    "quor","drift","idle",
]

REJECT_ENDINGS = ("a","ora","ana","ella","ina","illa")  # e.g. feminine endings
REJECT_SUFFIXES = ("ify","ly")
REJECT_PREFIXES = ("ai-","ai_")

# --- Platform context (used in generation prompt) ---
PLATFORM_CONTEXT = """Autonomous AI commerce-OS for Shopify operators. Five specialized AI agents coordinate to run the full commerce operation: catalog optimization, Google/Meta Ads, customer service, reputation, domain research. Think governance body / orchestrator of specialists / always-on operating mind. User observes as "steward of estates." """

AESTHETIC_TARGET = "Brex / Plaid / Stripe / Mercury / Ramp / Bolt / Vercel / Linear / Notion — post-2018 SaaS naming. Masculine/neutral. Direct. Modern fintech."

SEMANTIC_TARGET = "evoke governance, oversight, command, orchestration, decisive autonomous operation — WITHOUT literally saying 'AI' or 'agent'."

# ============================================================


CATEGORIES = [
    "Old Norse — obscure deities/concepts (skip Thor/Odin/Loki, use Bragi/Vidar/Tyr derivatives)",
    "Anglo-Saxon — regnal/legal/administrative terms (sceap, gerefa, witan, thegn family)",
    "Old Frisian / Old Saxon — pre-Dutch Germanic",
    "Gothic / Vandal / Lombard — pre-Latin Germanic",
    "Celtic / Welsh / Gaelic — Cymric vocabulary",
    "Sumerian / Akkadian / Old Babylonian",
    "Old Egyptian — obscure titles and deities (not Ra/Anubis/Horus)",
    "Phoenician / Punic / Aramaic",
    "Etruscan / Oscan / Umbrian — pre-Latin Italian",
    "Mycenaean / Linear B vocabulary",
    "Hittite / Luwian",
    "Brex-tier ultra-short 4-5L plosive coined (no Latin/Greek, English-feel)",
    "Plivo/Brevo/Twilio -o ending coined (4-6L, plosive opening)",
    "Vercel/Codex-tier 5-6L coined (AVOID Latin/Greek over-suffixed -ex/-ix/-on)",
    "Compound English (Northbeam/TripleWhale tradition) — pick 2 strong stems",
    "Action verbs / English present-tense that imply doing/running",
    "Architecture/construction English nouns (lintel, plinth, dado etc.)",
    "Nautical English — less-common terms (transom, gunwale, capstan, bollard)",
    "Heraldic/royal/legal English (sigil, charter, edict, fiat, mandate, behest)",
    "Forge/metalwork English (anvil, kiln, smelt, ingot, billet, swage)",
    "Music/tempo/rhythm English (cadence, riff, chord, baton)",
    "Geological/mineral/crystal English (schist, jasper, agate, basalt, quartz, garnet)",
    "Hand-tool/instrument English (adze, awl, gimlet, lathe, plane, gouge)",
    "Light/illumination English (glint, gleam, ember, flare, prism, torch)",
    "Map/cartography terms (lodestar, compass, azimuth, true-, nadir-)",
    "Mathematical/geometric concepts (vertex, axis, locus, scalar, vector — variants)",
    "Computer science / cybernetics short (kernel, axon, plexus, axis — variants)",
    "Old Slavic — Russian/Polish/Czech roots",
    "Korean Hanja / short Korean morphemes",
    "Japanese single-kanji concepts (transliterated) — short, distinctive",
    "Mandarin syllables (Hanyu Pinyin, masculine-feel) — 2-syllable max",
    "Sanskrit — only commerce/decision/governance roots",
    "Persian / Avestan — short forms",
    "Old Irish / Goidelic",
    "Basque — pre-Indo-European European",
    "Finnish / Karelian — Kalevala-derived",
    "Hungarian / Magyar",
    "Greek philosophical concepts BUT modernized (no academic -ix/-ex)",
    "Animals — commerce-tier brand candidates (oryx, ibex, drake — variants)",
    "Bird-of-prey / raptors (kestrel, falcon, peregrine — variants)",
]

def load_master_candidates() -> set:
    if not MASTER_CANDIDATES.exists():
        return set()
    return {l.strip().lower() for l in MASTER_CANDIDATES.read_text().splitlines() if l.strip()}

def save_new_candidates(names: list[str]) -> None:
    existing = load_master_candidates()
    new = [n for n in names if n not in existing]
    with MASTER_CANDIDATES.open("a", encoding="utf-8") as f:
        for n in new:
            f.write(n + "\n")
    return new

def load_cycle_log() -> list:
    if not CYCLE_LOG.exists():
        return []
    lines = [l.strip() for l in CYCLE_LOG.read_text().splitlines() if l.strip()]
    out = []
    for l in lines:
        try:
            out.append(json.loads(l))
        except Exception:
            pass
    return out

def get_last_category_index() -> int:
    log = load_cycle_log()
    if not log:
        return 0
    last = log[-1]
    return (last.get("category_index", 0) + 1) % len(CATEGORIES)

def filter_candidates(raw: list[str], existing: set) -> list[str]:
    out = []
    for name in raw:
        name = name.strip().lower()
        if not name or len(name) < 4 or len(name) > 9:
            continue
        if name in existing:
            continue
        if name in HARD_REJECT_NAMES:
            continue
        if any(name.startswith(s) for s in REJECT_STEMS):
            continue
        if name.endswith(REJECT_ENDINGS):
            continue
        if any(name.endswith(s) for s in REJECT_SUFFIXES):
            continue
        if any(name.startswith(p) for p in REJECT_PREFIXES):
            continue
        # No -ify/-ly suffix or -ai prefix
        if re.search(r'(ify|\.ly)$', name):
            continue
        # Only alpha
        if not re.match(r'^[a-z]+$', name):
            continue
        out.append(name)
    return list(dict.fromkeys(out))  # dedup

def load_research_context() -> str:
    """Load research insights if available, to inject into generation prompt."""
    research_file = TOOLS_DIR / "research_context.txt"
    if research_file.exists():
        content = research_file.read_text(encoding="utf-8").strip()
        if content:
            return f"\n\nRESEARCH INSIGHTS (from analysis of 100+ successful SaaS/fintech brands):\n{content}"
    return ""


def generate_candidates_via_claude(category: str, cycle_num: int) -> list[str]:
    client = anthropic.Anthropic(
        api_key=ANTHROPIC_API_KEY,
        base_url=ANTHROPIC_BASE_URL,
    )

    research_context = load_research_context()

    prompt = f"""
Generate 500 brand name candidates for an autonomous AI commerce-OS platform.

**CATEGORY:** [CATEGORY]

**PHONETIC REQUIREMENTS (strict):**
- Exactly 5-6 letters, 2 syllables
- Opening cluster MUST be one of: br-, gr-, tr-, kal-, bor-, gal-, tyr-, shar-
- MUST contain at least one liquid (l or r) — 87% of winners have this
- Ending MUST be one of: -ir, -or, -al, -u, -on, -in, -an
- First syllable vowel: short a, o, i, or u only — NO long e: or i: sounds
- Total consonants: exactly 3-4
- Include at least one nasal (n, m) when possible

**HARD REJECT PATTERNS (skip entirely):**
- Tech suffixes: -ex, -ix, -ly, -ify, -io, -ia, -eo
- Sibilant clusters: sk-, st-, sp-, str-, -grim, -sek, -nik
- Unvoiced stop clusters: zp-, kt-, pt-
- Recognizable English stems: draft, crew, deal, tribe, quill, loft, chief, pact
- Compound constructions or obvious portmanteaus
- 7+ letters — no exceptions
- Endings in -a

**SEMANTIC TARGETS:**
- Administrative authority: reeves, councils, edicts, measures, records
- Controlled flow: channels, tributaries, regulated movement
- Craft mastery: guild terms, artisan ranks, workshop governance
- Obscure/archaic terms ONLY — skip primary dictionary entries
- NO theonyms, battle terms, or recognizable mythology

**SOURCE PRIORITIZATION:**
- Prefer: liquid-rich vocabulary (l, r appear frequently)
- Prefer: terms with embedded authority/order semantics
- Avoid: harsh Germanic clusters, Egyptian phonemes

**QUALITY TEST:**
Before including any name, verify: "Could this be said confidently in a Stripe/Brex pitch meeting?"

**EXCLUSION LIST:** [HARD_REJECT_LIST]

**OUTPUT FORMAT:**
Raw list, one name per line, lowercase only. No definitions, no commentary.
"""

    message = client.messages.create(
        model="claude-haiku-4-5",
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}]
    )
    
    raw = message.content[0].text.strip().splitlines()
    return [l.strip().lower() for l in raw if l.strip() and re.match(r'^[a-z]+$', l.strip())]

def run_domain_check(names: list[str]) -> list[dict]:
    # Write batch file
    BATCH_FILE.write_text("\n".join(names), encoding="utf-8")
    
    cmd = [
        sys.executable, str(TOOLS_DIR / "domain_check.py"),
        "--file", str(BATCH_FILE),
        "--tlds", "com,io,ai",
        "--workers", "80",
        "--out", str(BATCH_RESULTS)
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    
    if not BATCH_RESULTS.exists():
        return []
    
    results = []
    for line in BATCH_RESULTS.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            results.append(json.loads(line))
        except Exception:
            pass
    return results

def score_candidates_via_claude(available: list[dict]) -> list[dict]:
    """Score available names using Claude. Returns list with score added."""
    if not available:
        return []
    
    client = anthropic.Anthropic(
        api_key=ANTHROPIC_API_KEY,
        base_url=ANTHROPIC_BASE_URL,
    )
    
    # Build availability summary per name
    name_tld_map: dict[str, list[str]] = {}
    for r in available:
        if r.get("available") is True:
            domain = r.get("domain", "")
            if "." in domain:
                name, _, tld = domain.rpartition(".")
                if name not in name_tld_map:
                    name_tld_map[name] = []
                name_tld_map[name].append(tld)
    
    if not name_tld_map:
        return []
    
    names_with_tlds = "\n".join(
        f"{name} [{', '.join(sorted(tlds))}]"
        for name, tlds in name_tld_map.items()
    )
    
    prompt = f"""Score these brand name candidates for an autonomous AI commerce-OS (Shopify, think Brex/Stripe/Plaid aesthetic).

{SCORING_RUBRIC}

CANDIDATES (name [available TLDs]):
{names_with_tlds}

Output ONLY a JSON array. Each element:
{{"name": "...", "score": <int 0-100>, "tlds": ["com","io","ai"], "note": "<10 word max reason>"}}

Only include names scoring ≥60. Sort by score descending. No other text."""

    message = client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}]
    )
    
    raw = message.content[0].text.strip()
    # Extract JSON array
    match = re.search(r'\[.*\]', raw, re.DOTALL)
    if not match:
        return []
    
    try:
        scored = json.loads(match.group())
        return scored
    except Exception:
        return []

def update_shortlist(new_entries: list[dict]) -> list[dict]:
    existing = []
    if MASTER_SHORTLIST.exists():
        try:
            existing = json.loads(MASTER_SHORTLIST.read_text())
        except Exception:
            pass
    
    # Merge: keep highest score per name
    name_map = {e["name"]: e for e in existing}
    for entry in new_entries:
        name = entry["name"]
        if name not in name_map or entry["score"] > name_map[name]["score"]:
            name_map[name] = entry
    
    shortlist = sorted(name_map.values(), key=lambda x: -x["score"])[:50]
    MASTER_SHORTLIST.write_text(json.dumps(shortlist, indent=2), encoding="utf-8")
    return shortlist

def append_to_master_results(results: list[dict]) -> None:
    with MASTER_RESULTS.open("a", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")

def log_alerts(scored: list[dict], cycle_num: int, category: str) -> int:
    alerts = [s for s in scored if s["score"] >= 85]
    urgent = [s for s in scored if s["score"] >= 90]
    
    if alerts:
        with MASTER_ALERTS.open("a", encoding="utf-8") as f:
            f.write(f"\n=== Cycle {cycle_num} — {category} ===\n")
            for a in alerts:
                f.write(f"  {a['name']:12} {a['score']}/100  .{', .'.join(a.get('tlds', [])):<20}  {a.get('note', '')}\n")
    
    if urgent:
        with URGENT_REVIEW.open("a", encoding="utf-8") as f:
            f.write(f"\n[URGENT Cycle {cycle_num} @ {datetime.datetime.now().isoformat()}]\n")
            for u in urgent:
                f.write(f"  {u['name']}  {u['score']}/100  {u.get('note', '')}\n")
    
    return len(alerts)

def run_cycle():
    ts_start = datetime.datetime.now()
    
    # Init master files if missing
    for f in [MASTER_CANDIDATES, MASTER_RESULTS, MASTER_ALERTS]:
        if not f.exists():
            f.touch()
    if not MASTER_SHORTLIST.exists():
        MASTER_SHORTLIST.write_text("[]")
    
    # Seed master candidates from existing rounds if first run
    existing_set = load_master_candidates()
    if len(existing_set) < 100:
        print("Seeding master_candidates from existing rounds...", flush=True)
        seed_names = set()
        for src in ["candidates.txt", "round2_candidates.txt"]:
            src_path = TOOLS_DIR / src
            if src_path.exists():
                seed_names.update(l.strip().lower() for l in src_path.read_text().splitlines() if l.strip())
        with MASTER_CANDIDATES.open("a") as f:
            for n in seed_names:
                f.write(n + "\n")
        existing_set = load_master_candidates()
        
        # Seed master results
        for src in ["results.jsonl", "results_round2.jsonl"]:
            src_path = TOOLS_DIR / src
            if src_path.exists():
                with MASTER_RESULTS.open("a") as f:
                    f.write(src_path.read_text())
        print(f"Seeded {len(existing_set)} candidates from existing rounds.", flush=True)
    
    # Determine cycle number
    log = load_cycle_log()
    cycle_num = len(log) + 1
    cat_idx = get_last_category_index()
    category = CATEGORIES[cat_idx]
    
    print(f"\n=== Cycle {cycle_num} @ {ts_start.strftime('%Y-%m-%d %H:%M:%S')} ===", flush=True)
    print(f"Category [{cat_idx}]: {category}", flush=True)
    
    # 1. Generate candidates via Claude
    print("Generating candidates...", flush=True)
    raw_candidates = generate_candidates_via_claude(category, cycle_num)
    print(f"Generated: {len(raw_candidates)}", flush=True)
    
    # 2. Filter
    existing_set = load_master_candidates()
    filtered = filter_candidates(raw_candidates, existing_set)
    print(f"Post-filter: {len(filtered)} (hard-rejected: {len(raw_candidates) - len(filtered)})", flush=True)
    
    if not filtered:
        print("No new candidates after filtering. Logging empty cycle.", flush=True)
        row = {
            "ts": ts_start.isoformat(),
            "category": category,
            "category_index": cat_idx,
            "generated": len(raw_candidates),
            "post_filter": 0,
            "checked": 0,
            "available": 0,
            "scored_75plus": 0,
            "scored_85plus": 0,
            "new_shortlist_entries": 0,
            "total_master_candidates": len(existing_set),
        }
        with CYCLE_LOG.open("a") as f:
            f.write(json.dumps(row) + "\n")
        return
    
    # 3. Append to master
    new_added = save_new_candidates(filtered)
    
    # 4. Domain check
    print(f"Running domain check on {len(filtered)} names ({len(filtered)*3} domains)...", flush=True)
    check_results = run_domain_check(filtered)
    append_to_master_results(check_results)
    
    available_count = sum(1 for r in check_results if r.get("available") is True)
    print(f"Available: {available_count} / {len(check_results)}", flush=True)
    
    # 5. Score available names
    available_results = [r for r in check_results if r.get("available") is True]
    print(f"Scoring {len(available_results)} available domains...", flush=True)
    scored = score_candidates_via_claude(available_results)
    
    scored_75 = [s for s in scored if s["score"] >= 75]
    scored_85 = [s for s in scored if s["score"] >= 85]
    print(f"Scored ≥75: {len(scored_75)}, ≥85: {len(scored_85)}", flush=True)
    
    # 6. Update shortlist
    prev_shortlist = []
    if MASTER_SHORTLIST.exists():
        try:
            prev_shortlist = json.loads(MASTER_SHORTLIST.read_text())
        except Exception:
            pass
    prev_names = {e["name"] for e in prev_shortlist}
    
    shortlist = update_shortlist(scored_75)
    new_entries = [e for e in shortlist if e["name"] not in prev_names]
    
    # 7. Alerts
    alert_count = log_alerts(scored, cycle_num, category)
    
    # 8. Log cycle
    total_master = len(load_master_candidates())
    row = {
        "ts": ts_start.isoformat(),
        "category": category,
        "category_index": cat_idx,
        "generated": len(raw_candidates),
        "post_filter": len(filtered),
        "checked": len(check_results),
        "available": available_count,
        "scored_75plus": len(scored_75),
        "scored_85plus": len(scored_85),
        "new_shortlist_entries": len(new_entries),
        "total_master_candidates": total_master,
    }
    with CYCLE_LOG.open("a") as f:
        f.write(json.dumps(row) + "\n")
    
    # 9b. Trigger prompt optimizer every 10 cycles
    if cycle_num % 10 == 0:
        print(f"\nCycle {cycle_num} — triggering prompt optimizer...", flush=True)
        try:
            import subprocess
            subprocess.Popen(
                [sys.executable, str(TOOLS_DIR / "prompt_optimizer.py")],
                cwd=str(TOOLS_DIR)
            )
            print("Prompt optimizer spawned in background.", flush=True)
        except Exception as e:
            print(f"Could not spawn optimizer: {e}", flush=True)

    # 9. Output summary
    elapsed = (datetime.datetime.now() - ts_start).total_seconds()
    print(f"\n=== Cycle {cycle_num} DONE in {elapsed:.0f}s ===")
    print(f"Category: {category}")
    print(f"Generated:        {len(raw_candidates)}")
    print(f"Post-filter:      {len(filtered)}")
    print(f"Available checks: {len(check_results)}")
    print(f"Available:        {available_count}")
    print(f"Scored ≥75:       {len(scored_75)}")
    print(f"Scored ≥85:       {len(scored_85)}")
    print(f"Master total:     {total_master:,} candidates ever tested")
    
    if new_entries:
        print(f"\nNEW SHORTLIST ENTRIES (from this cycle):")
        for i, e in enumerate(sorted(new_entries, key=lambda x: -x["score"])[:5], 1):
            tlds = "."+", .".join(e.get("tlds", [])) if e.get("tlds") else ""
            print(f"  {i}. {e['name']:<12} {e['score']}/100  {tlds:<20} {e.get('note','')}")
    
    print(f"\nCURRENT TOP-5 ALL-TIME SHORTLIST:")
    for i, e in enumerate(shortlist[:5], 1):
        tlds = "."+", .".join(e.get("tlds", [])) if e.get("tlds") else ""
        print(f"  {i}. {e['name']:<12} {e['score']}/100  {tlds}")
    
    if alert_count > 0:
        print(f"\n⚠️  {alert_count} ALERTS (score ≥85) — see master_alerts.txt")
    
    # Clean up temp files
    BATCH_FILE.unlink(missing_ok=True)
    BATCH_RESULTS.unlink(missing_ok=True)
    
    return row


if __name__ == "__main__":
    run_cycle()
