"""场景 2（收购后逐人分析）demo 数据：给 PKG-B01 已匹配债务人补 App 语义信号 + 区县级位置特征。
PKG-B01-0001 = 原 npl-borrower-profile 技能里写死的样例户（逾期62天/本金28400/月供1860/已还4期），信号按原表折算。
只存结论性信号（各类 App 个数、区县、稳定度），不存原始 App 清单和经纬度。全部虚构。"""
import random
random.seed(8)
DIST = ["闵行区","徐汇区","浦东新区","宝山区","松江区","嘉定区","普陀区","杨浦区"]
import subprocess, json
rows = subprocess.run(["docker","exec","agent-demo-mysql","mysql","-uroot","-p"+__import__("os").environ["AP_MYSQL_PWD"],"-N","-e",
  "SELECT d.debt_id, d.device_hash, IFNULL(s.active_days_30d,-1), IFNULL(s.consumption_tier,'') FROM agent_platform_dev.npl_debt d "
  "JOIN agent_platform_dev.sdk_device_profile s USING(device_hash) WHERE d.package_id='PKG-B01'"],
  capture_output=True, text=True).stdout.strip().splitlines()
out = []
for line in rows:
    debt_id, dh, a30, tier = line.split("\t"); a30 = int(a30)
    good = (tier == "高") + (a30 >= 15)
    r = lambda lo, hi: random.randint(lo, hi)
    bank = r(1, 3) if good >= 2 else r(0, 2)
    invest = r(0, 2) if tier == "高" else (1 if random.random() < 0.15 else 0)
    office = 1 if (good and random.random() < 0.6) or random.random() < 0.2 else 0
    loan = r(2, 7) if good >= 1 else r(4, 9)
    newloan = r(0, 1) if loan < 4 else r(1, 3)
    market = 1 if loan >= 4 and random.random() < 0.7 else 0
    gamble = 1 if random.random() < 0.06 else 0
    lottery = 1 if random.random() < 0.3 else 0
    crypto = 1 if random.random() < 0.05 else 0
    second = r(0, 2) if good else r(1, 4)
    gig = 1 if (not good and random.random() < 0.45) else 0
    complaint = 1 if random.random() < (0.15 if good else 0.4) else 0
    anticoll = 1 if complaint and random.random() < 0.4 else 0
    vphone = 1 if random.random() < 0.04 else 0
    lowend_only = 1 if (tier == "低" and random.random() < 0.7) else 0
    midhigh_ec = 1 if tier in ("高",) else 0
    night = r(65, 92) if good else r(30, 80)
    changes = 0 if night >= 70 else r(0, 2)
    commute = 1 if office and night >= 75 else 0
    loc_off = 1 if random.random() < 0.05 else 0
    d = random.choice(DIST); reg = d if random.random() < 0.75 else random.choice(DIST)
    price = random.choice(["高","中","低"]) if good else random.choice(["中","低","低"])
    out.append([debt_id, bank, invest, office, midhigh_ec, lowend_only, gig, loan, newloan, market, gamble, lottery, crypto,
                second, complaint, anticoll, vphone, night, changes, commute, loc_off, d, reg, price, 0])
# 原 skill 样例户：覆盖 PKG-B01-0001 的债务信息与信号
case = ["PKG-B01-0001", 2, 0, 0, 0, 1, 4, 7, 2, 1, 0, 1, 0, 4, 1, 0, 0, 78, 0, 0, 0, "闵行区", "闵行区", "中", 4]
out = [o for o in out if o[0] != "PKG-B01-0001"] + [case]
vals = ",\n".join("(" + ",".join(f"'{v}'" if isinstance(v, str) else str(v) for v in o) + ")" for o in out)
print(f"""-- 场景2 债务人信号表（结论性信号，非原始数据）
CREATE TABLE IF NOT EXISTS sdk_borrower_signal (
  debt_id varchar(20) PRIMARY KEY,
  bank_apps int, invest_apps int, office_apps int, midhigh_ecommerce tinyint, lowend_ecommerce_only tinyint, gig_apps int,
  loan_apps int, new_loan_apps_60d int, loan_market_apps int, gambling_apps int, lottery_apps int, crypto_apps int,
  secondhand_apps int, complaint_apps int, anti_collection_apps int, virtual_phone_apps int,
  night_return_pct int COMMENT '夜间归位率%', resident_changes_90d int COMMENT '90天常驻地变更次数', stable_commute tinyint,
  location_off_7d tinyint, resident_district varchar(16) COMMENT '常驻区县（对外最细粒度）', registered_district varchar(16),
  device_price_tier varchar(4), paid_terms int COMMENT '已还期数（来自甲方债务信息）'
) COMMENT='SDK 债务人语义信号（App 语义库聚合 + 区县级位置），不含原始 App 清单与坐标';
REPLACE INTO sdk_borrower_signal VALUES
{vals};
-- 原技能样例户的债务信息
UPDATE npl_debt SET province='上海' WHERE package_id='PKG-B01';
UPDATE npl_debt SET principal=28400, interest=1860, overdue_days=62, last_payment_date='2026-10-01', has_collateral=0, lawsuit_status='未起诉' WHERE debt_id='PKG-B01-0001';
""")
