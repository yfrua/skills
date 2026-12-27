#!/usr/bin/env bash
set -euo pipefail

# Links <repo>/global/AGENTS.md into local AI tool global rule locations.
#
# Default behavior: links only tools whose config directory already exists.
# Options:
#   --all                       Create parent dirs as needed and link all known targets
#   --targets <list>            Comma-separated targets: codex,claude,gemini,antigravity
#   -h, --help                  Show this help message

REPO="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$REPO/global/AGENTS.md"

if [ ! -f "$SRC" ]; then
  echo "error: source file not found: $SRC" >&2
  exit 1
fi

MODE="installed"
CUSTOM_TARGETS=""

while [ $# -gt 0 ]; do
  case "$1" in
    --all)
      MODE="all"
      shift
      ;;
    --targets)
      if [ $# -lt 2 ]; then
        echo "error: --targets requires a comma-separated value" >&2
        exit 1
      fi
      MODE="custom"
      CUSTOM_TARGETS="$2"
      shift 2
      ;;
    -h|--help)
      sed -n '4,11p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "error: unknown option: $1" >&2
      exit 1
      ;;
  esac
done

target_path_for() {
  case "$1" in
    codex)       printf '%s\n' "$HOME/.codex/AGENTS.md" ;;
    claude)      printf '%s\n' "$HOME/.claude/CLAUDE.md" ;;
    gemini)      printf '%s\n' "$HOME/.gemini/GEMINI.md" ;;
    antigravity) printf '%s\n' "$HOME/.gemini/config/AGENTS.md" ;;
    *)
      echo "error: unknown target '$1' (expected: codex, claude, gemini, antigravity)" >&2
      exit 1
      ;;
  esac
}

ALL_TARGETS=(codex claude gemini antigravity)
SELECTED=()

if [ "$MODE" = "all" ]; then
  SELECTED=("${ALL_TARGETS[@]}")
elif [ "$MODE" = "custom" ]; then
  IFS=',' read -r -a SELECTED <<< "$CUSTOM_TARGETS"
else
  for name in "${ALL_TARGETS[@]}"; do
    dest="$(target_path_for "$name")"
    parent="$(dirname "$dest")"
    if [ -d "$parent" ]; then
      SELECTED+=("$name")
    else
      echo "[skip]   $name ($parent not found)"
    fi
  done
fi

if [ ${#SELECTED[@]} -eq 0 ]; then
  echo "No matching targets selected. Re-run with --all or --targets <list>."
  exit 0
fi

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
SRC_REAL="$(readlink -f "$SRC")"

for name in "${SELECTED[@]}"; do
  [ -z "$name" ] && continue
  dest="$(target_path_for "$name")"
  parent="$(dirname "$dest")"
  mkdir -p "$parent"

  if [ -L "$dest" ]; then
    current="$(readlink -f "$dest" 2>/dev/null || true)"
    if [ "$current" = "$SRC_REAL" ]; then
      echo "[ok]     $name: $dest -> $SRC (already linked)"
      continue
    fi
    rm "$dest"
  elif [ -e "$dest" ]; then
    backup="${dest}.bak-${TIMESTAMP}"
    mv "$dest" "$backup"
    echo "[backup] $name: $dest -> $backup"
  fi

  ln -s "$SRC" "$dest"
  echo "[linked] $name: $dest -> $SRC"
done
