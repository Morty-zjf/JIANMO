# T20 MVP 验收运行记录（未接受）

## 结论

`MVP_NOT_ACCEPTED`。

本记录只保存已经实际执行的本地证据。没有逐项执行的 MUST 验收条件保持
`NOT_RUN` 或 `NOT_EVALUABLE`，不因相关单元测试通过而改记为 `PASS`。

## 运行身份

| 字段 | 值 |
|---|---|
| evaluation_run_id | `t20-local-20260809-g1` |
| 基线 commit | `86ff89a Fix R1 M04 UI field mapping` |
| 代码状态 | 工作区包含未提交的 G1 修复；尚无可绑定本次运行的提交 |
| Python | `3.13.0` |
| OS | `Windows-11-10.0.26200-SP0` |
| 架构 | `AMD64` |
| R1 资产 | `r1-local-poc-20260803`，SHA-256 `d79f9a8fea246b19a377124ec77a2708ef67dd8b5454c44872ccee13c1b26fb5` |
| D1 配置 | `demo_gate_v1`、`demo_scoring_v1`、`inventory_formula_demo_v1`，均为 `demo_only` |
| G1 语料 | `policy_g1_v1`，`standard_demo`、`function_only` |

## 实际运行结果

| 检查 | 命令/方法 | 结果 |
|---|---|---|
| 全套测试 | `python -m pytest -p no:cacheprovider --basetemp F:\\AgentCrossborder\\.pytest-t20-g1-final` | `126 passed in 47.71s` |
| 格式检查 | `python -m ruff format --check --no-cache src tests` | `70 files already formatted` |
| 静态检查 | `python -m ruff check --no-cache .` | `All checks passed` |
| G1 专项 | `tests/unit/compliance/test_compliance_retrieval.py` | `7 passed in 0.07s` |
| D1 正常路径诊断 | 本地临时运行目录，不含人工等待 | 5.071 秒；M03-M08 均 `completed`；gate=`sufficient`；生成 `DecisionReport`；recommendation=`enter`；overall score=`80.000`；在 `N12W` 以 `needs_review` 暂停 |

D1 报告为 `demo_only`，其 `enter` 仅表示 Demo 配置下的技术路径结果，绝不构成真实市场、合规、物流、利润或库存建议。

## G1 覆盖

固定测试集已覆盖以下六类受控场景：

1. 正确命中；
2. 错误市场；
3. 过期资料；
4. 类别不适用；
5. 冲突来源；
6. 无资料。

过期资料、类别不适用和无资料都必须保持 `unknown/insufficient_evidence`；冲突来源必须保留两条证据并标记 `NEEDS_MANUAL_REVIEW`。所有样例均为本地 Demo，不代表真实政策覆盖或法律意见。

## MUST 验收状态

| 范围 | 状态 | 原因 |
|---|---|---|
| AC-SCOPE | NOT_RUN | 尚未建立逐项场景—路径—证据矩阵。 |
| AC-REAL | NOT_EVALUABLE | R1 仅确认 local POC 用途；最终报告人工审查尚未完成。 |
| AC-DATA / AC-CALC / AC-ML / AC-INV | NOT_RUN | 虽有相关测试通过，但未作为 T20 逐项验收记录执行。 |
| AC-GATE / AC-DEC / AC-REP | NOT_RUN | 尚未形成逐条证据映射与人工报告审查表。 |
| AC-FLOW / AC-GAP / AC-ERR / AC-APR | NOT_RUN | 已运行 D1 正常诊断，缺完整 A-K 与故障恢复验收矩阵。 |
| AC-RAG | NOT_RUN | G1 Demo 六类场景已测试；尚未完成最终报告反查与人工黄金集审查。 |
| AC-OPS | NOT_RUN | 尚未形成完整调用、Token、节点延迟与敏感信息扫描记录。 |
| AC-TEST | NOT_RUN | 126 个测试通过，但未按 TC-01 至 TC-19 形成验收清单。 |
| AC-GH | NOT_EVALUABLE | 尚无最终交付清单；许可证选择和第三方许可审查需要人工决定。 |

## 阻断与人工审查

- 所有 MUST 必须为 `PASS` 前，结论不得改为 `MVP_ACCEPTED`。
- GitHub 发布前必须由用户确认许可证和第三方许可处理方式。
- 最终验收必须由用户审查评估记录，并以 `actor_id`、显式确认和时间记录批准；该批准不触发任何商业操作。
