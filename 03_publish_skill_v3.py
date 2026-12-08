import json, urllib.request, re
B = "http://127.0.0.1:8088/api"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", r.get("code"), r.get("msg")); return r
SK, TL, AG = "SKL20261207160546yk1e", "TOL20261207160546l0bf", "AGT20261207160546ukdq"
md = """---
name: ad_anomaly_diagnosis
description: 诊断投放效果异常、分析渠道或计划数据波动、做投放日报复盘时使用
version: v3
---

# 投放异常诊断规程（v3）

必须按 1→2→3→4 顺序逐步调用工具，**一次只做一步，拿到结果再做下一步**。

## 第 1 步 总览（sql_query）
执行：`SELECT * FROM v_channel_recent_vs_base`
判定：cvr_chg_pct 或 cpa_chg_pct 绝对值 ≥ 20 → 该渠道【异常】。
花费涨但 cpa_chg_pct 绝对值 < 10 → 【正常放量】，不是异常。

## 第 2 步 下钻到计划（sql_query，必做，不可跳过）
渠道汇总会被正常计划稀释，必须下钻。对每个异常渠道依次执行两条：
a) 计划级前后对比：`SELECT * FROM v_campaign_recent_vs_base WHERE channel='<渠道>'`
   cvr_chg_pct 或 cpa_chg_pct 绝对值 ≥ 20 的 campaign 就是异常计划；报告里的前后对比数字直接用这里的 base_* / recent_*。
b) 找开始日期：`SELECT dt, ROUND(conversions/clicks*100,2) AS cvr FROM ad_campaign_daily WHERE channel='<渠道>' AND campaign='<异常计划>' AND dt >= '2026-11-30' ORDER BY dt`
   cvr 第一次明显掉下去的那个 dt 就是开始日期。
**计划名、前后对比、开始日期只能取自这一步的结果。**

## 第 3 步 行业对标（kpi_benchmark，只查异常渠道）
industry=电商，channel=异常渠道，ctr/cvr/cpa 填第 1 步的 recent_ctr/recent_cvr/recent_cpa。

## 第 4 步 归因并输出报告
漏斗归因：CTR 正常而 CVR 骤降 → 点击后问题（落地页改版/表单或支付故障/转化回传丢失）；CTR 骤降 → 素材疲劳/定向；CTR、CVR 正常但 CPA 涨 → 竞价/出价。

报告固定四段，段首用【】：
- 【结论】哪个渠道的哪个计划异常 + 严重程度；同时点名正常放量的渠道；
- 【异常定位】计划名、开始日期、第 2a 步的 base_cvr→recent_cvr、base_cpa→recent_cpa；
- 【依据】第 1~3 步的关键数字；
- 【建议】按优先级给 2~3 条可执行动作。

红线：每个数字都必须来自工具返回，不得编造或估算；没查到写"未查到"。
"""
call("PUT", f"/skill/{SK}", {"name": "ad_anomaly_diagnosis", "description": "诊断投放效果异常、分析渠道或计划数据波动、做投放日报复盘时使用",
     "version": "v3", "content": md, "enforcement": "required",
     "requires": [{"refType": "tool", "refNo": "tl-20260825000000-seed01"}, {"refType": "tool", "refNo": TL}]})
a = call("GET", f"/agent/{AG}")["data"]
call("PUT", f"/agent/{AG}", {"name": a["name"], "description": a["description"], "systemPrompt": a["systemPrompt"], "modelNo": a["modelNo"],
     "toolNos": ["tl-20260825000000-seed01", TL], "skills": [{"skillNo": SK, "version": "v3"}, {"skillNo": "sk-20260825000000-seed01", "version": "v1"}],
     "thinkingMode": "enabled"})
