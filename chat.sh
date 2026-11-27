#!/usr/bin/env bash
# chat.sh — chat interactivo con el agente SmartMoney
#
# Uso:
#   ./chat.sh                        → invoca el runtime desplegado
#   ./chat.sh --local                → invoca el servidor local (agentcore dev)
#   ./chat.sh --local --port 8081    → servidor local en puerto distinto al default
#   ./chat.sh --user alice           → usa "alice" como actor_id (activa memoria)
#   ./chat.sh --local --user alice --port 8081
#
# Escribe "exit" o "quit" para salir. Ctrl+C también funciona.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# --- Defaults ---
LOCAL=false
USER_ID="student-$(whoami)"
SESSION_ID="session-$(date +%s)-$(cat /proc/sys/kernel/random/uuid 2>/dev/null || python3 -c 'import uuid; print(uuid.uuid4())')"
RUNTIME="SmartMoney"
PORT=""

# --- Parse args ---
while [[ $# -gt 0 ]]; do
  case "$1" in
    --local)   LOCAL=true; shift ;;
    --user)    USER_ID="$2"; shift 2 ;;
    --session) SESSION_ID="$2"; shift 2 ;;
    --port)    PORT="$2"; shift 2 ;;
    -h|--help)
      sed -n '2,10p' "$0" | sed 's/^# //'
      exit 0 ;;
    *) echo "Argumento desconocido: $1"; exit 1 ;;
  esac
done

# --- Banner ---
echo ""
echo "╔══════════════════════════════════════════╗"
echo "║        SmartMoney — Chat interactivo      ║"
echo "╚══════════════════════════════════════════╝"
if $LOCAL; then
  echo "  Modo    : local (puerto ${PORT:-8080})"
else
  echo "  Modo    : desplegado (AWS)"
fi
echo "  Usuario : $USER_ID"
echo "  Sesión  : $SESSION_ID"
echo "  Escribe 'exit' para salir."
echo ""

# --- Invoke helper ---
invoke() {
  local prompt="$1"
  local json_prompt
  json_prompt=$(printf '%s' "$prompt" | python3 -c 'import json,sys; print(json.dumps(sys.stdin.read()))')

  local base_args=(
    --runtime "$RUNTIME"
    --payload "{\"prompt\": $json_prompt}"
    --session-id "$SESSION_ID"
    --header "X-Amzn-Bedrock-AgentCore-Runtime-Custom-User-Id: $USER_ID"
    --json
  )

  if $LOCAL; then
    base_args+=(--local)
    [[ -n "$PORT" ]] && base_args+=(--port "$PORT")
  fi

  agentcore invoke "${base_args[@]}" | jq -r -f "$SCRIPT_DIR/sse.jq"
}

# --- Chat loop ---
while true; do
  printf "Tú: "
  read -r input || { echo ""; break; }

  [[ -z "$input" ]] && continue
  [[ "$input" == "exit" || "$input" == "quit" ]] && { echo "¡Hasta luego!"; break; }

  echo ""
  printf "SmartMoney: "
  invoke "$input"
  echo ""
done
