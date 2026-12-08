"""不良资产评估 demo：注册 2 个工具 + 1 个技能 + 1 个智能体（走平台管理 API）。"""
import json, urllib.request
B = "http://127.0.0.1:8088/api"; X = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra" / "tools")  # 与 extra 仓并排检出
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", r.get("code"), r.get("msg")); return r["data"]
def reg_tool(name):
    mf = json.load(open(f"{X}/{name}/manifest.json"))
    return call("POST", "/tool", {"name": name, "endpoint": f"http://127.0.0.1:8200/invoke/{name}",
        "paramSchema": json.dumps(mf["inputSchema"], ensure_ascii=False), "description": mf["description"][:255],
        "sandbox": False, "image": mf["image"]})["toolNo"]
SQL = "tl-20260825000000-seed01"
t_match, t_score = reg_tool("device_profile_match"), reg_tool("recovery_score")
md = """---
name: npl_package_evaluation
description: 评估不良资产包能否回款、给出收购报价建议、对比多个资产包时使用
version: v1
---

# 不良资产包评估规程

对用户提到的**每一个**资产包，按 1→2→3 顺序调用工具，一次一步，拿到结果再做下一步；全部包做完再写报告。

## 第 1 步 包概况（sql_query）
`SELECT * FROM v_npl_package_summary WHERE package_id IN ('<包1>','<包2>')`
用户没说包号时先执行 `SELECT package_id, bank, asset_type FROM npl_package` 列出全部包。
关注：本金规模、户均本金、平均逾期天数、逾期超 2 年占比（pct_over_2y）、挂牌价占本金比（asking_pct_of_principal）。

## 第 2 步 画像匹配（device_profile_match，每个包调一次）
关注：匹配率、匹配户中近 30 天活跃占比、可触达户数、居住地稳定户数。
匹配率低 = 失联户多，催收触达成本高。

## 第 3 步 回款评分（recovery_score，每个包调一次）
直接使用返回的分层、expected_recovery_rate_pct、suggested_bid_range、price_verdict，**不要自己重算**。

## 第 4 步 输出报告，固定五段，段首用【】：
- 【结论】每个包一句话：收 / 议价收 / 不收，附建议报价区间；
- 【资产包概况】第 1 步关键数字对比（可用表格）；
- 【可回款性分析】第 2、3 步：匹配率、活跃度、A/B/C/D 分层本金占比、预计回款率；
  要点明"挂牌价占本金比低≠便宜"，以预计回款为准；
- 【处置建议】A/B 档优先电催+协商分期，C 档批量委外，D 档打包转让或核销；有已判决户的走强制执行；
- 【风险提示】评分卡校准误差 ±15%、画像为脱敏聚合特征仅作辅助、处置需合法合规（禁止暴力催收、不得向第三方披露债务信息）。

红线：所有数字必须来自工具返回，不得编造；报告中不得出现任何个人身份信息或位置信息。
"""
s = call("POST", "/skill", {"name": "npl_package_evaluation", "description": "评估不良资产包能否回款、给出收购报价建议、对比多个资产包时使用",
    "version": "v1", "content": md, "enforcement": "required",
    "requires": [{"refType": "tool", "refNo": x} for x in (SQL, t_match, t_score)]})["skillNo"]
a = call("POST", "/agent", {"name": "不良资产评估助手", "description": "资产包概况 → SDK画像匹配(脱敏) → 回款评分卡 → 报价建议",
    "systemPrompt": "你是资产管理公司的不良资产收购评估助手。客户从银行受让个人不良债权包，你负责评估回款可能性并给出收购报价建议。结论必须有数据依据，数字只能来自工具结果。用中文回答。",
    "modelNo": "md-20260825000000-seed01", "toolNos": [SQL, t_match, t_score],
    "skills": [{"skillNo": s, "version": "v1"}], "thinkingMode": "enabled", "createdBy": "demo"})
print("AGENT", a["agentNo"], "TOKEN", a["token"])
