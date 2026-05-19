#!/bin/bash
# CatalogOS domain-discovery cycle runner
# Called by system cron every 5 minutes
# Logs to /home/jarvis/code/catalog.os/tools/cron.log

TOOLS_DIR="/home/jarvis/code/catalog.os/tools"
LOG="$TOOLS_DIR/cron.log"
OCPLATFORM="/home/jarvis/.npm-global/bin/openclaw"
DISCORD_CHANNEL="channel:1500818484576124991"
TELEGRAM_NICK="7793065269"

# Rotate log if > 5MB
if [ -f "$LOG" ] && [ $(stat -c%s "$LOG" 2>/dev/null || echo 0) -gt 5242880 ]; then
    mv "$LOG" "$LOG.old"
fi

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting cycle..." >> "$LOG"

cd "$TOOLS_DIR" || exit 1

OUTPUT=$(timeout 300 python3 run_cycle.py 2>&1)
EXIT_CODE=$?

echo "$OUTPUT" >> "$LOG"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Exit: $EXIT_CODE" >> "$LOG"
echo "---" >> "$LOG"

# --- Notification logic ---

# Get current cycle count
CYCLE_COUNT=$(python3 -c "
import json
rows=[json.loads(l) for l in open('$TOOLS_DIR/cycle_log.jsonl') if l.strip()]
print(len(rows))
" 2>/dev/null || echo 0)

# 1. Every 5 cycles: post digest to Discord
if [ $((CYCLE_COUNT % 5)) -eq 0 ] && [ "$CYCLE_COUNT" -gt 0 ]; then
    DIGEST=$(python3 - <<'PYEOF'
import json
sl = json.load(open('/home/jarvis/code/catalog.os/tools/master_shortlist.json'))
rows = [json.loads(l) for l in open('/home/jarvis/code/catalog.os/tools/cycle_log.jsonl') if l.strip()]
total_checked = sum(r.get('checked',0) for r in rows)
top5 = sl[:5]
lines = [f"**Domain Discovery update — cycle {len(rows)} | {total_checked:,} domains getest | {rows[-1]['total_master_candidates']:,} kandidaten**"]
lines.append("")
lines.append("Top-5 shortlist tot nu toe:")
for i,e in enumerate(top5,1):
    tlds = '.'+' .'.join(e.get('tlds',[]))
    lines.append(f"{i}. **{e['name']}** {e['score']}/100  {tlds}  — {e.get('note','')}")
lines.append("")
lines.append("Geen ≥85 hits nog. Grinder loopt door.")
print('\n'.join(lines))
PYEOF
)
    $OCPLATFORM message send --channel discord --target "$DISCORD_CHANNEL" -m "$DIGEST" >> "$LOG" 2>&1
fi

# 2. Check for >=90 hit (URGENT_REVIEW.txt updated in last 6 min)
if [ -f "$TOOLS_DIR/URGENT_REVIEW.txt" ]; then
    URGENT_RECENT=$(find "$TOOLS_DIR/URGENT_REVIEW.txt" -mmin -6 2>/dev/null | wc -l)
    if [ "$URGENT_RECENT" -gt 0 ]; then
        URGENT_CONTENT=$(tail -10 "$TOOLS_DIR/URGENT_REVIEW.txt")
        $OCPLATFORM message send --channel discord --target "$DISCORD_CHANNEL" \
            -m "🚨 **DOORBRAAK ≥90** — direct reviewen!
\`\`\`
${URGENT_CONTENT}
\`\`\`" >> "$LOG" 2>&1
        $OCPLATFORM message send --channel telegram --target "$TELEGRAM_NICK" \
            -m "🚨 CatalogOS naam DOORBRAAK ≥90 gevonden! Check Discord #catalogos-general" >> "$LOG" 2>&1
    fi
fi

# 3. Check for >=85 alert (master_alerts.txt updated in last 6 min)
if [ -f "$TOOLS_DIR/master_alerts.txt" ] && [ -s "$TOOLS_DIR/master_alerts.txt" ]; then
    ALERTS_RECENT=$(find "$TOOLS_DIR/master_alerts.txt" -mmin -6 2>/dev/null | wc -l)
    if [ "$ALERTS_RECENT" -gt 0 ]; then
        ALERT_CONTENT=$(tail -8 "$TOOLS_DIR/master_alerts.txt")
        $OCPLATFORM message send --channel discord --target "$DISCORD_CHANNEL" \
            -m "⚡ **Score ≥85 gevonden!**
\`\`\`
${ALERT_CONTENT}
\`\`\`" >> "$LOG" 2>&1
        $OCPLATFORM message send --channel telegram --target "$TELEGRAM_NICK" \
            -m "⚡ CatalogOS naam ≥85 gevonden! Check Discord #catalogos-general" >> "$LOG" 2>&1
    fi
fi

exit $EXIT_CODE
