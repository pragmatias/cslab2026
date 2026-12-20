#!/usr/bin/env bash
# Human arm of the bench (demo 4.4): runs the 15 questions of bench/questions.py against ONE server, one
# Claude Code session per question, in an empty working directory, with the built-in tools off.
# Usage (from the lab root, the server already up):
#   [MODEL=<model>] bench/run_arm.sh mcp-postgres|mcp-postgres-norules|mcp-cube|mcp-silver|mcp-silver-norules
# mcp-postgres-norules is the mcp-postgres server and tools without rules.md (revision 3 of PROTOCOL.md).
# mcp-silver and mcp-silver-norules: the same DBHub server, the silver_ro tool only (role_bench_silver, which
# cannot read gold), with bench/rules_silver.md or without any rules text (revision 4 of PROTOCOL.md).
# Writes Qnn.jsonl (full stream), Qnn.txt (final answer text) and meta.json under output/replay/demo_4_4/<server>/
# (ignored by git). REFERENCE=1 writes the reference run instead, under output/demo_4_4_transcripts/claude-code/<server>/.
set -euo pipefail
SERVER="${1:?mcp-postgres, mcp-postgres-norules, mcp-cube, mcp-silver or mcp-silver-norules}"
MODEL="${MODEL:-claude-haiku-5-5}"    # default: the model of the recorded runs
LAB="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${REFERENCE:-0}" = 1 ]; then OUT="$LAB/output/demo_4_4_transcripts/claude-code/$SERVER"; else OUT="$LAB/output/replay/demo_4_4/$SERVER"; fi
mkdir -p "$OUT"
CONFIG="$SERVER"
case "$SERVER" in
  mcp-postgres)
    ALLOW="mcp__postgres__execute_sql_gold_ro"
    DENY="mcp__postgres__execute_sql_gold_open mcp__postgres__execute_sql_silver_ro"
    RULES="$(cat "$LAB/bench/rules.md")" ;;
  mcp-postgres-norules)
    ALLOW="mcp__postgres__execute_sql_gold_ro"
    DENY="mcp__postgres__execute_sql_gold_open mcp__postgres__execute_sql_silver_ro"
    RULES=""; CONFIG="mcp-postgres" ;;
  mcp-cube)
    ALLOW="mcp__cube__cube_meta mcp__cube__cube_load"; DENY=""; RULES="" ;;
  mcp-silver)
    ALLOW="mcp__postgres__execute_sql_silver_ro"
    DENY="mcp__postgres__execute_sql_gold_ro mcp__postgres__execute_sql_gold_open"
    RULES="$(cat "$LAB/bench/rules_silver.md")"; CONFIG="mcp-postgres" ;;
  mcp-silver-norules)
    ALLOW="mcp__postgres__execute_sql_silver_ro"
    DENY="mcp__postgres__execute_sql_gold_ro mcp__postgres__execute_sql_gold_open"
    RULES=""; CONFIG="mcp-postgres" ;;
  *) echo "unknown server $SERVER" >&2; exit 2 ;;
esac
printf '{"server": "%s", "claude_code": "%s", "model": "%s", "date": "%s"}\n' \
  "$SERVER" "$(claude --version | cut -d' ' -f1)" "$MODEL" "$(date +%F)" > "$OUT/meta.json"
FORMAT="$(python3 -c "import sys; sys.path.insert(0, '$LAB/bench'); import questions; print(questions.FORMAT)")"
# The questions reach the loop on stdin: each client call reads /dev/null, or it would swallow the remaining questions.
python3 -c "
import sys; sys.path.insert(0, '$LAB/bench'); import questions
for q in questions.QUESTIONS: print(q['id'] + '\t' + q['text'])" | while IFS=$'\t' read -r QID TEXT; do
  WORK="$(mktemp -d)"
  echo "== $SERVER $QID"
  ( cd "$WORK" && timeout 900 claude -p "$TEXT $FORMAT" --model "$MODEL" \
      --strict-mcp-config --mcp-config "$LAB/bench/$CONFIG.json" --tools "" \
      --allowedTools $ALLOW ${DENY:+--disallowedTools $DENY} \
      --setting-sources project --no-session-persistence --permission-mode dontAsk \
      ${RULES:+--append-system-prompt "$RULES"} \
      --output-format stream-json --verbose < /dev/null > "$OUT/$QID.jsonl" ) || echo "session $QID ended with an error" >&2
  python3 - "$OUT/$QID.jsonl" "$OUT/$QID.txt" <<'PY'
import json, sys
text = ""
for line in open(sys.argv[1], encoding="utf-8"):
    try:
        ev = json.loads(line)
    except ValueError:
        continue
    if ev.get("type") == "result":
        text = ev.get("result", "")
open(sys.argv[2], "w", encoding="utf-8").write(text + "\n")
PY
  rm -rf "$WORK"
done
