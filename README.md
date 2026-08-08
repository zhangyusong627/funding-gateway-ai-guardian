# 智能守护（funding-gateway-ai-guardian）

资金网关异常分析与治理建议 Agent —— **学习型 Demo，非生产系统**。

> 对应真实生产"智能守护"项目第二期（大模型 + 专家规则兜底）的学习实现。  
> 真实第一期基于 Sentinel + Hippo4j + 专家规则匹配下发守护指令；  
> 本作品集将决策者升级为 LLM 建议 + 确定性规则兜底 + 人工审批，补齐可观测、成本控制与审计回滚。

---

## 快速开始

```bash
# 1. 安装依赖
pip install openai python-dotenv

# 2. 配置 API Key
cp .env.example .env
# 编辑 .env，填入 DEEPSEEK_API_KEY

# 3. 运行
python3 main.py

# 4. 提问示例
恒誉今天授信接口异常率多少？
给恒誉授信接口提个治理建议
宁银消金的用信接口最近表现怎么样？  # 不支持资方 → 明确拒绝
```

---

## 功能清单

| 层级 | 能力 | 说明 |
|---|---|---|
| Agent 循环 | `harness.py` | messages + tools → tool_calls → 执行 → role:tool 回填 → 再决策 |
| 只读工具 | 4 个自动执行 | query_metrics / query_history / query_governance_rules / generate_report |
| 写操作工具 | 1 个需审批 | suggest_adjustment（治理指令：调整 QPS/超时/线程池/熔断） |
| 确定性规则 | R101-R103 | 校验类规则先行拦截高危提案（幅度超限/熔断保护期/敏感参数） |
| 人工闸门 | approve/reject | 提案经规则校验后暂停等待人类拍板，批准→模拟执行，拒绝→中止 |
| 审计轨迹 | 落盘记录 | 每次治理动作记录：谁、何时、什么动作、结果 |
| 参数硬校验 | 代码层拦截 | 不支持的资方/接口在执行前被拒绝，不依赖 LLM 自觉 |
| 可观测 | 三支柱 | 步数/token/成本/错误/耗时 + Trace 链 |
| 错误处理 | 分类重试 | 瞬时失败（超时/限流）→ 指数退避重试 3 次；永久失败 → 停止 |
| 成本控制 | max_steps + 模型分层 | max_steps=10 兜底；config 预留强/轻模型切换 |

---

## 架构

```
用户提问 → main.py ──CLI 交互──→ harness.py (agent loop)
                                      │
                                  llm_client.py ←→ DeepSeek
                                      │
                              tools.py ── data/*.json (合成指标/事件/规则)
                                      │
                              guardrails.py ── R101-R103 校验 → 人工审批
                                      │
                              audit.py ── 日志/指标/追踪/审计
```

---

## 目录结构

```
funding-gateway-ai-guardian/
├── README.md
├── .env.example
├── requirements.txt
├── config.py            # 配置（模型/规则阈值/资方清单）
├── main.py              # CLI 入口
├── llm_client.py        # LLM 调用（错误重试 + 字符清理）
├── harness.py           # Agent 执行循环 + 参数硬校验
├── tools.py             # 工具 Schema + 执行
├── guardrails.py        # 动作分级 / 规则引擎 / 人工闸门 / 审计
├── audit.py             # 可观测三支柱收集器
├── data/                # 合成数据（标注：非真实业务）
│   ├── metrics_20260808.json
│   ├── events_20260808.json
│   └── rules.json
└── docs/
    ├── 需求文档.md
    └── 技术架构文档.md
```

---

## 红线

- **合成数据**：所有指标/事件/规则均为合成数据，代码与文档中明确标注
- **不写真实公司/资方名**：资方使用合成名 HY（恒誉）/ YT（云腾）/ HF（衡丰）；系统称"资金网关"
- **治理动作为模拟执行**：不连接真实系统
- **学习型 Demo 定位**：非生产系统，面试叙事中以"真实智能守护项目的学习实现"来讲
