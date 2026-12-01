#!/bin/bash
U=https://mcp.brickfact.com/mcp
H=(-H 'Content-Type: application/json' -H 'Accept: application/json, text/event-stream')
call() { curl -s "${H[@]}" -X POST $U -d "$1"; echo; }
echo "== names"
call '{"jsonrpc":"2.0","id":2,"method":"tools/list"}' | python3 -c "
import json,sys
d=json.load(sys.stdin)
for t in d['result']['tools']:
    print('TOOL', t['name'], '::', t['description'][:300])
    if 'price' in t['name'] or 'history' in t['name'] or 'value' in t['name']:
        print(json.dumps(t['inputSchema'])[:1500]); print(json.dumps(t.get('outputSchema',{}))[:3000])
"
for n in 10294 75313 7639; do
echo "== history $n"
call "{\"jsonrpc\":\"2.0\",\"id\":3,\"method\":\"tools/call\",\"params\":{\"name\":\"get_price_history\",\"arguments\":{\"market\":\"DE\",\"set_id\":$n}}}" | head -c 4000; echo
done
