"""生成模拟电商库 shop.db：用户(含VIP等级/消费/最近下单)、优惠券、活动额度。"""
import random, sqlite3, datetime as dt
from pathlib import Path
random.seed(20261207)
p = Path(__file__).with_name("shop.db"); p.unlink(missing_ok=True)
c = sqlite3.connect(p)
c.executescript("""
CREATE TABLE users(user_id TEXT PRIMARY KEY, nickname TEXT, vip_level INT, total_spend REAL,
  last_order_date TEXT, city TEXT, opt_out INT DEFAULT 0);
CREATE TABLE coupons(id INTEGER PRIMARY KEY AUTOINCREMENT, campaign_id TEXT, user_id TEXT,
  amount REAL, threshold REAL, created_at TEXT, UNIQUE(campaign_id, user_id));
CREATE TABLE campaigns(campaign_id TEXT PRIMARY KEY, title TEXT, max_coupons INT, tiers TEXT);
""")
today = dt.date(2026, 12, 7)
cities = ["上海", "杭州", "南京", "苏州", "北京", "深圳", "成都", "武汉"]
rows = []
for i in range(1, 2001):
    lvl = random.choices([0, 1, 2, 3], [70, 18, 9, 3])[0]
    spend = round(random.uniform(50, 800) * (1 + lvl * 3) * random.uniform(0.6, 1.6), 2)
    days = int(random.expovariate(1 / (25 + lvl * 5)))
    rows.append((f"U{i:05d}", f"用户{i:05d}", lvl, spend, str(today - dt.timedelta(days=min(days, 365))),
                 random.choice(cities), 1 if random.random() < 0.04 else 0))
c.executemany("INSERT INTO users VALUES(?,?,?,?,?,?,?)", rows)
# 面额/门槛按 VIP 等级配在活动上，由服务端决定，代码改不了
c.execute("INSERT INTO campaigns VALUES('XMAS2026','圣诞VIP回流券',300,?)",
          ('{"3": {"amount": 100, "threshold": 500}, "2": {"amount": 50, "threshold": 300}, "1": {"amount": 20, "threshold": 150}}',))
c.commit()
print("users", len(rows), "vip", sum(1 for r in rows if r[2] > 0))
