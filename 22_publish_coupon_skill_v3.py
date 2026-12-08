"""发券技能 v3：预览走 dry_run（只读凭证，发券会被服务端 403）；SDK 自带圈人过滤、默认排除退订。
起因：v2 某次运行模型在"预览"代码里就发了券，且臆造 list_vip_users 参数，最后漏掉退订过滤（被服务端拒了 10 次）。"""
import json, urllib.request
B = "http://127.0.0.1:8088/api"; X = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra" / "tools")  # 与 extra 仓并排检出
NAME, AG = "vip_coupon_campaign", "AGT20261207222209kshv"
DESC = "给 VIP 用户批量发放营销优惠券（圈人、核额度、发券、出报告）时使用"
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
version: v3
---

# VIP 发券规程（Code Mode，v3）

用 python_exec 写代码完成，**不要一个用户调一次工具**：圈人、过滤、发券的循环都写在代码里，只 print 汇总。
沙箱里已有 shop 模块（凭证已注入，代码里不要写 token / URL）：

```python
from shop import list_vip_users, send_coupon, campaign_info
list_vip_users(min_level=1, min_inactive_days=30)  # 只有这 3 个参数(还有 exclude_opt_out=True 默认排除退订)；字段 user_id, vip_level, total_spend, days_since_last_order
campaign_info(campaign_id)           # remaining 剩余张数, tiers 各等级面额/门槛, issued 已发张数, issued_amount 已发总面额
send_coupon(user_id, campaign_id)    # 面额门槛由服务端按等级定，不要传；返回 status=issued/already_issued 或 error=...
```

## 圈人规则（以此为准，用户另有要求时按用户的）
- vip_level >= 1 且 30 天没下单（流失风险 VIP），退订用户排除：直接 `list_vip_users(min_level=1, min_inactive_days=30)`。
- 人数超过 remaining 时：按 vip_level 降序、total_spend 降序取前 remaining 个。
- **面额和门槛不归你管**，不要在代码里写面额、不要自己算总面额。

## 第 1 步 预览（python_exec，**dry_run=true**）
campaign_info 取 remaining 和 tiers → 圈人 → 排序截断 → print 各等级人数、是否截断、tiers。
预览代码里不要调 send_coupon（dry_run 下会返回 read_only_token）。

## 第 2 步 发券（python_exec，**dry_run=false**）
预览人数 > 0 就直接执行。写**完整代码**重新圈人（沙箱每次都是新进程，上一步变量不在了）
→ 循环 send_coupon → 按 status / error 计数 → 最后 print(campaign_info(...)) 拿 issued、issued_amount、remaining。
发券接口幂等：同一活动同一用户重复调用返回 already_issued，不会重复发，出错可以放心重跑。

## 第 3 步 报告，固定四段，段首用【】
- 【结论】发了多少张、总面额（**只能用 campaign_info 的 issued_amount**）、剩余张数；
- 【圈人口径】规则 + 各等级人数 + 各等级面额门槛（取 tiers）；
- 【发送结果】issued / already_issued / 各类失败的数量；
- 【后续建议】如核销跟踪、未覆盖人群。

红线：数字只能来自代码输出；不得输出个人信息；代码报错就按 error 改代码重跑，不要编结果。
"""
skill = next(x for x in call("GET", "/skill?page=1&pageSize=100&search=" + NAME)["list"] if x["name"] == NAME)
old = call("GET", f"/skill/{skill['skillNo']}")
call("PUT", f"/skill/{skill['skillNo']}", {"name": NAME, "description": DESC, "version": "v3", "content": md, "enforcement": "required",
     "requires": [{"refType": r["refType"], "refNo": r["refNo"]} for r in old.get("requires", [])]})
a = call("GET", f"/agent/{AG}")
skills = [{"skillNo": x["skillNo"], "version": "v3" if x["skillNo"] == skill["skillNo"] else x["version"]} for x in a["skills"]]
call("PUT", f"/agent/{AG}", {"name": a["name"], "description": a["description"], "systemPrompt": a["systemPrompt"],
     "modelNo": a["modelNo"], "toolNos": [x["toolNo"] for x in a["tools"]], "skills": skills, "thinkingMode": a.get("thinkingMode") or "enabled"})
print("skills now:", [(x["skillNo"], x["version"]) for x in call("GET", f"/agent/{AG}")["skills"]])
