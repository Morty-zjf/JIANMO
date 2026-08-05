# Cross-border Product Intelligence Agent 领域模型与数据契约

## 文档信息

| 项目 | 内容 |
|---|---|
| 对应阶段 | Work Step 4：设计领域模型和数据契约 |
| 输入材料 | `docs/DesignReview.md`、`docs/V0ProjectBaseline.md`、`docs/BusinessWorkflow.md`、`docs/DataSourcePlan.md`、`docs/ModulePlan.md` |
| 固定输出 | `docs/DataSchema.md` |
| 设计目标 | 冻结业务对象、字段语义、校验边界、持久化边界和跨模块数据契约 |
| 不包含 | Tool/Service 实现、Node、条件边、Graph、API、数据库表和代码目录 |
| 状态 | 待人工审查 |

## 一、已冻结的契约原则

1. 系统只支持 `module_analysis`（单模块专项分析）和 `full_decision`（完整决策）两种 MVP 运行模式；
2. M03-M08 均有独立输入、输出和模块级证据状态，单模块结果不得伪装成完整决策；
3. M02 只使用本地 Python 完成数据校验、清洗、类型转换和路由，固定输出 `ready`、`degraded`、`blocked`；
4. `degraded` 自动继续运行可用指标，限制写入结构化结果和报告；`blocked` 只停止受影响模块；
5. Embedding、聚类、分类等使用本地机器学习模型，结果必须携带可复现元数据；
6. LLM 不进入原始数据、清洗后数据、数值结果、质量判断、评分或路由契约；
7. 未知、缺失、不适用和数值 `0` 的语义严格区分，未知值不得用 `0` 代替；
8. M08 库存基础结果属于 P1/MVP 强制契约，必须区分真实数据、人工情景和标准 Demo；
9. 完整建议状态只允许 `enter`、`pilot`、`hold`、`reject`、`insufficient_data`；
10. 所有报告生成后初始状态均为 `needs_review`，只有用户显式审批才能进入 `accepted`。

---

## 二、类型约定与固定枚举

### 2.1 类型记法

| 记法 | 含义与约束 |
|---|---|
| `UUID` | 系统生成的稳定唯一标识；不得用可变业务名称代替 |
| `String` | UTF-8 字符串；进入契约前去除首尾无意义空白 |
| `Decimal` | 十进制定点数；价格、成本、费率和重量计算不得使用二进制浮点作为持久化真值 |
| `Integer` | 整数；计数不得小于 0 |
| `Boolean` | `true/false`；未知状态不得用 `false` 代替 |
| `DateTime` | 带时区的 ISO 8601 时间 |
| `Date` | ISO 8601 日期 |
| `Enum` | 只能取本文件冻结的值 |
| `List[T]` | 同类型有序集合；无元素使用空列表，不使用 `null` |
| `Map[K,V]` | 键值映射；键类型和业务含义必须在配置或字段说明中可追溯 |
| `Any` | 只允许用于保真原始载荷或版本化参数；不得直接进入业务计算或最终结论 |
| `Ref[T]` | 指向已持久化对象的稳定引用，不把大型对象内联到 State |
| `Optional[T]` | 可以为 `null`，但必须遵守对应字段的缺失处理规则 |

### 2.2 值状态与来源

任何允许未知的数值都使用 `TypedValue[T]`，避免把“未知”写成 `0`。

#### `TypedValue[T]`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `value` | `Optional[T]` | 是 | 原始数据/用户/计算 | `status=known` 时必须有值；其他状态必须为 `null` | 不补默认值 | 是，若属于任务上下文或结果 |
| `status` | `ValueStatus` | 是 | 本地 Python | 值的可用语义 | 缺失即校验失败 | 是 |
| `origin` | `ValueOrigin` | 是 | 数据来源登记/计算过程 | 区分观测、声明、计算、估算和 Demo | 缺失即不得进入正式结论 | 是 |
| `source_ref` | `Optional[UUID]` | 条件必填 | 来源资产/假设/结果 | `observed`、`user_declared`、`estimated` 时必须可追溯 | 标记 `degraded` 或 `blocked` | 是 |
| `as_of` | `Optional[DateTime]` | 条件必填 | 来源时间 | 费率、价格、规则和时序值必须有时点 | 标记时效风险 | 是 |

#### `MoneyValue`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `amount` | `Optional[Decimal]` | 是 | 原始数据/用户/计算 | `status=known` 时必须存在；允许真实的 `0` | 未知不得填 `0` | 是 |
| `currency` | `Optional[String]` | 条件必填 | 数据/任务范围 | ISO 4217 代码；有金额时必填 | 金额不可参与跨币种计算 | 是 |
| `status` | `ValueStatus` | 是 | 本地 Python | 同 `TypedValue` | 缺失即失败 | 是 |
| `origin` | `ValueOrigin` | 是 | 来源登记 | 金额来源 | 缺失即不得形成正式利润结论 | 是 |
| `source_ref` | `Optional[UUID]` | 条件必填 | 来源资产/假设/结果 | 指向报价、费率、用户假设或计算结果 | 标记限制 | 是 |
| `as_of` | `Optional[DateTime]` | 条件必填 | 来源时间 | 汇率、报价和费率必须记录时点 | 标记过期或不可计算 | 是 |

### 2.3 固定枚举

| 枚举 | 允许值 | 规则 |
|---|---|---|
| `RunMode` | `module_analysis`, `full_decision` | MVP 不支持任意多模块组合模式 |
| `ModuleCode` | `M03`, `M04`, `M05`, `M06`, `M07`, `M08` | M01/M02/M09-M12 是共享流程能力，不作为专项专业模块值 |
| `DataAvailability` | `available`, `partially_available`, `planned`, `unavailable`, `requires_authorization`, `requires_manual_input` | 描述当前数据资产状态，不代表模块运行状态 |
| `ReadinessStatus` | `ready`, `degraded`, `blocked` | M02 固定输出，不得扩充同义状态 |
| `EvidenceStatus` | `sufficient`, `limited`, `insufficient_evidence` | `limited` 可支持受限专项报告；完整决策只有 `sufficient` 才可进入评分 |
| `GateScope` | `module_scope`, `full_decision_scope` | 模块门禁和完整决策门禁不得混用 |
| `RecommendationStatus` | `enter`, `pilot`, `hold`, `reject`, `insufficient_data` | 仅完整决策存在；阈值不在本步骤虚构 |
| `ValueStatus` | `known`, `unknown`, `not_available`, `not_applicable` | `unknown` 与 `known + value=0` 不等价 |
| `ValueOrigin` | `observed`, `user_declared`, `calculated`, `estimated`, `standard_demo` | `standard_demo` 不得支持真实业务有效性声明 |
| `DataBasis` | `real_observation`, `manual_scenario`, `standard_demo` | 用于库存、成本等结果的业务适用范围 |
| `ReportType` | `module_report`, `decision_report`, `gap_report` | `gap_report` 只描述证据缺口，不伪装为完整决策 |
| `ReportReviewStatus` | `needs_review`, `accepted`, `changes_requested`, `data_requested`, `rejected`, `superseded` | 初始值只能是 `needs_review` |
| `BusinessStatus` | `draft`, `waiting_for_input`, `analyzable`, `analyzed`, `needs_review`, `accepted`, `rejected`, `superseded` | 描述用户可见业务闭环，不与执行状态或数据就绪状态混用 |
| `ApprovalAction` | `accept`, `request_changes`, `request_data`, `reject`, `create_scenario` | 只有 `accept` 可产生 `accepted` |
| `IssueSeverity` | `info`, `warning`, `error`, `blocking` | `blocking` 必须关联 `blocked` 或门禁失败原因 |
| `RiskLevel` | `unknown`, `low`, `medium`, `high`, `prohibited` | 合规证据不足时不得自动降低为 `low` |
| `ExecutionStatus` | `pending`, `running`, `completed`, `failed`, `cancelled`, `skipped` | 与数据就绪三态分开记录 |

---

## 三、领域对象关系

```mermaid
flowchart LR
    A["AnalysisRequest"] --> B["AnalysisScope"]
    A --> C["DataAssetRef"]
    C --> D["RawDataRecord"]
    D --> E["CleanDatasetRef"]
    E --> F["DataReadinessResult"]
    F --> G["M03-M08 ModuleInput"]
    G --> H["ModuleResult"]
    H --> I["EvidenceItem"]
    H --> J["EvidenceGateResult"]
    J --> K["DecisionResult (full only)"]
    I --> L["ModuleReport / DecisionReport / GapReport"]
    K --> L
    L --> M["ApprovalRecord"]
```

关系约束：

- 一个任务只有一个当前 `AnalysisRequest` 版本，但可以通过 `parent_scenario_id` 派生新情景；
- 专项模式只有一个 `selected_module`，完整模式隐含运行 M03-M08；
- 每个模块使用自己的 `DataReadinessResult`，其他模块 `blocked` 不得连带阻断专项任务；
- 模块结果、证据、报告和审批都必须引用同一 `task_id`、`scenario_id` 和输入版本；
- 报告内容可单独存储，State 只保存引用、摘要、哈希和审核状态。

---

## 四、用户请求与运行范围模型

### 4.1 `AnalysisRequest`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `task_id` | `UUID` | 是 | 系统 | 任务稳定标识 | 不得创建任务 | 是 |
| `scenario_id` | `UUID` | 是 | 系统 | 当前分析情景标识 | 不得运行 | 是 |
| `parent_scenario_id` | `Optional[UUID]` | 否 | 系统 | 修改市场或核心方案时指向父情景 | 新任务为 `null` | 是 |
| `request_version` | `Integer` | 是 | 系统 | 同一情景内单调递增，从 1 开始 | 不得覆盖旧版本 | 是 |
| `run_mode` | `RunMode` | 是 | 用户 | 专项或完整决策 | 缺失即阻断 | 是 |
| `selected_module` | `Optional[ModuleCode]` | 条件必填 | 用户 | 专项模式必须且只能选择一个；完整模式必须为 `null` | 模式不一致即阻断 | 是 |
| `objective` | `String` | 是 | 用户 | 本次希望回答的业务问题 | 缺失即阻断 | 是 |
| `scope` | `AnalysisScope` | 是 | 用户/数据集说明 | 市场、品类、时间和声明范围 | 按模块最低要求判断 | 是 |
| `candidate_product` | `Optional[CandidateProduct]` | 条件必填 | 用户/供应商 | 完整决策、物流、单位经济性和库存所需候选品上下文 | 对无关专项不强制；目标模块需要时阻断或降级 | 是 |
| `price_scenarios` | `List[PriceScenario]` | 条件必填 | 用户/M03 | M07 或完整决策的售价情景 | M07 无任何售价情景则阻断 | 是 |
| `report_audience` | `Optional[String]` | 否 | 用户 | 报告受众，不改变事实与数值 | 使用中性默认受众 | 是 |
| `requested_by` | `String` | 是 | 用户身份/会话 | 发起人标识 | 不得进入审批流程 | 是 |
| `requested_at` | `DateTime` | 是 | 系统 | 请求创建时间 | 系统补充 | 是 |

### 4.2 `AnalysisScope`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `target_market` | `Optional[String]` | 条件必填 | 用户/数据说明 | 市场代码；完整模式必填 | 专项可限定为“数据集范围”；完整模式阻断 | 是 |
| `category` | `Optional[String]` | 条件必填 | 用户 | 目标品类；完整模式和合规模块必填 | 对目标模块阻断或降级 | 是 |
| `keyword` | `Optional[String]` | 否 | 用户 | 产品关键词或搜索范围 | 不自动猜测 | 是 |
| `dataset_scope` | `Optional[String]` | 条件必填 | 数据提供者 | 无市场/商品关联时说明数据集适用范围 | 评论 POC 缺失时标记限制 | 是 |
| `period_start` | `Optional[DateTime]` | 否 | 用户/数据 | 分析时间窗开始 | 不宣称时间代表性 | 是 |
| `period_end` | `Optional[DateTime]` | 否 | 用户/数据 | 分析时间窗结束；不得早于开始 | 不宣称时间代表性 | 是 |
| `filters` | `Map[String,String]` | 否 | 用户 | 可追溯的样本过滤条件 | 使用空映射 | 是 |
| `claim_scope` | `String` | 是 | 系统根据输入生成，用户可审查 | 允许报告声称的范围，例如“仅限该评论数据集” | 无法确定时 `blocked` | 是 |

### 4.3 `CandidateProduct`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `candidate_id` | `UUID` | 是 | 系统 | 候选方案标识 | 不得运行候选品相关模块 | 是 |
| `name` | `String` | 是 | 用户/供应商 | 候选产品名称 | 完整模式阻断 | 是 |
| `sku_or_model` | `Optional[String]` | 否 | 用户/供应商 | 内部 SKU 或型号 | 保持 `null` | 是 |
| `purchase_cost` | `MoneyValue` | 条件必填 | 用户/供应商 | 采购成本；可显式 `unknown` | M07 降级或阻断，不得按 0 | 是 |
| `weight_kg` | `TypedValue[Decimal]` | 条件必填 | 用户/供应商 | 包装后实际重量，必须大于 0 | M06 降级或阻断 | 是 |
| `length_cm` | `TypedValue[Decimal]` | 条件必填 | 用户/供应商 | 包装后长度，必须大于 0 | M06 降级或阻断 | 是 |
| `width_cm` | `TypedValue[Decimal]` | 条件必填 | 用户/供应商 | 包装后宽度，必须大于 0 | M06 降级或阻断 | 是 |
| `height_cm` | `TypedValue[Decimal]` | 条件必填 | 用户/供应商 | 包装后高度，必须大于 0 | M06 降级或阻断 | 是 |
| `has_battery` | `TypedValue[Boolean]` | 条件必填 | 用户/供应商 | 电池属性 | 未知时不得假设 `false` | 是 |
| `contains_liquid` | `TypedValue[Boolean]` | 条件必填 | 用户/供应商 | 液体属性 | 未知时不得假设 `false` | 是 |
| `is_magnetic` | `TypedValue[Boolean]` | 条件必填 | 用户/供应商 | 磁性属性 | 未知时不得假设 `false` | 是 |
| `is_fragile` | `TypedValue[Boolean]` | 条件必填 | 用户/供应商 | 易碎属性 | 未知时不得假设 `false` | 是 |
| `features` | `List[String]` | 否 | 用户/供应商 | 已声明功能或规格 | 空列表，不由 LLM 补造 | 是 |
| `source_ref` | `UUID` | 是 | 来源登记 | 指向供应商资料或用户假设 | 无来源不得形成正式结论 | 是 |

### 4.4 `PriceScenario`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `price_scenario_id` | `UUID` | 是 | 系统 | 售价情景标识 | 不得计算 | 是 |
| `label` | `String` | 是 | 用户/系统 | 例如用户目标价、区间下限或市场基准 | 使用稳定标识，不生成误导描述 | 是 |
| `selling_price` | `MoneyValue` | 是 | M01 用户声明或 M03 基准 | 必须为正数且币种明确 | M07 阻断该情景 | 是 |
| `basis` | `Enum[user_declared, market_benchmark]` | 是 | M01/M03 | 区分用户目标价与市场基准 | 缺失即不得计算 | 是 |
| `market_result_id` | `Optional[UUID]` | 条件必填 | M03 | `market_benchmark` 时引用 M03 结果 | 降为用户声明情景或移除该情景 | 是 |
| `assumption_ids` | `List[UUID]` | 否 | 用户/系统 | 与情景相关的假设 | 空列表 | 是 |

---

## 五、原始数据、来源和清洗结果模型

### 5.1 `DataSourceDescriptor`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `source_id` | `UUID` | 是 | 系统 | 来源登记标识 | 不得接入数据 | 仅引用 |
| `source_name` | `String` | 是 | 数据提供者 | 来源名称 | `blocked` | 仅引用 |
| `source_type` | `Enum[user_upload, authorized_api, authoritative_public, internal, manual_input, demo]` | 是 | 数据提供者/系统 | 来源类别 | `blocked` | 仅引用 |
| `market` | `Optional[String]` | 条件必填 | 来源说明 | 适用市场 | 标记范围限制 | 仅引用 |
| `official` | `Optional[Boolean]` | 是 | 来源核验 | `true` 为官方/权威，`false` 为已确认非官方，`null` 为未知 | 未知时正式结论不可用 | 仅引用 |
| `real_time` | `Boolean` | 是 | 来源核验 | 是否实时；Demo 必须为 `false` | 按非实时处理并警告 | 仅引用 |
| `license_or_permission` | `String` | 是 | 数据提供者 | 许可、授权或允许用途 | 未确认时仅隔离 POC 或 `blocked` | 仅引用 |
| `owner` | `Optional[String]` | 否 | 数据提供者 | 维护责任人 | 标记维护风险 | 仅引用 |
| `retrieved_at` | `DateTime` | 是 | 系统/来源 | 获取时间 | 不得进入时效判断 | 仅引用 |
| `effective_from` | `Optional[Date]` | 条件必填 | 规则/费率来源 | 生效日期 | 规则与费率不可正式使用 | 仅引用 |
| `effective_to` | `Optional[Date]` | 否 | 规则/费率来源 | 失效日期 | 按仍需复核处理 | 仅引用 |
| `data_version` | `String` | 是 | 系统/来源 | 不可变快照版本 | 不得复现结果 | 仅引用 |

### 5.2 `DataAssetRef`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `asset_id` | `UUID` | 是 | 系统 | 数据资产标识 | 不得加载 | 是 |
| `source_id` | `UUID` | 是 | 来源登记 | 指向 `DataSourceDescriptor` | `blocked` | 是 |
| `data_kind` | `Enum[products,reviews,policy_documents,logistics_rates,cost_rates,inventory_inputs,supplier_specs]` | 是 | 上传说明/映射 | 资产业务类型 | 不猜测；要求显式映射 | 是 |
| `uri` | `String` | 是 | 存储层 | 文件或对象存储引用；State 不保存内容 | `blocked` | 是 |
| `format` | `String` | 是 | 文件检测 | CSV/JSON/Markdown/PDF 等 | 不支持则 `blocked` | 是 |
| `content_hash` | `String` | 是 | 本地 Python | 内容哈希，用于复现和去重 | 不得进入正式运行 | 是 |
| `schema_version` | `String` | 是 | 系统 | 声明的原始契约版本 | 使用兼容映射，否则 `blocked` | 是 |
| `row_count` | `Optional[Integer]` | 否 | 本地 Python | 结构化资产行数 | 记录未知，不伪造 | 是 |
| `byte_size` | `Integer` | 是 | 文件系统 | 资产大小 | 系统补充 | 是 |
| `created_at` | `DateTime` | 是 | 系统 | 快照登记时间 | 系统补充 | 是 |

### 5.3 `RawDataRecord`

原始记录采用统一信封，保留源字段，不在 State 内保存记录集合。

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `raw_record_id` | `UUID` | 是 | 系统 | 原始记录稳定标识 | 丢弃该记录并报错 | 否，存外部数据层 |
| `asset_id` | `UUID` | 是 | 数据资产 | 所属原始资产 | 丢弃并报错 | 否 |
| `source_row` | `Optional[Integer]` | 否 | 解析器 | 源文件行号/对象序号 | 保留空值但降低定位能力 | 否 |
| `raw_payload` | `Map[String,Any]` | 是 | 原始文件/API | 未改写的原始字段和值 | 解析失败则 `blocked` | 否 |
| `raw_hash` | `String` | 是 | 本地 Python | 单条记录哈希 | 不得去重或追溯 | 否 |
| `ingested_at` | `DateTime` | 是 | 系统 | 接入时间 | 系统补充 | 否 |
| `parse_warnings` | `List[UUID]` | 否 | 本地 Python | 解析期问题引用 | 空列表 | 否 |

### 5.4 `CleanDatasetRef`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `clean_dataset_id` | `UUID` | 是 | 系统 | 清洗后数据集标识 | 模块不得运行 | 是 |
| `source_asset_ids` | `List[UUID]` | 是 | M02 | 输入资产；至少一个 | `blocked` | 是 |
| `data_kind` | `DataAssetRef.data_kind` | 是 | M02 | 清洗后数据类别 | `blocked` | 是 |
| `uri` | `String` | 是 | 存储层 | 清洗后数据引用 | `blocked` | 是 |
| `content_hash` | `String` | 是 | 本地 Python | 清洗结果哈希 | 不得进入正式结论 | 是 |
| `schema_version` | `String` | 是 | M02 | 本文件规范对应版本 | 不兼容则 `blocked` | 是 |
| `record_count` | `Integer` | 是 | 本地 Python | 有效记录数，不得小于 0 | 使用 0 并触发目标模块门槛判断 | 是 |
| `rejected_record_count` | `Integer` | 是 | 本地 Python | 被固定规则拒绝的记录数 | 使用 0 | 是 |
| `profile` | `DataProfile` | 是 | 本地 Python | 数据质量摘要 | `blocked` | 是 |
| `transformation_ids` | `List[UUID]` | 是 | M02 | 完整转换记录 | 空列表仅允许确实未转换 | 是 |
| `created_at` | `DateTime` | 是 | 系统 | 清洗快照创建时间 | 系统补充 | 是 |

### 5.5 `DataProfile`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `field_count` | `Integer` | 是 | 本地 Python | 字段数量 | `blocked` | 作为 CleanDatasetRef 内联 |
| `missing_ratio_by_field` | `Map[String,Decimal]` | 是 | 本地 Python | 各字段缺失率，范围 0-1 | 缺字段记录错误 | 内联 |
| `duplicate_ratio` | `Decimal` | 是 | 本地 Python | 重复记录比例，范围 0-1 | 记录未知质量错误 | 内联 |
| `invalid_ratio_by_field` | `Map[String,Decimal]` | 是 | 本地 Python | 类型/取值无效比例 | 缺失则不可声明数据已验证 | 内联 |
| `association_coverage` | `Map[String,Decimal]` | 是 | 本地 Python | 如评论到商品、数据到市场的关联覆盖率 | 无关联键时填 0 并记录限制 | 内联 |
| `time_min` | `Optional[DateTime]` | 否 | 本地 Python | 数据时间范围开始 | 标记时效未知 | 内联 |
| `time_max` | `Optional[DateTime]` | 否 | 本地 Python | 数据时间范围结束 | 标记时效未知 | 内联 |
| `language_distribution` | `Map[String,Decimal]` | 否 | 本地模型/规则 | 评论等文本的语言占比 | 空映射并限制语言结论 | 内联 |

### 5.6 `TransformationRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `transformation_id` | `UUID` | 是 | 系统 | 转换记录标识 | 不得发布清洗版本 | 仅引用 |
| `operation` | `String` | 是 | 本地 Python | 如类型转换、去重、单位归一、匿名化 | 不得用自然语言猜测替代 | 仅引用 |
| `field_path` | `Optional[String]` | 否 | 本地 Python | 受影响字段 | 数据集级操作可为空 | 仅引用 |
| `rule_id` | `String` | 是 | 校验配置 | 固定规则标识及版本 | `blocked` | 仅引用 |
| `input_count` | `Integer` | 是 | 本地 Python | 操作前记录数 | 缺失则无法审计 | 仅引用 |
| `affected_count` | `Integer` | 是 | 本地 Python | 被修改/删除的记录数 | 缺失则无法审计 | 仅引用 |
| `parameters` | `Map[String,Any]` | 是 | 固定配置 | 转换参数 | 使用空映射 | 仅引用 |
| `executed_at` | `DateTime` | 是 | 系统 | 执行时间 | 系统补充 | 仅引用 |

### 5.7 `DataReadinessResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `readiness_id` | `UUID` | 是 | 系统 | 本次模块专属数据检查标识 | 模块不得运行 | 是 |
| `task_id` | `UUID` | 是 | 请求 | 所属任务 | `blocked` | 是 |
| `scenario_id` | `UUID` | 是 | 请求 | 所属情景 | `blocked` | 是 |
| `module` | `ModuleCode` | 是 | 运行范围 | 本次检查对应模块 | 不得用通用全量门槛代替 | 是 |
| `status` | `ReadinessStatus` | 是 | 本地 Python | `ready/degraded/blocked` | 缺失按 `blocked` | 是 |
| `clean_data_refs` | `List[UUID]` | 是 | M02 | 可供模块使用的清洗数据引用 | `ready/degraded` 至少一个；无则 `blocked` | 是 |
| `available_metrics` | `List[String]` | 是 | 本地 Python | 允许计算的指标标识 | 空列表通常为 `blocked` | 是 |
| `disabled_metrics` | `List[String]` | 是 | 本地 Python | 因缺数/质量禁止计算的指标 | 无则空列表 | 是 |
| `warning_ids` | `List[UUID]` | 是 | M02 | 非阻断问题 | 无则空列表 | 是 |
| `error_ids` | `List[UUID]` | 是 | M02 | 错误与阻断问题 | 无则空列表 | 是 |
| `transformation_ids` | `List[UUID]` | 是 | M02 | 已执行固定转换 | 无则空列表 | 是 |
| `validation_config_version` | `String` | 是 | 配置 | 模块专属校验规则版本 | 不得运行 | 是 |
| `llm_calls` | `Integer` | 是 | 运行记录 | 必须恒为 `0` | 非 0 即契约失败 | 是 |
| `evaluated_at` | `DateTime` | 是 | 系统 | 就绪判断时间 | 系统补充 | 是 |

---

## 六、清洗后规范记录

所有规范记录存放在 `CleanDatasetRef` 指向的数据层；State 只保存引用和质量摘要。

### 6.1 `ProductRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `product_id` | `String` | 是 | 商品源 | 来源内稳定商品标识 | 拒绝该记录 | 否 |
| `market` | `String` | 是 | 商品源 | 市场代码 | 拒绝或禁止市场指标 | 否 |
| `category` | `String` | 是 | 商品源 | 标准化品类 | 拒绝或降级品类分析 | 否 |
| `title` | `String` | 是 | 商品源 | 商品标题 | 拒绝该记录 | 否 |
| `seller_id` | `String` | 是 | 商品源 | 卖家标识 | 禁用卖家集中度 | 否 |
| `brand` | `Optional[String]` | 否 | 商品源 | 品牌 | 缺失归入“未知品牌”，单独披露 | 否 |
| `price` | `MoneyValue` | 是 | 商品源 | 当前分析价格 | 无效则拒绝该记录 | 否 |
| `promotion_price` | `Optional[MoneyValue]` | 否 | 商品源 | 促销价 | 不与原价混用 | 否 |
| `rating` | `Optional[Decimal]` | 否 | 商品源 | 商品级评分，范围按来源规则校验 | 禁用相关指标或降级 | 否 |
| `review_count` | `Optional[Integer]` | 否 | 商品源 | 商品级评论量，不得小于 0 | 禁用相关分布 | 否 |
| `sold_count` | `Optional[Integer]` | 否 | 商品源 | 来源口径下的销量代理 | 不跨口径合并 | 否 |
| `weight_kg` | `Optional[Decimal]` | 否 | 商品源 | 包装后重量 | 不用于候选品物流结论 | 否 |
| `length_cm` | `Optional[Decimal]` | 否 | 商品源 | 包装后长度 | 不用于候选品物流结论 | 否 |
| `width_cm` | `Optional[Decimal]` | 否 | 商品源 | 包装后宽度 | 不用于候选品物流结论 | 否 |
| `height_cm` | `Optional[Decimal]` | 否 | 商品源 | 包装后高度 | 不用于候选品物流结论 | 否 |
| `features` | `List[String]` | 否 | 商品源 | 原始/标准化特征 | 空列表 | 否 |
| `source_ref` | `UUID` | 是 | M02 | 来源引用 | 拒绝该记录 | 否 |
| `collected_at` | `DateTime` | 是 | 商品源 | 数据采集时间 | 拒绝正式使用或降级 | 否 |

### 6.2 `ReviewRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `review_id` | `String` | 是 | 评论源/M02 | 稳定评论标识；合成标识须记录规则 | 无法稳定生成则降级并限制去重 | 否 |
| `product_id` | `Optional[String]` | 条件必填 | 评论源 | 正式商品级分析必填 | 评论专项可为 `null`，禁止商品外推 | 否 |
| `market` | `Optional[String]` | 条件必填 | 评论源 | 正式市场结论必填 | 数据集专项可为 `null`，禁止市场外推 | 否 |
| `review_text` | `String` | 是 | 评论源 | 去除空白后的评论文本；不得为空 | 拒绝该记录 | 否 |
| `rating` | `Optional[Decimal]` | 否 | 评论源 | 单条评论评分 | 禁用评论级评分分布 | 否 |
| `review_time` | `Optional[DateTime]` | 否 | 评论源 | 评论发生时间 | 标记时间范围未知 | 否 |
| `variation` | `Optional[String]` | 否 | 评论源 | 商品变体 | 禁用变体比较 | 否 |
| `likes` | `Optional[Integer]` | 否 | 评论源 | 点赞数，不得小于 0 | 不用于代表性权重 | 否 |
| `language` | `Optional[String]` | 否 | 本地规则/模型 | 语言代码 | 限制语言相关结论 | 否 |
| `existing_label` | `Optional[String]` | 否 | 现有数据 | 既有标签；在字典确认前不得等同聚类主题 | 仅作未验证字段 | 否 |
| `source_ref` | `UUID` | 是 | M02 | 来源引用 | 拒绝正式使用 | 否 |
| `collected_at` | `Optional[DateTime]` | 条件必填 | 评论源 | 采集时间，与评论时间分开 | 无法声称实时或时效 | 否 |

### 6.3 `PolicyDocument`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `document_id` | `String` | 是 | 文档源 | 稳定文档标识 | 拒绝文档 | 否 |
| `market` | `String` | 是 | 文档源 | 适用市场 | 不得用于目标市场结论 | 否 |
| `document_type` | `Enum[platform_policy,prohibited_product,restricted_product,logistics_rule,shipping_fee,tax_rule,customs_rule,labeling_rule,certification_rule,return_policy,seller_performance]` | 是 | 文档源/M02 | 文档类型 | 要求显式映射 | 否 |
| `title` | `String` | 是 | 文档源 | 标题 | 拒绝文档 | 否 |
| `source_identifier` | `String` | 是 | 文档源 | URL 或权威来源标识 | 不得作为正式证据 | 否 |
| `effective_date` | `Date` | 是 | 文档源 | 生效日期 | `insufficient_evidence` | 否 |
| `expiry_date` | `Optional[Date]` | 否 | 文档源 | 失效日期 | 要求时效复核 | 否 |
| `retrieved_at` | `DateTime` | 是 | 系统 | 检索时间 | 不得评估时效 | 否 |
| `content_ref` | `String` | 是 | 存储层 | 正文引用，不把全文放入 State | 拒绝文档 | 否 |
| `content_hash` | `String` | 是 | 本地 Python | 正文哈希 | 不得复现引用 | 否 |
| `authority_level` | `String` | 是 | 来源配置 | 权威等级；具体等级字典后续配置 | 无法单独支持否决 | 否 |
| `applicable_categories` | `List[String]` | 否 | 文档源 | 适用品类 | 空列表表示需人工匹配，不表示全品类 | 否 |
| `language` | `Optional[String]` | 否 | 文档源 | 文档语言 | 标记翻译风险 | 否 |
| `source_ref` | `UUID` | 是 | M02 | 来源登记引用 | 拒绝正式使用 | 否 |

### 6.4 `LogisticsRateRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `rate_id` | `String` | 是 | 费率源/M02 | 费率记录标识 | 拒绝记录 | 否 |
| `market` | `String` | 是 | 费率源 | 适用市场 | 拒绝记录 | 否 |
| `carrier` | `String` | 是 | 费率源 | 承运商 | 拒绝记录 | 否 |
| `shipping_mode` | `String` | 是 | 费率源 | 运输模式 | 拒绝记录 | 否 |
| `weight_min_kg` | `Decimal` | 是 | 费率源/M02 | 重量区间下限，不得小于 0 | 拒绝记录 | 否 |
| `weight_max_kg` | `Decimal` | 是 | 费率源/M02 | 上限必须大于下限 | 拒绝记录 | 否 |
| `size_limit` | `Optional[String]` | 否 | 费率源 | 尺寸限制的可追溯表达 | 不确认尺寸适配 | 否 |
| `base_fee` | `MoneyValue` | 是 | 费率源 | 基础费用 | 不计算该渠道费用 | 否 |
| `incremental_fee` | `Optional[MoneyValue]` | 否 | 费率源 | 增量费用 | 仅在无需增量时可为空 | 否 |
| `estimated_days` | `Optional[Integer]` | 否 | 费率源 | 预计天数 | 不输出确定时效 | 否 |
| `cod_supported` | `Optional[Boolean]` | 否 | 费率源 | 是否支持 COD | 返回未知 | 否 |
| `remote_area_rule_ref` | `Optional[String]` | 否 | 费率源 | 偏远区规则引用 | 标记附加费未知 | 否 |
| `effective_date` | `Date` | 是 | 费率源 | 生效日期 | 不得正式使用 | 否 |
| `expiry_date` | `Optional[Date]` | 否 | 费率源 | 失效日期 | 需要时效复核 | 否 |
| `source_ref` | `UUID` | 是 | M02 | 来源引用 | 拒绝记录 | 否 |

### 6.5 `CostRateRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `cost_rate_id` | `UUID` | 是 | 系统 | 成本/费率记录标识 | 拒绝记录 | 否 |
| `cost_type` | `Enum[purchase,exchange_rate,international_shipping,last_mile,platform_fee,payment_fee,promotion,return_loss,tax,packaging,storage,inspection,customs,fixed_cost]` | 是 | 用户/资料 | 成本类别 | 不猜测；要求映射 | 否 |
| `amount` | `Optional[MoneyValue]` | 条件必填 | 用户/资料 | 固定金额类成本 | 与 `rate` 至少一个存在 | 否 |
| `rate` | `Optional[Decimal]` | 条件必填 | 用户/资料 | 比例类费率，口径必须说明 | 与 `amount` 至少一个存在 | 否 |
| `rate_basis` | `Optional[String]` | 条件必填 | 用户/资料 | 费率分母，例如售价或货值 | 有 `rate` 时缺失则不可计算 | 否 |
| `currency` | `Optional[String]` | 条件必填 | 用户/资料 | 金额类币种 | 有金额时必填 | 否 |
| `market` | `Optional[String]` | 条件必填 | 用户/资料 | 市场适用范围 | 完整决策标记限制 | 否 |
| `effective_date` | `Optional[Date]` | 条件必填 | 用户/资料 | 生效日期 | 外部费率不可正式使用 | 否 |
| `assumption` | `Boolean` | 是 | 用户/系统 | 是否为人工情景假设 | 缺失按 `true` 并警告 | 否 |
| `source_ref` | `UUID` | 是 | M02 | 指向来源或用户假设 | 不得计算正式利润 | 否 |

### 6.6 `InventoryInputRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `inventory_input_id` | `UUID` | 是 | 系统 | 库存输入标识 | 不得计算 | 否，State 保存引用 |
| `candidate_id` | `UUID` | 是 | 请求 | 候选方案 | 不得关联结果 | 否 |
| `basis` | `DataBasis` | 是 | 用户/系统 | 真实观测、人工情景或标准 Demo | 缺失即 `blocked` | 否 |
| `average_daily_sales` | `TypedValue[Decimal]` | 是 | 销售数据/用户/Demo | 平均日销量，不得小于 0 | `blocked` | 否 |
| `demand_stddev` | `TypedValue[Decimal]` | 是 | 销售数据/用户/Demo | 日需求标准差，不得小于 0 | `blocked` | 否 |
| `lead_time_days` | `TypedValue[Decimal]` | 是 | 供应商/用户/Demo | 采购提前期，必须大于 0 | `blocked` | 否 |
| `service_level` | `TypedValue[Decimal]` | 是 | 用户/Demo | 服务水平，范围 0-1 | `blocked` | 否 |
| `on_hand_units` | `Optional[TypedValue[Decimal]]` | 否 | ERP/用户 | 当前可用库存 | 不计算覆盖天数或输出未知 | 否 |
| `in_transit_units` | `Optional[TypedValue[Decimal]]` | 否 | ERP/用户 | 在途库存 | 不参与基础公式 | 否 |
| `minimum_order_qty` | `Optional[TypedValue[Decimal]]` | 否 | 供应商/用户 | 最小起订量 | 不做 MOQ 调整 | 否 |
| `period_start` | `Optional[Date]` | 条件必填 | 真实销售数据 | 观测期开始 | 真实结论降级 | 否 |
| `period_end` | `Optional[Date]` | 条件必填 | 真实销售数据 | 观测期结束 | 真实结论降级 | 否 |
| `source_ref` | `UUID` | 是 | M02 | 来源或 Demo 定义引用 | `blocked` | 否 |

---

## 七、跨模块公共分析模型

### 7.1 `ModuleInputHeader`

每个 M03-M08 输入模型都必须包含该公共头部。

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `task_id` | `UUID` | 是 | 请求 | 所属任务 | 不得运行 | 作为模块输入引用 |
| `scenario_id` | `UUID` | 是 | 请求 | 所属情景 | 不得运行 | 是 |
| `request_version` | `Integer` | 是 | 请求 | 输入对应请求版本 | 版本不一致则拒绝运行 | 是 |
| `run_mode` | `RunMode` | 是 | 请求 | 专项或完整模式 | 不得运行 | 是 |
| `module` | `ModuleCode` | 是 | 运行范围 | 必须与具体输入模型一致 | 不得运行 | 是 |
| `scope` | `AnalysisScope` | 是 | 请求 | 本次允许分析和声明的范围 | 不得运行 | 是 |
| `readiness_id` | `UUID` | 是 | M02 | 对应模块的数据就绪结果 | `blocked` | 是 |
| `config_version` | `String` | 是 | 分析配置 | 公式、口径或模型配置版本 | 不得生成可复现结果 | 是 |
| `as_of` | `DateTime` | 是 | 系统 | 分析时点 | 系统补充 | 是 |

### 7.2 `ModuleResultHeader`

每个 M03-M08 输出模型都必须包含该公共头部。

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `result_id` | `UUID` | 是 | 系统 | 模块结果标识 | 结果无效 | 是 |
| `task_id` | `UUID` | 是 | 输入 | 所属任务 | 结果无效 | 是 |
| `scenario_id` | `UUID` | 是 | 输入 | 所属情景 | 结果无效 | 是 |
| `request_version` | `Integer` | 是 | 输入 | 对应请求版本 | 过期结果不得进入报告 | 是 |
| `module` | `ModuleCode` | 是 | 输入 | 结果所属模块 | 结果无效 | 是 |
| `run_mode` | `RunMode` | 是 | 输入 | 生成结果时的模式 | 结果无效 | 是 |
| `readiness_status` | `ReadinessStatus` | 是 | M02 | 继承就绪状态 | 缺失不得生成报告 | 是 |
| `data_basis` | `DataBasis` | 是 | 输入来源 | 结果基于真实数据、人工情景或 Demo | 缺失不得声明适用性 | 是 |
| `evidence_status` | `EvidenceStatus` | 是 | 模块固定质量规则 | 模块结果的初步证据充分性，供 M09 独立复核 | 缺失按 `insufficient_evidence` | 是 |
| `evidence_ids` | `List[UUID]` | 是 | 模块 | 支持结果的证据 | 无证据时为空且状态不得为 `sufficient` | 是 |
| `assumption_ids` | `List[UUID]` | 是 | 输入/模块 | 使用的假设 | 无则空列表 | 是 |
| `warning_ids` | `List[UUID]` | 是 | 模块 | 结果警告 | 无则空列表 | 是 |
| `error_ids` | `List[UUID]` | 是 | 模块 | 结果错误 | 无则空列表 | 是 |
| `disabled_metrics` | `List[String]` | 是 | M02/模块 | 明确未计算的指标 | 无则空列表 | 是 |
| `prohibited_claims` | `List[String]` | 是 | 门禁规则 | 报告中禁止外推的结论 | 无则空列表 | 是 |
| `calculated_at` | `DateTime` | 是 | 系统 | 计算时间 | 系统补充 | 是 |
| `result_hash` | `String` | 是 | 本地 Python | 结构化结果哈希 | 不得进入可追溯报告 | 是 |

### 7.3 `DistributionSummary`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `count` | `Integer` | 是 | 本地 Python | 有效样本数 | 使用 0 并标记证据不足 | 随结果内联 |
| `minimum` | `Optional[Decimal]` | 是 | 本地 Python | 最小值 | 无样本时 `null` | 内联 |
| `maximum` | `Optional[Decimal]` | 是 | 本地 Python | 最大值 | 无样本时 `null` | 内联 |
| `mean` | `Optional[Decimal]` | 是 | 本地 Python | 均值 | 无样本时 `null` | 内联 |
| `median` | `Optional[Decimal]` | 是 | 本地 Python | 中位数 | 无样本时 `null` | 内联 |
| `p25` | `Optional[Decimal]` | 是 | 本地 Python | 25% 分位 | 无样本时 `null` | 内联 |
| `p75` | `Optional[Decimal]` | 是 | 本地 Python | 75% 分位 | 无样本时 `null` | 内联 |
| `buckets` | `List[DistributionBucket]` | 是 | 本地 Python | 分布区间及计数 | 无样本为空列表 | 内联 |
| `unit` | `Optional[String]` | 否 | 数据/配置 | 单位或币种 | 若指标要求单位则结果不可比较 | 内联 |

### 7.4 `DistributionBucket`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `lower_bound` | `Optional[Decimal]` | 是 | 本地 Python | 区间下界，开放下界可为 `null` | 保留 `null` | 随分布内联 |
| `upper_bound` | `Optional[Decimal]` | 是 | 本地 Python | 区间上界，开放上界可为 `null` | 保留 `null` | 内联 |
| `count` | `Integer` | 是 | 本地 Python | 区间样本数 | 使用 0 | 内联 |
| `ratio` | `Decimal` | 是 | 本地 Python | 区间占比，范围 0-1 | 无有效分母时为 0 并警告 | 内联 |

### 7.5 `LocalMLRunMetadata`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `ml_run_id` | `UUID` | 是 | 系统 | 本地模型运行标识 | 模型结果不可发布 | 是 |
| `purpose` | `Enum[embedding,clustering,classification,language_detection,anomaly_detection]` | 是 | 模块 | 模型用途 | 结果不可解释 | 是 |
| `model_name` | `String` | 是 | 模型配置 | 模型名称 | 结果不可复现 | 是 |
| `model_version` | `String` | 是 | 模型配置 | 权重/包版本 | 结果不可复现 | 是 |
| `parameters` | `Map[String,Any]` | 是 | 模型配置 | 完整参数 | 使用空映射仅限无参数模型 | 是 |
| `random_seed` | `Optional[Integer]` | 条件必填 | 模型配置 | 随机算法必须提供；确定性算法可为空 | 随机算法结果不可验收 | 是 |
| `input_dataset_hash` | `String` | 是 | 数据引用 | 输入数据哈希 | 结果不可复现 | 是 |
| `sample_count` | `Integer` | 是 | 本地 Python | 实际参与模型的样本数 | 结果不可用 | 是 |
| `vector_dimension` | `Optional[Integer]` | 条件必填 | Embedding 模型 | 向量维度 | Embedding 运行失败 | 是 |
| `quality_metrics` | `Map[String,Optional[Decimal]]` | 是 | 本地 Python/ML | 如 silhouette、无法归类比例；不虚构不存在的指标 | 空映射时标记无法评估模型质量 | 是 |
| `applicable_languages` | `List[String]` | 是 | 模型配置/检测 | 模型适用语言 | 空列表则限制语义结论 | 是 |
| `started_at` | `DateTime` | 是 | 系统 | 开始时间 | 系统补充 | 是 |
| `completed_at` | `DateTime` | 是 | 系统 | 完成时间，不早于开始时间 | 系统补充 | 是 |
| `llm_calls` | `Integer` | 是 | 运行记录 | 核心模型运行必须为 0 | 非 0 即契约失败 | 是 |

---

## 八、M03-M08 模块输入与输出

### 8.1 M03 竞品样本与市场基准

#### `MarketBenchmarkInput`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleInputHeader` | 是 | M01/M02 | `module` 必须为 `M03` | 不得运行 | 是 |
| `product_dataset_ref` | `UUID` | 是 | M02 | 指向 `ProductRecord` 数据集 | `blocked` | 是 |
| `candidate_price_scenarios` | `List[PriceScenario]` | 否 | M01 | 用于判断候选价格位置 | 仍可生成纯样本基准 | 是 |
| `grouping_keys` | `List[String]` | 是 | 配置 | 允许的市场/品类/品牌/卖家分组 | 缺失使用市场+品类最小分组 | 是 |
| `sample_filters` | `Map[String,String]` | 是 | 范围/配置 | 实际样本过滤条件 | 使用空映射但必须披露全样本口径 | 是 |

#### `MarketBenchmarkResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleResultHeader` | 是 | M03 | 公共结果元数据 | 结果无效 | 是 |
| `sample_count` | `Integer` | 是 | 本地 Python | 有效商品样本数 | 0 时证据不足 | 是 |
| `sample_definition` | `String` | 是 | 范围+过滤条件 | 样本口径，不得声称全站 | 缺失不得出报告 | 是 |
| `price_distribution` | `DistributionSummary` | 条件必填 | 本地 Python | 统一币种后的价格分布 | 数据不足时为 `null` 并禁用价格结论 | 是 |
| `rating_distribution` | `Optional[DistributionSummary]` | 否 | 本地 Python | 商品级评分分布 | 禁用该指标 | 是 |
| `review_count_distribution` | `Optional[DistributionSummary]` | 否 | 本地 Python | 商品级评论量分布 | 禁用该指标 | 是 |
| `sold_count_distribution` | `Optional[DistributionSummary]` | 否 | 本地 Python | 同一口径内销量代理分布 | 口径不一时禁用 | 是 |
| `brand_concentration` | `Optional[Decimal]` | 否 | 本地 Python | 品牌集中度，公式版本由配置记录 | 品牌不足时禁用 | 是 |
| `seller_concentration` | `Optional[Decimal]` | 否 | 本地 Python | 卖家集中度 | 卖家不足时禁用 | 是 |
| `competition_metrics` | `Map[String,Decimal]` | 是 | 本地 Python | 可复现的竞争指标；方向由配置定义 | 空映射且禁用竞争结论 | 是 |
| `candidate_price_positions` | `Map[UUID,Optional[Decimal]]` | 否 | 本地 Python | 各售价情景在样本分布中的分位位置 | 无候选价为空映射 | 是 |

### 8.2 M04 评论需求与痛点

#### `ReviewInsightInput`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleInputHeader` | 是 | M01/M02 | `module` 必须为 `M04` | 不得运行 | 是 |
| `review_dataset_ref` | `UUID` | 是 | M02 | 指向 `ReviewRecord` 数据集 | `blocked` | 是 |
| `text_field` | `String` | 是 | 配置 | 固定为规范字段 `review_text` | 不得猜测字段 | 是 |
| `rating_field` | `Optional[String]` | 否 | 配置 | 规范字段 `rating` | 缺失则禁用评论评分分布 | 是 |
| `ml_config_version` | `String` | 是 | 模型配置 | 本地 Embedding/聚类配置版本 | 不得运行主题分析 | 是 |
| `representative_sample_limit` | `Integer` | 是 | 配置 | 每主题代表评论上限，必须大于 0 | 使用经批准配置，不在本文件给数值 | 是 |

#### `ReviewTopic`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `topic_id` | `String` | 是 | 本地聚类/分类 | 稳定主题标识 | 主题无效 | 随结果内联 |
| `cluster_id` | `Optional[String]` | 否 | 本地聚类 | 原始聚类标识 | 分类方案可为空 | 内联 |
| `name` | `Optional[String]` | 否 | 规则或可选 LLM | 人可读主题名；不改变统计 | 缺失使用稳定 `topic_id` | 内联 |
| `sentiment` | `Enum[positive,negative,mixed,unknown]` | 是 | 本地分类/规则 | 主题倾向 | 不确定为 `unknown` | 内联 |
| `sample_count` | `Integer` | 是 | 本地 Python | 主题样本数 | 主题无效 | 内联 |
| `sample_ratio` | `Decimal` | 是 | 本地 Python | 占有效评论比例，范围 0-1 | 无有效分母时主题无效 | 内联 |
| `keywords` | `List[String]` | 是 | 本地模型 | 关键词 | 空列表允许但降低可解释性 | 内联 |
| `representative_review_ids` | `List[String]` | 是 | 本地 Python | 代表评论引用，不内联全量文本 | 空列表时标记不可解释 | 内联 |
| `average_rating` | `Optional[Decimal]` | 否 | 本地 Python | 主题内评论级平均评分 | 无评分时 `null` | 内联 |

#### `ReviewInsightResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleResultHeader` | 是 | M04 | 公共结果元数据 | 结果无效 | 是 |
| `review_count` | `Integer` | 是 | 本地 Python | 有效评论数 | 0 时证据不足 | 是 |
| `rating_distribution` | `Optional[DistributionSummary]` | 否 | 本地 Python | 单条评论评分分布，不得与商品评分混用 | 无评分时禁用 | 是 |
| `topics` | `List[ReviewTopic]` | 是 | 本地 ML | 主题列表 | 空列表时主题证据不足 | 是 |
| `positive_topic_ids` | `List[String]` | 是 | 本地规则/分类 | 正面主题引用 | 无则空列表 | 是 |
| `negative_topic_ids` | `List[String]` | 是 | 本地规则/分类 | 负面主题/痛点引用 | 无则空列表 | 是 |
| `unclassified_ratio` | `Decimal` | 是 | 本地 Python | 无法归类比例，范围 0-1 | 缺失则质量不可评估 | 是 |
| `ml_run_ids` | `List[UUID]` | 是 | 本地 ML | 引用全部模型运行元数据 | 主题结果存在时不得为空 | 是 |
| `product_association_coverage` | `Decimal` | 是 | M02 | 评论关联商品比例 | 0 时禁止商品级外推 | 是 |
| `market_association_coverage` | `Decimal` | 是 | M02 | 评论关联市场比例 | 0 时禁止市场级外推 | 是 |

### 8.3 M05 政策与合规证据

#### `ComplianceInput`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleInputHeader` | 是 | M01/M02 | `module` 必须为 `M05` | 不得运行 | 是 |
| `policy_dataset_ref` | `UUID` | 是 | M02 | 指向 `PolicyDocument` 数据集 | `blocked` 或证据不足 | 是 |
| `target_market` | `String` | 是 | 范围 | 目标市场 | `blocked` | 是 |
| `category` | `String` | 是 | 范围 | 候选品类 | `blocked` | 是 |
| `product_attributes` | `Map[String,ValueStatus]` | 是 | CandidateProduct | 电池、液体等属性及未知状态 | 未知属性进入人工复核 | 是 |
| `query_terms` | `List[String]` | 是 | 用户/规则 | 检索词，不由 LLM 补造事实 | 空列表使用品类和已知属性生成固定查询 | 是 |
| `as_of_date` | `Date` | 是 | 任务 | 合规判断时点 | 系统补充 | 是 |

#### `ComplianceResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleResultHeader` | 是 | M05 | 公共结果元数据 | 结果无效 | 是 |
| `risk_level` | `RiskLevel` | 是 | 规则+证据 | 证据不足为 `unknown`，不得默认为低风险 | 缺失按 `unknown` | 是 |
| `prohibited_flags` | `List[String]` | 是 | 文档证据 | 明确禁售命中 | 无则空列表，不等于已证明允许 | 是 |
| `restricted_flags` | `List[String]` | 是 | 文档证据 | 限售或条件性风险 | 无则空列表 | 是 |
| `certification_requirements` | `List[String]` | 是 | 文档证据 | 可能认证要求 | 无则空列表 | 是 |
| `labeling_requirements` | `List[String]` | 是 | 文档证据 | 标签要求 | 无则空列表 | 是 |
| `citation_ids` | `List[UUID]` | 是 | M05 | 相关证据引用 | 高风险结论不得为空 | 是 |
| `needs_manual_review` | `Boolean` | 是 | 固定规则 | 高风险、证据不足、过期或歧义时为 `true` | 缺失按 `true` | 是 |
| `effective_date_min` | `Optional[Date]` | 否 | 证据 | 使用证据中最早生效日期 | 标记时间边界未知 | 是 |
| `retrieved_at_max` | `Optional[DateTime]` | 否 | 证据 | 最近检索时间 | 标记资料时效未知 | 是 |

### 8.4 M06 物流适配

#### `LogisticsInput`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleInputHeader` | 是 | M01/M02 | `module` 必须为 `M06` | 不得运行 | 是 |
| `candidate_product` | `CandidateProduct` | 是 | M01 | 规格和特殊属性 | 核心规格未知时降级或阻断 | 是 |
| `logistics_rate_dataset_ref` | `Optional[UUID]` | 否 | M02 | 规范物流费率 | 无资料仍可算几何值，不确认渠道/费用 | 是 |
| `logistics_rule_dataset_ref` | `Optional[UUID]` | 否 | M02 | 规范物流规则文档 | 无资料不确认可运输 | 是 |
| `volumetric_divisor` | `Optional[TypedValue[Decimal]]` | 条件必填 | 正式规则/用户情景 | 体积重除数 | 不计算体积重或标记情景值 | 是 |

#### `ShippingModeAssessment`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `shipping_mode` | `String` | 是 | 物流规则 | 渠道/模式 | 记录无效 | 随结果内联 |
| `availability` | `Enum[available,unavailable,unknown]` | 是 | 规则判断 | 渠道可用状态；缺规则必须为 `unknown` | 使用 `unknown` | 内联 |
| `reason_codes` | `List[String]` | 是 | 固定规则 | 支持状态的原因 | 空列表则不可解释 | 内联 |
| `estimated_cost` | `Optional[MoneyValue]` | 否 | 费率计算 | 预计物流费用 | 无费率为 `null` | 内联 |
| `estimated_days` | `Optional[Integer]` | 否 | 物流规则 | 预计时效 | 返回未知 | 内联 |
| `evidence_ids` | `List[UUID]` | 是 | M06 | 规则与费率证据 | `available/unavailable` 时不得为空 | 内联 |

#### `LogisticsResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleResultHeader` | 是 | M06 | 公共结果元数据 | 结果无效 | 是 |
| `actual_weight_kg` | `TypedValue[Decimal]` | 是 | CandidateProduct | 实际重量 | 未知时限制物流结论 | 是 |
| `volumetric_weight_kg` | `TypedValue[Decimal]` | 是 | 本地 Python | 体积重 | 缺除数时为 `unknown` | 是 |
| `chargeable_weight_kg` | `TypedValue[Decimal]` | 是 | 本地 Python | 计费重 | 输入不足时为 `unknown` | 是 |
| `size_class` | `Optional[String]` | 否 | 固定规则 | 尺寸等级 | 无规则时 `null` | 是 |
| `special_handling_flags` | `List[String]` | 是 | 固定规则 | 电池、液体、磁性、易碎等风险 | 未知属性写入警告，不当作无风险 | 是 |
| `shipping_modes` | `List[ShippingModeAssessment]` | 是 | 规则+计算 | 各渠道评估 | 无规则为空列表 | 是 |
| `last_mile_risks` | `List[String]` | 是 | 规则证据 | 末端物流风险 | 无证据为空但状态不得默认为低风险 | 是 |
| `reverse_logistics_risks` | `List[String]` | 是 | 规则证据 | 逆向物流风险 | 无证据为空并限制结论 | 是 |

### 8.5 M07 单位经济性

#### `UnitEconomicsInput`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleInputHeader` | 是 | M01/M02 | `module` 必须为 `M07` | 不得运行 | 是 |
| `price_scenarios` | `List[PriceScenario]` | 是 | M01；M03 可增强 | 至少一个用户声明售价；完整模式可附市场基准情景 | 无售价则 `blocked` | 是 |
| `validated_cost_dataset_ref` | `UUID` | 是 | M02 | 仅表示格式、来源、币种、时效和完整性已校验，不表示业务真实性被“批准” | 无成本输入则 `blocked` 或按指标降级 | 是 |
| `market_benchmark_result_id` | `Optional[UUID]` | 否 | M03 | 用于构造或校验价格情景 | 专项模式可为空 | 是 |
| `logistics_result_id` | `Optional[UUID]` | 否 | M06 | 优先使用计算后的物流费用 | 可使用经 M02 校验的人工物流成本 | 是 |
| `target_currency` | `String` | 是 | 范围/用户 | 输出币种 | `blocked` | 是 |
| `exchange_rate_ref` | `Optional[UUID]` | 条件必填 | 成本数据 | 存在跨币种时必填 | 跨币种情景不可计算 | 是 |

#### `CostComponentResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `cost_type` | `CostRateRecord.cost_type` | 是 | 输入 | 成本类别 | 组件无效 | 随结果内联 |
| `amount` | `MoneyValue` | 是 | 本地 Python | 统一币种后的单位成本 | 未知保持 `unknown` | 内联 |
| `calculation_basis` | `String` | 是 | 固定公式 | 金额或费率计算口径 | 未知成本也需说明缺口 | 内联 |
| `source_ref` | `UUID` | 是 | 成本/物流结果 | 来源引用 | 不得形成确定利润 | 内联 |

#### `UnitEconomicsScenarioResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `price_scenario_id` | `UUID` | 是 | 输入 | 售价情景 | 结果无效 | 随 M07 结果内联 |
| `selling_price` | `MoneyValue` | 是 | 输入 | 售价 | 结果无效 | 内联 |
| `cost_components` | `List[CostComponentResult]` | 是 | 本地 Python | 成本构成 | 空列表不得输出利润 | 内联 |
| `known_cost_total` | `MoneyValue` | 是 | 本地 Python | 已知成本下界 | 无已知成本则 `unknown` | 内联 |
| `missing_cost_types` | `List[String]` | 是 | 本地 Python | 未知/缺失成本项 | 无则空列表 | 内联 |
| `contribution_margin` | `MoneyValue` | 是 | 本地 Python | 售价减完整成本 | 有必需成本缺失时必须 `unknown` | 内联 |
| `contribution_margin_rate` | `TypedValue[Decimal]` | 是 | 本地 Python | 贡献毛利率 | 毛利未知或售价无效时 `unknown` | 内联 |
| `break_even_units` | `TypedValue[Decimal]` | 是 | 本地 Python | 盈亏平衡销量 | 固定成本或边际贡献不足时 `unknown` | 内联 |

#### `UnitEconomicsResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleResultHeader` | 是 | M07 | 公共结果元数据 | 结果无效 | 是 |
| `target_currency` | `String` | 是 | 输入 | 结果币种 | 结果无效 | 是 |
| `scenario_results` | `List[UnitEconomicsScenarioResult]` | 是 | 本地 Python | 各售价情景结果 | 空列表时证据不足 | 是 |
| `exchange_rate_source_ref` | `Optional[UUID]` | 条件必填 | 输入 | 跨币种时的汇率来源 | 跨币种结果无效 | 是 |
| `profitable_scenario_ids` | `List[UUID]` | 是 | 本地 Python | 仅列完整成本已知且毛利为正的情景 | 无则空列表，不自动等同拒绝 | 是 |

### 8.6 M08 库存与供应链

#### `InventoryAnalysisInput`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleInputHeader` | 是 | M01/M02 | `module` 必须为 `M08` | 不得运行 | 是 |
| `inventory_input_ref` | `UUID` | 是 | M02 | 指向 `InventoryInputRecord` | `blocked` | 是 |
| `formula_config_version` | `String` | 是 | 配置 | 安全库存、补货点和覆盖天数公式版本 | 不得生成可复现结果 | 是 |
| `rounding_rule` | `String` | 是 | 配置 | 单位数取整规则 | 使用已批准配置，不在本文件虚构 | 是 |

#### `InventoryAnalysisResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ModuleResultHeader` | 是 | M08 | 公共结果元数据；`data_basis` 必须准确 | 结果无效 | 是 |
| `average_daily_sales` | `TypedValue[Decimal]` | 是 | 输入/本地 Python | 计算采用的平均日销量 | 未知则 `blocked` | 是 |
| `safety_stock_units` | `TypedValue[Decimal]` | 是 | 本地 Python | 安全库存 | 输入不足时 `unknown` | 是 |
| `reorder_point_units` | `TypedValue[Decimal]` | 是 | 本地 Python | 补货点 | 输入不足时 `unknown` | 是 |
| `inventory_coverage_days` | `TypedValue[Decimal]` | 是 | 本地 Python | 当前库存覆盖天数 | 无现货数据时 `unknown` | 是 |
| `service_level` | `TypedValue[Decimal]` | 是 | 输入 | 使用的服务水平 | 未知则不得计算安全库存 | 是 |
| `lead_time_days` | `TypedValue[Decimal]` | 是 | 输入 | 使用的采购提前期 | 未知则不得计算 | 是 |
| `formula_trace` | `Map[String,String]` | 是 | 本地 Python | 公式名、变量和版本的可读追踪，不保存可执行代码 | 缺失则验收失败 | 是 |
| `business_validity` | `Enum[validated_for_scenario,function_only,not_evaluable]` | 是 | 固定规则 | 真实数据/人工情景可为情景有效；标准 Demo 必须为 `function_only` | 缺失按 `not_evaluable` | 是 |
| `claim_limit` | `String` | 是 | 固定规则 | Demo 必须明确“仅证明公式功能，不构成真实备货建议” | 缺失不得生成报告 | 是 |

---

## 九、证据、假设、警告与错误

### 9.1 `EvidenceItem`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `evidence_id` | `UUID` | 是 | 系统 | 证据稳定标识 | 不得引用 | 是 |
| `task_id` | `UUID` | 是 | 请求 | 所属任务 | 证据无效 | 是 |
| `scenario_id` | `UUID` | 是 | 请求 | 所属情景 | 证据无效 | 是 |
| `evidence_type` | `Enum[data_metric,record_sample,document_excerpt,user_assumption,module_result,model_quality]` | 是 | 生产模块 | 证据类别 | 证据无效 | 是 |
| `module` | `Optional[ModuleCode]` | 否 | 生产模块 | 证据所属专业模块 | 共享假设可为空 | 是 |
| `source_ref` | `UUID` | 是 | 数据/文档/假设/结果 | 原始来源或上游结果引用 | 不得支持结论 | 是 |
| `locator` | `String` | 是 | 生产模块 | 行号、记录 ID、文档片段或指标路径 | 不得声称可追溯 | 是 |
| `summary` | `String` | 是 | 结构化结果/受限解释 | 简短证据说明，不新增事实 | 缺失则使用字段路径表达 | 是 |
| `observed_value` | `Optional[String]` | 否 | 数据/计算 | 供人工审查的值或摘要 | 保持 `null` | 是 |
| `authority_level` | `Optional[String]` | 否 | 来源配置 | 文档类证据权威等级 | 不得单独支持高风险否决 | 是 |
| `effective_at` | `Optional[Date]` | 否 | 来源 | 规则/费率生效日期 | 标记时效限制 | 是 |
| `retrieved_at` | `Optional[DateTime]` | 否 | 来源 | 数据/文档取得时间 | 标记时效限制 | 是 |
| `supports_claim_ids` | `List[String]` | 是 | 报告/模块 | 证据支持的结构化结论标识 | 无则空列表 | 是 |
| `content_hash` | `String` | 是 | 本地 Python | 被引用内容或结果哈希 | 证据不可复现 | 是 |

### 9.2 `AssumptionRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `assumption_id` | `UUID` | 是 | 系统 | 假设标识 | 不得引用 | 是 |
| `task_id` | `UUID` | 是 | 请求 | 所属任务 | 假设无效 | 是 |
| `scenario_id` | `UUID` | 是 | 请求 | 所属情景 | 假设无效 | 是 |
| `field_path` | `String` | 是 | 用户/系统 | 假设对应字段 | 不得应用假设 | 是 |
| `value` | `String` | 是 | 用户/Demo 配置 | 可审查的假设值表达 | 不得补造 | 是 |
| `unit` | `Optional[String]` | 否 | 用户/配置 | 单位或币种 | 数值假设不可计算 | 是 |
| `basis` | `DataBasis` | 是 | 用户/系统 | 真实、人工情景或 Demo | 缺失不得应用 | 是 |
| `provided_by` | `String` | 是 | 用户/系统 | 假设责任来源 | 不得进入审批 | 是 |
| `provided_at` | `DateTime` | 是 | 系统 | 提供时间 | 系统补充 | 是 |
| `source_ref` | `Optional[UUID]` | 否 | 来源 | 支持该假设的资料 | 无则明确为未证实假设 | 是 |

### 9.3 `IssueRecord`

警告和错误使用同一结构，通过 `severity` 区分；State 可分别建立 `warning_ids` 和 `error_ids` 索引。

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `issue_id` | `UUID` | 是 | 系统 | 问题标识 | 无法追踪问题 | 是 |
| `code` | `String` | 是 | 固定规则/模块 | 稳定问题代码 | 不得只保存自由文本 | 是 |
| `severity` | `IssueSeverity` | 是 | 固定规则 | 问题等级 | 缺失按 `error` | 是 |
| `module` | `Optional[ModuleCode]` | 否 | 发生位置 | 受影响模块 | 共享输入问题可为空 | 是 |
| `field_path` | `Optional[String]` | 否 | 校验器 | 受影响字段路径 | 数据集级问题可为空 | 是 |
| `message` | `String` | 是 | 固定模板 | 人工可读说明，不由 LLM 决定路由 | 缺失使用 `code` | 是 |
| `source_ref` | `Optional[UUID]` | 否 | 数据/结果 | 问题来源 | 降低可追溯性并警告 | 是 |
| `affected_metric_ids` | `List[String]` | 是 | 固定规则 | 被禁用或限制的指标 | 无则空列表 | 是 |
| `remediation` | `Optional[String]` | 否 | 固定规则 | 最小补数或修复动作 | 保持 `null` | 是 |
| `created_at` | `DateTime` | 是 | 系统 | 产生时间 | 系统补充 | 是 |

---

## 十、模块级与完整决策级证据门禁

### 10.1 `EvidenceGateResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `gate_result_id` | `UUID` | 是 | 系统 | 门禁结果标识 | 后续不得运行 | 是 |
| `task_id` | `UUID` | 是 | 请求 | 所属任务 | 结果无效 | 是 |
| `scenario_id` | `UUID` | 是 | 请求 | 所属情景 | 结果无效 | 是 |
| `request_version` | `Integer` | 是 | 请求 | 对应输入版本 | 过期门禁不得使用 | 是 |
| `scope` | `GateScope` | 是 | 运行模式 | 模块或完整决策门禁 | 缺失按失败处理 | 是 |
| `module` | `Optional[ModuleCode]` | 条件必填 | 运行范围 | `module_scope` 必填；完整门禁必须为空 | 结果无效 | 是 |
| `evidence_status` | `EvidenceStatus` | 是 | 本地 Python 固定规则 | 证据充分性 | 缺失按 `insufficient_evidence` | 是 |
| `evaluated_module_result_ids` | `Map[ModuleCode,Optional[UUID]]` | 是 | M09 | 被检查的模块结果；`null` 表示该模块因 `blocked`、失败或未产出结果 | 模块门禁必须包含所选模块且结果非空；完整门禁键必须覆盖 M03-M08，缺失结果保留 `null` 并写入缺口 | 是 |
| `missing_requirements` | `List[String]` | 是 | 固定规则 | 最小补数清单 | 无则空列表 | 是 |
| `prohibited_claims` | `List[String]` | 是 | 固定规则 | 当前不得输出的结论 | 无则空列表 | 是 |
| `manual_review_issue_ids` | `List[UUID]` | 是 | M09 | 需人工复核的问题 | 无则空列表 | 是 |
| `confidence_cap` | `Optional[Decimal]` | 否 | 固定配置 | 对报告置信度的上限，范围 0-1；公式待后续批准 | 未配置时不虚构上限 | 是 |
| `may_generate_report` | `Boolean` | 是 | 固定规则 | 模块 `limited` 可为真；证据不足时仅可生成缺口报告 | 缺失按 `false` | 是 |
| `may_calculate_decision` | `Boolean` | 是 | 固定规则 | 仅完整门禁 `sufficient` 可为真 | 缺失按 `false` | 是 |
| `rule_config_version` | `String` | 是 | 配置 | 门禁规则版本 | 不得复现 | 是 |
| `evaluated_at` | `DateTime` | 是 | 系统 | 检查时间 | 系统补充 | 是 |

### 10.2 门禁不变量

1. `module_scope + sufficient`：允许生成该模块专项报告；
2. `module_scope + limited`：允许生成受限专项报告，必须展示 `prohibited_claims`；
3. `module_scope + insufficient_evidence`：只生成模块缺口说明，不生成该模块确定结论；
4. `full_decision_scope + sufficient`：只有此组合允许计算 M10；
5. `full_decision_scope + limited/insufficient_evidence`：`may_calculate_decision=false`，不创建 `DecisionResult`；`GapReport.recommendation` 固定为 `insufficient_data`，总分不存在；
6. 专项模式下 `may_calculate_decision` 必须恒为 `false`。

---

## 十一、完整决策模型

### 11.1 `ScoreComponent`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `dimension` | `Enum[demand,competition,differentiation,profitability,logistics,compliance,inventory]` | 是 | 评分配置 | 七个固定维度之一 | 组件无效 | 随决策内联 |
| `score` | `Optional[Decimal]` | 是 | 本地 Python | 标准化分数；范围由后续评分配置冻结 | 不可计算时 `null` | 内联 |
| `weight` | `Optional[Decimal]` | 是 | 评分配置 | 当前配置权重 | 配置未批准时 `null` | 内联 |
| `computable` | `Boolean` | 是 | 固定规则 | 是否具备计算条件 | 缺失按 `false` | 内联 |
| `reason_codes` | `List[String]` | 是 | 评分/门禁规则 | 得分或不可计算原因 | 无则空列表 | 内联 |
| `module_result_ids` | `List[UUID]` | 是 | M10 | 支持该分项的结果 | 可计算时不得为空 | 内联 |
| `evidence_ids` | `List[UUID]` | 是 | M10 | 支持得分的证据 | 可计算时不得为空 | 内联 |

### 11.2 `VetoRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `veto_id` | `UUID` | 是 | 系统 | 否决记录标识 | 否决无效 | 随决策内联 |
| `rule_id` | `String` | 是 | 评分配置 | 明确否决规则 | 不得触发否决 | 内联 |
| `triggered` | `Boolean` | 是 | 本地 Python | 是否命中 | 缺失按 `false` 并报错 | 内联 |
| `reason` | `String` | 是 | 固定规则 | 人工可审查原因 | 命中时缺失则决策无效 | 内联 |
| `evidence_ids` | `List[UUID]` | 是 | 结构化证据 | 命中时至少一个；证据不足不得伪装为明确否决 | 无证据时转 `insufficient_data/hold` 并人工复核 | 内联 |
| `needs_manual_review` | `Boolean` | 是 | 固定规则 | 是否需要人工复核 | 缺失按 `true` | 内联 |

### 11.3 `DecisionResult`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `decision_id` | `UUID` | 是 | 系统 | 完整决策标识 | 不得生成决策报告 | 是 |
| `task_id` | `UUID` | 是 | 请求 | 所属任务 | 决策无效 | 是 |
| `scenario_id` | `UUID` | 是 | 请求 | 所属情景 | 决策无效 | 是 |
| `request_version` | `Integer` | 是 | 请求 | 对应输入版本 | 过期决策不得审批 | 是 |
| `gate_result_id` | `UUID` | 是 | M09 | 必须引用 `full_decision_scope + sufficient` 的门禁结果 | 非 `sufficient` 时不得创建 `DecisionResult` | 是 |
| `score_components` | `List[ScoreComponent]` | 是 | 本地 Python | 七个维度各一项 | 缺项时总分 `null` | 是 |
| `overall_score` | `Optional[Decimal]` | 是 | 本地 Python | 仅全部必需维度可计算且配置已批准时存在 | 保持 `null`，不得补平均值 | 是 |
| `recommendation` | `RecommendationStatus` | 是 | 固定评分/门禁规则 | 五种固定状态 | 证据不足时固定 `insufficient_data` | 是 |
| `vetoes` | `List[VetoRecord]` | 是 | 本地 Python | 否决检查结果 | 无规则命中仍保留已检查记录或空列表 | 是 |
| `recommended_price_min` | `Optional[MoneyValue]` | 否 | M07/M10 | 推荐价格下限 | 数据不足为 `null` | 是 |
| `recommended_price_max` | `Optional[MoneyValue]` | 否 | M07/M10 | 推荐价格上限，不得低于下限 | 数据不足为 `null` | 是 |
| `recommended_features` | `List[String]` | 是 | 结构化证据+受限表达 | 推荐规格/差异化方向，必须有证据 | 无证据为空列表 | 是 |
| `features_to_avoid` | `List[String]` | 是 | 结构化证据 | 应规避属性 | 无证据为空列表 | 是 |
| `main_risks` | `List[String]` | 是 | 模块结果 | 主要风险 | 无则空列表但不得声称无风险 | 是 |
| `data_gaps` | `List[String]` | 是 | 门禁 | 未解决的数据缺口 | 无则空列表 | 是 |
| `confidence` | `Optional[Decimal]` | 是 | 后续批准的固定规则 | 范围 0-1；未冻结公式前保持 `null` | 不虚构置信度 | 是 |
| `scoring_config_version` | `String` | 是 | 配置 | 权重、方向、阈值和否决规则版本 | 未批准配置时不得生成非 `insufficient_data` 决策 | 是 |
| `calculated_at` | `DateTime` | 是 | 系统 | 决策计算时间 | 系统补充 | 是 |

专项模式不得创建 `DecisionResult`，也不得在专项报告中出现其字段的替代品。

---

## 十二、报告模型

### 12.1 `ReportHeader`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `report_id` | `UUID` | 是 | 系统 | 报告标识 | 不得审核 | 是 |
| `report_version` | `Integer` | 是 | 系统 | 同一报告单调递增 | 不得覆盖旧版本 | 是 |
| `task_id` | `UUID` | 是 | 请求 | 所属任务 | 报告无效 | 是 |
| `scenario_id` | `UUID` | 是 | 请求 | 所属情景 | 报告无效 | 是 |
| `request_version` | `Integer` | 是 | 请求 | 使用的输入版本 | 过期报告不得接受 | 是 |
| `report_type` | `ReportType` | 是 | M11 | 专项、完整决策或缺口报告 | 报告无效 | 是 |
| `review_status` | `ReportReviewStatus` | 是 | M11/M12 | 新报告必须为 `needs_review` | 缺失按 `needs_review` | 是 |
| `title` | `String` | 是 | 固定模板/受限 LLM | 必须明显区分报告类型和范围 | 使用固定模板标题 | 是 |
| `claim_scope` | `String` | 是 | AnalysisScope/门禁 | 报告允许声明的范围 | 不得生成报告 | 是 |
| `generated_at` | `DateTime` | 是 | 系统 | 生成时间 | 系统补充 | 是 |
| `content_ref` | `String` | 是 | 存储层 | Markdown 内容引用 | 不得导出 | 是 |
| `content_hash` | `String` | 是 | 本地 Python | 报告内容哈希 | 不得审批 | 是 |
| `evidence_ids` | `List[UUID]` | 是 | 模块/M11 | 报告引用证据 | 无证据只允许 gap_report | 是 |
| `assumption_ids` | `List[UUID]` | 是 | 输入/结果 | 报告披露假设 | 无则空列表 | 是 |
| `warning_ids` | `List[UUID]` | 是 | 结果/门禁 | 报告披露警告 | 无则空列表 | 是 |
| `prohibited_claims` | `List[String]` | 是 | 门禁 | 报告生成器必须检查的禁用结论 | 无则空列表 | 是 |

### 12.2 `ModuleReport`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ReportHeader` | 是 | M11 | `report_type=module_report` | 报告无效 | 是 |
| `module` | `ModuleCode` | 是 | 请求 | 只能是所选单模块 | 报告无效 | 是 |
| `module_result_id` | `UUID` | 是 | M03-M08 | 专项模块结果 | 不得生成结论 | 是 |
| `gate_result_id` | `UUID` | 是 | M09 | 模块级门禁 | 不得生成报告 | 是 |
| `data_readiness_id` | `UUID` | 是 | M02 | 数据三态及限制 | 不得生成报告 | 是 |
| `result_summary` | `Map[String,Any]` | 是 | 结构化模块结果 | 只包含该模块关键结构化摘要 | 空映射时仅可生成缺口说明 | 是 |
| `limitations` | `List[String]` | 是 | 结果/门禁 | 数据、样本、模型和范围限制 | 无则空列表 | 是 |
| `recommended_data_actions` | `List[String]` | 是 | 固定规则 | 最小补数动作 | 无则空列表 | 是 |

专项报告禁止字段：`overall_score`、`recommendation`、跨模块否决结论、未运行模块结果和完整市场进入建议。

### 12.3 `DecisionReport`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ReportHeader` | 是 | M11 | `report_type=decision_report` | 报告无效 | 是 |
| `full_gate_result_id` | `UUID` | 是 | M09 | 完整门禁且必须 `sufficient` | 改为 `gap_report` | 是 |
| `module_result_ids` | `Map[ModuleCode,UUID]` | 是 | M03-M08 | 必须覆盖 M03-M08 | 缺任一项改为 `gap_report` | 是 |
| `decision_id` | `UUID` | 是 | M10 | 完整决策结果 | 改为 `gap_report` | 是 |
| `executive_summary` | `String` | 是 | 结构化结果+受限 LLM | 不得改变推荐状态和数值 | 使用固定模板摘要 | 是 |
| `market_positioning` | `Optional[String]` | 否 | 结构化证据+受限 LLM | 目标人群和价值定位；必须映射证据 | 无充分证据时保持 `null` | 是 |
| `product_spec_recommendations` | `List[String]` | 是 | M04-M06 证据+受限表达 | 推荐保留、强化或规避的规格 | 无证据为空列表 | 是 |
| `differentiation_directions` | `List[String]` | 是 | M03/M04 证据+受限表达 | 差异化方向 | 无证据为空列表 | 是 |
| `listing_selling_points` | `List[String]` | 是 | 已验证证据+受限 LLM | Listing 卖点草案，不得新增产品事实 | 无证据为空列表 | 是 |
| `pricing_summary` | `Optional[String]` | 否 | M03/M07/DecisionResult | 价格区间和成本限制的可读说明 | 无可靠价格结果时保持 `null` | 是 |
| `strategy_evidence_map` | `Map[String,List[UUID]]` | 是 | M11 | 每项策略/卖点到证据 ID 的映射 | 无映射的策略不得进入报告 | 是 |
| `recommended_actions` | `List[String]` | 是 | 决策结果/受限表达 | 与五种建议状态一致的下一步动作 | 无则空列表 | 是 |
| `limitations` | `List[String]` | 是 | 模块/门禁 | 全部关键限制 | 无则空列表 | 是 |

### 12.4 `GapReport`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `header` | `ReportHeader` | 是 | M11 | `report_type=gap_report` | 报告无效 | 是 |
| `gate_result_id` | `UUID` | 是 | M09 | 未通过的模块或完整门禁 | 报告无效 | 是 |
| `affected_modules` | `List[ModuleCode]` | 是 | 门禁 | 证据不足模块 | 空列表时报告无意义 | 是 |
| `missing_requirements` | `List[String]` | 是 | 门禁 | 结构化缺口 | 空列表时报告无意义 | 是 |
| `available_partial_results` | `Map[ModuleCode,UUID]` | 是 | 已运行模块 | 可审查但不得外推的结果引用 | 无则空映射 | 是 |
| `next_data_actions` | `List[String]` | 是 | 固定规则 | 最小补数路径 | 无则空列表 | 是 |
| `recommendation` | `RecommendationStatus` | 条件必填 | 固定规则 | 完整范围 gap_report 必须为 `insufficient_data`；模块范围不得创建此字段语义 | 完整范围固定补为 `insufficient_data` | 是 |

---

## 十三、用户审批模型

### 13.1 `ApprovalRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `approval_id` | `UUID` | 是 | 系统 | 审批记录标识 | 不得改变报告状态 | 是 |
| `report_id` | `UUID` | 是 | 报告 | 被审核报告 | 不得审批 | 是 |
| `report_version` | `Integer` | 是 | 报告 | 被审核的精确版本 | 版本不一致则拒绝动作 | 是 |
| `action` | `ApprovalAction` | 是 | 用户 | 显式审批动作 | 保持 `needs_review` | 是 |
| `actor_id` | `String` | 是 | 用户身份 | 执行动作者 | 不得审批 | 是 |
| `explicit_confirmation` | `Boolean` | 是 | 用户界面/请求 | `accept` 时必须为 `true`；系统不得默认填 `true` | 不接受报告 | 是 |
| `comment` | `Optional[String]` | 否 | 用户 | 审核说明 | 可为空 | 是 |
| `change_requests` | `List[String]` | 是 | 用户 | `request_changes` 时至少一项 | 动作无效 | 是 |
| `requested_data` | `List[String]` | 是 | 用户 | `request_data` 时至少一项 | 动作无效 | 是 |
| `rejection_reason` | `Optional[String]` | 条件必填 | 用户 | `reject` 时必填 | 动作无效 | 是 |
| `resulting_status` | `ReportReviewStatus` | 是 | 固定规则 | 动作映射后的报告状态 | 不得直接接受 | 是 |
| `created_scenario_id` | `Optional[UUID]` | 条件必填 | 系统 | `create_scenario` 时的新情景 | 动作无效 | 是 |
| `decided_at` | `DateTime` | 是 | 系统 | 审批时间 | 系统补充 | 是 |

### 13.2 审批状态不变量

| 用户动作 | 合法前置状态 | 结果状态 | 额外要求 |
|---|---|---|---|
| `accept` | `needs_review` | `accepted` | `explicit_confirmation=true`，报告版本必须仍为当前版本 |
| `request_changes` | `needs_review` | `changes_requested` | `change_requests` 非空；新报告形成新版本并重新进入 `needs_review` |
| `request_data` | `needs_review` | `data_requested` | `requested_data` 非空；只重跑受影响模块 |
| `reject` | `needs_review` | `rejected` | 必须记录拒绝原因 |
| `create_scenario` | `needs_review` | `superseded` | 新建 `scenario_id`，不得覆盖原报告 |

不得存在“生成报告后自动写入 `ApprovalRecord(action=accept)`”的系统路径。

---

## 十四、持久化 State 与运行记录

### 14.1 `ProductResearchState`

该模型是持久化任务状态的领域契约，不等同于 LangGraph 实现类。

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `state_version` | `Integer` | 是 | 系统 | 乐观并发/版本追踪，单调递增 | 不得覆盖状态 | 是 |
| `request` | `AnalysisRequest` | 是 | M01 | 当前请求快照 | 不得运行 | 是 |
| `business_status` | `BusinessStatus` | 是 | 固定业务规则/M12 | 用户可见业务闭环状态 | 缺失按 `draft`，不得自动接受 | 是 |
| `data_asset_refs` | `List[UUID]` | 是 | 数据登记 | 原始资产引用 | 无则空列表 | 是 |
| `clean_dataset_refs` | `List[UUID]` | 是 | M02 | 清洗后数据引用 | 无则空列表 | 是 |
| `readiness_by_module` | `Map[ModuleCode,UUID]` | 是 | M02 | 本次所选/必需模块的就绪结果 | 专项仅含所选模块；完整模式应覆盖 M03-M08 | 是 |
| `module_result_ids` | `Map[ModuleCode,UUID]` | 是 | M03-M08 | 已完成专业模块结果 | 未运行模块不得创建空结果 | 是 |
| `gate_result_ids` | `List[UUID]` | 是 | M09 | 模块级和完整门禁结果 | 无则空列表 | 是 |
| `decision_id` | `Optional[UUID]` | 条件必填 | M10 | 仅完整模式且完整门禁 `sufficient` 时存在 | 专项或完整门禁不足时必须为 `null` | 是 |
| `report_ids` | `List[UUID]` | 是 | M11 | 全部报告版本引用 | 无则空列表 | 是 |
| `current_report_id` | `Optional[UUID]` | 否 | M11/M12 | 当前待审或已审报告 | 无报告时 `null` | 是 |
| `approval_ids` | `List[UUID]` | 是 | M12 | 显式用户动作记录 | 无则空列表 | 是 |
| `evidence_ids` | `List[UUID]` | 是 | 各模块 | 证据索引 | 无则空列表 | 是 |
| `assumption_ids` | `List[UUID]` | 是 | 用户/系统 | 假设索引 | 无则空列表 | 是 |
| `warning_ids` | `List[UUID]` | 是 | 各阶段 | 警告索引 | 无则空列表 | 是 |
| `error_ids` | `List[UUID]` | 是 | 各阶段 | 错误索引 | 无则空列表 | 是 |
| `runtime` | `RuntimeRecord` | 是 | 运行系统 | 状态、计数、版本和时间 | 不得宣称运行完成 | 是 |
| `updated_at` | `DateTime` | 是 | 系统 | 最后更新时间 | 系统补充 | 是 |

### 14.2 `RuntimeRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `run_id` | `UUID` | 是 | 系统 | 本次执行标识 | 不得运行 | 是 |
| `status` | `ExecutionStatus` | 是 | 运行系统 | 整体执行状态 | 缺失按 `failed` | 是 |
| `current_stage` | `String` | 是 | 运行系统 | 业务阶段名称，不在本步骤定义 Node | 缺失使用空字符串 | 是 |
| `module_executions` | `Map[ModuleCode,ModuleExecutionRecord]` | 是 | 运行系统 | 仅记录实际选择/运行模块 | 未选择模块不得创建伪完成记录 | 是 |
| `started_at` | `Optional[DateTime]` | 是 | 系统 | 开始时间 | 未开始可为 `null` | 是 |
| `completed_at` | `Optional[DateTime]` | 是 | 系统 | 完成/失败时间 | 运行中为 `null` | 是 |
| `llm_calls_total` | `Integer` | 是 | 运行计数 | 全任务 LLM 调用数 | 使用 0 | 是 |
| `data_processing_llm_calls` | `Integer` | 是 | 运行计数 | M02、数值计算和路由中必须恒为 0 | 非 0 即验收失败 | 是 |
| `local_ml_run_ids` | `List[UUID]` | 是 | 本地模型 | 本次本地 ML 运行引用 | 无则空列表 | 是 |
| `operation_counts` | `Map[String,Integer]` | 是 | 运行系统 | 本地计算、检索、报告等操作计数 | 空映射 | 是 |
| `stage_timings_ms` | `Map[String,Integer]` | 是 | 运行系统 | 各业务阶段耗时 | 未记录阶段省略 | 是 |
| `data_versions` | `Map[UUID,String]` | 是 | 数据引用 | 资产/清洗数据版本 | 缺失不得声明可复现 | 是 |
| `config_versions` | `Map[String,String]` | 是 | 配置 | 校验、模型、公式、门禁、评分配置版本 | 缺失对应结果不可复现 | 是 |
| `token_usage` | `Map[String,Integer]` | 是 | LLM Provider | 仅记录确实发生的语义/报告调用 | 无调用为空映射 | 是 |

### 14.3 `ModuleExecutionRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `module` | `ModuleCode` | 是 | 运行范围 | 模块标识 | 记录无效 | 随 Runtime 内联 |
| `status` | `ExecutionStatus` | 是 | 运行系统 | 实际执行状态 | 缺失按 `failed` | 内联 |
| `readiness_id` | `Optional[UUID]` | 条件必填 | M02 | 实际运行前必须存在 | 未开始可为空；运行后缺失即无效 | 内联 |
| `result_id` | `Optional[UUID]` | 条件必填 | 模块 | 完成时必须存在 | 未完成为 `null` | 内联 |
| `started_at` | `Optional[DateTime]` | 是 | 系统 | 模块开始时间 | 未开始可为空 | 内联 |
| `completed_at` | `Optional[DateTime]` | 是 | 系统 | 模块结束时间 | 未结束可为空 | 内联 |
| `failure_issue_id` | `Optional[UUID]` | 条件必填 | 运行系统 | `failed` 时必须存在 | 失败记录无效 | 内联 |

### 14.4 State 明确不保存

| 对象 | 原因 | State 中替代内容 |
|---|---|---|
| 大型 DataFrame 或整份 CSV | 体积大、难持久化、易造成版本混乱 | `DataAssetRef` / `CleanDatasetRef` |
| 原始评论、商品或费率全量记录 | 可能含隐私且不适合跨阶段复制 | 数据集引用、记录数、哈希、质量摘要 |
| 全量 Embedding 矩阵 | 体积大且依赖模型版本 | 向量存储引用（后续实现决定）和 `LocalMLRunMetadata` |
| 模型实例或 tokenizer | 不可序列化且不属于业务状态 | 模型名称、版本、参数和运行 ID |
| 数据库连接、文件句柄、API 客户端 | 运行期资源 | 不进入 State |
| LLM/外部服务密钥 | 安全风险 | 不进入任何业务模型 |
| 临时中间数组和缓存 | 可重算且无业务审计价值 | 最终结构化结果与哈希 |
| 报告完整 Markdown 正文 | 版本较大且单独审核 | `content_ref`、`content_hash`、摘要与审核状态 |

---

## 十五、结果血缘与变更契约

### 15.1 `LineageRecord`

| 字段名 | 类型 | 必填 | 来源 | 含义与校验 | 缺失时处理 | 持久化 State |
|---|---|---:|---|---|---|---:|
| `lineage_id` | `UUID` | 是 | 系统 | 血缘记录标识 | 产物不可声明可复现 | 仅引用 |
| `artifact_type` | `String` | 是 | 生产模块 | 清洗数据、模块结果、决策或报告 | 记录无效 | 仅引用 |
| `artifact_id` | `UUID` | 是 | 生产模块 | 产物标识 | 记录无效 | 仅引用 |
| `input_ids` | `List[UUID]` | 是 | 生产模块 | 直接输入对象 | 无输入时必须说明为根资产 | 仅引用 |
| `input_hashes` | `Map[UUID,String]` | 是 | 本地 Python | 输入内容哈希 | 不得复现 | 仅引用 |
| `config_versions` | `Map[String,String]` | 是 | 配置 | 使用的规则/模型/公式版本 | 不得复现 | 仅引用 |
| `output_hash` | `String` | 是 | 本地 Python | 产物哈希 | 不得验证一致性 | 仅引用 |
| `created_at` | `DateTime` | 是 | 系统 | 产物时间 | 系统补充 | 仅引用 |

### 15.2 变更与失效规则

| 变更 | 必须失效/重算 | 不必重算 |
|---|---|---|
| 售价、成本、费率、汇率或物流费用 | M07、相关门禁、M10、报告 | 无关专项模块 |
| 重量、尺寸或特殊属性 | M06、可能受影响的 M05/M07、完整门禁、M10、报告 | M03/M04，除非范围同时变化 |
| 目标市场或品类 | 新建情景；M03-M08、门禁、决策、报告全部重新评估 | 原情景保留，不覆盖 |
| 商品数据版本 | M03、相关门禁、完整决策和报告 | 独立评论专项（未引用商品基准时） |
| 评论数据版本或本地模型配置 | M04、相关门禁、完整决策和报告 | 其他不引用评论的专项 |
| 库存输入或公式配置 | M08、完整门禁、M10、报告 | 其他专项模块 |
| 仅修改报告措辞 | 新报告版本和重新审批 | 底层结构化数值、门禁、决策不得改变 |

所有失效产物保留历史引用并标记 `superseded`，不得静默覆盖。

---

## 十六、现有评论文件到规范模型的映射

当前 `data/shopee_comment_datasets_annotated.csv` 只用于隔离的评论 POC；本步骤不分析评论内容。

| 当前字段 | 规范字段/处理 | 状态与限制 |
|---|---|---|
| `Username` | 不进入 `ReviewRecord`；按隐私规则删除或散列后仅用于去重辅助 | 隐私处理规则未确认，正式使用前必须解决 |
| `Rating` | `ReviewRecord.rating` | 本地 Python 转为数值并检查范围；只支持评论级评分分布 |
| `Date and Time` | `ReviewRecord.review_time` | 本地 Python 解析；不得当作 `collected_at` |
| `Comment` | `ReviewRecord.review_text` | 空文本剔除；不得把字段内容用于猜测市场或商品 |
| `label` | `ReviewRecord.existing_label` | 标签字典未确认，不得等同本地聚类主题或作为正确答案 |
| 缺失 `review_id` | 仅在明确配置稳定 ID 规则后确定性生成 | 无规则时降级并披露去重限制 |
| 缺失 `product_id` | 保持 `null` | 禁止商品级评论量、商品比较和候选品外推 |
| 缺失 `market` | 保持 `null` | 禁止指定 Shopee 市场结论 |
| 缺失 `source`/`collected_at` | 由 `DataSourceDescriptor` 单独登记，不从评论文本猜测 | 许可/采集信息未确认前只能隔离 POC |

---

## 十七、核心跨字段校验规则

| ID | 校验规则 | 失败结果 |
|---|---|---|
| DS-01 | `run_mode=module_analysis` 时必须且只能有一个 `selected_module` | 请求 `blocked` |
| DS-02 | `run_mode=full_decision` 时 `selected_module=null`，完整门禁必须检查 M03-M08 | 请求或门禁失败 |
| DS-03 | `ReadinessStatus=ready/degraded` 必须有可用清洗数据和至少一个 `available_metric` | 改为 `blocked` |
| DS-04 | `ReadinessStatus=degraded` 必须至少有一个警告、禁用指标或限制 | 状态不合法 |
| DS-05 | `ReadinessStatus=blocked` 不得创建成功的模块结果 | 执行契约失败 |
| DS-06 | M02、数据清洗、数值计算、门禁和路由的 `llm_calls` 必须为 0 | 验收失败 |
| DS-07 | `ValueStatus=known` 必须有值；其他值状态必须为 `null` | 字段校验失败 |
| DS-08 | 金额跨币种计算必须有带时点的汇率来源 | 对应情景不可计算 |
| DS-09 | 评论级 `rating` 不得写入 M03 商品级评分分布 | 模块结果无效 |
| DS-10 | 评论缺 `product_id/market` 时允许 M04 数据集专项，但必须禁止商品/市场外推 | 门禁追加禁止结论 |
| DS-11 | M07 至少一个售价情景来自 M01 用户声明；受控 D1 技术演示可使用 `demo/request.json` 中显式标记 `demo_only` 的虚拟用户声明售价；M02 只校验成本/费率可用性 | 输入契约失败 |
| DS-12 | M08 `basis=standard_demo` 时 `business_validity=function_only` 且必须包含 Demo 限制 | 结果不得出报告 |
| DS-13 | 完整门禁非 `sufficient` 时不得创建 `DecisionResult`；`GapReport` 必须使用 `insufficient_data` 且不得出现总分 | 决策/报告无效 |
| DS-14 | 专项模式不得创建 `DecisionResult`，专项报告不得包含综合评分或完整建议 | 报告验收失败 |
| DS-15 | `DecisionReport` 必须覆盖 M03-M08 结果和 `sufficient` 完整门禁；仅当已批准的 `technical_demo_sufficient=true` 时，标准 Demo 可满足技术演示门禁，报告仍必须标记 `demo_only`，不得形成真实业务结论 | 改为 `GapReport` |
| DS-16 | 所有新报告初始状态必须为 `needs_review` | 报告状态重置并记录错误 |
| DS-17 | 只有显式 `ApprovalAction=accept` 且 `explicit_confirmation=true` 可产生 `accepted` | 保持 `needs_review` |
| DS-18 | 被修改、补数或新建情景影响的结果必须新建版本，不得覆盖原审批对象 | 版本契约失败 |

---

## 十八、持久化与数据最小化矩阵

| 对象 | 是否持久化 | 保存方式 | 目的 |
|---|---:|---|---|
| `AnalysisRequest` / `AnalysisScope` | 是 | State 内联 | 恢复任务和确认范围 |
| `DataSourceDescriptor` | 是 | 独立对象，State 保存引用 | 来源、许可和时效审计 |
| `RawDataRecord` | 是，但不进 State | 原始数据层 | 保真、重放和问题定位 |
| `ProductRecord` 等规范记录 | 是，但不进 State | 清洗数据层 | 分析与复现 |
| `DataProfile` / `DataReadinessResult` | 是 | 摘要内联+引用 | 自动降级和人工审查 |
| `LocalMLRunMetadata` | 是 | 独立记录，State 保存 ID | 模型结果复现 |
| M03-M08 结构化结果 | 是 | 小结果可内联，统一以 ID/哈希索引 | 报告、门禁和重算 |
| `EvidenceItem` / `AssumptionRecord` / `IssueRecord` | 是 | 独立记录，State 保存 ID | 可追溯性 |
| `DecisionResult` | 是，仅完整模式 | State 保存 ID | 完整决策与审批 |
| 报告正文 | 是，但不内联 State | Markdown 对象+哈希 | 版本化审核与导出 |
| `ApprovalRecord` | 是 | 不可变追加记录 | 证明用户显式审批 |
| 全量 Embedding、模型实例和临时对象 | 不进业务 State | 运行/向量存储按后续实现决定 | 控制体积与耦合 |

---

## 十九、已确认项与保留配置项

### 19.1 已在本文件冻结

- 两种运行模式和单模块选择约束；
- M03-M08 模块输入/输出边界；
- `ready/degraded/blocked` 数据就绪三态及最小输出；
- 数据处理与本地机器学习运行的可追溯字段；
- `sufficient/limited/insufficient_evidence` 两级门禁语义；
- 五种完整建议状态；
- M08 P1 库存结果及 Demo 隔离语义；
- 专项、完整决策、缺口三类报告契约；
- 报告强制人工显式审批规则；
- State 只保存引用和结构化小对象的边界。

### 19.2 后续只能通过版本化配置确认，不得在实现中猜测

1. 商品、评论和文档的最低样本阈值；
2. 七个评分维度的方向、标准化区间、权重和建议切分阈值；
3. 置信度计算公式；
4. 高风险且政策证据不足时 `hold`、`insufficient_data` 与 `reject` 的具体映射；
5. 价格区间是否固定采用下限、中位和上限三个情景；
6. 评论现有 `label` 的字典、生成方式和质量标准；
7. 现有评论文件的许可、市场、商品和时间范围；
8. 物流体积重除数、费率、税费、退货和其他成本的权威来源；
9. 库存服务水平、公式参数和取整规则；
10. 最终市场进入批准人的具体业务角色。

这些未确认项不会改变本文件的数据对象边界；缺失时按相应 `unknown`、`degraded`、`insufficient_evidence` 或 `insufficient_data` 处理。

---

## 二十、本步骤完成标准

- 已定义用户请求、运行模式和分析范围模型；
- 已定义来源登记、原始记录、清洗数据引用、质量摘要和三态就绪结果；
- 已定义商品、评论、政策、物流费率、成本费率和库存输入的规范记录；
- 已定义 M03-M08 的独立输入与结构化输出；
- 已定义证据、假设、警告、错误以及模块级/完整决策级门禁；
- 已定义五种状态的完整决策模型，并禁止专项模式产生综合决策；
- 已冻结专项报告、完整决策报告和缺口报告字段边界；
- 已定义强制用户显式审批模型，不存在自动 `accepted`；
- 已定义本地机器学习运行元数据和 LLM 禁止进入的数据/计算边界；
- 已将 M08 作为 P1 完整契约并区分真实、人工情景和标准 Demo；
- 已定义 State 的保存与不保存内容、版本、血缘和失效规则；
- 未提前设计 Tool、Service、Node、Graph、API、数据库表或代码目录；
- 本文件经人工审查后，Work Step 5 可据此生成 `docs/ToolContracts.md`。
