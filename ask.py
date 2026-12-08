import json, sys, time, urllib.request
# 用法: python3 ask.py <智能体token> <问题> [thinking: disabled|enabled] [模型名，如 gemma4:12b，不填用智能体默认]
token, q = sys.argv[1], sys.argv[2]
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
req = urllib.request.Request("http://127.0.0.1:8088/v1/chat/completions", method="POST",
    data=json.dumps({**({"model": sys.argv[4]} if len(sys.argv) > 4 else {}), "stream": True, "thinking": {"type": sys.argv[3] if len(sys.argv)>3 else "disabled"}, "messages": [{"role": "user", "content": q}]}).encode(),
    headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
t0 = time.time(); text = []
for raw in op.open(req, timeout=600):
    line = raw.decode().strip()
    if not line.startswith("data:") or line == "data: [DONE]": continue
    d = json.loads(line[5:])
    ev = d.get("agent_event")
    if ev:
        print(f"[{time.time()-t0:5.1f}s] STEP", json.dumps(ev, ensure_ascii=False)[:260])
    for c in d.get("choices", []):
        text.append((c.get("delta") or {}).get("content") or "")
print("\n==== ANSWER (%.1fs) ====\n" % (time.time()-t0) + "".join(text))
