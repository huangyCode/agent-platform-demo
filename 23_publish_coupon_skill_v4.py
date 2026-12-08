"""发券技能 v4：一次 python_exec 完成圈人+发券+汇总（给出参考代码）。
起因：v3 两步法（dry_run 预览→正式发券）对 14B 本地模型太难，3 次只成 1 次；安全由服务端护栏兜底，不靠模型分步。"""
import json, urllib.request
B = "http://127.0.0.1:8088/api"; X = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra" / "tools")  # 与 extra 仓并排检出
NAME, AG = "vip_coupon_campaign", "AGT20261207222209kshv"
DESC = "给 VIP 用户批量发放营销优惠券（圈人、发券、出报告）时使用"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", r.get("code"), r.get("msg")); return r["data"]
tool = next(x for x in call("GET", "/tool?page=1&pageSize=100")["list"] if x["name"] == "python_exec")
mf = json.load(open(f"{X}/python_exec/manifest.json"))
call("PUT", f"/tool/{tool['toolNo']}", {"name": "python_exec", "endpoint": tool["endpoint"], "description": mf["description"][:255],
     "paramSchema": json.dumps(mf["inputSchema"], ensure_ascii=False), "sandbox": True, "image": mf["image"]})
md = f"""---
name: {NAME}
description: {DESC}
version: v4
---

# VIP 发券规程（Code Mode，v4）

**只调用一次 python_exec**，在一段代码里完成圈人、发券、汇总。沙箱已预装 shop 模块，凭证已注入。
面额、门槛、退订拦截、防重复发都由电商服务端负责，代码里不要写面额。

参考代码（按用户要求改活动号/圈人条件；用户没特别要求就原样用）：

```python
from collections import Counter
from shop import list_vip_users, send_coupon, campaign_info

CAMPAIGN = "XMAS2026"
info = campaign_info(CAMPAIGN)
users = list_vip_users(min_level=1, min_inactive_days=30)          # 30 天没下单的 VIP，已排除退订
users.sort(key=lambda u: (-u["vip_level"], -u["total_spend"]))
users = users[: info["remaining"]]                                    # 名额不够时高等级、高消费优先

levels = Counter(u["vip_level"] for u in users)
results = Counter()
for u in users:
    r = send_coupon(u["user_id"], CAMPAIGN)
    results[r.get("status") or r.get("error")] += 1

after = campaign_info(CAMPAIGN)
print("圈中人数", len(users), "各等级", dict(levels))
print("面额门槛", after["tiers"])
print("发送结果", dict(results))
print("已发张数", after["issued"], "已发总面额", after["issued_amount"], "剩余张数", after["remaining"])
```

代码报错就按 error 修改后再调用一次。

## 报告，固定四段，段首用【】
- 【结论】发了多少张、总面额（取「已发总面额」）、剩余张数；
- 【圈人口径】规则 + 各等级人数 + 各等级面额门槛；
- 【发送结果】issued / already_issued / 其他失败的数量；
- 【后续建议】如核销跟踪、未覆盖人群。

红线：数字只能来自代码输出，不要编；不得输出个人信息。
"""
skill = next(x for x in call("GET", "/skill?page=1&pageSize=100&search=" + NAME)["list"] if x["name"] == NAME)
old = call("GET", f"/skill/{skill['skillNo']}")
call("PUT", f"/skill/{skill['skillNo']}", {"name": NAME, "description": DESC, "version": "v4", "content": md, "enforcement": "required",
     "requires": [{"refType": r["refType"], "refNo": r["refNo"]} for r in old.get("requires", [])]})
a = call("GET", f"/agent/{AG}")
call("PUT", f"/agent/{AG}", {"name": a["name"], "description": a["description"], "systemPrompt": a["systemPrompt"],
     "modelNo": a["modelNo"], "toolNos": [x["toolNo"] for x in a["tools"]],
     "skills": [{"skillNo": skill["skillNo"], "version": "v4"}], "thinkingMode": a.get("thinkingMode") or "enabled"})
print("skills now:", [(x["skillNo"], x["version"]) for x in call("GET", f"/agent/{AG}")["skills"]])
