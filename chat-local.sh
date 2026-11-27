#!/usr/bin/env bash
# chat-local.sh — chat interactivo contra el servidor local (agentcore dev)
#
# Uso:
#   ./chat-local.sh               → conecta al puerto 8081
#   ./chat-local.sh --port 8080   → usa otro puerto
#
# Escribe "exit" o "quit" para salir. Ctrl+C también funciona.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

exec "$SCRIPT_DIR/chat.sh" --local --port 8081 "$@"
