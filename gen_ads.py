import random, datetime
random.seed(1207)
start = datetime.date(2026, 11, 23)
# channel, campaign, daily impressions, ctr, cvr, cpc(元/点击)
plans = [
  ("抖音", "双12主会场", 1_100_000, 0.020, 0.032, 1.45),
  ("抖音", "新客拉新",     700_000, 0.018, 0.030, 1.50),
  ("微信", "双12主会场",   520_000, 0.015, 0.041, 2.20),
  ("微信", "老客召回",     380_000, 0.014, 0.039, 2.25),
  ("快手", "双12主会场",   650_000, 0.024, 0.030, 1.25),
  ("快手", "双12预热",     550_000, 0.023, 0.029, 1.28),
]
rows = []
for d in range(14):
    dt = start + datetime.timedelta(days=d)
    for ch, cp, imp, ctr, cvr, cpc in plans:
        j = lambda: random.uniform(0.96, 1.04)
        i = imp * j()
        if ch == "微信" and dt >= datetime.date(2026, 12, 4):   # 正常放量：曝光+40%，效率不变
            i *= 1.40
        c_ctr, c_cvr = ctr * j(), cvr * j()
        if ch == "快手" and cp == "双12预热" and dt >= datetime.date(2026, 12, 4):  # 落地页改版后转化腰斩
            c_cvr *= 0.42
        clicks = round(i * c_ctr)
        conv = round(clicks * c_cvr)
        cost = round(clicks * cpc * j(), 2)
        rows.append(f"('{dt}','{ch}','{cp}',{cost},{round(i)},{clicks},{conv})")
print("""-- 投放异常诊断 demo 数据（2026-11-23 ~ 12-06，3 渠道 × 2 计划 × 14 天），幂等可重跑。
-- 埋点：快手/双12预热 自 12-04 起 CVR 腰斩（CTR 正常）→ 真异常；微信 12-04 起放量 40% 但 CPA 稳定 → 不是异常。
CREATE TABLE IF NOT EXISTS ad_campaign_daily (
  dt          date          NOT NULL COMMENT '日期',
  channel     varchar(32)   NOT NULL COMMENT '投放渠道',
  campaign    varchar(64)   NOT NULL COMMENT '投放计划',
  cost        decimal(12,2) NOT NULL COMMENT '花费（元）',
  impressions bigint        NOT NULL COMMENT '曝光量',
  clicks      bigint        NOT NULL COMMENT '点击量',
  conversions bigint        NOT NULL COMMENT '转化数',
  PRIMARY KEY (dt, channel, campaign)
) COMMENT='投放计划日报（电商客户，演示）';
INSERT IGNORE INTO ad_campaign_daily VALUES
""" + ",\n".join(rows) + ";")
print("""
-- 诊断宽表：近 3 天 vs 前 7 天，按渠道汇总，*_chg_pct 为变化率（%）
CREATE OR REPLACE VIEW v_channel_recent_vs_base AS
SELECT channel,
  ROUND(SUM(IF(rc,cost,0))/3)  AS recent_daily_cost,
  ROUND(SUM(IF(rc,0,cost))/7)  AS base_daily_cost,
  ROUND((SUM(IF(rc,cost,0))/3)/(SUM(IF(rc,0,cost))/7)*100-100,1) AS cost_chg_pct,
  ROUND(SUM(IF(rc,clicks,0))/SUM(IF(rc,impressions,0))*100,2) AS recent_ctr,
  ROUND(SUM(IF(rc,0,clicks))/SUM(IF(rc,0,impressions))*100,2) AS base_ctr,
  ROUND((SUM(IF(rc,clicks,0))/SUM(IF(rc,impressions,0)))/(SUM(IF(rc,0,clicks))/SUM(IF(rc,0,impressions)))*100-100,1) AS ctr_chg_pct,
  ROUND(SUM(IF(rc,conversions,0))/SUM(IF(rc,clicks,0))*100,2) AS recent_cvr,
  ROUND(SUM(IF(rc,0,conversions))/SUM(IF(rc,0,clicks))*100,2) AS base_cvr,
  ROUND((SUM(IF(rc,conversions,0))/SUM(IF(rc,clicks,0)))/(SUM(IF(rc,0,conversions))/SUM(IF(rc,0,clicks)))*100-100,1) AS cvr_chg_pct,
  ROUND(SUM(IF(rc,cost,0))/SUM(IF(rc,conversions,0)),2) AS recent_cpa,
  ROUND(SUM(IF(rc,0,cost))/SUM(IF(rc,0,conversions)),2) AS base_cpa,
  ROUND((SUM(IF(rc,cost,0))/SUM(IF(rc,conversions,0)))/(SUM(IF(rc,0,cost))/SUM(IF(rc,0,conversions)))*100-100,1) AS cpa_chg_pct
FROM (
  SELECT a.*, a.dt > DATE_SUB(m.mx, INTERVAL 3 DAY) AS rc
  FROM ad_campaign_daily a, (SELECT MAX(dt) AS mx FROM ad_campaign_daily) m
  WHERE a.dt > DATE_SUB(m.mx, INTERVAL 10 DAY)
) t
GROUP BY channel;""")
print("""
-- 计划级诊断宽表：同口径到 campaign，避免让模型读逐日明细自己算前后对比
CREATE OR REPLACE VIEW v_campaign_recent_vs_base AS
SELECT channel, campaign,
  ROUND(SUM(IF(rc,clicks,0))/SUM(IF(rc,impressions,0))*100,2) AS recent_ctr,
  ROUND(SUM(IF(rc,0,clicks))/SUM(IF(rc,0,impressions))*100,2) AS base_ctr,
  ROUND(SUM(IF(rc,conversions,0))/SUM(IF(rc,clicks,0))*100,2) AS recent_cvr,
  ROUND(SUM(IF(rc,0,conversions))/SUM(IF(rc,0,clicks))*100,2) AS base_cvr,
  ROUND((SUM(IF(rc,conversions,0))/SUM(IF(rc,clicks,0)))/(SUM(IF(rc,0,conversions))/SUM(IF(rc,0,clicks)))*100-100,1) AS cvr_chg_pct,
  ROUND(SUM(IF(rc,cost,0))/SUM(IF(rc,conversions,0)),2) AS recent_cpa,
  ROUND(SUM(IF(rc,0,cost))/SUM(IF(rc,0,conversions)),2) AS base_cpa,
  ROUND((SUM(IF(rc,cost,0))/SUM(IF(rc,conversions,0)))/(SUM(IF(rc,0,cost))/SUM(IF(rc,0,conversions)))*100-100,1) AS cpa_chg_pct
FROM (
  SELECT a.*, a.dt > DATE_SUB(m.mx, INTERVAL 3 DAY) AS rc
  FROM ad_campaign_daily a, (SELECT MAX(dt) AS mx FROM ad_campaign_daily) m
  WHERE a.dt > DATE_SUB(m.mx, INTERVAL 10 DAY)
) t
GROUP BY channel, campaign;""")
