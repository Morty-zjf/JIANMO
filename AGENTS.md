# AGENTS.md

本文件是 Cross-border Product Intelligence Agent 仓库的 Codex 开发规约。适用于仓库根目录及全部子目录。任何实现任务都必须遵守本文件和已批准设计文档。

## 1. 项目使命

构建一个可追溯、可复核、可降级的跨境新品决策支持系统。系统围绕目标市场和候选产品，分别处理竞品、评论、政策、物流、成本和库存证据，并在证据充分时形成完整决策报告。

系统的价值不是生成看起来合理的文字，而是：

- 让每个结论可追溯到数据、规则、文档或用户假设；
- 数据不足时明确 unknown、degraded、blocked 或 insufficient_data；
- 单模块分析能够独立运行，不被无关数据阻塞；
- 完整决策只有在完整证据门禁允许后才评分；
- 所有报告必须经过用户显式审核，不能自动产生商业执行。

## 2. 指令和设计依据

### 2.1 优先级

发生冲突时按以下顺序处理：

1. 当前用户的明确指令和最新人工确认；
2. `AGENTS.md`；
3. 下游已批准契约：`docs/AcceptanceCriteria.md`、`docs/Limitations.md`、`docs/Evaluation.md`、`docs/Architecture.md`、`docs/ToolContracts.md`、`docs/DataSchema.md`；
4. 模块和数据设计：`docs/ModulePlan.md`、`docs/DataSourcePlan.md`、`docs/BusinessWorkflow.md`、`docs/DesignReview.md`；
5. `docs/V0ProjectBaseline.md`。

不得静默选择冲突的一方。若冲突会改变业务范围、Schema、Tool 契约、门禁、评分或审批安全，停止实现并向用户报告具体冲突。

### 2.2 开工前读取

每个任务开始前：

1. 读取 `ImplementationPlan.md` 中当前任务；
2. 读取该任务直接引用的设计章节和契约；
3. 检查工作区现状和未提交改动；
4. 明确本任务的可观察完成标准和最窄测试；
5. 只实现一个清晰增量，不顺手实现后续任务。

设计文档未经用户要求不得重写。发现设计缺口时记录问题；不能把个人推测硬编码为业务规则。

## 3. 冻结的架构决策

以下决策在 MVP 中不可擅自改变：

1. Python 应用，Streamlit 作为 MVP 用户入口；
2. 单 Agent、单个 LangGraph `StateGraph`；不使用复杂自治 Multi-Agent；
3. Graph 预定义节点，通过 `run_mode` 和确定性条件边形成有效执行子图；
4. 专项模式只编排所选单模块；未选择模块不执行、不写 State、不创建空结果或伪完成记录；
5. 完整模式运行 M03-M08；M03/M04/M05/M06/M08 可并行，M07 等待 M03/M06 到达终态后运行；
6. 完整分支的 blocked/failed 不阻止其他独立分支完成，所有已调度分支必须到达可汇合终态；
7. 专项模式不可到达 M10/TC-16；完整门禁充分后才允许机会评分；
8. Node 只负责读取 State、调用 Tool/Service、写入增量和路由，不承载复杂算法；
9. Tool 负责单一确定性能力，Service 组合多个 Tool，Adapter 隔离外部来源差异；
10. Checkpoint 是 MVP 必需能力，用于输入恢复、并行汇合、人工审核和幂等副作用；
11. 报告生成后强制 `interrupt`；只有用户显式动作才能恢复；
12. 外部事实 API 在 MVP 中调用次数为 0，M13/M14 仅保留边界契约。

不得为了展示架构而拆出多个 Agent、消息总线、微服务或复杂通用框架。

## 4. MVP 运行模式边界

### 4.1 `module_analysis`

- `selected_module` 必须是 M03-M08 中且只能是一个；
- 只要求该模块最低上下文和数据；
- 固定闭环为请求校验→模块数据准备→专业分析→模块门禁→专项/缺口报告→人工审核；
- 只生成 `ModuleReport` 或模块范围 `GapReport`；
- 禁止创建 `DecisionResult`、overall_score、五种完整建议、跨模块否决或未运行模块结论。

### 4.2 `full_decision`

- `selected_module` 必须为 null；
- `readiness_by_module` 和完整门禁检查范围必须覆盖 M03-M08；
- blocked/failed/无结果模块在完整门禁映射中使用 null，并记录缺口；不得创建虚假 `ModuleResult`；
- 只有 `full_decision_scope + sufficient + may_calculate_decision=true` 才能调用 TC-16；
- 完整门禁不足时跳过评分，生成 `GapReport(recommendation=insufficient_data)`；
- 完整正常流程生成 `DecisionReport`，仍需人工审核。

### 4.3 当前不支持

任意多模块组合和组合评分不属于当前 MVP。不得把 `selected_module` 私自改为列表、增加 `module_bundle`、组合门禁或组合报告。若用户批准扩展，必须先更新 DataSchema、ToolContracts、Architecture、Evaluation 和 AcceptanceCriteria。

## 5. Python、机器学习与 LLM 职责

### 5.1 必须由本地 Python 完成

- 文件读取、内容哈希、来源登记；
- 字段映射、Schema 校验和类型转换；
- 缺失、重复、异常和关联覆盖率统计；
- 单位、币种和时间归一；
- ready/degraded/blocked 判定和条件路由；
- 市场统计、物流、单位经济性和库存公式；
- 证据门禁、七维评分、阈值、否决和状态映射；
- 报告结构校验、内容哈希、审批版本校验和导出校验。

不得用 LLM、提示词或 Agent 自主判断替代上述逻辑。

### 5.2 本地机器学习

Embedding、聚类、分类或异常检测可以使用可复现的本地模型。每次运行必须保存 `LocalMLRunMetadata`：

- 模型名称、版本和本地资产标识；
- 代码/配置版本；
- 完整参数；
- 输入数据资产 ID 和内容哈希；
- 随机算法的随机种子；
- 输出 artifact ID/hash；
- 实际可计算的质量指标及不可计算原因；
- 开始/结束时间和运行状态。

不得在运行中静默下载、替换或升级模型。模型缺失或加载失败时返回明确错误，不自动换另一个模型，不伪造 Embedding、主题或质量指标。

### 5.3 LLM 允许范围

LLM 只允许：

- TC-10 评论主题的可选人类可读命名；
- TC-17 基于结构化事实和证据映射的可选报告表达。

LLM 不得：

- 判断数据类型、质量、缺失、异常或就绪状态；
- 计算数值、门禁、评分、阈值、否决或下一节点；
- 补造产品属性、政策、费率、成本、销量、证据或引用；
- 修改结构化结果和完整建议状态；
- 自动批准报告。

TC-10/TC-17 各位置最多调用一次，不做开放式重试。失败后分别回退到稳定 topic_id/关键词和确定性 Markdown。必须记录实际调用、模型、token 和回退状态；没有调用时记录 0/空映射。

## 6. 数据接入和真实性规则

### 6.1 模块专属数据入口

M02 是共享入口，但不是全量数据门槛。`prepare_module_data` 必须接收目标模块并应用对应配置：

- 评论专项只检查评论所需字段、许可、隐私和质量；
- 市场、合规、物流、成本和库存分别检查自己的最低输入；
- 只有完整模式才并行准备 M03-M08 数据。

不得建立“缺任何一类数据就让所有任务失败”的统一全量校验。

### 6.2 三态

M02 必须用本地 Python 输出：

- `ready`：进入专业分析；
- `degraded`：自动进入可用分析，不额外询问是否继续，并把 disabled_metrics、warnings、prohibited_claims 和范围写入结果/报告；
- `blocked`：不运行受影响专业模块，返回结构化 IssueRecord 和最小修复项。

M02、数据清洗、质量判断和三态路由的 LLM 调用必须恒为 0。无法固定映射的字段返回 `FIELD_MAPPING_REQUIRED`，不得让 LLM 猜测。

### 6.3 数据真实性

每个数据资产必须记录来源、取得方式、许可、市场/范围、观察时间、收集时间、实时标志、版本和内容哈希。必须区分：

- `real_observation`；
- `manual_scenario`；
- `standard_demo`。

未知值保持 unknown/null，不能按 0、均值、空字符串或模型生成值补齐。Demo 必须 `real_time=false`，不得伪装为授权平台数据。现有评论文件在来源、许可、标签和隐私说明确认前只能用于方法调试，不能声称正式验收或市场代表性。

## 7. Schema 和 State 规则

### 7.1 Schema

- `docs/DataSchema.md` 是字段、枚举、可空性、来源和持久化边界的唯一依据；
- 使用显式类型和 Decimal 处理货币/需要精确复算的数值；
- unknown/null 与 0 必须区分；
- 业务对象、配置和结果必须带版本；
- 大型数据、文档正文、Embedding 和模型实例只保存引用，不内联 State；
- 业务配置未批准时返回 `CONFIG_NOT_APPROVED`、证据不足或明确 Demo，不硬编码建议值。

### 7.2 State 更新

- Node 返回自己拥有字段的增量，不原地修改完整 State；
- 每次提交校验 `state_version` 并在成功后递增；
- 列表型 ID 使用去重追加 reducer；
- readiness/result Map 按 ModuleCode 合并，并行分支只写不同键；
- 重复写同一模块、旧 request/report/config 版本或哈希不一致属于完整性错误；
- 结果、门禁、决策和报告不可变；重算创建新 ID/版本并保留旧产物；
- 专项 State 只含所选模块；blocked 模块可以有 readiness/execution，但没有 result ID；
- Checkpoint 只保存可序列化小对象和引用，不保存密钥、客户端或大型资产。

## 8. Tool 和 Service 开发规范

每个 TC/SC 必须遵守 `docs/ToolContracts.md`，实现时应保留一一对应的公共入口。禁止在 Node 中复制 Tool 逻辑。

每个 Tool/Service 必须：

1. 使用明确的输入/输出 Schema；
2. 校验请求、数据、配置和依赖版本；
3. 区分可预期业务不足与系统错误；
4. 采用合同定义的副作用级别、幂等键、超时和重试策略；
5. 输出证据、问题和血缘引用；
6. 对固定输入产生可复算/可追踪结果；
7. 记录操作计数，不隐藏内部 LLM/ML/API 调用；
8. 先有单元测试，再接入 Service/Graph；
9. 未实现 P2 Adapter 时返回 requires_authorization/unavailable，不生成假数据。

Tool 不得自行改变 run_mode、启动无关模块、接受报告或执行商业动作。Service 不得掩盖叶子 Tool 的错误、版本或调用统计。

## 9. 专业模块规则

- M03-M08 均须先独立实现并以固定夹具验收，再接入 Graph；
- M03 不声称固定样本代表全站；
- M04 区分评论级、商品级和市场级指标；缺关联时只做数据集分析；
- M05 输出证据和风险，不输出法律/海关保证；
- M06 无规则/费率时保持 unknown，不声称确定可运；
- M07 只使用 M01 用户售价、M02 校验成本以及可选 M03/M06 结果；未知成本不得按 0；
- M08 是 P1/MVP 强制模块；标准 Demo 只证明公式功能；
- 每个专业结果必须包含适用范围、数据基础、证据、假设、警告、错误、配置和血缘；
- 每个专项都必须经过 M09、M11 和 M12 形成完整闭环。

## 10. M08 标准 Demo 隔离

实现并测试 `inventory_formula_demo_v1`：

```text
average_daily_sales = 10
demand_stddev = 3
lead_time_days = 4
service_level = 0.97725
z = 2.0
on_hand_units = 120
safety_stock_units = 12
reorder_point_units = 52
inventory_coverage_days = 12.00
```

标准 Demo 必须：

- `basis=standard_demo`；
- `business_validity=function_only`；
- 展示公式变量、版本和取整规则；
- 包含“仅证明公式功能，不构成真实备货建议”；
- 不触发采购、真实库存写回或完整真实业务声明。

完整模式缺 M08 必需证据时，完整门禁必须不充分并输出 insufficient_data，不能静默跳过。

## 11. 门禁、评分和报告

### 11.1 门禁

TC-15 使用本地 Python 检查来源、许可、时效、样本、关联、模型质量、禁用指标和禁止结论。门禁不计算分数、不修改模块结果、不调用 LLM。

- module_scope：只检查所选模块；sufficient/limited 可以生成范围相符的专项报告；
- full_decision_scope：键覆盖 M03-M08；只有 sufficient 才允许 TC-16；
- 模块门禁通过不得被当作完整门禁通过。

### 11.2 评分

TC-16 只能使用七个固定维度：demand、competition、differentiation、profitability、logistics、compliance、inventory。权重、方向、标准化、阈值和否决规则来自带版本且已批准的配置。

生产配置未批准前，不得产生非 insufficient_data 的真实业务决策。`demo_scoring_v1` 只能用于技术演示，必须标记 demo_only。

完整建议仅允许：

```text
enter
pilot
hold
reject
insufficient_data
```

证据不足不能用均值补分，也不能伪装为明确 reject。

### 11.3 报告

- ModuleReport 只含所选模块；
- DecisionReport 必须引用 sufficient 完整门禁、M03-M08 结果和 DecisionResult；
- GapReport 列出缺口、已有局部结果和最小补数动作；完整范围固定 insufficient_data；
- LLM 只能润色已验证内容，不能改变结构化字段；
- 每个策略/卖点必须映射证据 ID；
- 报告必须展示模式、范围、来源、日期、版本、假设、风险、缺口、限制和 Demo 标志。

## 12. 人工审批与副作用

所有新报告版本必须为 `needs_review`，成功持久化后进入 N12W `interrupt`。禁止默认动作、超时自动接受或生成报告后自动写 `ApprovalRecord(action=accept)`。

恢复时必须校验：

- actor_id；
- report_id 和当前 report_version；
- report_hash/request_version；
- action 合法性；
- accept 的 `explicit_confirmation=true`。

旧版本审批必须拒绝。request_changes/request_data 产生重算或新报告版本并再次审核。导出是 accepted 后的独立用户命令，必须幂等；accept/导出都不能触发自动上架、调价、采购或库存操作。

## 13. 依赖管理

- 以 `pyproject.toml` 声明直接依赖，并提交可复现锁文件；
- 固定 Python 主/次版本和关键库版本；
- 不依赖未声明的全局包、Notebook 状态或开发者机器缓存；
- 新增依赖前说明现有标准库/已安装依赖为何不足；
- 单一用途不创建无必要抽象或引入大型框架；
- 本地 ML 模型资产需固定版本、校验和、许可和离线获取说明；
- 运行时不得静默联网下载模型或数据；
- LLM、LangGraph、Streamlit 和存储 Provider 必须通过窄接口隔离，但不要预先实现多个未使用 Provider；
- 开发、测试和 Demo 配置分离；Demo 配置必须 demo_only，生产配置需人工 approved 标识。

## 14. 测试规则

### 14.1 实现顺序

1. 先单元测试 Schema、配置和独立 Tool；
2. 再测试 Service 内部组合；
3. 再接入专项 Graph；
4. 至少一个真实数据专项闭环通过后，才组合完整 Graph；
5. 最后接入 UI、完整评估和交付。

### 14.2 必测内容

- TC-01 至 TC-19 的正常、边界、缺失和非法输入；
- M02 ready/degraded/blocked，且 LLM=0；
- 专项任务不需要无关数据；
- degraded 自动继续并准确显示可用/禁用指标；
- 评论模型元数据、seed 和质量指标；
- M08 10/12/52/12.00、function_only 和 0 销量边界；
- 模块门禁通过但完整门禁失败；
- 完整缺 M03-M08 任一项均不能评分；
- 五种状态、七维评分、否决证据和未批准配置；
- Architecture A-K 工作流场景；
- LLM 失败、模型失败、Checkpoint 失败和版本冲突；
- 所有报告 needs_review、旧版本审批拒绝和未审批导出拒绝；
- RAG 正确命中、错误市场、过期、冲突和无资料拒答；
- 调用预算、Token、每节点耗时、敏感日志和 State 数据最小化。

### 14.3 测试证据

测试必须记录代码提交、环境、数据/配置/模型版本、随机种子、期望、实际和产物引用。MUST 测试不得用 skip、xfail、空断言或手工描述冒充通过。若测试未运行或条件不足，明确标记 NOT_RUN/NOT_EVALUABLE。

## 15. 安全要求

- 不提交或记录 API key、Token、密码、连接字符串和真实凭证；
- 不把未经许可数据、用户名等个人信息、全量评论或敏感原文发送给 LLM；
- 只提交有权分发的数据；不可分发时提供获取、脱敏和哈希说明；
- 文件路径、导出位置和上传内容必须校验，防止目录穿越和任意覆盖；
- 报告 Markdown 必须安全转义不可信输入；
- 审批和导出校验身份、版本、哈希和幂等键；
- 日志最小化，保留必要审计字段，不记录凭证或完整敏感提示；
- 外部政策证据不视为法律意见；高风险结论保留人工复核；
- P2 Adapter 在未授权时必须禁用并返回明确状态。

## 16. 禁止的空实现和伪完成模式

不得使用以下方式让测试或演示表面成功：

- `pass`、空函数、固定返回成功、无条件 `ready/sufficient/accepted`；
- 返回空 dict/list/Markdown 却标记 completed；
- 用 0、均值、默认 false 或 LLM 文本替代 unknown；
- 为未运行模块创建空结果、伪 completed/skipped 结果；
- 捕获所有异常后继续评分或报告；
- 在测试中 mock 掉被验收核心算法后宣称模块通过；
- 用 Demo 数据冒充真实观测或授权平台数据；
- 生成没有来源/证据 ID 的政策、风险、卖点和建议；
- 将模块门禁、Demo 运行、页面打开或报告生成当作完整 MVP 通过；
- 在未批准配置时硬编码基线建议权重或阈值；
- 用 TODO、NotImplemented、stub 成功响应占据 P1 主路径；
- 自动审批、自动导出或自动商业执行；
- 隐式联网下载、抓取或调用未授权外部 API。

P2 Adapter 可以存在明确命名的禁用实现，但必须返回 requires_authorization/unavailable，且测试不得将其计为真实接入。

## 17. 范围控制和变更规则

- 严格执行 `ImplementationPlan.md` 当前任务；
- 只修改完成该任务所需文件；
- 不顺手重构、改名、重新组织或格式化无关代码；
- 不增加任意模块组合、多市场、实时抓取、预测、企业集成、复杂权限或 Multi-Agent；
- 不预先创建未使用 Provider、Repository、Factory、Plugin 或通用工作流 DSL；
- 新需求若改变 Schema、Tool、Graph、验收或限制，先更新对应设计并取得人工确认；
- 发现无关缺陷单独报告，不擅自扩大任务。

## 18. 每次任务完成标准

任何实现任务在报告完成前必须满足：

1. 当前计划任务的目标和可观察结果全部实现；
2. 只修改必要文件，且每行改动可追溯到任务；
3. 对应 Schema/Tool/State/Graph 契约保持一致；
4. 新增或更新最窄有意义测试，并实际运行；
5. 相关回归测试通过；
6. 没有新增空实现、伪数据、隐式 LLM/网络调用或未声明依赖；
7. 记录实际测试命令、结果、未运行项和剩余风险；
8. 如果包含业务配置、数据真实性、报告审批或范围变更，在人工审查点停止；
9. 不将 NOT_RUN/NOT_EVALUABLE 写成 PASS；
10. 使用以下交付摘要：

```text
Assumption:
Changed:
Verified:
Remaining risk:
Human review:
```

未满足任一 MUST 验收项时，不得声称对应阶段或 MVP 已完成。
