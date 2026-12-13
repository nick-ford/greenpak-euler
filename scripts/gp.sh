#!/usr/bin/env bash
# GreenPAK SLG46826V (SLG4DVKINTRO) build, simulate, probe, RAM-load, and NVM-flash helper.
# Supports both the starter design and isolated subprojects (e.g. PROJECT=project-euler/001-multiples-of-3-or-5).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

if [ -f "$WORKSPACE_DIR/env.sh" ]; then
    # shellcheck disable=SC1091
    source "$WORKSPACE_DIR/env.sh"
fi

PROJECT="${PROJECT:-designs/starter}"
if [[ "$PROJECT" = /* ]]; then
    PROJECT_DIR="$PROJECT"
else
    PROJECT_DIR="$WORKSPACE_DIR/$PROJECT"
fi

if [ ! -d "$PROJECT_DIR" ]; then
    echo "ERROR: Project directory not found: $PROJECT_DIR" >&2
    exit 1
fi

CMD="${1:-help}"
shift || true

case "$CMD" in
    check|probe|build|sim|load|flash|reset)
        exec python3 "$WORKSPACE_DIR/tools/gp_cli.py" --project "$PROJECT_DIR" "$CMD" "$@"
        ;;
    clean)
        rm -rf "$PROJECT_DIR/build"
        echo "Cleaned $PROJECT_DIR/build"
        ;;
    help|-h|--help)
        cat <<EOF
Usage: $(basename "$0") <command> [args...]

Commands:
  check               Verify Python 3 and SLG4DVKINTRO USB HID detection/permissions.
  probe               Switch SLG4DVKINTRO to Active Mode, power VDD/VDD2, scan I2C & read counters.
  sim                 Run cycle-accurate bitstream simulation (test_sim.py).
  build               Compile design.py -> build/design.hex, build/design.bin, build/resources.txt.
  load                Load compiled bitstream into SLG46826V volatile RAM (zero NVM wear).
  flash               Erase, program, verify MTP NVM (pages 0..13), and soft-reset.
  reset               Soft-reset SLG46826V (0xC8 <- 0x02).
  clean               Remove \$PROJECT/build artifacts.

Environment overrides:
  PROJECT=<dir>       Target design directory (default: designs/starter)
EOF
        ;;
    *)
        echo "Unknown command: $CMD" >&2
        exit 1
        ;;
esac
