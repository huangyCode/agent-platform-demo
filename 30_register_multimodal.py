"""多模态两个场景（二期 M6）：图纸报价助手 + 报销归类助手。可重复执行：同名工具/技能/智能体已存在就复用。

  图纸报价助手：上传零件图（PNG/JPG/PDF 扫描件）→ 模型看图读参数（能看图的模型直接看，不能看的走 parse_file
                交给平台视觉模型）→ machining_quote 确定性算价 → 报价单。价格一个数字都不让模型算。
  报销归类助手：上传报销 Excel → parse_file 看结构 → python_data 在沙箱里写代码归类、汇总、标异常 → 产出 Excel。

前置：extra 已加载 tools/machining_quote 与 tools/python_data（镜像 agent-tools/python-data:0.1）。
用法：python 30_register_multimodal.py     （不打印调用凭证，凭证去智能体详情页复制）
"""
import json, urllib.request, urllib.parse
B = "http://127.0.0.1:8088/api"; X = str(__import__("pathlib").Path(__file__).resolve().parent.parent / "agent-platform-extra" / "tools")  # 与 extra 仓并排检出
VISION_MODEL = "gemma4:12b"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def call(method, path, body=None):
    req = urllib.request.Request(B + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    r = json.load(op.open(req))
    if r.get("code") != 0:
        raise SystemExit(f"{method} {path} 失败: {r.get('msg')}")
    return r["data"]


def find(path, name, key):
    data = call("GET", f"{path}?pageNum=1&pageSize=50&search={urllib.parse.quote(name)}")
    rows = data["list"] if isinstance(data, dict) else data
    return next((r[key] for r in rows if r.get("name") == name), None)


def ensure_tool(name, sandbox, image=None):
    mf = json.load(open(f"{X}/{name}/manifest.json"))
    body = {"name": name, "endpoint": f"http://127.0.0.1:8200/invoke/{name}",
            "paramSchema": json.dumps(mf["inputSchema"], ensure_ascii=False), "description": mf["description"],
            "sandbox": sandbox, "image": image or mf["image"], "sideEffect": False}
    no = find("/tool", name, "toolNo")
    if no:
        call("PUT", f"/tool/{no}", body); print("工具已存在，已更新", name, no)
    else:
        no = call("POST", "/tool", body)["toolNo"]; print("工具已注册", name, no)
    return no


def ensure_agent(body):
    no = find("/agent", body["name"], "agentNo")
    if no:
        call("PUT", f"/agent/{no}", body); print("智能体已存在，已更新", body["name"], no)
    else:
        no = call("POST", "/agent", body)["agentNo"]; print("智能体已创建", body["name"], no)
        call("POST", f"/agent/{no}/status", {"status": "running"})
    return no


models = call("GET", "/model?pageNum=1&pageSize=50")
models = models["list"] if isinstance(models, dict) else models
model_no = next(m["modelNo"] for m in models if m["modelId"] == VISION_MODEL)

quote_tool = ensure_tool("machining_quote", sandbox=False)
data_tool = ensure_tool("python_data", sandbox=True, image="agent-tools/python-data:0.1")

QUOTE_SKILL = """---
name: drawing_quote
description: 根据零件图纸（图片 / PDF 扫描件）报价时使用：读图纸参数 → 确定性算价 → 出报价单
version: v2
---

# 图纸报价规程

## 第 1 步 读图纸
图纸是附件：图片你能直接看到就直接读；看不到就先用 parse_file 解析。逐项读出并列成清单：
零件名称、图号、材料（含热处理，如"45#钢 调质"）、外形（盘/法兰/环=disc，轴=shaft，块=block）、
外径、内孔径、厚度或长度、宽/高（块类）、数量、表面处理、最严公差（如 ±0.1、h7）、钻孔个数（如 8×Φ18 → 8）、键槽个数、标题栏单重。

## 第 2 步 算价
用 machining_quote，参数全部来自第 1 步的清单。图纸上没有的参数不要猜：
- 数量没写 → 先问用户；
- 尺寸读不清 → 先问用户，不要带着猜的尺寸去算；
- 表面处理 / 热处理 / 公差没写 → 按"无 / 一般"算，并在报价单里写明"按无/一般计"。
- 工具报 dimension_conflict（尺寸和图纸单重对不上）→ 不出价，把工具给的反推值告诉用户、请用户确认尺寸。

调用后核对：返回里的 basis（钻孔、键槽、热处理、表面处理、公差等级）和 part 要与第 1 步清单逐项一致，
有不一致（比如清单写了 8 个孔、basis 里钻孔是 0）就改参数重新调用一次，以最后一次的结果为准。

## 第 3 步 报价单，固定四段，段首用【】
- 【图纸识别】第 1 步的参数清单（读不清的标"待确认"）；
- 【报价】单价、数量、总价、交期；分项明细表（材料费、工时费、热处理费、表面处理费、开机费分摊、管理与利润）；
- 【计算依据】成品/毛坯单重、公差等级、数量折扣、价目表版本；工具有 warnings 原样列出；
- 【待确认】需要客户确认的事项，没有就写"无"。

红线：所有价格、重量只能来自 machining_quote 的返回，不得自己算或改；价目表是演示数据，报价单末尾注明"演示价目表，非正式报价"。
"""
SKILL_VERSION = "v2"
SKILL_DESC = "根据零件图纸（图片 / PDF 扫描件）报价时使用：读图纸参数 → 确定性算价 → 出报价单"
skill_no = find("/skill", "drawing_quote", "skillNo")
if skill_no:  # 已存在：PUT 即发布新版本（同版本号则覆盖内容）
    call("PUT", f"/skill/{skill_no}", {"name": "drawing_quote", "description": SKILL_DESC, "version": SKILL_VERSION,
         "content": QUOTE_SKILL, "enforcement": "required", "requires": [{"refType": "tool", "refNo": quote_tool}]})
    print("技能已更新 drawing_quote", SKILL_VERSION)
if not skill_no:
    skill_no = call("POST", "/skill", {"name": "drawing_quote", "description": "根据零件图纸（图片 / PDF 扫描件）报价时使用：读图纸参数 → 确定性算价 → 出报价单",
                    "version": SKILL_VERSION, "content": QUOTE_SKILL, "enforcement": "required",
                    "requires": [{"refType": "tool", "refNo": quote_tool}]})["skillNo"]
    print("技能已发布 drawing_quote", skill_no)

ensure_agent({
    "name": "图纸报价助手",
    "description": "多模态场景：上传零件图（PNG/JPG/PDF 扫描件），读图纸参数后用确定性报价工具出报价单",
    "systemPrompt": "你是机加工厂的报价工程师助手。客户发来零件图纸时，按 drawing_quote 技能的规程读图、算价、出报价单。"
                    "价格只能来自报价工具。用中文回答，简洁。",
    "modelNo": model_no, "toolNos": [quote_tool], "mcpNos": [], "skills": [{"skillNo": skill_no, "version": SKILL_VERSION}],
    "multiAgent": False, "subAgentNos": [], "thinkingMode": "disabled", "permissionMode": "auto",
    "contextMode": "shadow", "createdBy": "demo",
})

ensure_agent({
    "name": "报销归类助手",
    "description": "多模态场景：上传报销明细 Excel，在沙箱里写代码归类、按部门汇总、标出异常，产出 Excel",
    "systemPrompt": """你是财务报销审核助手。用户上传报销明细表格时：
1. 先用 parse_file 看表结构（列名、行数、金额合计）；
2. 用 python_data 写代码处理，不要心算。读文件直接 pd.read_excel("FIL…文件编号")；
3. 默认归类口径（按"费用说明"关键词）：交通（机票、高铁、火车、打车、滴滴、地铁、停车、加油、过路）、差旅住宿（酒店、住宿、宾馆）、
   餐饮招待（餐、宴请、招待、咖啡）、办公用品（打印、文具、显示器、键盘、采购、快递）、通讯（话费、流量、宽带）、
   会议培训（会议、培训、讲座、场地）、其他；用户另有口径按用户的；
4. 默认标出的异常：没有发票的、单笔超过 2000 元的、同一员工同一天同类费用重复的（重复的每一笔都列出来，
   用 df.duplicated([...], keep=False)）；异常清单要有"异常原因"列，一笔命中多条原因就都写上；
5. 结果用相对路径存成一个 Excel（df.to_excel("报销归类结果.xlsx")，多个表用 ExcelWriter 分 sheet：明细加类别列 / 部门×类别汇总 / 异常清单），
   回复里给汇总数字（只能来自代码输出），并说明产出文件。
用中文回答，简洁。""",
    "modelNo": model_no, "toolNos": [data_tool], "mcpNos": [], "skills": [],
    "multiAgent": False, "subAgentNos": [], "thinkingMode": "disabled", "permissionMode": "auto",
    "contextMode": "shadow", "createdBy": "demo",
})
