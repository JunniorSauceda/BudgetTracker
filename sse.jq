# sse.jq — extrae el texto de la respuesta SSE que devuelve agentcore invoke --json
#
# Uso:
#   agentcore invoke ... --json | jq -r -f sse.jq

.body
| split("\n\n")[]
| select(startswith("data: "))
| ltrimstr("data: ")
| if startswith("{") then
    ( fromjson? | .text // .content // tostring ) // .
  else
    .
  end
