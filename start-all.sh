#!/usr/bin/env bash
# 一键拉起智能体平台本地全栈（demo 用）。端口：backend 8088（8080 被别的项目占）、worker 8100、extra 8200、web 8094
set -uo pipefail
W=~/Documents/Work; L=/tmp/agent-demo-logs; mkdir -p $L
NP="env -u http_proxy -u https_proxy -u all_proxy -u HTTP_PROXY -u HTTPS_PROXY -u ALL_PROXY"
docker info >/dev/null 2>&1 || { open -a Docker; until docker info >/dev/null 2>&1; do sleep 2; done; }
docker start agent-demo-mysql agent-demo-minio demo-shop >/dev/null   # MySQL 3307 / RustFS(S3) 9000 / 模拟电商 8300(挂 agent-sbx 内部网络)
pgrep -x ollama >/dev/null || (ollama serve > $L/ollama.log 2>&1 &)
until docker exec agent-demo-mysql mysqladmin -uroot -p"$AP_MYSQL_PWD" ping 2>/dev/null | grep -q alive; do sleep 2; done
(cd $W/agent-platform-backend && APP_ENV=dev APP_ADDR=:8088 nohup $NP go run ./cmd/server > $L/backend.log 2>&1 &)
(cd $W/agent-platform-extra   && nohup ./scripts/start-extra.sh > $L/extra.log 2>&1 &)
(cd $W/agent-worker           && REPORT_URL=http://127.0.0.1:8088/internal/run-events nohup $NP node src/http/server.ts > $L/worker.log 2>&1 &)
(cd $W/agent-platform-web     && API_TARGET=http://localhost:8088 nohup npm run dev > $L/web.log 2>&1 &)
sleep 20
for p in 8088 8100 8200 8094; do printf "%s %s\n" $p "$(lsof -nP -iTCP:$p -sTCP:LISTEN | awk 'NR==2{print $1}')"; done
# 预热模型，避免现场第一问慢 10 秒
curl -s --noproxy '*' http://127.0.0.1:11434/api/generate -d '{"model":"gemma4:12b","prompt":"hi","stream":false,"keep_alive":"2h"}' >/dev/null && echo "gemma4:12b 已预热"
curl -s --noproxy '*' http://127.0.0.1:11434/api/generate -d '{"model":"qwen3:14b","prompt":"hi","stream":false,"keep_alive":"2h"}' >/dev/null && echo "qwen3:14b 已预热"
echo "页面: http://localhost:8094   日志: $L"
