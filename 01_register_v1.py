import json, urllib.request
B = "http://127.0.0.1:8088/api"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", json.dumps(r, ensure_ascii=False)[:300]); return r

mf = json.load(open(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra/tools/kpi_benchmark/manifest.json"))
t = call("POST", "/tool", {"name": mf["name"], "endpoint": "http://127.0.0.1:8200/invoke/kpi_benchmark",
         "paramSchema": json.dumps(mf["inputSchema"], ensure_ascii=False), "description": mf["description"][:255],
         "sandbox": False, "image": mf["image"]})
tool_no = t["data"]["toolNo"] if isinstance(t.get("data"), dict) and "toolNo" in t["data"] else t["data"]
print("tool_no", tool_no)

skill_md = """---
name: ad_anomaly_diagnosis
description: 诊断投放效果异常、分析渠道或计划数据波动、做投放日报复盘时使用
version: v1
---

# 投放异常诊断规程

按顺序执行，不要跳步，每一步都要真的调用工具：

1. **总览**：用 sql_query 执行 `SELECT * FROM v_channel_recent_vs_base`
   （近 3 天 vs 前 7 天，*_chg_pct 是变化率 %）。
   判定：cvr_chg_pct 或 cpa_chg_pct 绝对值 ≥ 20 的渠道记为【异常】。
   注意：花费涨但 CPA 变化 < 10% 属于**正常放量**，不算异常，要在报告里说明。
2. **下钻**：对每个异常渠道，用 sql_query 执行
   `SELECT dt, campaign, clicks, conversions, ROUND(clicks/impressions*100,2) AS ctr, ROUND(conversions/clicks*100,2) AS cvr, ROUND(cost/conversions,2) AS cpa FROM ad_campaign_daily WHERE channel='<渠道>' AND dt >= '2026-11-30' ORDER BY campaign, dt`
   找出是哪个计划、从哪天开始变差。
3. **对标**：对异常渠道调用 kpi_benchmark（industry=电商，channel=该渠道，带上第 1 步的 recent_ctr / recent_cvr / recent_cpa），看在行业中的位置。
4. **归因**（按漏斗判断）：
   - CTR 正常、CVR 骤降 → 点击之后的问题：落地页改版、表单/支付故障、转化回传丢失；
   - CTR 骤降 → 素材疲劳或定向变化；
   - CTR、CVR 都正常但 CPA 涨 → 竞价环境/出价问题。
5. **输出报告**，固定四段，段首用【】标注：
   - 【结论】一句话：哪个渠道哪个计划异常、严重程度；
   - 【异常定位】计划名、开始日期、关键指标前后对比；
   - 【依据】列出第 1~3 步查到的数字；
   - 【建议】可执行动作（先查什么、要不要降预算/暂停）。

红线：报告里每个数字都必须来自工具返回，不得编造或估算；没查到就写"未查到"。
"""
s = call("POST", "/skill", {"name": "ad_anomaly_diagnosis", "description": "诊断投放效果异常、分析渠道或计划数据波动、做投放日报复盘时使用",
         "version": "v1", "content": skill_md, "enforcement": "required",
         "requires": [{"refType": "tool", "refNo": "tl-20260825000000-seed01"}, {"refType": "tool", "refNo": tool_no}]})
skill_no = s["data"]["skillNo"] if isinstance(s.get("data"), dict) and "skillNo" in s["data"] else s["data"]
print("skill_no", skill_no)

a = call("POST", "/agent", {"name": "投放诊断助手", "description": "电商客户投放异常诊断：查数→下钻→行业对标→漏斗归因→四段式报告",
         "systemPrompt": "你是广告投放团队的投放诊断助手，服务电商客户。回答必须有数据依据，数字只能来自工具结果，不编造。用中文回答。",
         "modelNo": "md-20260825000000-seed01", "toolNos": ["tl-20260825000000-seed01", tool_no],
         "skills": [{"skillNo": skill_no, "version": "v1"}, {"skillNo": "sk-20260825000000-seed01", "version": "v1"}],
         "thinkingMode": "disabled", "createdBy": "demo"})
