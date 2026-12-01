#!/bin/bash
U=https://mcp.brickfact.com/mcp
H=(-H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream')
echo "== CORS preflight"
curl -s -i -X OPTIONS $U -H 'Origin: https://stephanweigelt-ger.github.io' -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: content-type,accept,mcp-session-id' | head -20
echo "== initialize"
curl -s -D h.txt "${H[@]}" -H 'Origin: https://stephanweigelt-ger.github.io' -X POST $U -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"collector","version":"1.0"}}}' | head -c 3000; echo
cat h.txt
SID=$(grep -i '^mcp-session-id' h.txt | cut -d' ' -f2 | tr -d '\r')
S=(); [ -n "$SID" ] && S=(-H "Mcp-Session-Id: $SID")
curl -s "${H[@]}" "${S[@]}" -X POST $U -d '{"jsonrpc":"2.0","method":"notifications/initialized"}' >/dev/null
echo "== tools/list"
curl -s "${H[@]}" "${S[@]}" -X POST $U -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | head -c 12000; echo
