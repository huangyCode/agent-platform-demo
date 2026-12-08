"""场景 2：把原 npl-borrower-profile 演示技能升级为平台技能 + 2 个工具，并挂到不良资产评估助手上（双技能路由）。"""
import json, urllib.request
B = "http://127.0.0.1:8088/api"; X = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra" / "tools")  # 与 extra 仓并排检出
AG = "AGT202612071613431e94"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", r.get("code"), r.get("msg")); return r["data"]
def reg_tool(name):
    mf = json.load(open(f"{X}/{name}/manifest.json"))
    return call("POST", "/tool", {"name": name, "endpoint": f"http://127.0.0.1:8200/invoke/{name}",
        "paramSchema": json.dumps(mf["inputSchema"], ensure_ascii=False), "description": mf["description"][:255],
        "sandbox": False, "image": mf["image"]})["toolNo"]
t_bp, t_ra = reg_tool("borrower_profile"), reg_tool("repayment_assess")
md = """---
name: npl_borrower_profile
description: 收购后对单个债务人做还款评估（还得起吗、愿意还吗、找得到人吗），或对全包做能力×意愿四象限分流时使用
version: v1
---

# 不良资产债务人还款评估规程

## A. 问的是某个债务人（给了债权编号，如 PKG-B01-0001）
一次一步，按顺序调用：
1. borrower_profile(debt_id) —— 拿债务信息与脱敏画像；
2. repayment_assess(debt_id) —— 拿分项分、能力/意愿 0/1、档位、四象限、每条加减分证据。
**分数、档位、概率区间一律用工具返回值，不要自己算。**

输出格式：
```
## 债务人画像
结论：还款概率 XX（X 档），四象限：XX，建议 [处置方式]
### 还款能力  分项分 —— 逐条证据
### 还款意愿  分项分 —— 逐条证据
### 稳定性/可触达  分项分 —— 逐条证据
### 风险扣分  分项分 —— 逐条证据
### 处置建议
触达方式与时段 / 是否分期 / 减免空间（取工具 disposal）
### 数据盲区
```

## B. 问的是全包怎么分流（给了包号）
调用 repayment_assess(package_id)，按四象限给出人数、本金和催收资源分配建议；列出优先跟进的前 10 户编号。

## 硬要求
- 每条判断都要挂证据：不写"还款意愿较低"，写"近 60 天新增 2 个借款 App + 1 个投诉类 App，债务恶化且有对抗准备"。
- 位置只说到区县，翻译成人话（"常驻闵行区，夜间 78% 归位，90 天未搬家，失联风险低"）。
- 分档就是分档，不要写"52.3%"这种伪精度。
- **必须写"数据盲区"**：App 只看得到装了什么类别，看不到用没用、花了多少；位置只有区县级聚合，没有征信、社保、流水。结论是概率不是判决。
- 不给违规催收建议（骚扰通讯录、冒充公检法、上门堵门一律不写），只给合规触达时段、协商与分期方案。
- 未匹配的债务人直接说明"无法评估"，不要硬判。
"""
s = call("POST", "/skill", {"name": "npl_borrower_profile", "description": "收购后对单个债务人做还款评估（还得起吗、愿意还吗、找得到人吗），或对全包做能力×意愿四象限分流时使用",
    "version": "v1", "content": md, "enforcement": "required",
    "requires": [{"refType": "tool", "refNo": t_bp}, {"refType": "tool", "refNo": t_ra}]})["skillNo"]
a = call("GET", f"/agent/{AG}")
skills = [{"skillNo": x["skillNo"], "version": x["version"]} for x in a.get("skills", [])] + [{"skillNo": s, "version": "v1"}]
tools = list(dict.fromkeys([x["toolNo"] for x in a.get("tools", [])] + [t_bp, t_ra]))
call("PUT", f"/agent/{AG}", {"name": a["name"], "description": "场景1 收购前包评估报价 + 场景2 收购后逐人还款评估与四象限分流",
    "systemPrompt": "你是资产管理公司的不良资产评估助手。客户从银行受让个人不良债权包：收购前评估包能否回款、给报价建议（场景1）；收购后对债务人逐人评估还款能力与意愿、给合规处置建议（场景2）。结论必须有数据依据，数字只能来自工具结果。用中文回答。",
    "modelNo": a["modelNo"], "toolNos": tools, "skills": skills, "thinkingMode": "enabled"})
print(json.dumps(call("GET", f"/agent/{AG}/preview")["skillFragment"], ensure_ascii=False))
