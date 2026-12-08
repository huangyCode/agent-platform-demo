"""场景 2 技能 v2：输出格式写清占位符、要求区县人话；发布新版本并把智能体改绑到 v2（v1 原样保留）。"""
import json, urllib.request
B = "http://127.0.0.1:8088/api"; AG = "AGT202612071613431e94"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", r.get("code"), r.get("msg")); return r["data"]

NAME = "npl_borrower_profile"
DESC = "收购后对单个债务人做还款评估（还得起吗、愿意还吗、找得到人吗），或对全包做能力×意愿四象限分流时使用"
skill = next(x for x in call("GET", "/skill?page=1&pageSize=100&search=" + NAME)["list"] if x["name"] == NAME)
old = call("GET", f"/skill/{skill['skillNo']}")
md = f"""---
name: {NAME}
description: {DESC}
version: v2
---

# 不良资产债务人还款评估规程（v2）

## A. 问的是某个债务人（给了债权编号，如 PKG-B01-0001）
按顺序调用，一次一步：
1. borrower_profile(debt_id) —— 债务信息与脱敏画像；
2. repayment_assess(debt_id) —— 分项分 sub_scores、能力/意愿 0/1、tier、repay_probability、quadrant、disposal、evidence、case、location_summary。
**分数、档位、概率区间一律用工具返回值，不要自己算。**

输出格式（尖括号换成工具返回的真实值，不要照抄尖括号）：
## 债务人画像（<debt_id>）
<case>；<location_summary 改写成一句人话>
**结论**：还款概率 <repay_probability>（<tier> 档，总分 <score>），<quadrant>，建议 <disposal>
### 还款能力（<sub_scores.ability> 分）
逐条列 evidence.ability，并用一句话解读
### 还款意愿（<sub_scores.willingness> 分）
### 稳定性/可触达（<sub_scores.stability> 分）
### 风险扣分（<sub_scores.risk> 分）
### 处置建议
合规触达方式与时段（夜间归位率高 → 晚间 19-21 点电话）、是否建议分期、减免空间（取 disposal）
### 数据盲区

## B. 问的是全包怎么分流（给了包号）
调用 repayment_assess(package_id)，用表格给出四象限人数与本金，再给催收资源分配建议，列出优先跟进的前 10 户。

## 硬要求
- 每条判断都要挂证据：不写"还款意愿较低"，写"近 60 天新增 2 个借款 App + 1 个投诉类 App，债务恶化且有对抗准备"。
- 位置只说到区县，翻译成人话。
- 分档就是分档，不要写"52.3%"这种伪精度。
- **必须写"数据盲区"**：App 只看得到装了什么类别，看不到用没用、花了多少；位置只有区县级聚合，没有征信、社保、流水。结论是概率不是判决。
- 不给违规催收建议（骚扰通讯录、冒充公检法、上门堵门一律不写），只给合规触达时段、协商与分期方案。
- 未匹配的债务人直接说明"无法评估"，不要硬判。
"""
call("PUT", f"/skill/{skill['skillNo']}", {"name": NAME, "description": DESC, "version": "v2", "content": md,
     "enforcement": "required", "requires": [{"refType": r["refType"], "refNo": r["refNo"]} for r in old.get("requires", [])]})
a = call("GET", f"/agent/{AG}")
TOOLS = list(dict.fromkeys(["tl-20260825000000-seed01"] + [x["toolNo"] for x in call("GET", "/tool?page=1&pageSize=100")["list"] if x["name"] in ("device_profile_match", "recovery_score")] + [x["toolNo"] for x in a["tools"]]))
skills = [{"skillNo": x["skillNo"], "version": "v2" if x["skillNo"] == skill["skillNo"] else x["version"]} for x in a["skills"]]
call("PUT", f"/agent/{AG}", {"name": a["name"], "description": a["description"], "systemPrompt": a["systemPrompt"],
     "modelNo": a["modelNo"], "toolNos": TOOLS, "skills": skills, "thinkingMode": a.get("thinkingMode") or "enabled"})
print("tools now:", [x["name"] for x in call("GET", f"/agent/{AG}")["tools"]])
print("skills now:", [(x["skillNo"], x["version"]) for x in call("GET", f"/agent/{AG}")["skills"]])
