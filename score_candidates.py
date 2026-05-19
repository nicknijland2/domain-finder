#!/usr/bin/env python3
"""
score_candidates.py — Read availability results, score names on objective criteria,
output ranked shortlist.

Reads:
  results.jsonl — output from domain_check.py

Outputs:
  ranked.json — sorted full ranking
  shortlist.txt — top 100 in readable format
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

RESULTS = Path("C:/Users/nanij/Documents/catalog-os/tools/results.jsonl")
OUT_RANKED = Path("C:/Users/nanij/Documents/catalog-os/tools/ranked.json")
OUT_SHORT = Path("C:/Users/nanij/Documents/catalog-os/tools/shortlist.txt")

# User-stated rejections — exclude any name with these stems
HARD_REJECT_STEMS = [
    'pilot', 'pilo', 'pilor', 'pilux', 'pilv', 'piloton', 'pilotes',
    'steward', 'stewex', 'stewor',
    'helmex',   # specifically rejected
    'decret',   # decreta rejected as too heavy (but allow decree/decro variants? keep block for now)
    'magist',   # magistry rejected (Dutch G)
    'vendov',   # vendova rejected (Italian luxury)
    'pilora',
    'stelva',
    'merchio',
    'phaos', 'laphos', 'phengos',  # random Greek
    'idlex',    # idle = wrong meaning
]

# Feminine-ending penalties
FEMININE_RE = re.compile(r'(a|ora|ana|ella|ina|illa|enna|etta|ona)$', re.I)

# Stems that signal direct semantic match for "AI runs your store"
SEMANTIC_BUCKETS = {
    'governance':  ['reg', 'regn', 'reign', 'rex', 'lex', 'magn', 'sovron', 'sover', 'monarx', 'prim',
                    'chief', 'gov', 'rule', 'judge', 'iud', 'arch', 'kratos', 'krat', 'nomos', 'nom',
                    'demex', 'demos', 'logon', 'logos', 'praxon', 'praxis', 'mandate', 'sanct',
                    'edict', 'verdict', 'gavel', 'charter', 'tribune', 'praex', 'praeto', 'praetor',
                    'arbex', 'arbon', 'arbiter', 'curat', 'tutel', 'centr', 'imper', 'pact'],
    'orchestrate': ['maest', 'conduct', 'baton', 'tempo', 'cadent', 'rhythm', 'choir', 'sympho',
                    'harm', 'tune', 'synap', 'synex', 'plex', 'nex', 'hub', 'core', 'kern',
                    'axon', 'pivot', 'piv', 'mesh', 'link', 'weav', 'knit', 'lattex', 'concord',
                    'quor', 'senex', 'sent', 'board', 'concil', 'council'],
    'helm_steer':  ['helm', 'capto', 'capt', 'nav', 'course', 'route', 'drive', 'driv', 'steer',
                    'anchor', 'mast', 'prow', 'tower', 'deck', 'hull', 'beacon', 'cmd', 'com',
                    'head', 'marshix', 'marsh'],
    'oversee':     ['vigil', 'sentin', 'observ', 'watch', 'mone', 'sentry', 'sentex',
                    'custodix', 'custod', 'curator', 'conserv', 'estat', 'manor', 'demesne',
                    'holdex', 'holden'],
    'ops_run':     ['oper', 'opex', 'ops', 'exec', 'work', 'runex', 'run'],
    'forge_infra': ['forge', 'mint', 'vault', 'anvil', 'kiln', 'granite', 'beam', 'bridge',
                    'plinth', 'brace', 'stilt', 'truss', 'girder', 'joist', 'beacon', 'lodestar',
                    'foundation', 'bedrock', 'keystone', 'cornerstone', 'linchpin', 'pillar'],
    'motion':      ['flux', 'surge', 'stream', 'tide', 'crest', 'swell', 'eddy', 'ripple',
                    'stroke', 'glide', 'sprint', 'dart', 'swift', 'velox', 'pulse', 'helix',
                    'vortex', 'flow', 'pace', 'beat', 'kinet', 'turb', 'cyclex'],
    'decisive':    ['mark', 'tally', 'edict', 'gavel', 'oath', 'vow', 'pact', 'bond', 'seal',
                    'crest', 'crown', 'reign', 'banner', 'verdict', 'pron', 'prex', 'precis'],
}

# Modern-tech-feel endings (Stripe/Vercel/Brex-tier)
MODERN_ENDINGS = ['x', 'ix', 'ex', 'ox', 'on', 'or', 'us', 'el', 'en', 'us',
                  'k', 't', 'p', 'd', 'q', 'ck', 'rt', 'nt', 'mp', 'lt', 'ke']

# Dated/clunky endings
DATED_ENDINGS = ['ify', 'ly', 'ation', 'ize']


def syllable_count(name):
    """Rough syllable count via vowel groups."""
    name = name.lower()
    groups = re.findall(r'[aeiouy]+', name)
    n = len(groups)
    # Silent -e
    if name.endswith('e') and n > 1:
        n -= 0  # don't reduce for now — too noisy
    return max(1, n)


def has_harsh_cluster(name):
    """Detect uncomfortable consonant clusters."""
    # Triple-consonant clusters mid-word are usually rough
    if re.search(r'[bcdfghjklmnpqrstvwxz]{4,}', name, re.I):
        return True
    # -ngth, -mpth etc.
    if re.search(r'(ngth|mpth|rgth)', name, re.I):
        return True
    return False


def has_plosive_opening(name):
    """Strong consonant/cluster opening — Stripe-tier recall."""
    plosives = ('b', 'p', 't', 'd', 'k', 'g', 'c', 'q')
    clusters = ('br', 'cr', 'dr', 'fl', 'gl', 'gr', 'pl', 'pr', 'sc', 'sk',
                'sl', 'sm', 'sn', 'sp', 'st', 'sw', 'tr', 'spr', 'scr', 'str',
                'kn', 'kr')
    nl = name.lower()
    if any(nl.startswith(c) for c in clusters):
        return 2
    if nl[0] in plosives:
        return 1
    return 0


def has_feminine_ending(name):
    """Returns 1 if -a, -ora, etc."""
    nl = name.lower()
    # Single -a
    if nl.endswith('a') and not nl.endswith(('ia', 'ea', 'ua')):  # -ia/-ea can read masc
        return 1
    # Specific feminine clusters
    if FEMININE_RE.search(nl):
        return 1
    return 0


def has_modern_ending(name):
    """Vercel/Brex-tier suffix."""
    nl = name.lower()
    for suf in sorted(MODERN_ENDINGS, key=len, reverse=True):
        if nl.endswith(suf):
            return True
    return False


def liquid_density(name):
    """Count of liquid/nasal consonants (l, r, m, n) per length."""
    nl = name.lower()
    return sum(1 for c in nl if c in 'lrmn') / max(1, len(nl))


def open_vowel_density(name):
    """Count of open vowels (a, o, e)."""
    nl = name.lower()
    return sum(1 for c in nl if c in 'aoe') / max(1, len(nl))


def semantic_bucket(name):
    """Returns (bucket_name, match_strength) or (None, 0)."""
    nl = name.lower()
    best = (None, 0)
    for bucket, stems in SEMANTIC_BUCKETS.items():
        for stem in stems:
            if nl.startswith(stem) or stem in nl:
                strength = len(stem) / max(1, len(nl))
                if strength > best[1]:
                    best = (bucket, strength)
    return best


def is_hard_rejected(name):
    nl = name.lower()
    for stem in HARD_REJECT_STEMS:
        if nl.startswith(stem) or stem in nl:
            return True
    return False


def score_name(name, has_io, has_ai):
    """Compute total score and breakdown."""
    breakdown = {}
    score = 0
    flags = []

    # Length scoring
    L = len(name)
    if L < 4:
        breakdown['length'] = -5; score -= 5
        flags.append('too_short')
    elif L == 4:
        breakdown['length'] = 5; score += 5
    elif L == 5:
        breakdown['length'] = 7; score += 7  # sweet spot
    elif L == 6:
        breakdown['length'] = 6; score += 6
    elif L == 7:
        breakdown['length'] = 3; score += 3
    elif L == 8:
        breakdown['length'] = -1; score -= 1
    else:
        breakdown['length'] = -4; score -= 4
        flags.append('too_long')

    # Syllables
    syl = syllable_count(name)
    if syl == 1:
        breakdown['syllables'] = 4; score += 4
    elif syl == 2:
        breakdown['syllables'] = 5; score += 5
    elif syl == 3:
        breakdown['syllables'] = 1; score += 1
    else:
        breakdown['syllables'] = -3; score -= 3
        flags.append('too_many_syllables')

    # Opening
    op = has_plosive_opening(name)
    breakdown['opening'] = op * 3
    score += op * 3
    if op == 0:
        flags.append('soft_opening')

    # Feminine ending
    fem = has_feminine_ending(name)
    breakdown['feminine'] = -fem * 8  # heavy penalty
    score -= fem * 8
    if fem:
        flags.append('feminine_ending')

    # Modern ending
    if has_modern_ending(name):
        breakdown['modern_ending'] = 3; score += 3
    else:
        breakdown['modern_ending'] = 0

    # Cluster pain
    if has_harsh_cluster(name):
        breakdown['cluster_pain'] = -3; score -= 3
        flags.append('harsh_cluster')
    else:
        breakdown['cluster_pain'] = 0

    # Phonetic beauty
    liq = liquid_density(name)
    breakdown['liquid_density'] = round(liq * 8, 1)
    score += liq * 8

    ov = open_vowel_density(name)
    breakdown['open_vowels'] = round(ov * 6, 1)
    score += ov * 6

    # Semantic match
    bucket, strength = semantic_bucket(name)
    if bucket:
        bucket_bonus = {
            'governance': 9, 'orchestrate': 8, 'helm_steer': 9, 'oversee': 7,
            'ops_run': 8, 'forge_infra': 6, 'motion': 6, 'decisive': 7
        }.get(bucket, 5)
        breakdown['semantic'] = round(bucket_bonus * strength, 1)
        breakdown['bucket'] = bucket
        score += bucket_bonus * strength
    else:
        breakdown['semantic'] = 0
        breakdown['bucket'] = None
        flags.append('no_semantic_match')

    # TLD availability bonus
    tld_bonus = 0
    if has_io and has_ai:
        tld_bonus = 4
        breakdown['tlds'] = 'io+ai'
    elif has_io:
        tld_bonus = 3
        breakdown['tlds'] = 'io'
    elif has_ai:
        tld_bonus = 2
        breakdown['tlds'] = 'ai'
    score += tld_bonus

    breakdown['_flags'] = flags
    return score, breakdown


def main():
    # Read results
    available_per_name = defaultdict(dict)  # name -> {tld: bool}
    with open(RESULTS, encoding='utf-8') as f:
        for line in f:
            r = json.loads(line)
            domain = r.get('domain', '')
            if '.' not in domain:
                continue
            name, _, tld = domain.rpartition('.')
            available_per_name[name][tld] = r.get('available', None)

    scored = []
    for name, tlds in available_per_name.items():
        has_io = tlds.get('io') is True
        has_ai = tlds.get('ai') is True
        if not (has_io or has_ai):
            continue  # skip if neither available

        if is_hard_rejected(name):
            continue

        s, b = score_name(name, has_io, has_ai)
        scored.append({
            'name': name,
            'score': round(s, 2),
            'io_available': has_io,
            'ai_available': has_ai,
            'breakdown': b,
        })

    scored.sort(key=lambda x: -x['score'])

    with open(OUT_RANKED, 'w', encoding='utf-8') as f:
        json.dump(scored, f, indent=2)

    # Top 100 readable
    with open(OUT_SHORT, 'w', encoding='utf-8') as f:
        f.write(f"# Top 100 names by score (of {len(scored)} available + non-rejected)\n\n")
        for i, x in enumerate(scored[:100], 1):
            tlds = []
            if x['io_available']: tlds.append('.io')
            if x['ai_available']: tlds.append('.ai')
            bucket = x['breakdown'].get('bucket') or '-'
            flags = ', '.join(x['breakdown']['_flags']) or '-'
            f.write(f"{i:3d}. {x['name']:14s}  score={x['score']:6.2f}  {'/'.join(tlds):8s}  bucket={bucket:12s}  flags={flags}\n")

    print(f"Total scored (available, non-rejected): {len(scored)}")
    print(f"Top 100 written to {OUT_SHORT}")
    print(f"Full ranking JSON written to {OUT_RANKED}")
    print(f"\nTop 20:")
    for i, x in enumerate(scored[:20], 1):
        tlds = []
        if x['io_available']: tlds.append('.io')
        if x['ai_available']: tlds.append('.ai')
        bucket = x['breakdown'].get('bucket') or '-'
        print(f"{i:3d}. {x['name']:14s}  score={x['score']:6.2f}  {'/'.join(tlds):8s}  bucket={bucket}")


if __name__ == '__main__':
    main()
