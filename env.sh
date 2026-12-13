#!/usr/bin/env bash
# Source this file to put GreenPAK workspace tools and ~/.local/bin on PATH:
#   source ./env.sh

GREENPAK_WORKSPACE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export GREENPAK_WORKSPACE_DIR

if [ -d "$HOME/.local/bin" ]; then
    case ":$PATH:" in
        *":$HOME/.local/bin:"*) ;;
        *) export PATH="$HOME/.local/bin:$PATH" ;;
    esac
fi

case ":${PYTHONPATH:-}:" in
    *":$GREENPAK_WORKSPACE_DIR:"*) ;;
    *) export PYTHONPATH="$GREENPAK_WORKSPACE_DIR${PYTHONPATH:+:$PYTHONPATH}" ;;
esac
