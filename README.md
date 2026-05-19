# domain-finder 🔍

**Autonomous 24/7 brand name discovery tool.**

Continuously generates brand name candidates, checks domain availability, scores them against a configurable rubric, and surfaces only the top hits. Built for founders who need to find a great name and are willing to test 100k+ candidates to get there.

---

## What it does

Every cycle:
1. **Generates** 500 fresh candidates via Claude (configurable model) in a rotating category (40 language/aesthetic families)
2. **Filters** against a hard-reject list you define
3. **Checks** domain availability via DNS (Cloudflare DoH) + RDAP for `.com`, `.io`, `.ai` (or any TLD)
4. **Scores** available names against a phonetic/semantic/brand rubric
5. **Surfaces** only names scoring ≥75/100 to a persistent shortlist

Separate agents run in parallel:
- **Research agent** — analyzes 100+ successful SaaS/fintech brands, extracts naming patterns, injects insights into generation prompts
- **Prompt optimizer** — every N cycles, analyzes what's working in the shortlist and rewrites the generation prompt automatically

---

## Stack

- Python 3.11+
- Claude API (via Anthropic SDK) — Haiku for generation, Sonnet for scoring, Opus for deep analysis
- Cloudflare DoH for DNS checks
- RDAP (Verisign, Identity Digital, NIC.ai) for authoritative availability
- System cron for scheduling

---

## Setup

```bash
pip install anthropic
```

Set your Anthropic API key:
```bash
export ANTHROPIC_API_KEY=sk-ant-...
```

Or if using OCPlatform proxy:
```python
client = anthropic.Anthropic(api_key="proxy", base_url="http://127.0.0.1:18801")
```

---

## Configuration

Edit `run_cycle.py` to set your project context:

```python
# In run_cycle.py — customize these for your project:

HARD_REJECT_NAMES = {"name1", "name2", ...}   # specific names to never generate
REJECT_STEMS = ["stem1", "stem2", ...]         # stem families to block
REJECT_ENDINGS = ("a", "ora", ...)             # feminine/unwanted endings

# In generate_candidates_via_claude():
# Edit the prompt to describe YOUR platform and aesthetic target
```

---

## Usage

### Run one cycle manually
```bash
python3 run_cycle.py
```

### Run continuously via cron (every 2 minutes)
```bash
# Add to crontab:
*/2 * * * * /path/to/run_cycle_cron.sh
```

### Run the research agent (analyze competitor naming patterns)
```bash
python3 research_agent.py
```

### Run the prompt optimizer
```bash
python3 prompt_optimizer.py
```

---

## Output files

| File | Contents |
|---|---|
| `master_candidates.txt` | All names ever tested (dedup) |
| `master_results.jsonl` | All domain check results |
| `master_shortlist.json` | Top 50 names scoring ≥75 |
| `master_alerts.txt` | Names scoring ≥85 |
| `URGENT_REVIEW.txt` | Names scoring ≥90 |
| `cycle_log.jsonl` | One row per cycle with stats |
| `research_insights.md` | Full research agent analysis |
| `research_context.txt` | Condensed guidance injected into prompts |
| `cron.log` | Full cron execution log |

---

## Domain check tool (standalone)

`domain_check.py` works independently:

```bash
# Check specific domains
python3 domain_check.py --file candidates.txt --tlds com,io,ai --workers 80 --out results.jsonl

# Check single names
python3 domain_check.py stripe.com plaid.io brex.ai
```

Two-phase check:
1. Cloudflare DoH → fast NXDOMAIN pre-filter
2. RDAP → authoritative confirm (where available)

Confidence levels: `high` (RDAP confirmed), `medium` (DNS only), `unknown` (rate-limited/error)

---

## Scoring rubric

Max 100 points across 5 dimensions:

| Dimension | Weight | Criteria |
|---|---|---|
| Phonetics | 30% | Beauty, opening strength, universality, no harsh clusters |
| Semantic | 25% | Fit to product, scalability across product lines, originality |
| Brand strategy | 20% | Fintech-tier feel, distinctiveness, memorability |
| Practical | 15% | Length (4-5L ideal), TLD combo, spell-after-hearing |
| Time-resistance | 10% | No 2024-cringe suffixes, tattoo test |

Thresholds: ≥75 → shortlist, ≥85 → alert, ≥90 → urgent review

---

## Category rotation (40 families)

Old Norse → Anglo-Saxon → Old Frisian → Gothic → Celtic → Sumerian → Egyptian → Phoenician → Etruscan → Mycenaean → Hittite → Ultra-short coined → -o ending coined → Vercel-tier coined → Compound English → Action verbs → Architecture → Nautical → Heraldic → Forge/metalwork → Music → Geological → Hand tools → Light/illumination → Cartography → Mathematical → CS/cybernetics → Old Slavic → Korean → Japanese → Mandarin → Sanskrit → Persian → Old Irish → Basque → Finnish → Hungarian → Greek modernized → Animals → Raptors

After 40, resets with deeper/rarer instructions per category.

---

## Scale expectations

- ~30s per cycle (Haiku generation + 80-worker domain check)
- ~30 cycles/hour at 2-min cron
- ~720 cycles/day → ~5,000 fresh names/day tested
- IP block risk: minimal at this scale (well within Cloudflare DoH + RDAP limits)

---

## Frontend

`index.html` — standalone browser UI for interactive name exploration (no backend required).
