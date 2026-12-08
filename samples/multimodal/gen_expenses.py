"""生成多模态演示用的模拟费用报销明细（Excel）。数据全部虚构。用法：python gen_expenses.py <输出目录>"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(20261208)
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
DEPTS = {"销售部": ["张伟", "李娜", "王强"], "研发部": ["刘洋", "陈静", "赵磊"], "行政部": ["孙丽", "周敏"]}
ITEMS = [  # (说明模板, 金额区间) —— 故意不给"类别"列，让智能体按说明归类
    ("滴滴打车 去客户{c}拜访", (25, 120)), ("北京-上海 高铁二等座", (553, 553)), ("上海-北京 机票 经济舱", (680, 1450)),
    ("如家酒店 出差住宿{n}晚", (260, 980)), ("客户{c}商务午餐", (180, 860)), ("团队加班晚餐", (120, 450)),
    ("京东 采购A4打印纸5箱", (115, 140)), ("办公室绿植月租", (300, 300)), ("手机话费报销 {m}月", (100, 199)),
    ("地铁月票", (100, 200)), ("加油费 自驾去{c}", (200, 500)), ("快递费 合同寄送", (12, 45)),
    ("会议室外租 季度培训", (1500, 3800)), ("显示器 戴尔27寸", (1299, 1899)), ("停车费 客户园区", (10, 60)),
]
CLIENTS = ["华东机电", "远航物流", "博泰电子", "鼎盛建材"]
rows = []
d0 = date(2026, 11, 1)
for i in range(64):
    dept = random.choice(list(DEPTS))
    tmpl, (lo, hi) = random.choice(ITEMS)
    rows.append({
        "报销单号": f"BX202611{i + 1:03d}",
        "日期": (d0 + timedelta(days=random.randint(0, 29))).isoformat(),
        "部门": dept,
        "员工": random.choice(DEPTS[dept]),
        "费用说明": tmpl.format(c=random.choice(CLIENTS), n=random.randint(1, 3), m=random.randint(9, 11)),
        "金额(元)": round(random.uniform(lo, hi), 2),
        "是否有发票": random.choice(["是", "是", "是", "否"]),
    })
pd.DataFrame(rows).to_excel(OUT / "费用报销明细_2026-11.xlsx", index=False, sheet_name="11月明细")
print("ok", len(rows))
