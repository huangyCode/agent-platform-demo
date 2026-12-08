"""不良资产包 demo 数据：2 个资产包 × 各 200 户 + SDK 脱敏画像表。全部虚构。"""
import random, datetime, hashlib
random.seed(20261207)
pk = [
  # package_id, bank, type, n, principal range, overdue range, match rate, active bias
  ("PKG-B01", "A城商行", "信用卡", 200, (8000, 60000), (120, 540), 0.78, 0.65),
  ("PKG-B02", "B股份行", "个人消费贷", 200, (30000, 220000), (420, 1500), 0.46, 0.35),
]
provs = ["江苏","浙江","广东","山东","河南","四川","湖北","安徽"]
debts, profiles = [], []
for pid, bank, typ, n, (pmin, pmax), (omin, omax), mr, act in pk:
    for i in range(n):
        did = f"{pid}-{i+1:04d}"
        principal = round(random.uniform(pmin, pmax), -2)
        interest = round(principal * random.uniform(0.08, 0.35), -1)
        overdue = random.randint(omin, omax)
        last_pay = (datetime.date(2026,12,1) - datetime.timedelta(days=overdue + random.randint(0, 60)))
        collateral = 1 if (typ == "个人消费贷" and random.random() < 0.12) else 0
        lawsuit = random.choices(["未起诉","诉讼中","已判决"], [0.6,0.25,0.15])[0]
        dh = hashlib.sha256(f"dev-{did}".encode()).hexdigest()[:16]
        age = random.choice(["25-34","35-44","45-54","55+"])
        debts.append(f"('{did}','{pid}',{principal},{interest},{overdue},'{last_pay}',{collateral},'{lawsuit}','{random.choice(provs)}','{age}','{dh}')")
        if random.random() < mr:   # SDK 能匹配上
            active = random.random() < act
            a30 = random.randint(15, 30) if active else random.randint(0, 8)
            stab = random.choices(["稳定","一般","频繁变动"], [0.55,0.3,0.15] if active else [0.25,0.35,0.4])[0]
            tier = random.choices(["高","中","低"], [0.25,0.5,0.25] if active else [0.1,0.4,0.5])[0]
            reach = "可触达" if a30 >= 10 else "弱触达"
            profiles.append(f"('{dh}',{a30},'{stab}','{stab if random.random()<0.7 else '一般'}','{tier}','{reach}','2026-12-01')")
print("""-- 不良资产包评估 demo 数据（全部虚构，银行名为代号），幂等可重跑。
CREATE TABLE IF NOT EXISTS npl_package (
  package_id varchar(16) PRIMARY KEY, bank varchar(32) COMMENT '出让方（代号）', asset_type varchar(32),
  cutoff_date date COMMENT '基准日', asking_price decimal(14,2) COMMENT '出让方挂牌价（元）'
) COMMENT='不良资产包';
INSERT IGNORE INTO npl_package VALUES
 ('PKG-B01','A城商行','信用卡','2026-12-01',1150000),
 ('PKG-B02','B股份行','个人消费贷','2026-12-01',2300000);
CREATE TABLE IF NOT EXISTS npl_debt (
  debt_id varchar(20) PRIMARY KEY, package_id varchar(16) NOT NULL, principal decimal(12,2) COMMENT '本金余额',
  interest decimal(12,2) COMMENT '利息罚息', overdue_days int COMMENT '逾期天数', last_payment_date date COMMENT '最后还款日',
  has_collateral tinyint COMMENT '是否有抵押/担保', lawsuit_status varchar(8) COMMENT '诉讼状态', province varchar(8),
  age_band varchar(8), device_hash varchar(16) COMMENT '设备ID哈希（与SDK画像关联键，非明文）',
  KEY idx_pkg (package_id)
) COMMENT='资产包债权明细（脱敏）';
INSERT IGNORE INTO npl_debt VALUES
""" + ",\n".join(debts) + ";")
print("""CREATE TABLE IF NOT EXISTS sdk_device_profile (
  device_hash varchar(16) PRIMARY KEY, active_days_30d int COMMENT '近30天活跃天数',
  residence_stability varchar(8) COMMENT '居住地稳定度（由常驻地聚类得出，不存坐标）',
  work_stability varchar(8) COMMENT '工作地稳定度', consumption_tier varchar(4) COMMENT '消费能力分层',
  reachability varchar(8) COMMENT '可触达性', snapshot_date date
) COMMENT='SDK 设备画像（脱敏聚合特征，不含坐标轨迹/明文ID）';
INSERT IGNORE INTO sdk_device_profile VALUES
""" + ",\n".join(profiles) + ";")
print("""
CREATE OR REPLACE VIEW v_npl_package_summary AS
SELECT p.package_id, p.bank, p.asset_type, p.asking_price, COUNT(*) AS debt_cnt,
  ROUND(SUM(d.principal)) AS total_principal, ROUND(SUM(d.principal+d.interest)) AS total_claim,
  ROUND(AVG(d.principal)) AS avg_principal, ROUND(AVG(d.overdue_days)) AS avg_overdue_days,
  ROUND(SUM(d.overdue_days>730)/COUNT(*)*100,1) AS pct_over_2y,
  SUM(d.has_collateral) AS collateral_cnt, SUM(d.lawsuit_status='已判决') AS judged_cnt,
  ROUND(p.asking_price/SUM(d.principal)*100,2) AS asking_pct_of_principal
FROM npl_package p JOIN npl_debt d ON d.package_id=p.package_id
GROUP BY p.package_id, p.bank, p.asset_type, p.asking_price;""")
