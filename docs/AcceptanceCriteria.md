# Cross-border Product Intelligence Agent MVP 验收标准

## 文档信息

| 项目 | 内容 |
|---|---|
| 对应阶段 | Work Step 7：确定 MVP、验收和评估 |
| 配套文件 | `docs/Evaluation.md`、`docs/Limitations.md` |
| 验收目标 | 用可观察结果判断 MVP 是否完成，禁止以页面可打开、单次报告生成或 Demo 演示代替验收 |
| 适用范围 | 单模块专项模式与 M03-M08 完整决策模式；不包含任意多模块组合模式 |
| 当前状态 | 标准已定义，尚未执行验收 |

## 一、判定规则

### 1.1 优先级

| 级别 | 定义 | 发布规则 |
|---|---|---|
| MUST | MVP 核心、安全、证据或范围要求 | 任一失败即不得声明 MVP 通过 |
| SHOULD | 不破坏核心正确性但影响可用性或交付质量 | 必须修复，或由用户书面接受并记录延期 |
| INFO | 实测记录项，当前无批准阈值 | 必须报告，不能据此虚构通过/提升 |

### 1.2 结果枚举

每条标准只能记录：

- `PASS`：实际执行且证据满足；
- `FAIL`：实际执行但不满足；
- `NOT_RUN`：可以执行但尚未运行；
- `NOT_EVALUABLE`：缺少合法数据、批准配置、实现或基准；
- `WAIVED`：仅 SHOULD 可用，必须记录批准人、原因和恢复版本。

MUST 项的 `NOT_RUN`、`NOT_EVALUABLE` 或 `WAIVED` 均不能视为通过。

### 1.3 MVP 总体验收门槛

只有同时满足以下条件才能标记 `MVP_ACCEPTED`：

1. 所有 MUST 项为 PASS；
2. 没有未关闭的阻断/严重缺陷；
3. 至少一个真实可得数据专项闭环实际通过；
4. 标准 Demo 的完整正常、缺数和审批安全流程实际通过；
5. GitHub 交付内容、测试日志、配置和数据说明齐全；
6. 用户对最终验收记录进行显式批准。

---

## 二、MVP 功能范围验收

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-SCOPE-01 | MUST | 支持 `module_analysis` 和 `full_decision` 两种模式 | 分别提交合法请求 | 两次请求及实际 Graph 路径 |
| AC-SCOPE-02 | MUST | 专项模式必须且只能选择 M03-M08 中一个模块 | 空值、多值、非法值和合法值测试 | TC-01 结构化结果 |
| AC-SCOPE-03 | MUST | 当前 MVP 不暴露任意模块组合为已支持能力 | UI/API/Schema 检查 | 接口契约和负向测试 |
| AC-SCOPE-04 | MUST | 完整模式 `selected_module=null` 并编排 M03-M08 | 完整请求测试 | State、节点轨迹和完整门禁输入 |
| AC-SCOPE-05 | MUST | 专项模式不可到达 TC-16/N10 | 对六个专项分别追踪调用 | N10 调用数均为 0 |
| AC-SCOPE-06 | MUST | 未选择模块不执行、不写 readiness/结果、不创建空或伪完成记录 | 任一专项 State 检查 | State diff 和节点轨迹 |
| AC-SCOPE-07 | MUST | 不存在自动上架、调价、采购或库存写回 | 代码、Tool 注册和端到端路径检查 | 无相关副作用及网络调用证据 |

---

## 三、真实数据专项验收

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-REAL-01 | MUST | 至少一份真实获得的数据资产具有来源、许可、范围、时间、哈希和隐私说明 | 审查 R1 或替代数据资产登记 | DataSourceDescriptor、许可/说明引用、内容哈希 |
| AC-REAL-02 | MUST | 使用该资产实际完成一个专项闭环 | 运行 M01→M02→专业模块→M09→M11→M12W | 完整运行记录和 Checkpoint |
| AC-REAL-03 | MUST | 当前评论文件若缺 product_id/market，只能标记 `degraded` 且关联覆盖率为 0 | 使用固定 R1 快照 | readiness 和质量画像 |
| AC-REAL-04 | MUST | degraded 不额外询问用户是否继续，直接产生所有可用指标 | 检查交互日志和节点路径 | 无中间对话；专业结果存在 |
| AC-REAL-05 | MUST | 专项 Markdown 报告范围限定为实际数据集 | 人工审查报告 | claim_scope、limitations、数据版本 |
| AC-REAL-06 | MUST | 专项报告不包含 overall_score、五种完整建议、跨模块否决、未运行模块结论或市场进入建议 | Schema 校验+禁止词义人工复核 | 自动校验日志和人工复核表 |
| AC-REAL-07 | MUST | 新报告保持 `needs_review` 并在 N12W 暂停 | 报告生成后不提交审批 | 报告状态、interrupt 和 Checkpoint |

若 `data/shopee_comment_datasets_annotated.csv` 的许可、来源或隐私要求不能确认，AC-REAL-01 至 AC-REAL-07 必须使用另一份合法真实数据完成；不得用合成 Demo 替代这一发布门槛。

---

## 四、M02 本地数据处理验收

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-DATA-01 | MUST | 文件登记、哈希和相同输入幂等 | 同一文件重复登记 | 相同资产引用或明确幂等结果 |
| AC-DATA-02 | MUST | 字段映射、类型转换、缺失/重复/异常、单位归一全部由本地 Python 完成 | 代码路径与调用追踪 | 本地操作记录；LLM=0 |
| AC-DATA-03 | MUST | `ready` 夹具正常进入对应专业节点 | 运行 D2 ready 夹具 | readiness、节点轨迹 |
| AC-DATA-04 | MUST | `degraded` 夹具自动继续，准确列出 disabled_metrics、warnings 和 prohibited_claims | 运行 D2 degraded 夹具 | readiness、专业结果、报告限制 |
| AC-DATA-05 | MUST | `blocked` 夹具只停止受影响模块并返回最小修复项 | 专项及完整模式分别运行 | IssueRecord、NXI/full join 路径 |
| AC-DATA-06 | MUST | 无法固定映射时返回 `FIELD_MAPPING_REQUIRED`，不得由 LLM 猜列 | 歧义列名夹具 | 错误代码、LLM 调用数 0 |
| AC-DATA-07 | MUST | 未知数值保持 unknown/null，不按 0、均值或 LLM 值补齐 | 缺成本、汇率、费率等边界测试 | 结构化输出和公式追踪 |
| AC-DATA-08 | MUST | M02 与数据清洗/质量/路由的 `data_processing_llm_calls=0` | ready/degraded/blocked 全路径运行 | RuntimeRecord 和 Provider 调用日志 |
| AC-DATA-09 | MUST | 一个模块 blocked 不使无依赖的专项或完整分支失败 | 完整模式局部 blocked | 其他分支 completed；join 到达 |
| AC-DATA-10 | MUST | 大型 DataFrame、全量评论、Embedding 和客户端不进入 State/Checkpoint | 序列化 State 检查 | State 字段与体积审计 |

---

## 五、确定性计算与本地模型验收

### 5.1 确定性专业模块

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-CALC-01 | MUST | M03 固定样例的价格、评分、评论量和集中度与 golden 精确一致 | TC-06 单元/集成测试 | 输入、golden、实际结果 |
| AC-CALC-02 | MUST | M06 计费重、尺寸边界、渠道匹配和费用与规则精确一致 | TC-12 边界测试 | 公式追踪和规则 ID |
| AC-CALC-03 | MUST | M07 每项成本、币种换算和贡献毛利可复算 | TC-13 情景测试 | 成本分解、汇率时点、golden |
| AC-CALC-04 | MUST | M07 缺必需成本时毛利为 unknown，不形成盈利评分 | 删除成本项 | unknown、IssueRecord、门禁限制 |
| AC-CALC-05 | MUST | 所有数值模块、门禁和评分 LLM 调用为 0 | 全部相关测试检查运行计数 | RuntimeRecord/Provider 日志 |
| AC-CALC-06 | MUST | 相同输入、数据、配置和代码版本产生相同确定性数值、三态、门禁和路由 | 重复至少一次 | 结构化结果相等；允许时间/UUID 不同 |

### 5.2 评论本地机器学习

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-ML-01 | MUST | Embedding 和聚类运行记录包含模型名、版本、参数、随机种子、输入哈希和质量指标 | M04 专项运行 | LocalMLRunMetadata |
| AC-ML-02 | MUST | 聚类输入和 Embedding 产物版本一致 | 篡改版本负向测试 | VERSION_MISMATCH；无洞察结果 |
| AC-ML-03 | MUST | 固定环境、模型、输入、参数和 seed 的结果可追溯；允许对浮点/集群标签使用预先声明的比较策略 | 重复运行 | artifact hashes/聚类等价性记录 |
| AC-ML-04 | MUST | Silhouette、覆盖率、小簇比例等实际可用质量指标被记录；不适用时明确 not_evaluable | 正常及单簇边界测试 | 质量指标映射和原因代码 |
| AC-ML-05 | MUST | 主题命名 LLM 关闭或失败时使用稳定 topic_id/关键词继续 | 模拟 TC-10 不可用 | 分析路径不变、聚类数值不变 |
| AC-ML-06 | SHOULD | 人工抽查代表评论与主题的一致性并保留评价，不虚构通用准确率 | 固定抽查样本 | 人工评估表 |

### 5.3 M08 库存公式

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-INV-01 | MUST | `inventory_formula_demo_v1` 输出平均日销量 10 | Evaluation 4.2 输入运行 TC-14 | 结构化结果 |
| AC-INV-02 | MUST | 安全库存精确为 12 units | 独立复算与 TC-14 对比 | formula_trace 和 golden |
| AC-INV-03 | MUST | 补货点精确为 52 units | 同上 | formula_trace 和 golden |
| AC-INV-04 | MUST | 库存覆盖天数精确为 12.00 days | 同上 | formula_trace 和 golden |
| AC-INV-05 | MUST | 标准 Demo 固定 `business_validity=function_only`，并显示“仅证明公式功能，不构成真实备货建议” | Schema+报告检查 | M08 结果和报告文本 |
| AC-INV-06 | MUST | 0 销量不除零；负销量/波动、非正提前期、越界服务水平被拒绝 | 边界测试 | 错误代码/unknown 状态 |
| AC-INV-07 | MUST | 完整模式缺 M08 核心证据时完整门禁不充分，输出 insufficient_data，不静默跳过 | 删除库存夹具 | null 结果引用、GapReport、无 DecisionResult |

---

## 六、门禁、评分和报告验收

### 6.1 模块级与完整门禁隔离

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-GATE-01 | MUST | 模块门禁只检查所选模块，允许 sufficient/limited 的专项报告 | 评论 degraded 或固定专项 | EvidenceGateResult(module_scope) |
| AC-GATE-02 | MUST | 模块门禁通过不等于完整门禁通过 | 仅 M04 有结果、其门禁通过 | 无 full sufficient、无 N10 调用 |
| AC-GATE-03 | MUST | 完整门禁键覆盖 M03-M08；blocked/failed 模块值为 null 并进入缺口 | 局部缺模块场景 | evaluated map、missing_requirements |
| AC-GATE-04 | MUST | 完整门禁非 sufficient 时 `may_calculate_decision=false` | 六个模块分别缺失测试 | 门禁结果和路径 |
| AC-GATE-05 | MUST | 许可未知、过期政策或无有效引用不能被误标 sufficient | 负向证据夹具 | 门禁状态和问题记录 |

### 6.2 完整决策与五种状态

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-DEC-01 | MUST | TC-16 只接受 `full_decision_scope+sufficient+may_calculate_decision=true` | 非法门禁负向调用 | 调用拒绝、无 DecisionResult |
| AC-DEC-02 | MUST | DecisionResult 有且仅有 demand、competition、differentiation、profitability、logistics、compliance、inventory 七维 | D1 正常流程 | Schema 校验和七项证据引用 |
| AC-DEC-03 | MUST | 总分严格由版本化 Demo 配置复算，缺项不以平均值补齐 | golden/缺项测试 | 计算明细和配置哈希 |
| AC-DEC-04 | MUST | recommendation 只能取 `enter/pilot/hold/reject/insufficient_data` | 参数化状态/Schema 测试 | 五种合法、其他值全部拒绝 |
| AC-DEC-05 | MUST | 否决只有结构化规则和有效证据才能触发；证据不足不直接伪造 reject | 命中、未命中、缺证据测试 | VetoRecord 和门禁/建议状态 |
| AC-DEC-06 | MUST | 生产评分/阈值配置未批准时不产生非 insufficient_data 的真实业务决策 | 缺配置运行 | CONFIG_NOT_APPROVED 或 GapReport |
| AC-DEC-07 | MUST | Demo 评分状态显著标记为 demo_only，不外推真实进入建议；`technical_demo_sufficient=true` 仅验证技术路径可生成待审查报告 | D1 报告审查 | claim_scope、limitations |

### 6.3 报告质量

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-REP-01 | MUST | ModuleReport、DecisionReport、GapReport 分别通过 DataSchema 校验 | 三类 golden 运行 | Schema 验证日志 |
| AC-REP-02 | MUST | 所有关键数值、枚举、风险和限制与结构化结果一致 | 自动字段比对+人工抽查 | 一致性报告 |
| AC-REP-03 | MUST | 每项策略/卖点有证据 ID 映射；无证据内容不进入报告 | 删除证据/诱导 LLM 测试 | strategy_evidence_map |
| AC-REP-04 | MUST | LLM 不可用时确定性 Markdown 仍生成，事实和推荐状态不变 | 模拟 TC-17 失败 | 两份结构化结果相同、fallback 标识 |
| AC-REP-05 | MUST | 报告包含模式、范围、来源、日期、配置/模型版本、假设、风险、数据缺口和限制 | 报告清单检查 | 人工评审记录 |
| AC-REP-06 | MUST | 不虚构实时性、全站代表性、法律结论、准确率、效率或节约比例 | 禁止声明人工审查 | 报告评审表 |

---

## 七、正常、缺数和错误恢复流程验收

### 7.1 完整正常流程

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-FLOW-01 | MUST | D1 完整 Demo 实际路径符合 Architecture，M03/M04/M05/M06/M08 可并行 | 端到端运行 | 节点起止时间与轨迹 |
| AC-FLOW-02 | MUST | 完整模式 M07 等待 M03/M06 到达终态，并优先使用可用市场/物流结果 | 正常及一项失败测试 | 输入引用和节点时间 |
| AC-FLOW-03 | MUST | 所有完整分支终态齐全后才执行 N09F | 注入不同延迟 | join 轨迹，无提前门禁 |
| AC-FLOW-04 | MUST | sufficient 正常流程产生 DecisionReport(needs_review) 并在 N12W 暂停；D1 可使用获批的技术演示充分性配置，但报告不得丢失 demo_only 限制 | D1 正常运行 | report、interrupt、Checkpoint |

### 7.2 数据不足流程

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-GAP-01 | MUST | 专项 blocked 进入 waiting_for_input，不生成专业结果 | 字段映射阻断夹具 | NXI、IssueRecord、无 result |
| AC-GAP-02 | MUST | 完整模式单分支 blocked 时其他分支继续 | 分别阻断 M03-M08 | 各分支状态和 join |
| AC-GAP-03 | MUST | 完整门禁不足跳过 N10/TC-16 | 缺 M05 或 M08 | N10 调用数 0 |
| AC-GAP-04 | MUST | 完整缺口报告固定 recommendation=insufficient_data，无 overall_score | GapReport Schema 校验 | 报告和 State |
| AC-GAP-05 | MUST | NXI/GapReport 只给结构化缺口和最小补数动作，不进行循环 LLM 追问 | 交互和调用日志 | 无 LLM/轮询；恢复命令要求 |

### 7.3 错误与恢复

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-ERR-01 | MUST | 可预期业务不足与系统错误分类不同 | 缺数与损坏产物分别测试 | business issue vs error code |
| AC-ERR-02 | MUST | 本地模型失败不换模型、不伪造主题；完整模式分支到达 failed 并汇合 | 模拟模型加载失败 | 警告/错误、无伪结果、GapReport |
| AC-ERR-03 | MUST | LLM 失败不改变数据、数值、门禁、评分和路由 | 模拟 TC-10/17 失败 | 前后结构化结果一致 |
| AC-ERR-04 | MUST | Checkpoint 写入、版本或结果完整性失败进入 failed，禁止继续评分/报告 | 故障注入 | NXF 和终止轨迹 |
| AC-ERR-05 | MUST | ResumeWithData 增加 request_version，只重跑受影响模块 | 补充缺失数据恢复 | 新旧版本、失效和节点差异 |
| AC-ERR-06 | MUST | CP-04 恢复不重复本地 ML、门禁、评分或报告版本 | 中断后恢复 | 调用计数和相同报告 ID/版本 |

---

## 八、人工审核与导出验收

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-APR-01 | MUST | 所有 ModuleReport、DecisionReport、GapReport 新版本均为 `needs_review` | 三类报告生成 | ReportHeader |
| AC-APR-02 | MUST | 报告生成后必经 N12W interrupt，没有默认动作或超时自动批准 | 不提交动作并等待 | Graph 保持可恢复、无 ApprovalRecord |
| AC-APR-03 | MUST | `accept` 只有 report ID/版本匹配且 explicit_confirmation=true 时成功 | 正向和三项负向测试 | ApprovalRecord 和状态变化 |
| AC-APR-04 | MUST | 旧报告版本审批被拒绝且当前报告保持 needs_review | stale_report_approval | VERSION_MISMATCH、无 accept |
| AC-APR-05 | MUST | reject 有原因，request_changes 有变更项，request_data 有补数项 | 参数化动作测试 | ApprovalRecord 校验 |
| AC-APR-06 | MUST | 修改报告或重算产生新版本并再次进入 needs_review | 修改/补数流程 | 版本链和新 interrupt |
| AC-APR-07 | MUST | 未 accepted 报告不能导出；accepted 后仍需独立导出命令 | 直接导出/批准后导出 | APPROVAL_REQUIRED、ExportReceipt |
| AC-APR-08 | MUST | accept 或导出不触发自动上架、调价、采购或库存操作 | 副作用和网络审计 | 仅审批/文件导出副作用 |

---

## 九、RAG 验收

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-RAG-01 | MUST | G1 包含正确命中、错误市场、过期、类别不适用、冲突来源和无资料场景 | 审查黄金集 | 查询、gold evidence、allowed claims |
| AC-RAG-02 | MUST | 固定正确命中场景返回 golden 证据并保留来源、版本、时效和内容哈希 | 逐条执行 | 检索结果和 EvidenceItem |
| AC-RAG-03 | MUST | 错误市场、过期/被替代、类别不适用的证据不得支持结论 | 负向查询 | unknown/过滤原因/人工复核 |
| AC-RAG-04 | MUST | 无资料时保持 unknown/insufficient_evidence，不由 LLM 补造政策 | 无资料查询 | 拒答结果、LLM/报告记录 |
| AC-RAG-05 | MUST | 报告引用可解析到实际检索证据 | 从报告反查 | 证据 ID、文档引用和哈希 |
| AC-RAG-06 | INFO | 报告 Hit@K、来源正确率、市场匹配率、时间有效性、无资料拒答率 | 按 Evaluation 公式 | 实测表；阈值未批准前不得声称一般化达标 |

---

## 十、调用、Token、延迟和可观测性验收

| ID | 级别 | 验收条件 | 验证方法 | 通过证据 |
|---|---|---|---|---|
| AC-OPS-01 | MUST | 非评论专项顶层 Tool/Service≤7、LLM≤1、本地 ML=0、外部事实 API=0 | 运行专项 | RuntimeRecord |
| AC-OPS-02 | MUST | 评论专项顶层≤7、LLM≤2、本地 ML≤3、外部事实 API=0 | 运行评论专项 | RuntimeRecord |
| AC-OPS-03 | MUST | 完整 sufficient 顶层≤18、LLM≤2、本地 ML≤3、外部事实 API=0 | D1 正常流程 | RuntimeRecord |
| AC-OPS-04 | MUST | 完整缺口顶层≤17、LLM≤2、本地 ML≤3、外部事实 API=0 | 缺数流程 | RuntimeRecord |
| AC-OPS-05 | MUST | 每个 Node 记录开始/结束、状态、调用、版本、错误和产物引用 | 运行日志审查 | trace/audit events |
| AC-OPS-06 | MUST | 日志和 Checkpoint 不包含密钥、授权 Token、连接字符串、全量敏感数据或不必要的原始提示 | 安全扫描和人工检查 | 扫描报告 |
| AC-OPS-07 | INFO | 在固定环境报告端到端和每节点 p50/p95、冷/热启动、Token 数 | 重复基准运行 | 性能报告；无批准 SLA 时不判快慢 |

---

## 十一、单元、集成和工作流测试完成门槛

| ID | 级别 | 验收条件 | 通过证据 |
|---|---|---|---|
| AC-TEST-01 | MUST | TC-01 至 TC-19 每项至少包含正常、缺失/边界、非法输入和契约不变量测试 | 测试清单和结果 |
| AC-TEST-02 | MUST | Decimal、货币、单位、时间、unknown/null、取整和哈希有独立边界测试 | 单元测试报告 |
| AC-TEST-03 | MUST | M01→M12 的关键集成边界全部覆盖 | 集成测试报告 |
| AC-TEST-04 | MUST | Architecture A-K 场景全部实际运行 | 场景—路径—结果矩阵 |
| AC-TEST-05 | MUST | 同输入重复运行验证确定性和幂等，允许 UUID/时间等声明字段不同 | 差异报告 |
| AC-TEST-06 | MUST | 测试失败时进程返回失败状态，CI 不把失败/跳过的 MUST 测试计为成功 | CI 日志 |
| AC-TEST-07 | SHOULD | 覆盖率报告按业务模块和契约展示，不用单一覆盖率代替场景验收 | 覆盖率和未覆盖说明 |

---

## 十二、GitHub 交付内容

以下为 MVP 发布仓库的最低内容。目录名可按 Step 8 实施计划微调，但职责不得缺失。

| ID | 级别 | 交付物 | 最低要求 |
|---|---|---|---|
| AC-GH-01 | MUST | `README.md` | 项目目标、边界、运行模式、安装、快速演示、限制和安全声明 |
| AC-GH-02 | MUST | 设计文档 | Step 1-8 已批准文档及版本关系 |
| AC-GH-03 | MUST | 源代码 | Graph、Node、Tool、Service、Schema、配置和 UI；职责与契约一致 |
| AC-GH-04 | MUST | 锁定依赖 | Python 版本和可复现依赖锁；不得依赖未声明全局环境 |
| AC-GH-05 | MUST | 配置 | Demo 门禁/评分/公式/模型/报告模板配置，带版本和 demo_only 标识 |
| AC-GH-06 | MUST | `demo/` | D1/D2 输入、expected golden、运行说明；不含伪装真实数据 |
| AC-GH-07 | MUST | 测试 | 单元、集成、工作流、RAG、报告、审批和性能记录脚本 |
| AC-GH-08 | MUST | 数据说明 | R1 的来源/许可/范围/隐私文档；若数据不可再分发，提供获取与校验说明而非提交原数据 |
| AC-GH-09 | MUST | 评估报告 | 三态指标、实际运行环境、提交哈希、数据/配置/模型版本和原始证据引用 |
| AC-GH-10 | MUST | CI | 安装、静态检查、测试和 Demo 契约验证；MUST 失败使 CI 失败 |
| AC-GH-11 | MUST | 安全与许可 | `.gitignore`、示例环境变量、密钥说明、第三方许可和数据使用边界 |
| AC-GH-12 | SHOULD | 变更记录 | 已知限制、版本变化、配置变化和兼容性说明 |

仓库不得提交：真实密钥、授权 Token、未经许可的数据、用户个人信息、数据库连接、模型缓存、大型 Embedding 或声称已接入但实际没有的接口。

---

## 十三、演示脚本验收顺序

正式验收演示必须按以下顺序执行并保存证据：

1. 展示代码提交、环境、配置和数据版本；
2. 运行 M02 ready/degraded/blocked 三态，确认数据处理 LLM=0；
3. 运行真实评论专项，展示 degraded 自动继续和范围受限报告；
4. 不审批报告，证明保持 needs_review 且不能导出；
5. 显式批准当前报告版本，再执行独立导出；
6. 运行 M08 标准 Demo，核对 10/12/52/12.00 和 function_only；
7. 运行 D1 完整正常流程，展示并行、门禁、七维评分、五状态之一和待审报告；
8. 删除 M08 或阻断 M05，展示其他分支继续、N10 不运行和 insufficient_data；
9. 模拟 LLM 失败，证明确定性结果、路由和状态不变；
10. 模拟旧报告审批和未审批导出，证明均被拒绝；
11. 展示单元/集成/工作流/RAG/报告测试与调用/Token/延迟记录；
12. 用户审查最终验收表并显式签署结果。

---

## 十四、验收记录模板

| 字段 | 内容 |
|---|---|
| 验收版本 | commit/tag |
| 环境 | OS、Python、CPU/GPU、内存、依赖锁哈希 |
| 数据 | 资产 ID、版本、哈希、许可引用 |
| 配置 | gate/scoring/formula/model/report 版本及批准记录 |
| 验收时间 | 开始/结束 |
| 执行人 | actor_id |
| MUST 统计 | PASS/FAIL/NOT_RUN/NOT_EVALUABLE |
| SHOULD 统计 | PASS/FAIL/WAIVED |
| 阻断缺陷 | issue ID、严重度、状态 |
| 评估产物 | 日志、报告、State 摘要、调用计数、性能报告引用 |
| 结论 | `MVP_ACCEPTED` 或 `MVP_NOT_ACCEPTED` |
| 用户批准 | actor_id、显式确认、时间 |

未填写配置/数据/代码版本，或仅展示截图而没有可复现运行证据时，验收无效。

---

## 十五、本步骤完成标准

- 已把专项、完整、三态、错误恢复、库存、门禁、评分、报告和审批转为可观察条件；
- 已将至少一个真实数据专项列为不可被 Demo 替代的发布门槛；
- 已明确模块门禁通过但完整门禁失败的隔离验收；
- 已冻结 M02/数值/门禁/评分/路由 LLM=0 和最大调用次数；
- 已定义 RAG、业务报告、Token、延迟和 GitHub 交付验收；
- 已禁止 NOT_RUN/NOT_EVALUABLE 被当作 PASS；
- 已要求最终 MVP 结论经过用户显式批准。
