#!/usr/bin/env bash
# 发券 demo 连跑 N 次：每次清空券表 → 提问 → 打印沙箱调用摘要 + 回答首行 + 库里实际结果
# 用法：./run_coupon_check.sh 3 ["问题"]
cd "$(dirname "$0")"
N=${1:-3}; Q=${2:-圣诞活动 XMAS2026 开始了，帮我给流失风险的 VIP 用户发券，发完给我个报告}
T=$(docker exec agent-demo-mysql mysql -uroot -p"$AP_MYSQL_PWD" agent_platform_dev -N -e "select token from ap_agent where agent_no='AGT20261207222209kshv'" 2>/dev/null)
for i in $(seq 1 $N); do
  sqlite3 shop/shop.db "delete from coupons"; : > /tmp/agent-demo-logs/sandbox-audit.jsonl
  python3 -u ask.py "$T" "$Q" > /tmp/agent-demo-logs/coupon_check_$i.txt 2>&1
  echo "### run $i $(grep ANSWER /tmp/agent-demo-logs/coupon_check_$i.txt | tail -1)"
  python3 -c "
import json
for l in open('/tmp/agent-demo-logs/sandbox-audit.jsonl'):
    r=json.loads(l); res=json.loads(r['result']).get('result',{}); print('  sandbox ->',(res.get('stdout') or res.get('error','')[-120:])[:200].replace(chr(10),' / '))"
  grep -A3 "ANSWER" /tmp/agent-demo-logs/coupon_check_$i.txt | sed -n 3p | cut -c1-120
  echo "  DB 实际: $(sqlite3 shop/shop.db 'select count(*)||" 张 / "||coalesce(sum(amount),0)||" 元" from coupons')"
done
