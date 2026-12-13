#!/usr/bin/env bash
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec env PROJECT="$PROJECT_DIR" "$PROJECT_DIR/../../scripts/gp.sh" "$@"
