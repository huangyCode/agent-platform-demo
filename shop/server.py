"""模拟电商系统 API（标准库实现，零依赖）。沙箱里的代码只能通过这里读 VIP、发券。

护栏全在服务端，不靠模型自觉：
  - Bearer token 校验（token 由 extra 注入沙箱，模型看不到）
  - 活动额度 max_coupons；面额/门槛由活动按 VIP 等级配置，调用方传不进来
  - (campaign_id, user_id) 唯一：重复调用/重试不会重复发
  - 退订用户(opt_out)拒发
"""
import datetime as dt, json, os, sqlite3, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

DB = os.environ.get("SHOP_DB", "/data/shop.db")
TOKEN = os.environ["SHOP_SANDBOX_TOKEN"]          # 读写：可以发券
TOKEN_RO = os.environ["SHOP_SANDBOX_TOKEN_RO"]    # 只读：预览用，发券直接 403
TODAY = dt.date(2026, 12, 7)
LOCK = threading.Lock()


def db():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; return c


class H(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def _auth(self, write=False):
        got = self.headers.get("Authorization")
        if got == f"Bearer {TOKEN}" or (not write and got == f"Bearer {TOKEN_RO}"):
            return True
        if write and got == f"Bearer {TOKEN_RO}":
            self._send(403, {"error": "read_only_token", "message": "预览模式(dry_run)不能发券"}); return False
        self._send(401, {"error": "unauthorized"}); return False

    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path == "/healthz":
            return self._send(200, {"ok": True})
        if not self._auth():
            return
        if u.path == "/api/vip_users":
            lvl = int(q.get("min_level", 1)); page = max(1, int(q.get("page", 1)))
            size = min(100, max(1, int(q.get("page_size", 100))))
            with db() as c:
                total = c.execute("SELECT COUNT(*) FROM users WHERE vip_level>=?", (lvl,)).fetchone()[0]
                rows = c.execute("SELECT user_id,nickname,vip_level,total_spend,last_order_date,city,opt_out "
                                 "FROM users WHERE vip_level>=? ORDER BY user_id LIMIT ? OFFSET ?",
                                 (lvl, size, (page - 1) * size)).fetchall()
            items = []
            for r in rows:
                d = dict(r); d["days_since_last_order"] = (TODAY - dt.date.fromisoformat(d.pop("last_order_date"))).days
                d["opt_out"] = bool(d["opt_out"]); items.append(d)
            return self._send(200, {"total": total, "page": page, "page_size": size, "items": items})
        if u.path.startswith("/api/campaigns/"):
            cid = u.path.rsplit("/", 1)[-1]
            with db() as c:
                camp = c.execute("SELECT * FROM campaigns WHERE campaign_id=?", (cid,)).fetchone()
                if not camp:
                    return self._send(404, {"error": "campaign_not_found"})
                s = c.execute("SELECT COUNT(*) n, COALESCE(SUM(amount),0) amt FROM coupons WHERE campaign_id=?", (cid,)).fetchone()
            return self._send(200, {**dict(camp), "tiers": json.loads(camp["tiers"]), "issued": s["n"],
                                    "issued_amount": s["amt"], "remaining": camp["max_coupons"] - s["n"]})
        self._send(404, {"error": "not_found"})

    def do_POST(self):
        if not self._auth(write=True):
            return
        if urlparse(self.path).path != "/api/coupons":
            return self._send(404, {"error": "not_found"})
        try:
            b = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            cid, uid = b["campaign_id"], b["user_id"]
        except Exception as e:
            return self._send(400, {"error": "bad_request", "message": str(e)})
        with LOCK, db() as c:
            camp = c.execute("SELECT * FROM campaigns WHERE campaign_id=?", (cid,)).fetchone()
            if not camp:
                return self._send(404, {"error": "campaign_not_found"})
            user = c.execute("SELECT opt_out, vip_level FROM users WHERE user_id=?", (uid,)).fetchone()
            if not user:
                return self._send(404, {"error": "user_not_found"})
            tier = json.loads(camp["tiers"]).get(str(user["vip_level"]))
            if not tier:
                return self._send(403, {"error": "not_eligible", "vip_level": user["vip_level"]})
            amount, thr = tier["amount"], tier["threshold"]
            if user["opt_out"]:
                return self._send(403, {"error": "user_opted_out"})
            old = c.execute("SELECT id FROM coupons WHERE campaign_id=? AND user_id=?", (cid, uid)).fetchone()
            if old:
                return self._send(200, {"status": "already_issued", "coupon_id": old["id"]})
            n = c.execute("SELECT COUNT(*) FROM coupons WHERE campaign_id=?", (cid,)).fetchone()[0]
            if n >= camp["max_coupons"]:
                return self._send(403, {"error": "campaign_quota_exhausted", "max_coupons": camp["max_coupons"]})
            cur = c.execute("INSERT INTO coupons(campaign_id,user_id,amount,threshold,created_at) VALUES(?,?,?,?,?)",
                            (cid, uid, amount, thr, dt.datetime.now().isoformat(timespec="seconds")))
        self._send(201, {"status": "issued", "coupon_id": cur.lastrowid, "amount": amount, "threshold": thr})

    def log_message(self, fmt, *args):
        print("[shop]", self.address_string(), fmt % args, flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8300), H).serve_forever()
