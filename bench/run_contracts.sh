#!/usr/bin/env bash
# Human arm of the contract bench (demo 4.5): the 5 questions of bench/contracts.py, one session per question,
# in an empty working directory, against the MCP contracts server (profile mcp-contracts, port 8082).
# Usage (from the lab root, the server up):  [MODEL=<model>] bench/run_contracts.sh claude-code
#   MODEL is a Claude Code model name, claude-haiku-5-5 by default. Claude Code is the only client (2026-12-16).
# Writes Knn.jsonl (full stream), Knn.txt (final answer text) and meta.json under output/replay/demo_4_5/<client>/
# (ignored by git). REFERENCE=1 writes the reference run instead, under output/demo_4_5_transcripts/<client>/mcp-contracts/.
set -euo pipefail
CLIENT="${1:?claude-code}"
MODEL="${MODEL:-claude-haiku-5-5}"    # default: the model of the recorded runs
LAB="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${REFERENCE:-0}" = 1 ]; then OUT="$LAB/output/demo_4_5_transcripts/$CLIENT/mcp-contracts"; else OUT="$LAB/output/replay/demo_4_5/$CLIENT"; fi
mkdir -p "$OUT"
case "$CLIENT" in
  claude-code) VERSION="$(claude --version | cut -d' ' -f1)" ;;
  *) echo "unknown client $CLIENT" >&2; exit 2 ;;
esac
printf '{"client": "%s", "version": "%s", "model": "%s", "date": "%s"}\n' "$CLIENT" "$VERSION" "$MODEL" "$(date +%F)" > "$OUT/meta.json"
FORMAT="$(python3 -c "import sys; sys.path.insert(0, '$LAB/bench'); import questions; print(questions.FORMAT)")"
# The questions reach the loop on stdin: each client call reads /dev/null, or it would swallow the remaining questions.
python3 -c "
import sys; sys.path.insert(0, '$LAB/bench'); import contracts
for q in contracts.QUESTIONS: print(q['id'] + '\t' + q['text'])" | while IFS=$'\t' read -r QID TEXT; do
  WORK="$(mktemp -d)"
  echo "== $CLIENT $QID"
  ( cd "$WORK" && timeout 900 claude -p "$TEXT $FORMAT" --model "$MODEL" \
      --strict-mcp-config --mcp-config "$LAB/bench/mcp-contracts.json" --tools "" \
      --allowedTools mcp__contracts__list_contracts mcp__contracts__read_contract mcp__contracts__search_contracts \
      --setting-sources project --no-session-persistence --permission-mode dontAsk \
      --output-format stream-json --verbose < /dev/null > "$OUT/$QID.jsonl" ) || echo "session $QID ended with an error" >&2
  python3 - "$OUT/$QID.jsonl" "$OUT/$QID.txt" <<'PY'
import json, sys
src, dst = sys.argv[1:3]
text = ""
for line in open(src, encoding="utf-8"):
    try:
        ev = json.loads(line)
    except ValueError:
        continue
    if ev.get("type") == "result":
        text = ev.get("result", "")
open(dst, "w", encoding="utf-8").write(text + "\n")
PY
  rm -rf "$WORK"
done
