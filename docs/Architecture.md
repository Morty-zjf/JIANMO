# Cross-border Product Intelligence Agent 运行时架构与 LangGraph 设计

## 文档信息

| 项目 | 内容 |
|---|---|
| 对应阶段 | Work Step 6：设计运行时架构和 LangGraph |
| 输入材料 | `docs/DesignReview.md`、`docs/V0ProjectBaseline.md`、`docs/BusinessWorkflow.md`、`docs/ModulePlan.md`、`docs/DataSchema.md`、`docs/ToolContracts.md` |
| 固定输出 | `docs/Architecture.md` |
| 设计目标 | 将已冻结的业务、数据和 Tool 契约编排为可暂停、可恢复、可审计的专项与完整决策流程 |
| MVP 形态 | 单 Agent/单 Graph 编排；本地 Python 与本地 ML 为核心，可选 LLM 只负责语义表达 |
| 不包含 | 代码目录、具体数据库、部署拓扑、API 路径、第三方 Provider 选型和复杂 Multi-Agent |
| 状态 | 待人工审查 |

## 一、架构结论

1. 使用一个按 `RunMode` 动态裁剪的 LangGraph，不为每个专业模块创建独立 Agent；
2. 专项模式只实例化所选模块的数据准备、专业分析、模块门禁、专项报告和审核路径；
3. 完整模式对 M03、M04、M05、M06、M08 并行执行，M07 在 M03/M06 到达终态后运行，以便优先消费市场基准和物流费用；
4. M02 的校验、清洗和 `ready/degraded/blocked` 判断完全由本地 Python Tool/Service 完成，条件边只读取结构化状态，LLM 调用为 0；
5. `degraded` 自动继续并携带限制；`blocked` 只停止受影响模块，不创建空结果或伪完成结果；
6. 完整门禁必须显式检查 M03-M08；缺失模块以 `null` 结果引用和缺口记录表示，不创建虚假 `ModuleResult`；
7. 完整门禁非 `sufficient` 时跳过 M10，生成 `GapReport(recommendation=insufficient_data)`；
8. TC-10/TC-17 的 LLM 调用是可选表达能力，失败后使用 topic ID/关键词或确定性报告模板，不改变流程判断；
9. 所有报告生成后必须进入持久化人工审核中断；只有用户显式 `accept` 才能进入 `accepted`，导出还需单独的用户导出动作；
10. Checkpoint 是 MVP 必需能力，用于阻断输入恢复、并行结果汇合、人工审核暂停和幂等恢复。

---

## 二、运行时分层

```mermaid
flowchart TD
    UI["用户入口<br/>发起任务、补数、审批、导出"] --> APP["Python Application Service<br/>身份、请求版本、命令边界"]
    APP --> GRAPH["LangGraph Orchestrator<br/>模式裁剪、并行、路由、暂停恢复"]
    GRAPH --> TOOLS["Tool / Service Layer<br/>TC-01 至 TC-19"]
    TOOLS --> LOCAL["本地 Python / 本地 ML<br/>数据、统计、聚类、门禁、评分"]
    TOOLS --> RETRIEVAL["本地证据检索<br/>政策、物流、费率快照"]
    TOOLS -.可选.-> LLM["LLM Provider<br/>主题命名与报告表达"]
    GRAPH --> CP["Checkpoint Store<br/>小型 State 与引用"]
    TOOLS --> ART["Artifact Store<br/>原始/清洗数据、模型产物、报告"]
```

### 2.1 分层责任

| 层 | 负责 | 不负责 |
|---|---|---|
| 用户入口 | 收集显式任务、文件说明、补数、审批和导出动作 | 不判断数据三态，不自动批准 |
| Application Service | 用户身份、命令校验、`task_id/scenario_id/request_version`、启动/恢复调用 | 不计算业务指标，不承载 Graph 分支 |
| LangGraph | Node 顺序、并行、条件边、Checkpoint、interrupt、终止状态 | 不执行清洗、聚类、公式、评分或报告事实判断 |
| Tool/Service | 按 `docs/ToolContracts.md` 完成单一或复合业务能力 | 不改变运行模式，不隐式运行无关模块 |
| 本地数据/模型 | 可复现的数据与机器学习处理 | 不生成完整业务建议 |
| LLM Provider | 可选语义命名和语言组织 | 不提供事实、计算、门禁、评分、路由或审批 |
| Checkpoint Store | 持久化 `ProductResearchState` 小对象和引用 | 不保存 DataFrame、全量 Embedding、客户端或密钥 |
| Artifact Store | 保存不可变数据、模型和报告产物及哈希 | 不决定业务状态 |

### 2.2 为什么不采用 Multi-Agent

M03-M08 虽然业务目标不同，但都共享同一任务、同一用户权限和统一证据/报告契约；并行 Tool/Service Node 已能提供隔离和并发。当前没有独立权限、独立长期上下文或跨团队自治目标，因此 Multi-Agent 只会增加通信、状态合并和调试成本，不进入 MVP。

---

## 三、Graph 输入、输出和 State 更新规则

### 3.1 Graph 输入命令

| 命令 | 最低内容 | 使用场景 |
|---|---|---|
| `StartAnalysis` | `AnalysisRequest`、来源/资产声明 | 创建专项或完整任务 |
| `ResumeWithData` | `task_id`、`scenario_id`、新 `request_version`、补充资产/映射 | 从 `waiting_for_input` 恢复 |
| `SubmitApproval` | `ApprovalCommand` | 从报告人工审核中断恢复 |
| `ExportAcceptedReport` | 报告 ID、版本、目标位置 | 用户显式导出已接受报告 |

`ResumeWithData` 必须增加 `request_version`；`SubmitApproval` 不允许修改报告正文或结构化结果。

### 3.2 State 使用范围

Graph 只读写 `ProductResearchState` 已定义字段：

- `request`、`business_status`；
- `data_asset_refs`、`clean_dataset_refs`、`readiness_by_module`；
- `module_result_ids`、`gate_result_ids`、`decision_id`；
- `report_ids`、`current_report_id`、`approval_ids`；
- `evidence_ids`、`assumption_ids`、`warning_ids`、`error_ids`；
- `runtime`、`state_version`、`updated_at`。

大型数据、全量评论、Embedding、模型实例、文档正文和 Markdown 正文只通过引用访问。

### 3.3 Node 更新规则

1. Node 只返回自己拥有字段的增量更新，不在原 State 上原地修改；
2. 每次提交检查 `state_version`，成功后版本加 1；版本冲突进入系统错误路径；
3. `warning_ids/error_ids/evidence_ids/approval_ids/report_ids` 采用按 ID 去重的追加 reducer；
4. `readiness_by_module/module_result_ids` 按 `ModuleCode` 合并；并行分支写入不同键；重复写同一模块视为冲突；
5. 未选择模块不得出现在 `runtime.module_executions`、`readiness_by_module` 或 `module_result_ids`；
6. 被选择但 `blocked` 的模块可以有 readiness 和 execution 状态，但不得有 `module_result_id`；
7. 模块结果、门禁、决策和报告均为不可变版本；重算创建新 ID，旧产物标记 `superseded`；
8. Node 不直接拼装领域对象；只调用已定义 Tool/Service 并将返回引用写入 State；
9. 所有条件边只读取枚举、布尔值、错误代码或显式用户动作，不调用 LLM。

---

## 四、Node 目录与 State 读写

### 4.1 共享 Node

| Node ID | Node 名称 | 读取 State | 调用契约 | 写入 State | 顺序/并行约束 |
|---|---|---|---|---|---|
| N00 | `initialize_request` | `request`、`state_version` | TC-01 | `business_status`、`warning_ids/error_ids`、`runtime.status/current_stage/started_at`、版本时间 | START 后第一个，必须顺序执行 |
| N01 | `prepare_module_data` | `request`、数据来源命令、`data_asset_refs` | SC-02 | `data_asset_refs`、`clean_dataset_refs`、`readiness_by_module[module]`、问题/假设、数据/配置版本 | 专项调用一次；完整模式按 M03-M08 并行调用 |
| N02 | `route_readiness` | `request.run_mode/selected_module`、`readiness_by_module` | 无 | 只更新对应 `runtime.module_executions.status` 和 `current_stage` | N01 后；纯确定性路由 |
| N09M | `evaluate_module_gate` | 所选 `readiness/result/evidence/issues` | TC-15 `module_scope` | 追加 `gate_result_ids`、问题 | 专项专业结果后顺序执行 |
| N09F | `evaluate_full_gate` | M03-M08 readiness、已有模块结果、证据/问题 | TC-15 `full_decision_scope` | 追加 full gate ID、问题和缺口 | 完整专业分支汇合后执行 |
| N10 | `calculate_decision` | full gate、M03-M08 结果、配置版本 | TC-16 | `decision_id`、证据/问题 | 仅 full gate sufficient 时 |
| N11M | `build_module_report` | 请求、一个模块结果、module gate、证据/假设/问题 | SC-11 `module_report` | `report_ids/current_report_id`、`business_status=needs_review`、问题 | 专项 gate 允许报告后 |
| N11D | `build_decision_report` | 请求、M03-M08 结果、full gate、decision、证据/假设/问题 | SC-11 `decision_report` | 同上 | N10 后 |
| N11G | `build_gap_report` | 请求、readiness、已有结果、未通过 gate、问题 | SC-11 `gap_report` | 同上；`decision_id` 保持 `null` | 门禁不足时；不调用 N10 |
| N12W | `await_user_review` | 当前报告头、摘要、证据/限制、允许动作 | LangGraph `interrupt`，不调用 Tool | 提交强制 Checkpoint；运行状态保持可恢复 | 所有报告后强制进入 |
| N12A | `apply_user_action` | 当前报告、`SubmitApproval` 命令、业务状态 | TC-18 | `approval_ids`、报告审核状态引用、`business_status`、新情景/问题 | 仅从 N12W 显式恢复 |
| N12E | `export_report` | 已接受报告、匹配审批记录、导出命令 | TC-19 | 导出 receipt 引用/运行计数 | 只有用户提交导出命令时 |
| NXI | `input_required` | blocked readiness、错误和最小修复项 | 无 | `business_status=waiting_for_input`、`runtime.status=completed`、Checkpoint | 不生成长篇反馈；等待新版本恢复 |
| NXF | `handle_system_failure` | 系统错误、当前运行元数据 | 无 | `runtime.status=failed`、`error_ids/completed_at` | 仅系统/完整性错误；终止当前执行 |

### 4.2 专业分析 Node

| Node ID | Node 名称 | 读取 State/产物 | 调用契约 | 写入 State | 独立与依赖规则 |
|---|---|---|---|---|---|
| N03 | `run_market_benchmark` | M03 readiness、商品清洗数据、范围/售价情景 | TC-06 | `module_result_ids[M03]`、证据/问题/血缘、模块运行记录 | 可独立；不读评论/物流/合规/成本结果 |
| N04 | `run_review_analysis` | M04 readiness、评论清洗数据、模型配置 | SC-04 | `module_result_ids[M04]`、模型运行 ID、证据/问题/血缘 | 可独立；核心本地 ML；主题命名可选 |
| N05 | `run_compliance_analysis` | M05 readiness、政策数据、市场/品类/属性 | TC-11 | `module_result_ids[M05]`、证据/问题/血缘 | 可独立；证据不足不输出确定合规结论 |
| N06 | `run_logistics_analysis` | M06 readiness、候选规格、物流规则/费率 | TC-12 | `module_result_ids[M06]`、证据/问题/血缘 | 可独立；无规则时可输出几何值和 unknown |
| N07 | `run_unit_economics` | M07 readiness、M01 售价、M02 成本；可选 M03/M06 结果 | TC-13 | `module_result_ids[M07]`、证据/问题/血缘 | 专项直接运行；完整模式等待 M03/M06 到达终态后运行 |
| N08 | `run_inventory_analysis` | M08 readiness、真实/人工/Demo 库存输入、公式配置 | TC-14 | `module_result_ids[M08]`、证据/问题/血缘 | 可独立；P1 必需；Demo 强制 function_only |

### 4.3 Node 纯编排限制

- N00/N01/N03-N19 不实现 pandas、Embedding、聚类、检索、物流、成本、库存或评分算法；
- N02 只读取 `ReadinessStatus`，不得重新判断数据质量；
- N09M/N09F 不自行检查证据，必须消费 TC-15 结果；
- N11M/N11D/N11G 不直接调用 LLM，LLM 由 SC-11 内部按 TC-17 受限调用；
- N12W 只暂停并展示可审查数据，不自动选择动作；
- N12A 不解释用户意图，只接受 `ApprovalCommand` 明确枚举。

---

## 五、专项分析路径

### 5.1 START 到 END

```mermaid
flowchart TD
    S(["START"]) --> A["N00 initialize_request"]
    A --> B["N01 prepare_module_data<br/>仅所选模块"]
    B --> C["N02 route_readiness"]
    C -->|"ready / degraded"| D{"selected_module"}
    C -->|"blocked"| X["NXI input_required"]
    D -->|"M03"| M03["N03 market"]
    D -->|"M04"| M04["N04 reviews"]
    D -->|"M05"| M05["N05 compliance"]
    D -->|"M06"| M06["N06 logistics"]
    D -->|"M07"| M07["N07 unit economics"]
    D -->|"M08"| M08["N08 inventory"]
    M03 --> G["N09M module gate"]
    M04 --> G
    M05 --> G
    M06 --> G
    M07 --> G
    M08 --> G
    G -->|"sufficient / limited"| R["N11M module report"]
    G -->|"insufficient_evidence"| RG["N11G module gap report"]
    R --> W["N12W human review interrupt"]
    RG --> W
    W --> U["N12A apply user action"]
    U -->|"accept"| E1(["END accepted"])
    U -->|"reject"| E2(["END rejected"])
    U -->|"request changes/data"| X
    U -->|"create scenario"| E3(["END superseded<br/>new scenario starts separately"])
    X --> E4(["END waiting_for_input"])
```

### 5.2 专项路径规则

1. N00 只接受 `module_analysis + exactly one selected_module`；
2. N01 只创建所选模块的 readiness，不为其他五个模块创建空状态；
3. `degraded` 与 `ready` 走同一专业 Node，差异通过 `available_metrics/disabled_metrics` 传递；
4. `blocked` 不进入专业 Node、门禁或长报告，NXI 只返回结构化错误和最小修复项；
5. 专业 Node 写入一个且仅一个 `module_result_ids[selected_module]`；
6. N09M 的 `may_calculate_decision` 必须为 `false`；
7. `limited` 可生成带显著限制的专项报告；`insufficient_evidence` 只生成模块缺口报告；
8. N10 在专项 Graph 编译/运行路径中不可达；
9. N11M/N11G 不得读取或展示未运行模块结果；
10. 所有专项报告仍必须经过 N12W/N12A，接受只表示认可该模块报告。

### 5.3 专项修改与恢复

| 用户动作 | 当前执行结果 | 后续恢复方式 |
|---|---|---|
| 补充数据/字段映射 | `waiting_for_input` | 提交 `ResumeWithData`，增加 request_version，只重跑 N01、所选专业 Node、N09M 和报告 |
| 修改业务输入 | `changes_requested` | 依据 DataSchema 失效规则创建新请求版本，只重跑受影响专项模块 |
| 只修改报告措辞 | `changes_requested` | 保留模块结果和门禁，重新运行 SC-11 产生新 report_version，再次 N12W |
| 拒绝 | `rejected` | 当前情景终止，保留全部产物 |
| 新建情景 | 原报告 `superseded` | 新 scenario_id 从 N00 开始，不覆盖原情景 |

---

## 六、完整决策路径

### 6.1 START 到 END

```mermaid
flowchart TD
    S(["START"]) --> A["N00 initialize_request"]
    A --> P["N01 x 6<br/>M03-M08 module-specific data prep"]
    P --> Q["N02 route readiness per module"]
    Q -->|"ready/degraded"| B1["N03 market"]
    Q -->|"ready/degraded"| B2["N04 reviews"]
    Q -->|"ready/degraded"| B3["N05 compliance"]
    Q -->|"ready/degraded"| B4["N06 logistics"]
    Q -->|"ready/degraded"| B6["N08 inventory"]
    Q -->|"M07 ready/degraded"| WAIT["wait M03/M06 terminal"]
    B1 --> WAIT
    B4 --> WAIT
    WAIT --> B5["N07 unit economics"]
    B1 --> J["parallel join"]
    B2 --> J
    B3 --> J
    B4 --> J
    B5 --> J
    B6 --> J
    Q -->|"blocked module"| MISS["record missing result as null"]
    MISS --> J
    J --> G["N09F full gate<br/>keys cover M03-M08"]
    G -->|"sufficient"| D["N10 decision"]
    G -->|"limited / insufficient"| RG["N11G gap report<br/>insufficient_data"]
    D --> RD["N11D decision report"]
    RD --> W["N12W human review interrupt"]
    RG --> W
    W --> U["N12A apply user action"]
    U -->|"accept"| EA(["END accepted"])
    U -->|"reject"| ER(["END rejected"])
    U -->|"request changes/data"| EI(["END waiting_for_input"])
    U -->|"create scenario"| ES(["END superseded"])
```

### 6.2 并行分组

| 分组 | Node | 原因 |
|---|---|---|
| 数据准备并行组 | 六个 N01 调用，分别对应 M03-M08 | 校验配置与 readiness 独立；共享资产写入依靠内容哈希幂等 |
| 第一分析并行组 | N03、N04、N05、N06、N08 | 相互没有强制业务依赖，写入不同 module key |
| 延迟分支 | N07 | 等待 N03/N06 到达 completed/blocked/failed 终态，以便可选使用市场基准与物流费用 |
| 汇合点 | N09F | 等待所有被调度分支达到终态；blocked/failed 分支以 `null` 结果和问题进入门禁 |

N07 的等待不是强依赖：

- N03 完成时，可用其市场价格基准校验或增强价格情景；否则只使用 M01 用户声明售价；
- N06 完成时，优先使用其物流费用；否则使用经 M02 校验的人工物流成本；
- 若 M07 自身 readiness 为 `blocked`，N07 不运行，完整门禁记录 M07 缺口；
- N03/M06 的失败不得让 N07 无限等待，它们到达终态即释放 N07。

### 6.3 完整路径不变量

1. `readiness_by_module` 的键覆盖 M03-M08；
2. `module_result_ids` 只包含实际成功产生结果的模块；
3. N09F 输入 `evaluated_module_result_ids` 的键覆盖 M03-M08，blocked/failed 模块值为 `null`；
4. M08 不得被静默跳过；其 readiness、result 或缺口必须进入 N09F；
5. 任何必需结果/证据不足时，N09F 不得返回 `may_calculate_decision=true`；
6. N10 只在 sufficient 时创建 `DecisionResult`；否则 `decision_id=null`；
7. N11D 必须覆盖 M03-M08 和完整决策；否则使用 N11G；
8. 标准 Demo 可以在明确 Demo claim_scope 中验证完整功能，但报告必须保留 `function_only`/不可用于真实业务的限制；
9. N12W 是完整报告和完整缺口报告的必经节点；
10. 报告接受不触发自动上架、调价、采购或库存写回。

---

## 七、条件边定义

| Edge ID | 来源 | 读取字段 | 条件 | 目标 |
|---|---|---|---|---|
| E-00 | N00 | TC-01 阻断性业务校验问题 | 请求可修复但当前不可运行 | NXI |
| E-01 | N00 | `request.run_mode` | `module_analysis` | 专项 N01 |
| E-02 | N00 | `request.run_mode` | `full_decision` | M03-M08 并行 N01 |
| E-03 | N01/N02 | `readiness.status` | `ready` | 对应专业 Node |
| E-04 | N01/N02 | `readiness.status` | `degraded` | 对应专业 Node，并保留限制 |
| E-05 | N01/N02 | `readiness.status` | `blocked` 且专项 | NXI |
| E-06 | N01/N02 | `readiness.status` | `blocked` 且完整 | 记录该模块 null，继续其他分支 |
| E-07 | 专项专业 Node | `runtime.module_executions.status` | `completed` | N09M |
| E-08 | N09M | `evidence_status` | `sufficient/limited` 且 `may_generate_report=true` | N11M |
| E-09 | N09M | `evidence_status` | `insufficient_evidence` | N11G |
| E-10 | 完整并行组 | 所有 M03-M08 执行终态 | completed/blocked/failed/skipped 已齐 | N09F |
| E-11 | N09F | `evidence_status/may_calculate_decision` | `sufficient + true` | N10 |
| E-12 | N09F | 同上 | 非 sufficient 或 false | N11G |
| E-13 | N10 | `decision_id` | 有效且哈希/版本一致 | N11D |
| E-14 | N11M/N11D/N11G | `current_report.review_status` | 必须为 `needs_review` | N12W |
| E-15 | N12W/N12A | `ApprovalCommand.action` | `accept` 且 explicit confirmation | END accepted |
| E-16 | N12W/N12A | 同上 | `reject` | END rejected |
| E-17 | N12W/N12A | 同上 | `request_changes/request_data` | END waiting_for_input |
| E-18 | N12W/N12A | 同上 | `create_scenario` | END superseded；新情景另行启动 |
| E-19 | 已接受状态 | 用户导出命令 | 报告/审批版本匹配 | N12E |
| E-20 | 任一 Node | 系统错误类别 | 完整性、版本、持久化或未处理异常 | NXF |

所有边均为本地枚举/布尔/错误代码判断。不得让 LLM 返回下一 Node 名称、布尔路由或数据就绪状态。

---

## 八、数据不足与输入恢复路径

### 8.1 三态处理

| 状态 | 专项模式 | 完整模式 | 用户反馈 |
|---|---|---|---|
| `ready` | 运行所选模块 | 运行对应模块 | 正常显示数据状态 |
| `degraded` | 自动运行可用指标 | 自动运行对应模块 | 只在结构化结果/报告显示禁用指标、警告和适用范围，不额外询问是否继续 |
| `blocked` | 不运行专业模块，进入 NXI | 只跳过受影响模块；其他模块继续，N09F 形成缺口 | 返回错误代码、字段路径和最小修复项，不生成长篇自然语言反馈 |

### 8.2 典型输入不足

| 情况 | M02/模块行为 | Graph 行为 |
|---|---|---|
| 字段名无法固定映射 | `FIELD_MAPPING_REQUIRED + blocked`，LLM 调用 0 | NXI；等待用户提交显式 `field_mapping` 后新版本恢复 |
| 评论缺 product_id/market | M04 `degraded`，关联覆盖率为 0，禁止商品/市场外推 | 继续 N04；专项可生成数据集范围报告；完整门禁记录限制 |
| 政策资料缺失/过期 | M05 证据不足、`risk_level=unknown`、人工复核 | 专项生成缺口；完整门禁通常不允许积极决策 |
| 物流规则/费率缺失 | M06 可计算基础几何值，渠道/费用 unknown | 继续 N06；N07 仅使用经校验人工物流成本（若有） |
| 必需成本/汇率未知 | M07 输出已知成本下界，利润 unknown | 专项受限报告；完整门禁记录盈利证据不足 |
| M08 只有标准 Demo | 完成公式计算并标记 `function_only` | Demo claim_scope 可验证流程；真实任务不得据此形成真实库存声明 |
| 某完整分支 blocked | 不创建该模块结果 | 其他分支继续；N09F map 中该模块值为 `null`；生成 GapReport |

### 8.3 NXI `input_required` 输出

NXI 只持久化并向用户呈现：

- `task_id/scenario_id/request_version`；
- 受影响 `ModuleCode`；
- `IssueRecord.code/field_path/message/remediation`；
- `disabled_metrics`；
- 需要补充的字段、来源、许可、映射或文件；
- 恢复必须提交的新 request_version。

NXI 不调用 LLM、不循环追问、不轮询用户。用户不补数时当前执行以 `waiting_for_input` 正常结束；补数后通过新命令恢复。

---

## 九、Tool/Service 失败路径

### 9.1 失败分类

| 类别 | 示例 | 专项模式 | 完整模式 |
|---|---|---|---|
| 业务可预期不足 | `INSUFFICIENT_EVIDENCE`、unknown 值、无匹配文档 | 进入模块门禁或缺口报告 | 分支形成受限结果或 `null`，完整门禁统一处理 |
| 数据阻断 | `FIELD_MAPPING_REQUIRED`、许可/隐私阻断、核心字段缺失 | NXI waiting_for_input | 仅该模块 blocked；其他分支继续 |
| 模块局部运行失败 | `LOCAL_MODEL_FAILURE`、局部索引不可用且无法回退 | 当前执行失败并保存问题；不生成伪报告 | 该模块标记 failed、结果为 `null`；其他模块继续，N09F 输出缺口 |
| 可选语义失败 | `LLM_UNAVAILABLE`、主题命名/报告语言失败 | 确定性回退并继续 | 确定性回退并继续 |
| 全局完整性/版本失败 | `VERSION_MISMATCH`、`RESULT_INTEGRITY_ERROR`、Checkpoint 写失败 | NXF 终止 | NXF 终止，不信任部分结果进入决策 |
| 审批/导出命令失败 | 版本冲突、未显式确认、哈希不一致 | 保持 needs_review/accepted 原状态 | 同左；不回滚已存在分析结果 |

### 9.2 Node 失败处理步骤

1. Node 捕获 `docs/ToolContracts.md` 定义的结构化业务结果与系统异常；
2. 业务不足写入 `IssueRecord`，按本节路由，不转换为未处理异常；
3. 模块局部失败写 `runtime.module_executions[module].status=failed` 和 `failure_issue_id`；
4. 完整模式的并行分支失败必须到达 join 终态，避免其他分支永久等待；
5. 全局完整性失败写 NXF Checkpoint，禁止继续 N09/N10/N11；
6. 重试遵守对应 Tool 策略，Node 不自行循环重试、不改参数、不切模型；
7. 恢复前检查内容哈希和产物是否已存在，避免重复副作用。

### 9.3 请求校验失败

TC-01 返回的业务字段错误不是系统失败：N00 将 `business_status` 置为 `waiting_for_input` 并路由 NXI。只有 TC-01 程序异常、状态版本错误或结果完整性错误进入 NXF。

---

## 十、LLM 失败与降级路径

MVP 只有两个可能的 LLM 使用点：

| 调用点 | 契约 | 失败回退 | 对 Graph 路由的影响 |
|---|---|---|---|
| 评论主题命名 | TC-10，由 SC-04 可选调用 | 使用稳定 `topic_id + keywords`，保留全部统计和模型质量 | 无；N04 仍可完成 |
| 报告语言与策略表达 | TC-17，由 SC-11 可选调用 | 使用确定性 Markdown 模板和结构化字段 | 无；N11 仍生成 needs_review 报告 |

LLM 失败处理不创建独立重试 Node：

- Service 内记录 `LLM_UNAVAILABLE` 警告和实际 token/调用数；
- 不改变 `ReadinessStatus`、`EvidenceStatus`、分数、推荐状态或审批状态；
- 不自动更换模型或扩大上下文；
- 不阻塞 TC-15、TC-16、TC-18 或 TC-19；
- 如果确定性模板本身因系统错误无法生成，按报告系统失败进入 NXF，而不是归因于 LLM。

---

## 十一、人工审核与恢复

### 11.1 N12W 强制 interrupt

N12W 在报告产物和 Checkpoint 成功后调用 LangGraph 人工中断。中断载荷只包含可审查小对象：

| 内容 | 来源 |
|---|---|
| 报告 ID、版本、类型、标题、内容引用和哈希 | `ReportHeader` |
| 任务模式、模块、claim_scope | `AnalysisRequest/ReportHeader` |
| readiness、门禁、推荐状态（若完整） | 结构化结果 |
| 来源、证据、假设、警告、禁止结论 | ID 与摘要 |
| 允许动作 | `accept/request_changes/request_data/reject/create_scenario` |

中断不设置自动批准、默认动作或超时回退。等待时 `business_status=needs_review`，`runtime.status` 保持可恢复的执行状态。

### 11.2 恢复校验

Application Service 收到 `SubmitApproval` 后，以同一 `task_id/scenario_id` 和 Checkpoint 恢复到 N12A：

1. 核对用户身份；
2. 核对 report_id/report_version/content_hash 仍为当前版本；
3. 核对 action 枚举和条件字段；
4. 调用 TC-18 追加 `ApprovalRecord`；
5. 根据结果状态终止或等待新输入；
6. `accept` 只改变审核/业务状态，不自动调用任何商业执行能力；
7. 用户另行提交 `ExportAcceptedReport` 时才调用 N12E。

### 11.3 用户动作后的最小重算

| 动作/变更 | 失效范围 | 恢复入口 |
|---|---|---|
| 报告措辞修改 | 当前报告版本 | N11M/N11D/N11G，随后重新 N12W |
| 售价/成本/费率/汇率/物流费用 | M07、相关门禁、M10、报告 | 新 request_version；从受影响 N01/N07 开始 |
| 重量/尺寸/特殊属性 | M06，可能 M05/M07，完整门禁/M10/报告 | 新 request_version；从受影响数据准备开始 |
| 商品/评论/政策/物流/库存数据变化 | 对应专业模块、门禁、决策/报告 | 新 request_version；只重跑对应分支 |
| 目标市场/品类变化 | 新情景，M03-M08 全部 | 新 scenario_id，从 N00 开始 |

依赖映射来自 `docs/DataSchema.md`，Graph 只应用固定失效表，不调用 LLM 推断影响范围。

---

## 十二、Checkpoint 设计

### 12.1 是否需要

需要，且属于 MVP 强制能力。原因：

- N12W 必须跨用户等待时间暂停并恢复；
- 评论本地模型和多模块分析成本较高，不应因审批等待重复执行；
- 完整模式有并行分支，需要安全汇合和失败恢复；
- 补数/修改必须保留原版本与血缘；
- 审批和导出具有不可变副作用，需要幂等状态证明。

### 12.2 Checkpoint 时点

| Checkpoint | 时点 | 必须保存的 State | 恢复目的 |
|---|---|---|---|
| CP-00 | N00 成功后 | 请求、版本、业务/运行状态 | 避免重复创建任务 |
| CP-01 | 各 N01 完成后 | 数据/清洗引用、readiness、问题、配置版本 | 从数据准备后恢复，不重复解析 |
| CP-02 | 每个专业分支完成/失败后 | module execution、结果 ID/问题、模型运行 ID | 支持并行分支独立恢复 |
| CP-03 | N09/N10 后 | 门禁、decision、证据和版本 | 避免审批前重复评分 |
| CP-04 | N11 报告写入后、N12W interrupt 前 | 报告 ID/版本/哈希、needs_review、全部引用 | 强制人工审核恢复点 |
| CP-05 | N12A 后 | ApprovalRecord、报告/业务状态、新情景 ID | 防止重复审批 |
| CP-06 | N12E 后 | ExportReceipt 和完成时间 | 防止重复/不一致导出 |
| CP-I | NXI/NXF 前 | 问题、终态、所有已完成产物引用 | 补数或故障审计 |

### 12.3 Checkpoint 键与一致性

- Graph thread/key：`task_id + scenario_id`；
- 并发控制：`state_version`；
- 业务输入版本：`request_version`；
- 产物一致性：数据、结果和报告 `content_hash/result_hash`；
- Checkpoint 只保存序列化小对象和引用，不保存外部连接、模型或大型数据；
- Checkpoint 存储技术在实现阶段选择，但必须支持持久化、版本冲突检测和 interrupt 恢复；
- CP-04/CP-05 写入失败时不得展示“已等待审核”或“已接受”。

---

## 十三、调用预算

### 13.1 计数口径

- `graph_contract_calls`：Node 对 Tool/Service 的顶层调用数；Service 内部叶子 Tool 记录在 `runtime.operation_counts`，不重复计入 Graph 顶层预算；
- `llm_calls_total`：实际 TC-10/TC-17 Provider 调用数；本地 Embedding/聚类不计入 LLM；
- `local_ml_runs`：产生 `LocalMLRunMetadata` 的本地模型运行数；
- `external_api_calls`：除可选 LLM Provider 外的事实/业务 API 调用；MVP 必须为 0；
- 预算按一个 `run_id` 计算。用户修改数据形成新 request_version 时创建新的执行 run；审批中断恢复仍属于原 run。

### 13.2 最大调用次数

| 运行类型 | Graph 顶层 Tool/Service 最大调用 | LLM 最大调用 | 本地 ML 最大运行 | 外部事实 API |
|---|---:|---:|---:|---:|
| 非评论专项 | 7 | 1（仅报告） | 0 | 0 |
| 评论专项 | 7 | 2（主题命名 1、报告 1） | 3（可选语言/质量 1、Embedding 1、聚类 1） | 0 |
| 完整决策 sufficient | 18 | 2 | 3 | 0 |
| 完整决策缺口 | 17（跳过 TC-16） | 2 | 3 | 0 |

顶层调用计算示例：

- 专项最大 7：TC-01、SC-02、一个专业 Tool/Service、TC-15、SC-11、TC-18、TC-19；
- 完整最大 18：TC-01（1）+ 六个 SC-02（6）+ 六个专业能力（6）+ TC-15（1）+ TC-16（1）+ SC-11（1）+ TC-18（1）+ TC-19（1）。

约束：

1. TC-10/TC-17 不做开放式重试，故每个位置最多调用 1 次；
2. 用户未请求语义命名或 LLM 不可用时，实际 LLM 调用可以为 0；
3. M02、数值模块、门禁、评分、审批的 LLM 调用必须恒为 0；
4. 超过预算不允许继续隐式调用，写入 `RUNTIME_BUDGET_EXCEEDED` 并使用可用的确定性回退；无法回退时进入 NXF；
5. P2 Adapter 不计入 MVP 预算，因为当前不得真实调用。

---

## 十四、终止条件

| 终止状态 | 触发条件 | 是否有报告 | 是否允许导出 |
|---|---|---:|---:|
| `accepted` | 用户对当前报告版本显式 accept | 是 | 只有另行导出命令时允许 |
| `rejected` | 用户显式 reject 并记录原因 | 是 | 否 |
| `waiting_for_input` | 请求/M02 blocked，或用户 request_data/request_changes | 可能无；已有报告则保留 | 否 |
| `superseded` | 用户创建新情景或新版本替代当前报告 | 原报告保留 | 仅已接受的旧版本按其审批状态处理 |
| `failed` | 全局完整性、版本、持久化或不可恢复系统错误 | 不保证 | 否 |

以下不是合法终止：

- 报告已经生成但尚未经过 N12W/N12A；
- `degraded` 被误当成失败；
- 完整模式只完成部分模块却静默输出 `DecisionReport`；
- LLM 不可用但确定性报告仍可生成；
- 用户没有显式 accept 却标记 `accepted`；
- 导出文件已写入但没有匹配的已接受报告和审批记录。

运行完成时写 `runtime.completed_at`；N12W 等待期间保持可恢复运行状态，不写已完成时间。

---

## 十五、可观测性与审计

### 15.1 每个 Node 记录

| 字段 | 内容 |
|---|---|
| `task_id/scenario_id/request_version/run_id` | 任务和版本关联 |
| `node_id/current_stage` | 业务阶段，不记录敏感输入正文 |
| `started_at/completed_at/duration_ms` | 执行时间 |
| `contract_name/config_version` | 调用契约和规则版本 |
| `input_hashes/output_ids/output_hashes` | 可复现血缘 |
| `readiness/evidence/execution status` | 结构化状态 |
| `issue_ids` | 警告和错误引用 |
| `llm_calls/local_ml_run_ids/operation_counts` | 成本与模型可追溯性 |

### 15.2 禁止记录

- API/LLM 密钥、授权 Token、数据库连接；
- 用户名等未完成隐私处理的原始字段；
- 全量评论、Embedding 或政策全文；
- LLM 完整提示中不必要的原始数据；
- 未脱敏的供应商内部成本资料正文。

### 15.3 审计事件

以下事件必须不可变记录：数据/规则/模型版本变化、门禁结果、否决命中、报告版本、人工中断创建、用户审批动作、导出哈希和失败恢复。

---

## 十六、安全与权限边界

1. Application Service 必须验证用户只能恢复和审批自己有权访问的 `task_id/scenario_id`；
2. Checkpoint 与 Artifact 引用必须进行任务级访问控制；
3. M13/M14 未授权时不得由 Graph 创建真实调用 Node；
4. 数据许可为 unknown/blocked 时，正式业务 Graph 不得绕过 M02；隔离 POC 必须有受限 claim_scope；
5. LLM 只接收最小化结构化摘要和必要代表片段，不接收凭证或全量敏感数据；
6. 人工审批命令必须包含 actor_id、报告 ID/版本和显式确认；
7. 报告导出前重新校验 content_hash，防止审批后正文被替换；
8. Graph 不包含自动上架、调价、采购、库存写回或企业系统写操作。

---

## 十七、架构验证场景

### 17.1 最窄有效场景

| 场景 | 输入/故障 | 预期路径 | 可观察结果 |
|---|---|---|---|
| A 评论专项降级 | 当前评论数据缺 product_id/market，但评论文本可用 | N00→N01(degraded)→N04→N09M(limited)→N11M→N12W | 数据集范围报告；无综合分；M02 LLM=0 |
| B 字段映射阻断 | 评论列名无法固定映射 | N00→N01(blocked)→NXI | `FIELD_MAPPING_REQUIRED`；不调用 LLM；无专业结果 |
| C 非评论专项 | 固定物流样例 | N00→N01→N06→N09M→N11M→N12W | 仅物流专项结果；其他模块不存在 |
| D M08 标准 Demo | 标准库存输入 | N00→N01→N08→N09M→N11M→N12W | 公式精确；`function_only`；无真实业务建议 |
| E 完整 Demo sufficient | M03-M08 均有明确 Demo/情景数据和门禁配置 | 并行分析→N09F→N10→N11D→N12W | 五种状态之一；报告明确 Demo claim_scope |
| F 完整分支 blocked | M05 无政策数据，其他分支可运行 | 其他分支继续→N09F(non-sufficient)→N11G→N12W | M05 结果 null；无 DecisionResult/总分；insufficient_data |
| G 本地模型失败 | M04 Embedding 无法加载 | 专项进入失败终态；完整模式该分支 failed 后汇合 | 不换模型、不伪造主题；完整生成缺口 |
| H LLM 全部不可用 | TC-10/17 均失败 | 分析路径不变 | topic_id/关键词和确定性 Markdown；数值不变 |
| I 审批暂停恢复 | 报告生成后用户稍后 accept | N11→CP-04→N12W interrupt→N12A | 无重新分析；显式 ApprovalRecord；accepted |
| J 审批版本冲突 | 用户审批旧 report_version | N12A 拒绝命令 | 保持当前 needs_review；无 accept 记录 |
| K 未审批导出 | 直接请求导出草稿 | N12E/TC-19 拒绝 | `APPROVAL_REQUIRED`；不创建导出文件 |

### 17.2 必须验证的架构性质

- Reachability：专项路径无法到达 N10；
- Pruning：未选择模块 Node 不被调度，State 不含其空键；
- Isolation：完整模式单分支 blocked/failed 不阻止其他独立分支完成；
- Join safety：所有被调度分支有 completed/blocked/failed 终态，N07/N09F 不无限等待；
- Determinism：相同输入/配置得到相同 readiness、数值、门禁、评分和路由；
- Degradation：LLM 失败不改变决策，degraded 不触发额外用户对话；
- Persistence：CP-04 恢复后不重复本地 ML、评分或报告版本；
- Approval safety：只有显式 accept 改变状态，导出只消费匹配版本；
- Budget：最大调用次数不超出第十三节；
- Data minimization：Checkpoint 中没有大型数据、模型实例或密钥。

---

## 十八、与上游契约的一致性修正

为满足“blocked 模块不创建空结果”与“完整门禁必须检查 M03-M08”两个同时成立的规则，`docs/DataSchema.md` 中 `EvidenceGateResult.evaluated_module_result_ids` 同步调整为：

`Map[ModuleCode, Optional[UUID]]`

- 专项门禁：只包含所选模块，值必须为实际结果 ID；
- 完整门禁：键覆盖 M03-M08；blocked/failed/未产出模块的值为 `null`，同时写入 `missing_requirements`；
- `module_result_ids` 仍只保存真实结果，不创建空对象或伪完成节点。

该调整不改变模块范围、决策状态或 Tool 职责，只消除缺数路径中的 Schema 冲突。

---

## 十九、待配置但不阻塞架构冻结的事项

1. Checkpoint Store 和 Artifact Store 的具体实现；
2. 各本地/LLM 调用的毫秒级超时和全任务时限；
3. 并行执行器的最大工作数和硬件资源限制；
4. TC-10/TC-17 的具体 Provider、模型和 token 上限；
5. 门禁、评分、物流、成本和库存配置的最终业务数值；
6. 最终市场进入批准人的业务角色和任务访问权限模型；
7. 报告措辞修改是否在 MVP UI 中单独支持，或统一走新报告版本；
8. 长期 Checkpoint、原始数据、模型产物和审批记录的保留周期。

这些选择不得改变：M02 LLM=0、数据三态路由、M03-M08 解耦、M10 完整模式限定、M08 P1、报告强制审批和禁止自动商业执行。

---

## 二十、本步骤完成标准

- 已给出 START 到 END 的专项与完整决策主流程；
- 已说明必须顺序执行和可并行执行的 Node；
- 已为每个 Node 定义 State 读取、写入和调用的 Tool/Service；
- 已冻结所有条件边的本地确定性判断；
- 已定义 ready/degraded/blocked、证据不足和输入恢复路径；
- 已定义 Tool 局部失败、全局失败和幂等恢复路径；
- 已定义两个可选 LLM 调用点及其确定性降级；
- 已实现报告后强制、可暂停、可恢复的人工审核架构；
- 已定义 LLM、本地 ML、Graph 顶层 Tool/Service 和外部 API 最大调用预算；
- 已定义终止条件和非法终止状态；
- 已确认 Checkpoint 为 MVP 必需，并定义保存时点与小 State 边界；
- 已确保专项模式不可到达机会评分，未选择模块不创建空结果；
- 已确保 M08 在完整模式中必经门禁且标准 Demo 不外推真实业务；
- 已保持单 Agent/单 Graph，不引入无业务必要的 Multi-Agent；
- 本文件经人工审查后，Work Step 7 可据此生成 `docs/Evaluation.md`、`docs/AcceptanceCriteria.md` 和 `docs/Limitations.md`。
