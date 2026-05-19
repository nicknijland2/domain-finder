#!/usr/bin/env python3
"""
curate_v3.py — Combine round 1+2, tier-categorize by aesthetic family.
"""

import json
import re
from collections import defaultdict
from pathlib import Path

R1 = Path("C:/Users/nanij/Documents/catalog-os/tools/results.jsonl")
R2 = Path("C:/Users/nanij/Documents/catalog-os/tools/results_round2.jsonl")
OUT = Path("C:/Users/nanij/Documents/catalog-os/tools/curated_v3.txt")

# Hard rejects (user-stated)
HARD_REJECT = {
    'pilot', 'pilora', 'piloton', 'pilotes', 'pilor', 'pilux', 'pilvo',
    'steward', 'stewex', 'stewor',
    'helmex', 'helmen', 'helmon', 'helmor', 'helmel', 'helmix',
    'decreta', 'decretex', 'decretor', 'decreon', 'decreten',
    'magistry', 'magnex', 'magnix', 'magnar',
    'vendova',
    'merchio',
    'stelva',
    'velix',
    'kratex', 'kratos', 'kratel', 'kratan', 'kratir', 'kratil', 'kratus',
    'comor', 'comel', 'comen', 'comix',
    'maestor', 'maestren', 'maestrex', 'maestrix', 'maestrum',
    'quorel', 'quorom', 'quorum', 'quorex', 'quorix',
    'phaos', 'laphos', 'phengos',
    'idlex',
}

FEMININE_RE = re.compile(r'(a|ora|ana|ella|ina|illa|enna|etta|ona|ia)$', re.I)


def is_feminine(name):
    nl = name.lower()
    if nl.endswith('a'):
        return True
    if nl.endswith('ina') or nl.endswith('ella') or nl.endswith('ora'):
        return True
    return False


def has_plosive_opening(name):
    plosives = ('b', 'p', 't', 'd', 'k', 'g', 'c', 'q')
    clusters = ('br', 'cr', 'dr', 'fl', 'gl', 'gr', 'pl', 'pr', 'sc', 'sk',
                'sl', 'sm', 'sn', 'sp', 'st', 'sw', 'tr', 'spr', 'scr', 'str',
                'kn', 'kr', 'fr', 'kl')
    nl = name.lower()
    if any(nl.startswith(c) for c in clusters):
        return 2
    if nl[0] in plosives:
        return 1
    return 0


# REAL ENGLISH WORDS that the user might recognize as legitimate brand names
# (subset of common dictionary words; not exhaustive)
REAL_ENGLISH = set("""
abet abut ace acme acorn acre adept adze aegis agate agent aim alder alloy
amber ambit ample amply anchor anode anvil apex apt arbor arc arch ardor
ark arm armor ascot aspen aster atlas atoll attic auger augur auto avid
awl axe axis axle bade badge baize balm banner barge basal basin baste baton
beacon beam beech behest belay belt bevel bezel bias bid billet binder birch
blade blaze blazon blend blink blip bloc block blue bluff bobbin bode bold
bollard bolt bond boom brace brand brass brawn brazen breach break brick
bridge brief brig brink brisk bronze brook brunt buckle budge buoy cache
cadence cairn caliper canon canto capstan captain carat cargo carve case
cast caster cedar center chain chamber charter chase chime chisel clamp
clarion clasp claw cleat cleave clef clerk clinch clip cloak clout clutch
coal coast cobalt cogent coin column comet compass console cornice cosset
craft crag crane crate credo crest crew crib crimp crown crucible cruise
crux cue curate cusp dado dart dash data davit deck decree dell delta depot
derby dial digit ditto dock docket domain dome dormer drake draught draw
drift drive drove duct edict ember ensign falcon fender flax fleet flint
forge fulcrum gable gauntlet gavel girder glade glance glean gleam glint
gouge granite grist gusset halyard herald ibex ingot jasper joist keel
kestrel kiln kindle lathe ledger lintel mallet mandate matrix mattock miter
mullion nexus oath oryx pact parley pennant pilaster pivot plinth plumb
prism quill ravelin relay rivet rudder scaffold schist scout scrivener
scupper sigil slate smelter soffit span spire sprint spry stag staple stave
stipple strake stride sturdy sumac surge tablet tally tarn temper tenor
tide tiller torch trove truss vellum verge vigil vow drape preset prowl
prune press print probe pace pack park parse pave plot plant pluck plunge
poise pour pivot prime post prop brace bake brand bend broker breed brood
build buy bound boost beam bid bind brew back tend tag tape test till tip
toll tow tame top tilt trace track trade train trail trim drum dwell deal
delve dock draw dredge dial keep keen kit knit knot crown crank chart churn
chase charge chime chip choose cite clip climb close clutch coach coast
code coin comb cord core count court cover gauge gild gird glean glide
goad graft graze greet grip groom guard guide gut goal gain dome cleat
gaff mast prow keel hull reef brig scow sloop awl adze vise drill file
gouge plane lathe chisel seal oath vow brief mark brand edict writ dart
dash leap glide brisk swift spurt bound weave braid mesh twine link splice
mint smelt weld mold cast plate ingot stash trunk crate route course path
glint gleam blaze flare torch prism spark glow crest sigil trump suit deck
chord beat note riff slate shale agate basalt bronze steel brass drake stag
lynx oryx ibex hawk kite swan finch crane crisp crock crook crux plait plump
plumb plume stalk stamp stark stomp stove trail track tract trade trent bunt
dunk flick flank flash flask flush gleam glade gloss grasp grist gulch gust
knack knell knurl plush pluck prong prune quench quill quirk quest shaft sheaf
shear shrub shunt skiff skirl skulk slant sleek sleet slosh sluice smelt smith
snare sneak snip snipe snug spire splay splint sprig sprout spry spume stalk
stark stash stead steed stem stilt stoat stoke stomp stout strop swath swing
swipe swirl swish swoop tarn tine trend trice trill trove trunk tryst twang
twine twist verge vouch wedge welt whisk whorl zenith brunt chock chord clamp
clasp cleft clink clout clump crank crock crypt darts delve drape drift ember
flare fleck flint flume frost gable gland glen gloss glyph gnarl grain grasp
grout grove heft hoist ingot jambs joust knurl loft mast mead mend moss mote
notch parse patch plait plumb prong prow quest quill realm rift rivet roost
rune sash scrim shed sheaf shore shire slate sleek slope sluice smith snare
spire sprig sprout stoke stone strop swift tarn thrum toll torch trove trunk
tusk vouch wedge whorl wreath yacht
""".split())

# Norse / mythological seed list (broader)
NORSE_MYTHO = set("""
freyr bragi tyr vidar vali forseti honir mimir skirnir magni modi ull
volund hodr sindri eitri hugin munin gungnir draupnir sigurd algiz tiwaz
fehu othala dagaz eiwaz kenaz gebo ansuz eorl thane ealdor reeve sceop
enki enlil atum ptah khnum sobek asshur marduk ninurta bran lugh goban
donn belenus volgar skagen drekken brokken vargin frenir voldir glenar
vraken krenar beldir frendr vandir skardir vorgan skerdir brenhar voldek
drengar hropt gylfi ragnar balder hermod nidhogg fenrir garmr ymir buri
borr kvasir gerd thrym surtr muspell glitnir folkvang bifrost midgard
asgard vanaheim jotnir brokr sindric eitric ragnir volsung helgi sigmund
hagen gunnar hogni atli hengist horsa beowulf hrothgar wiglaf unferth
grendel breca hygelac ohthere onela hrethel heorot geatland scyld beow
freawaru ingeld fitela sigemund elnir forkar grimnir hroth ulfgar gormund
varnir thengar skornir bregnar folkvar gondir hraefn wendel runar osric
draugr nidir varghr skoll hati hrym loptr ratatosk freki geri sleipner
""".split())


def main():
    by_name = defaultdict(dict)
    for path in (R1, R2):
        with open(path, encoding='utf-8') as f:
            for line in f:
                r = json.loads(line)
                d = r.get('domain', '')
                if '.' not in d:
                    continue
                name, _, tld = d.rpartition('.')
                by_name[name][tld] = r.get('available')

    available = {
        n: tlds for n, tlds in by_name.items()
        if (tlds.get('io') is True or tlds.get('ai') is True)
        and n not in HARD_REJECT
        and not is_feminine(n)
        and 4 <= len(n) <= 10
    }
    print(f"Pool of available + non-rejected + masculine + 4-10L: {len(available)}\n")

    # Tier S: Real English single words (Stripe/Plaid/Brex-tier territory)
    tier_s = sorted([n for n in available if n in REAL_ENGLISH], key=lambda n: (len(n), n))

    # Tier N: Norse / mythological non-Latin
    tier_n = sorted([n for n in available if n in NORSE_MYTHO and n not in tier_s], key=lambda n: (len(n), n))

    rest = [n for n in available if n not in tier_s and n not in tier_n]

    # Tier C: Compound English (length 7-10 with two recognizable English stems)
    # Heuristic: name contains stem like store/shop/trade/vend/cart/mart/sell/brand/ship/ledger
    #            AND length >= 7
    commerce_stems = ('store', 'shop', 'trade', 'vend', 'cart', 'mart', 'sell',
                       'brand', 'ship', 'ledger', 'mint', 'vault', 'forge', 'coin',
                       'pact', 'mark', 'fund', 'bond')
    def is_compound(n):
        if len(n) < 6:
            return False
        for s in commerce_stems:
            if n.startswith(s) and len(n) > len(s) + 2:
                return True
        return False
    tier_c = sorted([n for n in rest if is_compound(n)], key=lambda n: (len(n), n))
    rest = [n for n in rest if n not in tier_c]

    # Tier O: -o ending modern coined (Brevo/Plivo/Twilio family)
    tier_o = sorted([n for n in rest if n.endswith('o') and 4 <= len(n) <= 6 and has_plosive_opening(n)],
                    key=lambda n: (len(n), n))
    rest = [n for n in rest if n not in tier_o]

    # Tier P: 4-5L plosive-opening modern coined (Brex/Plex tier)
    tier_p = sorted([n for n in rest if 4 <= len(n) <= 5 and has_plosive_opening(n) >= 1],
                    key=lambda n: (len(n), n))
    rest = [n for n in rest if n not in tier_p]

    # Tier X: rest
    tier_x = sorted(rest, key=lambda n: (len(n), n))

    def fmt(n):
        tlds = available[n]
        marks = []
        if tlds.get('io') is True:
            marks.append('.io')
        if tlds.get('ai') is True:
            marks.append('.ai')
        return f"  {n:14s}  {'/'.join(marks)}"

    lines = []
    lines.append(f"# Curated v3 — {len(available)} available pool (round1 + round2)\n")
    lines.append(f"## TIER S — Real English single words  [{len(tier_s)}]")
    for n in tier_s: lines.append(fmt(n))
    lines.append(f"\n## TIER N — Norse / Mythological non-Latin  [{len(tier_n)}]")
    for n in tier_n: lines.append(fmt(n))
    lines.append(f"\n## TIER C — Compound English (store/trade/vend/... prefix)  [{len(tier_c)}]")
    for n in tier_c: lines.append(fmt(n))
    lines.append(f"\n## TIER O — -o ending modern coined (Brevo/Plivo family) 4-6L  [{len(tier_o)}]")
    for n in tier_o: lines.append(fmt(n))
    lines.append(f"\n## TIER P — 4-5L plosive coined (Brex/Plex tier)  [{len(tier_p)}]")
    for n in tier_p: lines.append(fmt(n))
    lines.append(f"\n## TIER X — rest  [{len(tier_x)}]")
    for n in tier_x[:80]: lines.append(fmt(n))
    lines.append(f"\n  ... +{len(tier_x)-80 if len(tier_x)>80 else 0} more")

    OUT.write_text('\n'.join(lines), encoding='utf-8')

    print(f"TIER S — Real English ({len(tier_s)}):")
    for n in tier_s: print(fmt(n))
    print(f"\nTIER N — Norse/Mytho ({len(tier_n)}):")
    for n in tier_n[:30]: print(fmt(n))
    print(f"\nTIER C — Compound English ({len(tier_c)}, showing 20):")
    for n in tier_c[:20]: print(fmt(n))
    print(f"\nTIER O — -o coined modern ({len(tier_o)}, showing 30):")
    for n in tier_o[:30]: print(fmt(n))
    print(f"\nTIER P — 4-5L plosive coined ({len(tier_p)}, showing 30):")
    for n in tier_p[:30]: print(fmt(n))

    print(f"\nFull output: {OUT}")


if __name__ == '__main__':
    main()
