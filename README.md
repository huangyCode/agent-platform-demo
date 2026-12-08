# agent-platform-demo

智能体平台的演示场景：注册工具/技能/智能体的脚本、样例数据和一个模拟商城服务。

## 前置

与其它仓并排检出（脚本按相对路径找 `agent-platform-extra/tools`）：

```
agent-platform-backend/   agent-platform-worker/   agent-platform-web/
agent-platform-extra/     agent-platform-demo/
```

本地起好 MySQL、MinIO、ollama（或其它 OpenAI 兼容模型服务），见 `start-all.sh`。

## 环境变量

| 变量 | 用途 |
|---|---|
| `AP_MYSQL_PWD` | 本地 MySQL root 密码（部分脚本直接查库拿智能体凭证） |
| `AP_AGENT_TOKEN` | `openai_sdk_demo.py` 用的智能体调用凭证（智能体详情页复制） |
| `SHOP_SANDBOX_TOKEN` / `SHOP_SANDBOX_TOKEN_RO` | 模拟商城的读写 / 只读凭证（`shop/server.py`） |

## 场景

- `01`–`03`：一期最小链路（KPI 对标工具 + 技能版本迭代）
- `10`–`13`、`24`：不良资产评估（资产包画像、回款评分、报价）
- `20`–`23`：沙箱发券（只读预览 → 确认后执行）
- `30_register_multimodal.py`：多模态（图纸报价、报销归类），样例在 `samples/multimodal/`

`演示脚本.md` 是完整的演示流程说明。所有数据均为脚本生成的演示数据。
