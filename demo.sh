#!/bin/sh
# The demos of the cslab lab, run from its root. Each demo is a file in demos/: a card (#@ lines)
# and the commands the article shows, in "# region:" blocks.
#   ./demo.sh                  the demos, then the validation commands
#   ./demo.sh 1.1              the card of one demo: question, claims, services, access, output, commands, validation
#   ./demo.sh 1.1 --run        runs the commands of the card one after the other and keeps what they print
#                              in output/demos/demo_1_1.log ("$ command", then its output)
#   ./demo.sh setup | stop | reset   prepare the warehouse and the tools of part 1 | stop | stop and drop the volumes
#   ./demo.sh governance       stop the BI tools, start OpenMetadata and Oxigraph, ingest and project (demos 3.3 to 3.5)
#   ./demo.sh serie --run      the whole series (part 5): ./validate.sh --list, then ./validate.sh, kept in output/demos/serie.log
# A line "#$ ..." in a demo is a command shown on the card and left out of --run: type it by hand.
# validate.sh stays the one validation command: demo.sh shows and replays. Before --run it checks one thing:
# the services a card lists in "#@ en-service:" (started by a prerequisite such as ./demo.sh governance) are running.
set -eu
cd "$(dirname "$0")"

file_of() {
  case "$1" in
    setup|stop|reset|governance|serie) echo "demos/$1.sh" ;;
    [1-5].[1-9]) echo "demos/demo_$(echo "$1" | tr . _).sh" ;;
    *) return 1 ;;
  esac
}

# Values of one card field, one per line (a field may repeat).
field() { sed -n "s/^#@ $2: //p" "$1"; }

# The commands as the article shows them: step comments and commands, without the card and the region markers.
body() { grep -v '^#@ ' "$1" | grep -v '^# \(end\)\{0,1\}region: ' | awk 'NF || started { started = 1; print }'; }

# One line per step comment (kept as is) or per command (continuation lines joined).
steps() {
  body "$1" | awk '
    /^[[:space:]]*$/ { next }
    /^#/ && cmd == "" { print; next }
    { line = $0; sub(/[[:space:]]*\\$/, "", line); if (cmd != "") sub(/^[[:space:]]+/, "", line)
      cmd = cmd (cmd == "" ? "" : " ") line
      if ($0 !~ /\\$/) { print cmd; cmd = "" } }'
}

card() {
  f=$1
  echo "== $(field "$f" titre)"
  for k in question claims prérequis services accès sortie; do
    case "$k" in
      question) label="Question  " ;; claims) label="Claims    " ;; prérequis) label="Prérequis " ;;
      services) label="Services  " ;; accès) label="Accès     " ;; sortie) label="Sortie    " ;;
    esac
    field "$f" "$k" | while IFS= read -r v; do echo "   $label $v"; done
  done
  echo
  echo "Commandes, depuis la racine du lab :"
  body "$f" | sed 's/^/   /'
  echo
  v=$(field "$f" validation)
  [ -z "$v" ] || echo "Validation de la démo : $v (repart de zéro : supprime le volume PostgreSQL, à lancer après vos manipulations)"
  echo "Validation globale : ./validate.sh"
}

# The terminal colour codes (dbt writes some even without a terminal) leave the log, not the screen.
strip_colours() { esc=$(printf '\033'); sed "s/${esc}\[[0-9;?]*[A-Za-z]//g" "$1" > "$1.tmp" && mv "$1.tmp" "$1"; }

# Services that another script starts (card field "#@ en-service:", compose service names): stop before the log is
# overwritten if one is not running, and name the prerequisite.
check_running() {
  missing=""
  for s in $(field "$1" en-service); do
    [ -n "$(docker ps -q --filter label=com.docker.compose.project=cslab --filter "label=com.docker.compose.service=$s" --filter status=running)" ] \
      || missing="$missing $s"
  done
  [ -z "$missing" ] && return 0
  echo "demo.sh: service(s) not running:$missing - prérequis : $(field "$1" prérequis)" >&2
  exit 3
}

run() {
  f=$1
  check_running "$f"
  log="output/demos/$(basename "$f" .sh).log"
  rc_file=$(mktemp)
  mkdir -p output/demos
  echo "# ./demo.sh $2 --run, $(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$log"
  steps "$f" > "$rc_file.steps"
  n=0
  while IFS= read -r line <&3; do
    case "$line" in
      "#"*) printf '\n%s\n' "$line" | tee -a "$log"; continue ;;
    esac
    n=$((n + 1))
    printf '$ %s\n' "$line" | tee -a "$log"
    # errexit is inherited by the group: the exit status is kept with if/else, not with ";".
    { if sh -c "$line" < /dev/null 2>&1; then c=0; else c=$?; fi; echo "$c" > "$rc_file"; } | tee -a "$log"
    rc=$(cat "$rc_file")
    if [ "$rc" != 0 ]; then
      echo "demo.sh: command $n exited with $rc, stopping (log: $log)" | tee -a "$log"
      rm -f "$rc_file" "$rc_file.steps"
      strip_colours "$log"
      exit "$rc"
    fi
  done 3< "$rc_file.steps"
  rm -f "$rc_file" "$rc_file.steps"
  strip_colours "$log"
  echo "demo.sh: $n commands, exit 0 (log: $log)"
}

list() {
  echo "Préparer et arrêter :"
  for name in setup governance stop reset; do printf '   ./demo.sh %-11s %s\n' "$name" "$(field "demos/$name.sh" titre)"; done
  echo
  echo "Démos (./demo.sh <n> affiche la fiche, ./demo.sh <n> --run exécute ses commandes) :"
  for f in demos/demo_*.sh; do
    n=$(basename "$f" .sh | sed 's/^demo_//; s/_/./')
    printf '   ./demo.sh %-11s %s\n' "$n" "$(field "$f" titre | sed 's/^Démo [0-9.]* - //')"
  done
  echo
  echo "Toute la série (partie 5) :"
  printf '   ./demo.sh %-11s %s\n' serie "$(field demos/serie.sh titre)"
  echo
  echo "Validation : ./validate.sh (tout le lab), ./validate.sh <partie> (1 à 4), ./validate.sh <n> (une démo), ./validate.sh --list"
}

usage() { echo "usage: ./demo.sh [setup | governance | stop | reset | serie | <n>] [--run]" >&2; exit 2; }

[ $# -le 2 ] || usage
if [ $# -eq 0 ]; then list; exit 0; fi
f=$(file_of "$1") || usage
[ -f "$f" ] || { echo "demo.sh: no demo $1 ($f)" >&2; exit 2; }
case "${2:-}" in
  "") card "$f" ;;
  --run) run "$f" "$1" ;;
  *) usage ;;
esac
