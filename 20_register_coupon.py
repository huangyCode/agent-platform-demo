"""VIP 发券 demo（Code Mode + 沙箱）：注册 python_exec 工具 + vip_coupon_campaign 技能 + 电商运营助手。"""
import json, urllib.request
B = "http://127.0.0.1:8088/api"; X = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra" / "tools")  # 与 extra 仓并排检出
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", r.get("code"), r.get("msg")); return r["data"]
mf = json.load(open(f"{X}/python_exec/manifest.json"))
tool = call("POST", "/tool", {"name": "python_exec", "endpoint": "http://127.0.0.1:8200/invoke/python_exec",
    "paramSchema": json.dumps(mf["inputSchema"], ensure_ascii=False), "description": mf["description"][:255],
    "sandbox": True, "image": mf["image"]})["toolNo"]
md = """---
name: vip_coupon_campaign
description: 给 VIP 用户批量发放营销优惠券（圈人、算面额、核额度、发券、出报告）时使用
version: v1
---

# VIP 发券规程（Code Mode）

用 python_exec 写代码完成，**不要一个用户调一次工具**：圈人、过滤、发券的循环都写在代码里，只 print 汇总。
沙箱里已有 shop 模块（凭证已注入，代码里不要写 token / URL）：

```python
from shop import list_vip_users, send_coupon, campaign_info
list_vip_users(min_level=1)   # 全部 VIP，自动翻页；字段 user_id, vip_level(1-3), total_spend, days_since_last_order, city, opt_out
campaign_info(campaign_id)    # max_coupons 总额度, max_amount 单券上限, issued 已发, remaining 剩余
send_coupon(user_id, campaign_id, amount, threshold)  # 返回 status=issued/already_issued，或 error=user_opted_out/amount_exceeds_limit/campaign_quota_exhausted
```

## 业务规则（以此为准，用户另有要求时按用户的）
- 圈人：vip_level >= 1 且 days_since_last_order >= 30（30 天没下单的流失风险 VIP），排除 opt_out=True。
- 面额：VIP3 满 500 减 100；VIP2 满 300 减 50；VIP1 满 150 减 20。
- 名额不够时：按 vip_level 降序、total_spend 降序取前 remaining 个。

## 第 1 步 预览（python_exec，只读，不发券）
写代码：campaign_info 取额度 → 圈人 → 按规则排序截断 → print 各等级人数、券总面额、剩余额度、是否截断。

## 第 2 步 发券（python_exec）
预览结果正常（人数 > 0、单券面额不超过 max_amount）就直接执行：
写**完整代码**重新圈人（沙箱每次都是新进程，上一步的变量不在了）→ 循环 send_coupon → 按 status/error 计数 → 最后 print 汇总和 campaign_info 的 issued / remaining。
发券接口幂等：同一活动同一用户重复调用返回 already_issued，不会重复发；出错重试可以放心重跑。

## 第 3 步 报告，固定四段，段首用【】
- 【结论】发了多少张、总面额、活动剩余额度；
- 【圈人口径】规则 + 各等级人数；
- 【发送结果】issued / already_issued / 各类失败的数量；
- 【后续建议】如核销跟踪、未覆盖人群。

红线：数字只能来自代码输出；不得输出用户手机号等个人信息；代码报错就按 error 改代码重跑，不要编结果。
"""
s = call("POST", "/skill", {"name": "vip_coupon_campaign", "description": "给 VIP 用户批量发放营销优惠券（圈人、算面额、核额度、发券、出报告）时使用",
    "version": "v1", "content": md, "enforcement": "required", "requires": [{"refType": "tool", "refNo": tool}]})["skillNo"]
a = call("POST", "/agent", {"name": "电商运营助手", "description": "Code Mode：模型写代码，在沙箱里调用电商 API 圈 VIP、自动发券",
    "systemPrompt": "你是电商平台的会员运营助手。你通过 python_exec 在隔离沙箱里写 Python 代码调用电商系统完成任务。结论里的数字只能来自代码输出。用中文回答。",
    "modelNo": "md-20260825000000-seed01", "toolNos": [tool],
    "skills": [{"skillNo": s, "version": "v1"}], "thinkingMode": "enabled", "createdBy": "demo"})
print("AGENT", a["agentNo"], "TOKEN", a["token"])
