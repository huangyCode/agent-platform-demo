"""把查询从技能正文挪进工具服务：
- 注册 npl_package_summary / ad_performance 两个业务查询工具（参数化查询，SQL 与表结构不出服务端）
- 技能发新版本，正文只写业务步骤和工具名，不出现任何 SQL / 表名
- 不良资产、投放诊断两个智能体解绑通用 sql_query（通用 SQL 只留给 SQL 审查助手）
"""
import json, urllib.request
B = "http://127.0.0.1:8088/api"; X = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra" / "tools")  # 与 extra 仓并排检出
NPL_AG, AD_AG = "AGT202612071613431e94", "AGT20261207160546ukdq"
SQL_TOOL = "tl-20260825000000-seed01"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    r = json.load(op.open(req)); print(method, path, "->", r.get("code"), r.get("msg")); return r["data"]
tools_by_name = {t["name"]: t["toolNo"] for t in call("GET", "/tool?page=1&pageSize=100")["list"]}
def reg_tool(name):
    if name in tools_by_name:
        return tools_by_name[name]
    mf = json.load(open(f"{X}/{name}/manifest.json"))
    no = call("POST", "/tool", {"name": name, "endpoint": f"http://127.0.0.1:8200/invoke/{name}",
        "paramSchema": json.dumps(mf["inputSchema"], ensure_ascii=False), "description": mf["description"][:255],
        "sandbox": False, "image": mf["image"]})["toolNo"]
    tools_by_name[name] = no
    return no
t_pkg, t_ad = reg_tool("npl_package_summary"), reg_tool("ad_performance")
skills_by_name = {s["name"]: s for s in call("GET", "/skill?page=1&pageSize=100")["list"]}

def publish(name, version, desc, body, tool_names):
    sk = skills_by_name[name]
    md = f"---\nname: {name}\ndescription: {desc}\nversion: {version}\n---\n\n{body}"
    call("PUT", f"/skill/{sk['skillNo']}", {"name": name, "description": desc, "version": version, "content": md,
         "enforcement": "required", "requires": [{"refType": "tool", "refNo": tools_by_name[t]} for t in tool_names]})
    return sk["skillNo"]

# ---------- 不良资产 场景 1：包评估 v2（无 SQL） ----------
npl_desc = "评估不良资产包能否回款、给出收购报价建议、对比多个资产包时使用"
npl_body = """# 不良资产包评估规程（v2）

对用户提到的**每一个**资产包，按 1→2→3 顺序调用工具，一次一步，拿到结果再做下一步；全部包做完再写报告。

## 第 1 步 包概况 —— npl_package_summary
传入全部包号（一次调用）。用户没说包号时不传参数，先列出全部包再问用户评估哪几个。
关注：本金规模、户均本金、平均逾期天数、逾期超 2 年占比、挂牌价占本金比。

## 第 2 步 画像匹配 —— device_profile_match（每个包调一次）
关注：匹配率、匹配户中近 30 天活跃占比、可触达户数、居住地稳定户数。匹配率低 = 失联户多，触达成本高。

## 第 3 步 回款评分 —— recovery_score（每个包调一次）
直接使用返回的分层、预计回款率、建议报价区间和价格判定，**不要自己重算**。

## 第 4 步 输出报告，固定五段，段首用【】：
- 【结论】每个包一句话：收 / 议价收 / 不收，附建议报价区间；
- 【资产包概况】第 1 步关键数字对比（可用表格）；
- 【可回款性分析】第 2、3 步：匹配率、活跃度、A/B/C/D 分层本金占比、预计回款率；要点明"挂牌价占本金比低≠便宜"，以预计回款为准；
- 【处置建议】A/B 档优先电催+协商分期，C 档批量委外，D 档打包转让或核销；有已判决户的走强制执行；
- 【风险提示】评分卡校准误差 ±15%、画像为脱敏聚合特征仅作辅助、处置需合法合规（禁止暴力催收、不得向第三方披露债务信息）。

红线：所有数字必须来自工具返回，不得编造；报告中不得出现任何个人身份信息或位置信息。
"""
publish("npl_package_evaluation", "v2", npl_desc, npl_body, ["npl_package_summary", "device_profile_match", "recovery_score"])

# ---------- 投放诊断 v4（无 SQL） ----------
ad_desc = "诊断投放效果异常、分析渠道或计划数据波动、做投放日报复盘时使用"
ad_body = """# 投放异常诊断规程（v4）

必须按 1→2→3→4 顺序逐步调用工具，**一次只做一步，拿到结果再做下一步**。

## 第 1 步 渠道总览 —— ad_performance(level=channel)
判定：cvr_chg_pct 或 cpa_chg_pct 绝对值 ≥ 20 → 该渠道【异常】。
花费涨但 cpa_chg_pct 绝对值 < 10 → 【正常放量】，不是异常。

## 第 2 步 下钻到计划（必做，不可跳过）
渠道汇总会被正常计划稀释，必须下钻。对每个异常渠道依次：
a) ad_performance(level=campaign, channel=<渠道>)：cvr_chg_pct 或 cpa_chg_pct 绝对值 ≥ 20 的就是异常计划；报告里的前后对比直接用这里的 base_* / recent_*。
b) ad_performance(level=daily, channel=<渠道>, campaign=<异常计划>)：cvr 第一次明显掉下去的那天就是开始日期。
**计划名、前后对比、开始日期只能取自这一步的结果。**

## 第 3 步 行业对标 —— kpi_benchmark（只查异常渠道）
industry=电商，channel=异常渠道，ctr/cvr/cpa 填第 1 步的 recent_ctr / recent_cvr / recent_cpa。

## 第 4 步 归因并输出报告
漏斗归因：CTR 正常而 CVR 骤降 → 点击后问题（落地页改版/表单或支付故障/转化回传丢失）；CTR 骤降 → 素材疲劳/定向；CTR、CVR 正常但 CPA 涨 → 竞价/出价。

报告固定四段，段首用【】：
- 【结论】哪个渠道的哪个计划异常 + 严重程度；同时点名正常放量的渠道；
- 【异常定位】计划名、开始日期、第 2a 步的 base_cvr→recent_cvr、base_cpa→recent_cpa；
- 【依据】第 1~3 步的关键数字；
- 【建议】按优先级给 2~3 条可执行动作。

红线：每个数字都必须来自工具返回，不得编造或估算；没查到写"未查到"。
"""
publish("ad_anomaly_diagnosis", "v4", ad_desc, ad_body, ["ad_performance", "kpi_benchmark"])

# ---------- 改绑：去掉 sql_query ----------
def rebind(ag, add_tools, skill_versions, drop_skills=()):
    a = call("GET", f"/agent/{ag}")
    tools = [t["toolNo"] for t in a["tools"] if t["toolNo"] != SQL_TOOL]
    tools = list(dict.fromkeys(tools + add_tools))
    skills = [{"skillNo": s["skillNo"], "version": skill_versions.get(s["name"], s["version"])}
              for s in a["skills"] if s["name"] not in drop_skills]
    call("PUT", f"/agent/{ag}", {"name": a["name"], "description": a["description"], "systemPrompt": a["systemPrompt"],
         "modelNo": a["modelNo"], "toolNos": tools, "skills": skills, "thinkingMode": a.get("thinkingMode") or "enabled"})
    a = call("GET", f"/agent/{ag}")
    print("  ", a["name"], "tools:", [t["name"] for t in a["tools"]], "skills:", [(s["name"], s["version"]) for s in a["skills"]])

rebind(NPL_AG, [t_pkg], {"npl_package_evaluation": "v2"})
# 投放诊断：sql_review 技能本身依赖 sql_query，一并解绑（它属于 SQL 审查助手）
rebind(AD_AG, [t_ad, tools_by_name["kpi_benchmark"]], {"ad_anomaly_diagnosis": "v4"}, drop_skills=("sql_review",))
