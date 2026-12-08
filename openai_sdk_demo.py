"""智能体对外就是一个"OpenAI 模型"：官方 SDK 改 base_url + api_key 就能调。"""
import os
os.environ["NO_PROXY"] = "127.0.0.1,localhost"
from openai import OpenAI
client = OpenAI(base_url="http://127.0.0.1:8088/v1", api_key=__import__("os").environ["AP_AGENT_TOKEN"])  # 智能体详情页复制
stream = client.chat.completions.create(model="", stream=True,
    messages=[{"role": "user", "content": "帮我看下最近几天投放有没有异常？"}])
for chunk in stream:
    ev = getattr(chunk, "agent_event", None) or (chunk.model_extra or {}).get("agent_event")
    if ev: print(f"\n  ⚙ {ev.get('tool')} {ev.get('status')}", flush=True)
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
print()
