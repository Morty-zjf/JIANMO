# Cross-border Product Intelligence Agent Tool 与 Service 契约

## 文档信息

| 项目 | 内容 |
|---|---|
| 对应阶段 | Work Step 5：设计 Tool 和 Service 契约 |
| 输入材料 | `docs/DesignReview.md`、`docs/V0ProjectBaseline.md`、`docs/ModulePlan.md`、`docs/DataSchema.md` |
| 固定输出 | `docs/ToolContracts.md` |
| 设计目标 | 冻结每项业务能力的调用边界、输入输出、错误语义、独立运行方式和 Python/本地 ML/LLM 分工 |
| 不包含 | LangGraph Node、条件边、Graph、Checkpoint、API 路由、代码目录和具体第三方库选型 |
| 状态 | 待人工审查 |

## 一、职责边界

### 1.1 Tool 与 Service 的定义

| 类型 | 责任 | 约束 |
|---|---|---|
| Tool | 完成一个可独立验证的确定性操作或一次受限模型调用 | 输入输出明确；不得隐式改变任务范围；确定性 Tool 不调用 LLM |
| Service | 组合多个 Tool 完成一个完整业务能力 | 只编排本模块所需能力；不得代替运行时 Graph；必须保留每个 Tool 的错误和血缘 |
| Adapter | 将外部或企业数据转换为 M02 可接入的数据资产 | P2 边界；未授权时不得真实调用；不包含业务分析算法 |

### 1.2 冻结的计算分工

- 本地 Python：请求校验、文件解析、字段映射、清洗、类型转换、去重、单位归一、统计、成本、物流、库存、评分、门禁和状态判断；
- 本地机器学习：Embedding、聚类、分类、语言识别和适用的异常检测，并输出 `LocalMLRunMetadata`；
- LLM：可选主题命名、结构化证据解释、策略表达和报告语言组织；
- 检索：只返回已有文档片段、来源、时间和权威等级；不得用语言模型记忆补齐事实；
- 用户：显式接受、修改、补数、拒绝或新建情景；任何 Service 不得代替用户审批。

### 1.3 LLM 禁止区

下列契约的 LLM 调用次数必须为 0：M01 请求校验、M02 全部数据操作、M03 市场统计、M04 的统计/Embedding/聚类、M05 检索与规则判断、M06 物流计算、M07 单位经济性、M08 库存计算、M09 证据门禁、M10 评分与否决、M12 审批状态转换。

LLM 不得：猜测字段映射、补造来源/市场/商品 ID、把未知写成 0、修改聚类或数值、创建证据、改变建议状态、绕过禁止结论或自动生成 `accept` 动作。

---

## 二、统一调用语义

### 2.1 业务不足与系统错误分离

| 情况 | 返回方式 | 是否抛系统错误 |
|---|---|---:|
| 数据部分不足但核心能力可运行 | 返回 `degraded`、禁用指标和 `IssueRecord` | 否 |
| 数据不满足模块最低输入 | 返回 `blocked` 或 `insufficient_evidence` | 否 |
| 未知成本、费率或库存输入 | 使用 `TypedValue/MoneyValue.status=unknown` | 否 |
| 文件不可解析、Schema 不兼容 | 记录阻断性 `IssueRecord` | 否；Service 正常返回结构化失败 |
| 程序缺陷、存储不可访问、结果哈希不一致 | 抛契约系统错误并记录 `IssueRecord` | 是 |
| LLM 超时或不可用 | 保留结构化结果，使用确定性模板/主题 ID 降级 | 否，除非用户明确只接受 LLM 表达 |

### 2.2 通用错误代码

| 错误代码 | 含义 | 默认处理 |
|---|---|---|
| `CONTRACT_VALIDATION_ERROR` | 输入不符合 `docs/DataSchema.md` | 不执行核心逻辑，返回字段路径 |
| `VERSION_MISMATCH` | 请求、数据、配置或报告版本不一致 | 拒绝使用过期对象 |
| `UNSUPPORTED_FORMAT` | 文件或文档格式不支持 | M02 对目标模块返回 `blocked` |
| `FIELD_MAPPING_REQUIRED` | 固定规则无法确定字段映射 | 要求显式配置，不调用 LLM |
| `SOURCE_PERMISSION_MISSING` | 来源或许可未确认 | 正式运行 `blocked`；隔离 POC 按范围限制 |
| `PRIVACY_RULE_BLOCKED` | 隐私规则禁止处理 | 目标模块 `blocked` |
| `CONFIG_NOT_APPROVED` | 评分、公式或规则配置未冻结 | 不计算受影响结果 |
| `INSUFFICIENT_EVIDENCE` | 证据不足 | 返回门禁/缺口结果，不伪造结论 |
| `LOCAL_MODEL_FAILURE` | 本地模型加载、内存或推理失败 | 保留统计结果，主题能力降级或阻断 |
| `LOCAL_MODEL_QUALITY_UNAVAILABLE` | 无法计算模型质量指标 | 标记限制，不虚构指标 |
| `LLM_UNAVAILABLE` | 可选语义调用失败 | 使用确定性回退，不改变结构化结果 |
| `RESULT_INTEGRITY_ERROR` | 输出与输入哈希/血缘不一致 | 结果作废并停止下游使用 |
| `APPROVAL_REQUIRED` | 未显式批准即尝试导出已审核报告 | 拒绝导出 |
| `APPROVAL_VERSION_CONFLICT` | 审批对象不是当前报告版本 | 拒绝审批 |
| `EXPORT_INTEGRITY_ERROR` | 导出内容哈希与已审报告不一致 | 拒绝导出 |

### 2.3 超时和重试策略

本步骤冻结行为，不虚构具体毫秒数；数值预算由 Work Step 6 在架构级统一设置。

| 策略 ID | 适用能力 | 超时行为 | 重试行为 |
|---|---|---|---|
| `P_LOCAL_PURE` | 校验、统计、物流、成本、库存、门禁、评分 | 服从调用者统一执行期限；超时记录系统错误 | Tool 内不自动重试；相同输入、数据哈希和配置可安全重跑 |
| `P_LOCAL_IO` | 文件读取、快照写入、报告保存、导出 | 超时前不提交不完整产物；写入必须原子化 | 先按内容哈希检查是否已完成，再进行幂等重试；解析错误不重试 |
| `P_LOCAL_ML` | 本地 Embedding、聚类、分类 | 超时/内存不足返回 `LOCAL_MODEL_FAILURE` | 不自动改变模型、参数、随机种子或样本；原配置可显式重跑 |
| `P_LOCAL_RETRIEVAL` | 本地政策/规则检索 | 超时返回已有可验证片段或证据不足 | 不改变查询含义自动重试；索引不可用可在修复后重跑 |
| `P_LLM_OPTIONAL` | 主题命名、报告语言组织 | 超时返回 `LLM_UNAVAILABLE` 并使用确定性模板 | 不进行开放式循环重试；不得通过改写输入扩大事实范围 |
| `P_EXTERNAL_P2` | M13/M14 未来 Adapter | 当前不真实调用 | 未来只对幂等、瞬态失败按已批准配置重试；鉴权/许可错误不重试 |

### 2.4 副作用等级

| 等级 | 定义 | 示例 |
|---|---|---|
| `none` | 纯读取或纯计算，不改变外部状态 | 统计、聚类、门禁、评分 |
| `artifact_write` | 生成不可变数据/报告产物 | 原始/清洗快照、Markdown 报告 |
| `audit_append` | 追加不可变业务记录 | `ApprovalRecord` |
| `user_export` | 将已审批内容复制为用户文件 | Markdown 导出 |

---

## 三、契约清单

| ID | 名称 | 类型 | 对应模块 | 主要执行方式 | MVP |
|---|---|---|---|---|---:|
| TC-01 | `validate_analysis_request` | Tool | M01 | 本地 Python | 是 |
| TC-02 | `register_data_asset` | Tool | M02 | 本地 Python + 文件 I/O | 是 |
| TC-03 | `normalize_dataset` | Tool | M02 | 本地 Python | 是 |
| TC-04 | `profile_dataset` | Tool | M02 | 本地 Python | 是 |
| TC-05 | `evaluate_module_readiness` | Tool | M02 | 本地 Python 固定规则 | 是 |
| SC-02 | `prepare_module_data` | Service | M02 | 组合 TC-02 至 TC-05 | 是 |
| TC-06 | `calculate_market_benchmark` | Tool | M03 | 本地 Python | 是 |
| TC-07 | `embed_reviews_local` | Tool | M04 | 本地机器学习 | 是 |
| TC-08 | `cluster_reviews_local` | Tool | M04 | 本地机器学习 + Python 统计 | 是 |
| TC-09 | `calculate_review_insights` | Tool | M04 | 本地 Python | 是 |
| TC-10 | `name_review_topics` | Tool | M04/M11 | 可选 LLM | 是，可降级 |
| SC-04 | `analyze_reviews` | Service | M04 | 组合 TC-07 至 TC-10 | 是 |
| TC-11 | `retrieve_compliance_evidence` | Tool | M05 | 本地检索 + 固定规则 | 是 |
| TC-12 | `assess_logistics_fit` | Tool | M06 | 本地 Python | 是 |
| TC-13 | `calculate_unit_economics` | Tool | M07 | 本地 Python | 是 |
| TC-14 | `calculate_inventory_metrics` | Tool | M08 | 本地 Python | 是，P1 强制验收 |
| TC-15 | `evaluate_evidence_gate` | Tool | M09 | 本地 Python 固定规则 | 是 |
| TC-16 | `calculate_opportunity_decision` | Tool | M10 | 本地 Python 固定规则 | 是，仅完整模式 |
| TC-17 | `compose_report_narrative` | Tool | M11 | 可选 LLM | 是，可降级 |
| SC-11 | `build_report` | Service | M11 | 确定性模板 + 可选 TC-17 | 是 |
| TC-18 | `record_user_approval` | Tool | M12 | 本地 Python + 审计追加 | 是 |
| TC-19 | `export_approved_report` | Tool | M12 | 本地 Python + 文件 I/O | 是 |
| AD-13 | `authorized_shopee_data_adapter` | Adapter | M13 | 未来授权 API | 否，P2 边界 |
| AD-14 | `external_business_data_adapter` | Adapter | M14 | 未来授权 API/企业数据 | 否，P2 边界 |

---

## 四、契约辅助输入与输出

以下对象只承担调用边界，不替代 `docs/DataSchema.md` 的领域模型。

### 4.1 `DataPreparationRequest`

| 字段 | 类型 | 规则 |
|---|---|---|
| `request` | `AnalysisRequest` | 必须已经通过 TC-01 |
| `module` | `ModuleCode` | 专项为所选模块；完整模式逐模块调用 |
| `source` | `DataSourceDescriptor` | 来源、许可、版本和时效信息完整 |
| `asset_uri` | `String` | 用户明确提供的文件/对象引用 |
| `declared_data_kind` | `DataAssetRef.data_kind` | 不允许 LLM 猜测 |
| `field_mapping` | `Map[String,String]` | 可为空；无法固定映射时返回 `FIELD_MAPPING_REQUIRED` |
| `validation_config_version` | `String` | 必须对应目标模块 |
| `isolated_poc` | `Boolean` | 许可/范围未完全确认时只能为 `true`，且限制写入结果 |

### 4.2 `DataPreparationResult`

| 字段 | 类型 | 规则 |
|---|---|---|
| `data_asset_ref` | `DataAssetRef` | 原始资产不可变引用 |
| `clean_dataset_ref` | `Optional[CleanDatasetRef]` | 文件不可解析时可为空 |
| `readiness` | `DataReadinessResult` | 固定三态；必须对应同一模块 |
| `issue_ids` | `List[UUID]` | 解析、质量、许可与隐私问题 |
| `lineage_id` | `Optional[UUID]` | 有清洗产物时必填 |

### 4.3 `EmbeddingArtifactRef`

| 字段 | 类型 | 规则 |
|---|---|---|
| `embedding_artifact_id` | `UUID` | 稳定引用，不内联向量矩阵 |
| `uri` | `String` | 本地临时/持久向量产物位置 |
| `input_dataset_hash` | `String` | 必须与 `LocalMLRunMetadata` 一致 |
| `vector_dimension` | `Integer` | 必须大于 0 |
| `included_review_count` | `Integer` | 不包含空评论 |
| `excluded_review_count` | `Integer` | 必须可追溯到问题记录 |
| `content_hash` | `String` | 用于聚类输入一致性验证 |
| `ml_run_id` | `UUID` | 指向 Embedding 的 `LocalMLRunMetadata` |

### 4.4 `ReviewClusterArtifact`

| 字段 | 类型 | 规则 |
|---|---|---|
| `cluster_artifact_id` | `UUID` | 本地聚类产物引用 |
| `topic_rows` | `List[ReviewTopic]` | 主题统计和代表评论引用，不包含全量 Embedding |
| `review_cluster_map_ref` | `String` | 评论 ID 到 cluster ID 的数据引用 |
| `unclassified_ratio` | `Decimal` | 范围 0-1 |
| `content_hash` | `String` | 供结果血缘校验 |
| `ml_run_id` | `UUID` | 指向聚类 `LocalMLRunMetadata` |

### 4.5 `ReportBuildRequest`

| 字段 | 类型 | 规则 |
|---|---|---|
| `request` | `AnalysisRequest` | 决定报告类型和范围 |
| `gate_result` | `EvidenceGateResult` | 必须与任务、情景和请求版本一致 |
| `module_results` | `Map[ModuleCode,ModuleResult]` | 专项只能一个；完整报告覆盖 M03-M08；缺口报告可为部分 |
| `decision` | `Optional[DecisionResult]` | 仅 `decision_report` 必填 |
| `report_type` | `ReportType` | 必须符合门禁不变量 |
| `narrative_fragments` | `Map[String,String]` | 可选；来源为 TC-10/TC-17，不得覆盖结构化字段 |
| `template_version` | `String` | 固定报告模板版本 |

### 4.6 `ApprovalCommand`

| 字段 | 类型 | 规则 |
|---|---|---|
| `report_id` | `UUID` | 必须指向当前 `needs_review` 报告 |
| `report_version` | `Integer` | 必须与当前报告版本一致 |
| `action` | `ApprovalAction` | 用户显式动作 |
| `actor_id` | `String` | 必须为当前用户身份 |
| `explicit_confirmation` | `Boolean` | `accept` 时必须由用户显式置为 `true` |
| `comment` | `Optional[String]` | 审核说明 |
| `change_requests` | `List[String]` | `request_changes` 时非空 |
| `requested_data` | `List[String]` | `request_data` 时非空 |
| `rejection_reason` | `Optional[String]` | `reject` 时必填 |

### 4.7 `ExportReceipt`

| 字段 | 类型 | 规则 |
|---|---|---|
| `export_id` | `UUID` | 导出记录标识 |
| `report_id` | `UUID` | 已接受报告 |
| `report_version` | `Integer` | 已接受的精确版本 |
| `format` | `Enum[markdown]` | MVP 只支持 Markdown |
| `output_uri` | `String` | 导出文件位置 |
| `content_hash` | `String` | 必须等于已审报告内容哈希 |
| `exported_at` | `DateTime` | 导出时间 |

---

## 五、M01 与 M02 契约

### 5.1 TC-01 `validate_analysis_request`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `validate_analysis_request` |
| 业务用途 | 校验任务模式、单模块选择、分析范围、候选品、售价情景和未知值语义 |
| 调用者 | 任务入口；也可由测试或用户修改流程独立调用 |
| 输入 Schema | `AnalysisRequest` |
| 输出 Schema | 校验后的 `AnalysisRequest`、`List[IssueRecord]`；不改变用户业务值 |
| 核心处理逻辑 | 执行 DS-01/DS-02/值状态规则；专项只检查目标模块最低上下文；完整模式检查跨模块上下文是否已声明 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`VERSION_MISMATCH`；字段缺失形成带路径的 `IssueRecord` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 对允许未知的字段保留 `unknown`；核心模式/模块/目标缺失则返回阻断问题，不补默认业务值 |
| 单元测试要求 | 两种模式；专项恰好一个模块；完整模式无 `selected_module`；目标价上下限；未知与 0；市场/品类条件必填 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为完整 `AnalysisRequest` 对象；禁止创建数据、分析结果、综合分或报告 |

### 5.2 TC-02 `register_data_asset`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `register_data_asset` |
| 业务用途 | 登记来源并将用户文件/文档保存为不可变原始数据资产 |
| 调用者 | `prepare_module_data` 或数据接入测试 |
| 输入 Schema | `DataSourceDescriptor`、`asset_uri`、`declared_data_kind`、格式声明 |
| 输出 Schema | `DataAssetRef`、原始记录存储引用、`List[IssueRecord]` |
| 核心处理逻辑 | 校验来源、许可、格式和文件存在性；计算内容哈希；按原始格式解析为 `RawDataRecord`；不做业务指标计算 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | MVP 否；只读取用户明确提供的本地/已取得资产 |
| 是否具有副作用 | `artifact_write`；按内容哈希幂等写入原始快照 |
| 可能错误 | `UNSUPPORTED_FORMAT`、`SOURCE_PERMISSION_MISSING`、`PRIVACY_RULE_BLOCKED`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_IO`；解析错误不重试 |
| 缺少数据时返回值 | 文件不存在/不可解析时不创建有效资产，返回阻断问题；许可未知的隔离 POC 必须保留范围限制 |
| 单元测试要求 | 内容哈希幂等；空文件；损坏 CSV；不支持格式；许可缺失；Demo `real_time=false`；UTF-8 与表头读取 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式共用，与分析模式无关 |
| 独立运行最低输入与禁止输出 | 最低为来源描述和明确资产引用；禁止猜测数据类型、抓取平台、清洗业务值或声明数据可用于正式结论 |

### 5.3 TC-03 `normalize_dataset`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `normalize_dataset` |
| 业务用途 | 按目标模块和版本化映射把原始记录转换为规范记录，完成类型、单位、空值、重复和隐私处理 |
| 调用者 | `prepare_module_data`、模块专属数据测试 |
| 输入 Schema | `DataAssetRef`、`ModuleCode`、显式 `field_mapping`、规范 Schema 版本、校验配置版本 |
| 输出 Schema | `CleanDatasetRef`、`List[TransformationRecord]`、`List[IssueRecord]` |
| 核心处理逻辑 | 使用本地 Python 固定规则映射至 `ProductRecord/ReviewRecord/PolicyDocument/LogisticsRateRecord/CostRateRecord/InventoryInputRecord`；保留来源与哈希 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `artifact_write`；生成不可变清洗快照 |
| 可能错误 | `FIELD_MAPPING_REQUIRED`、`CONTRACT_VALIDATION_ERROR`、`PRIVACY_RULE_BLOCKED`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_IO` + `P_LOCAL_PURE`；相同哈希/配置幂等，规则错误不重试 |
| 缺少数据时返回值 | 可丢弃无效行并记录数量；核心字段无法映射时不造字段，返回阻断问题或可审查的部分清洗数据 |
| 单元测试要求 | 数值/日期解析；未知与 0；重量尺寸单位；重复；空评论；用户名最小化；商品/市场缺失时评论专项降级；来源继承 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式；校验配置由目标模块决定 |
| 独立运行最低输入与禁止输出 | 最低为原始资产、目标模块和明确映射/配置；禁止模糊跨源关联、补造 ID/市场、计算业务指标或生成自然语言报告 |

### 5.4 TC-04 `profile_dataset`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `profile_dataset` |
| 业务用途 | 计算清洗数据的字段、缺失、重复、无效、关联覆盖率、时间范围和适用的语言分布 |
| 调用者 | `prepare_module_data`、质量验收测试 |
| 输入 Schema | `CleanDatasetRef`、目标 `ModuleCode`、质量配置版本 |
| 输出 Schema | `DataProfile`、`List[IssueRecord]`；若使用本地语言/异常模型，另输出 `LocalMLRunMetadata` |
| 核心处理逻辑 | 本地 Python 统计；语言识别可调用本地模型并记录 `LocalMLRunMetadata`，不得由 LLM 判断 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `none`；质量摘要随后由 Service 关联到清洗数据版本 |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`LOCAL_MODEL_FAILURE`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | 数值统计 `P_LOCAL_PURE`；可选语言模型 `P_LOCAL_ML` |
| 缺少数据时返回值 | 空数据集返回计数 0 和阻断问题；缺关联键时覆盖率为 0 并记录禁止外推范围 |
| 单元测试要求 | 空集；全缺失字段；重复率；非法评分；时间边界；评论到商品/市场关联率；语言模型失败降级 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式共用 |
| 独立运行最低输入与禁止输出 | 最低为可读取的 `CleanDatasetRef`；禁止决定完整证据门禁、解释评论主题或给业务建议 |

### 5.5 TC-05 `evaluate_module_readiness`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `evaluate_module_readiness` |
| 业务用途 | 根据目标模块固定规则把数据质量转换为 `ready/degraded/blocked` 和可用/禁用指标 |
| 调用者 | `prepare_module_data`；任何专业模块运行前 |
| 输入 Schema | `AnalysisRequest`、`ModuleCode`、`CleanDatasetRef` 列表、`DataProfile`、问题/转换记录、校验配置版本 |
| 输出 Schema | `DataReadinessResult` |
| 核心处理逻辑 | 只按模块专属最低要求判断；`degraded` 保留可用指标并自动继续；`blocked` 只影响该模块；`llm_calls=0` |
| 是否调用 LLM | 否，输出字段 `llm_calls` 必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`CONFIG_NOT_APPROVED`、`VERSION_MISMATCH` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 核心能力仍可运行则 `degraded`；核心文件、许可、隐私或最低字段失败则 `blocked`；不得产生长篇反馈 |
| 单元测试要求 | 每个 M03-M08 的 ready/degraded/blocked 三类样例；其他模块缺数不连带；`degraded` 至少一个限制；LLM 调用为 0 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式；完整模式仍逐模块产生结果 |
| 独立运行最低输入与禁止输出 | 最低为目标模块、质量摘要和版本化规则；禁止计算模块业务结果、改变运行模式、调用 LLM 或批准数据业务真实性 |

### 5.6 SC-02 `prepare_module_data`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `prepare_module_data`（Service） |
| 业务用途 | 为一个目标模块完成来源登记、接入、规范化、质量画像和三态就绪判断 |
| 调用者 | 专项任务入口或完整任务的数据准备阶段 |
| 输入 Schema | `DataPreparationRequest` |
| 输出 Schema | `DataPreparationResult` |
| 核心处理逻辑 | 顺序组合 TC-02→TC-03→TC-04→TC-05；任何步骤保留血缘与问题；不得把全模块门槛强加给单模块 |
| 是否调用 LLM | 否，整个 Service 和所有子 Tool 调用总数必须为 0 |
| 是否调用外部 API | MVP 否 |
| 是否具有副作用 | `artifact_write`；仅原始/清洗不可变快照，状态判断本身无副作用 |
| 可能错误 | 继承 TC-02 至 TC-05；系统错误不得被改写成业务数据不足 |
| 超时和重试 | 继承各子策略；通过内容哈希安全恢复，不重复写入相同产物 |
| 缺少数据时返回值 | 始终尽可能返回结构化 `DataReadinessResult`；`degraded` 不询问是否继续；`blocked` 返回最小修复项 |
| 单元测试要求 | 评论 POC 无 product/market 的降级；竞品无价格阻断；M07 未知费率；M08 Demo；跨模块互不阻断；幂等写入 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式；一次只处理一个 `ModuleCode` |
| 独立运行最低输入与禁止输出 | 最低为已校验请求、目标模块、来源和资产；禁止生成业务指标、报告、决策或任何自动用户反馈循环 |

---

## 六、M03-M08 专业分析契约

### 6.1 TC-06 `calculate_market_benchmark`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `calculate_market_benchmark` |
| 业务用途 | 对合法商品样本计算价格、商品级评分/评论量、销量代理、品牌/卖家集中度和候选价格位置 |
| 调用者 | M03 专项 Service 或完整决策中的 M03 能力 |
| 输入 Schema | `MarketBenchmarkInput` |
| 输出 Schema | `MarketBenchmarkResult`、相关 `EvidenceItem/IssueRecord/LineageRecord` |
| 核心处理逻辑 | 校验 M03 readiness；按市场/币种/样本范围过滤；使用本地 Python 计算 `DistributionSummary` 和配置化竞争指标；随结果披露样本口径 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否，只消费已接入商品数据 |
| 是否具有副作用 | `none`；结构化结果由调用者持久化 |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`VERSION_MISMATCH`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | `degraded` 时只计算 `available_metrics`；无有效商品/价格时结果为 `insufficient_evidence`，禁用价格带和竞争结论 |
| 单元测试要求 | 固定均值/中位/分位数；多币种无汇率；重复商品；商品级评分与评论量；集中度；样本为 0；候选价格分位 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为 M03 `ready/degraded` 和商品规范数据；禁止读取评论文本、判断合规/物流/利润、声称代表全站或输出进入建议 |

### 6.2 TC-07 `embed_reviews_local`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `embed_reviews_local` |
| 业务用途 | 将有效评论文本转换为本地 Embedding 产物 |
| 调用者 | `analyze_reviews` 或本地模型验收测试 |
| 输入 Schema | `ReviewInsightInput`、`CleanDatasetRef` 指向的 `ReviewRecord`、模型配置版本 |
| 输出 Schema | `EmbeddingArtifactRef`、`LocalMLRunMetadata`、`List[IssueRecord]` |
| 核心处理逻辑 | 排除空评论；按稳定 review_id 排序；使用固定模型/版本/参数；记录维度、样本数、数据哈希和适用语言；不内联向量到 State |
| 是否调用 LLM | 否；本地 Embedding 不是 LLM 语义生成调用，`llm_calls=0` |
| 是否调用外部 API | 否，MVP 必须使用本地模型 |
| 是否具有副作用 | `artifact_write`；写入按输入哈希和模型配置寻址的向量产物 |
| 可能错误 | `LOCAL_MODEL_FAILURE`、`CONTRACT_VALIDATION_ERROR`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_ML`；不得自动改模型、截样或改参数后重试 |
| 缺少数据时返回值 | 无有效文本则不生成 Embedding，返回阻断/证据不足问题；不支持语言时可降级并记录适用范围 |
| 单元测试要求 | 空评论不入模；固定排序；相同数据/模型哈希一致；维度记录；语言限制；模型加载失败；向量矩阵不进 State |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式共用 |
| 独立运行最低输入与禁止输出 | 最低为可用评论数据和本地模型配置；禁止主题命名、情感业务结论、统计改写或外部 Provider 调用 |

### 6.3 TC-08 `cluster_reviews_local`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `cluster_reviews_local` |
| 业务用途 | 对本地 Embedding 聚类并产生主题样本、关键词、代表评论和质量指标 |
| 调用者 | `analyze_reviews` 或本地聚类验收测试 |
| 输入 Schema | `EmbeddingArtifactRef`、评论 ID/文本引用、聚类配置版本 |
| 输出 Schema | `ReviewClusterArtifact`、`LocalMLRunMetadata`、`List[IssueRecord]` |
| 核心处理逻辑 | 使用固定本地聚类/关键词规则；配置冻结聚类参数和随机种子；本地 Python 计算样本数、占比、代表评论和无法归类比例 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `artifact_write`；生成不可变聚类映射和摘要 |
| 可能错误 | `LOCAL_MODEL_FAILURE`、`LOCAL_MODEL_QUALITY_UNAVAILABLE`、`VERSION_MISMATCH`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_ML`；不自动改变簇数、随机种子、降维方法或样本 |
| 缺少数据时返回值 | 样本不足时返回证据不足/质量不可评估，不强制产生主题；质量指标不可用时为 `null` 并警告 |
| 单元测试要求 | 随机种子复现；主题样本数总和；代表评论引用；无法归类比例；质量指标空值；小样本；相同输入哈希 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式共用 |
| 独立运行最低输入与禁止输出 | 最低为有效 Embedding 引用和固定配置；禁止调用 LLM 改簇、把现有 `label` 当真值或给市场/商品外推结论 |

### 6.4 TC-09 `calculate_review_insights`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `calculate_review_insights` |
| 业务用途 | 合并评论级评分分布、聚类主题、正负面分类、关联覆盖率和模型质量，生成结构化 M04 结果 |
| 调用者 | `analyze_reviews` |
| 输入 Schema | `ReviewInsightInput`、`ReviewClusterArtifact`、相关 `LocalMLRunMetadata`、`DataProfile` |
| 输出 Schema | `ReviewInsightResult`、`EvidenceItem/IssueRecord/LineageRecord` |
| 核心处理逻辑 | 本地 Python 计算评论级评分分布；验证主题占比和代表样本；按固定分类/规则标识正负面；写入商品/市场关联覆盖率和禁止外推结论 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`VERSION_MISMATCH`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 缺 `rating` 时评分分布为 `null`；缺 product/market 时结果仍可 `limited`，但写入禁止商品/市场外推；无主题则证据不足 |
| 单元测试要求 | 评论级与商品级指标隔离；评分分布；主题占比；关联覆盖率 0；禁止结论；ML 元数据引用完整 |
| 是否可以独立运行 | 是，但需要已生成聚类产物；不需要完整决策流程 |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为 M04 `ready/degraded`、评论数据和聚类产物；禁止商品级评论量分布、综合机会分或完整进入建议 |

### 6.5 TC-10 `name_review_topics`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `name_review_topics` |
| 业务用途 | 为已有主题 ID 生成简短可审查名称和解释，不改变任何统计 |
| 调用者 | `analyze_reviews` 或报告生成能力 |
| 输入 Schema | `List[ReviewTopic]`（topic_id、关键词、代表评论引用和统计）、允许的证据片段、语言要求 |
| 输出 Schema | `Map[topic_id,String]` 主题名、可选解释片段、`List[IssueRecord]` |
| 核心处理逻辑 | 只向 LLM 提供已结构化主题信息和有限代表片段；输出逐 topic_id 对齐；结果通过引用/禁止词校验；不回写 cluster_id、样本数或占比 |
| 是否调用 LLM | 是，可选；唯一职责是命名/解释 |
| 是否调用外部 API | 取决于可替换 LLM Provider；不允许其提供事实 |
| 是否具有副作用 | `none` |
| 可能错误 | `LLM_UNAVAILABLE`、结构化输出不匹配、主题 ID 遗失、无证据扩写 |
| 超时和重试 | `P_LLM_OPTIONAL`；失败使用 `topic_id + keywords` 确定性名称 |
| 缺少数据时返回值 | 无代表样本/关键词时不调用 LLM，保留 topic_id；不生成猜测名称 |
| 单元测试要求 | LLM 返回错 ID；修改统计尝试被拒；超时回退；无证据事实被过滤；同一 topic_id 不丢失 |
| 是否可以独立运行 | 是，输入为固定主题包 |
| 支持运行模式 | 两种模式；不决定模式 |
| 独立运行最低输入与禁止输出 | 最低为 topic_id、关键词和统计；禁止改变簇数、主题成员、情感统计、质量指标或创建市场事实 |

### 6.6 SC-04 `analyze_reviews`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `analyze_reviews`（Service） |
| 业务用途 | 完成从规范评论到 M04 结构化结果的独立评论分析闭环 |
| 调用者 | 评论专项任务或完整决策中的 M04 能力 |
| 输入 Schema | `ReviewInsightInput` |
| 输出 Schema | `ReviewInsightResult`、模型运行元数据、证据、问题和血缘引用 |
| 核心处理逻辑 | 验证 readiness；调用 TC-07→TC-08→TC-09；TC-10 仅在请求语义命名且有预算时可选调用；LLM 失败不影响统计结果 |
| 是否调用 LLM | 核心流程否；仅 TC-10 可选 |
| 是否调用外部 API | 核心流程否；可选主题命名视 Provider 而定 |
| 是否具有副作用 | `artifact_write` 仅限本地模型产物；结构化结果由调用者持久化 |
| 可能错误 | 继承 TC-07 至 TC-10；可选语义失败转换为警告 |
| 超时和重试 | 本地模型 `P_LOCAL_ML`，统计 `P_LOCAL_PURE`，可选语义 `P_LLM_OPTIONAL` |
| 缺少数据时返回值 | `degraded` 自动计算可用评分/主题；无有效评论则返回 `insufficient_evidence`，不生成虚假主题 |
| 单元测试要求 | 完整本地流程；LLM 完全关闭；LLM 超时；缺 product/market 的数据集专项；模型版本/随机种子/质量可追溯 |
| 是否可以独立运行 | 是，不启动完整决策 Graph |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为 M04 `ready/degraded` 和规范评论；禁止综合评分、市场进入建议、未运行模块结论和数据集范围外推 |

### 6.7 TC-11 `retrieve_compliance_evidence`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `retrieve_compliance_evidence` |
| 业务用途 | 从已登记的权威政策文档中检索目标市场/品类/属性证据并执行固定风险规则 |
| 调用者 | M05 专项或完整决策中的 M05 能力 |
| 输入 Schema | `ComplianceInput` |
| 输出 Schema | `ComplianceResult`、`List[EvidenceItem]`、`List[IssueRecord]` |
| 核心处理逻辑 | 本地索引检索；按市场、文档类型、生效期、权威等级过滤；返回片段定位和引用；规则判断禁限售/认证/标签；证据不足置 `unknown`/人工复核 |
| 是否调用 LLM | 否；检索与风险判断为 0 次，解释留给报告阶段 |
| 是否调用外部 API | MVP 否；只检索已获得文档快照 |
| 是否具有副作用 | `none` |
| 可能错误 | `INSUFFICIENT_EVIDENCE`、`VERSION_MISMATCH`、索引不可用、文档过期、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_RETRIEVAL` |
| 缺少数据时返回值 | 返回 `risk_level=unknown`、`needs_manual_review=true`、`insufficient_evidence`；不输出确定合规或法律结论 |
| 单元测试要求 | 市场/品类匹配；生效/失效日期；权威等级；禁售命中含证据；无结果拒答；过期文档；第三方资料不能单独否决 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为目标市场、品类/属性和至少一份可用文档；禁止法律/海关结论、无证据低风险或综合进入建议 |

### 6.8 TC-12 `assess_logistics_fit`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `assess_logistics_fit` |
| 业务用途 | 计算体积重、计费重、尺寸等级并按证据评估渠道、费用和运输风险 |
| 调用者 | M06 专项或完整决策中的 M06；M07 可读取其结果 |
| 输入 Schema | `LogisticsInput` |
| 输出 Schema | `LogisticsResult`、`EvidenceItem/IssueRecord/LineageRecord` |
| 核心处理逻辑 | 本地 Python 计算几何/重量；按正式规则评估 `available/unavailable/unknown`；按费率计算费用；未知属性不得当作 `false` |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | MVP 否 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`CONFIG_NOT_APPROVED`、`VERSION_MISMATCH`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 无规则仍可输出可确认几何值；渠道为 `unknown`，费用为未知；无核心规格则 `blocked` 或按指标降级 |
| 单元测试要求 | 体积重/计费重；单位换算；尺寸边界；电池/液体/磁性/易碎；无规则；费率区间；过期规则；未知布尔值 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为候选品规格/属性和范围；无规则可做基础值；禁止无证据确认可运、虚构物流费或输出完整进入建议 |

### 6.9 TC-13 `calculate_unit_economics`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `calculate_unit_economics` |
| 业务用途 | 按售价情景计算成本构成、已知成本下界、贡献毛利、毛利率和盈亏平衡销量 |
| 调用者 | M07 专项或完整决策中的 M07 |
| 输入 Schema | `UnitEconomicsInput` |
| 输出 Schema | `UnitEconomicsResult`、`EvidenceItem/IssueRecord/LineageRecord` |
| 核心处理逻辑 | 至少使用一个 M01 用户声明售价；消费经 M02 校验的成本/费率；M03 仅增强市场价格情景；M06 可提供物流费用；统一币种后逐情景确定性计算 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | MVP 否；汇率/费率为已登记快照或人工情景 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、跨币种无汇率、`VERSION_MISMATCH`、`CONFIG_NOT_APPROVED`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 输出已知成本下界和 `missing_cost_types`；必需成本未知时毛利/毛利率为 `unknown`，不得按 0 或标记为盈利 |
| 单元测试要求 | 单情景/多情景；零值与未知；比例/金额费率；币种转换；物流结果优先；人工物流成本回退；负毛利；缺固定成本的盈亏平衡 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为用户售价、采购成本/未知声明、币种和已知费用；禁止称 M02“批准”业务真实性、虚构利润、给综合进入建议 |

### 6.10 TC-14 `calculate_inventory_metrics`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `calculate_inventory_metrics` |
| 业务用途 | 计算平均日销量、安全库存、补货点和库存覆盖天数，完成 P1 基础库存能力 |
| 调用者 | M08 专项、完整决策中的 M08、MVP 标准 Demo 验收 |
| 输入 Schema | `InventoryAnalysisInput`、`InventoryInputRecord` |
| 输出 Schema | `InventoryAnalysisResult`、`EvidenceItem/IssueRecord/LineageRecord` |
| 核心处理逻辑 | 本地 Python 按版本化公式和取整规则计算；保留输入 basis、公式变量和追踪；真实、人工情景和 Demo 严格隔离 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否；未来 ERP/WMS 由 M14 提供输入 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`CONFIG_NOT_APPROVED`、负销量/波动、无效服务水平、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 关键情景值缺失则 `blocked`；无现货只使覆盖天数 `unknown`；标准 Demo 结果固定 `business_validity=function_only` |
| 单元测试要求 | 平均日销量；安全库存；补货点；覆盖天数；0 销量边界；提前期/服务水平校验；取整；标准 Demo 精确值；Demo 禁止真实建议 |
| 是否可以独立运行 | 是，P1 必须独立验收 |
| 支持运行模式 | `module_analysis`、`full_decision` |
| 独立运行最低输入与禁止输出 | 最低为销量/波动/提前期/服务水平真实值、人工情景或标准 Demo；禁止把 Demo 称为真实备货建议、做复杂预测或触发采购 |

---

## 七、M09-M12 门禁、决策、报告与审批契约

### 7.1 TC-15 `evaluate_evidence_gate`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `evaluate_evidence_gate` |
| 业务用途 | 按模块范围或完整决策范围判断证据是否足以支持报告、评分和具体结论 |
| 调用者 | 专项模块完成后；完整决策的 M03-M08 完成后；可由门禁测试独立调用 |
| 输入 Schema | `GateScope`、`AnalysisRequest`、对应 `DataReadinessResult`、模块结果、`EvidenceItem/IssueRecord`、门禁配置版本 |
| 输出 Schema | `EvidenceGateResult` |
| 核心处理逻辑 | 本地 Python 检查来源、许可、时效、样本、关联、模型质量、禁用指标和禁止结论；模块门禁只看所选模块；完整门禁必须覆盖 M03-M08 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`VERSION_MISMATCH`、`CONFIG_NOT_APPROVED`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 模块可受限报告则 `limited`；核心证据不足则 `insufficient_evidence`；完整范围非 sufficient 时 `may_calculate_decision=false` 并列出缺口 |
| 单元测试要求 | module/full 两级；模块 limited 可报告；专项永不评分；完整缺任一 M03-M08；过期证据；许可问题；置信度上限未配置保持空值 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式；`full_decision_scope` 仅完整模式 |
| 独立运行最低输入与禁止输出 | 模块门禁最低一个模块结果，完整门禁最低 M03-M08 结果包；禁止生成总分、修改模块结果、用 LLM 判断或把模块通过等同完整通过 |

### 7.2 TC-16 `calculate_opportunity_decision`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `calculate_opportunity_decision` |
| 业务用途 | 聚合七个分项、应用否决规则并产生完整决策的五种建议状态 |
| 调用者 | 仅完整决策模式，且 TC-15 返回 `full_decision_scope + sufficient + may_calculate_decision=true` 后 |
| 输入 Schema | M03-M08 结果、`EvidenceGateResult`、版本化评分/阈值/否决配置 |
| 输出 Schema | `DecisionResult`、相关 `EvidenceItem/IssueRecord/LineageRecord` |
| 核心处理逻辑 | 本地 Python 标准化分项、应用配置权重、检查缺失和明确否决；每个分项绑定模块结果/证据；建议只取五种冻结状态 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `none` |
| 可能错误 | `CONFIG_NOT_APPROVED`、`CONTRACT_VALIDATION_ERROR`、`VERSION_MISMATCH`、`RESULT_INTEGRITY_ERROR` |
| 超时和重试 | `P_LOCAL_PURE` |
| 缺少数据时返回值 | 完整门禁不足时本 Tool 不得调用、不创建 `DecisionResult`；由 `GapReport` 固定表达 `insufficient_data`；分项不可计算不得以均值补齐 |
| 单元测试要求 | 七维完整性；权重/方向；阈值边界；五种状态；否决有证据；证据不足不直接 reject；缺配置；LLM 调用为 0；专项调用拒绝 |
| 是否可以独立运行 | 是，可用固定结构化结果包测试，但仅代表完整模式能力 |
| 支持运行模式 | 仅 `full_decision` |
| 独立运行最低输入与禁止输出 | 最低为 sufficient 完整门禁、M03-M08 结果和已批准评分配置；禁止专项调用、无门禁评分、LLM 补分或声称商业成功率已校准 |

### 7.3 TC-17 `compose_report_narrative`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `compose_report_narrative` |
| 业务用途 | 将已验证结构化结果转为证据受限的解释、策略表达和报告段落 |
| 调用者 | `build_report`；不得被数据或评分 Tool 调用 |
| 输入 Schema | 报告类型、`AnalysisScope`、结构化模块结果摘要、`DecisionResult`（若有）、`EvidenceItem`、假设、限制、禁止结论、段落模板 |
| 输出 Schema | `Map[section_id,String]`、`strategy_evidence_map`、`List[IssueRecord]`、运行计数 |
| 核心处理逻辑 | 最小化输入；逐段要求证据 ID；结构化校验输出；将数值、推荐状态和引用与上游真值逐项比对；不允许新增事实 |
| 是否调用 LLM | 是，可选；只用于表达，不承担必需计算 |
| 是否调用外部 API | 取决于 LLM Provider；不得用 Provider 搜索事实 |
| 是否具有副作用 | `none` |
| 可能错误 | `LLM_UNAVAILABLE`、输出结构错误、引用不存在、违反禁止结论、数值/状态不一致 |
| 超时和重试 | `P_LLM_OPTIONAL`；失败返回空/部分段落，由确定性模板完成报告 |
| 缺少数据时返回值 | 缺证据的段落不生成；完整门禁不足只可表达缺口，不生成积极进入策略；不补造卖点 |
| 单元测试要求 | 专项越界提示；数值篡改检测；虚假引用；禁止结论；LLM 超时回退；gap 报告不出现综合分；证据映射完整 |
| 是否可以独立运行 | 是，固定证据包可测试 |
| 支持运行模式 | 两种模式，内容由 `ReportType` 限制 |
| 独立运行最低输入与禁止输出 | 最低为报告类型、结构化结果和禁止结论；禁止生成数据/证据、修改推荐状态、决定审批、输出未运行模块结论 |

### 7.4 SC-11 `build_report`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `build_report`（Service） |
| 业务用途 | 生成可追溯的专项报告、完整决策报告或缺口报告，并置为待用户审核 |
| 调用者 | 模块门禁或完整决策/完整缺口流程完成后 |
| 输入 Schema | `ReportBuildRequest` |
| 输出 Schema | `ModuleReport`、`DecisionReport` 或 `GapReport`，以及 Markdown 产物、`LineageRecord/IssueRecord` |
| 核心处理逻辑 | 先用固定模板放入范围、数据状态、结构化结果、证据、假设和限制；可选调用 TC-17；校验报告类型边界、内容哈希和证据映射；初始状态固定 `needs_review` |
| 是否调用 LLM | 可选 TC-17；即使关闭/失败也必须能用确定性模板生成可审核报告 |
| 是否调用外部 API | 仅可选 LLM Provider；不调用事实 API |
| 是否具有副作用 | `artifact_write`；保存不可变 Markdown 报告版本 |
| 可能错误 | `CONTRACT_VALIDATION_ERROR`、`VERSION_MISMATCH`、`RESULT_INTEGRITY_ERROR`、`LLM_UNAVAILABLE`（可降级） |
| 超时和重试 | 模板/写入 `P_LOCAL_IO`；可选语言 `P_LLM_OPTIONAL`；通过哈希幂等恢复 |
| 缺少数据时返回值 | 模块不足生成模块缺口/受限 `ModuleReport`；完整门禁不足只能生成 `GapReport(recommendation=insufficient_data)`，不得生成 `DecisionReport` |
| 单元测试要求 | 三类报告；专项禁止综合字段；完整覆盖 M03-M08；gap 无总分；来源/假设/限制；LLM 关闭；初始 needs_review；哈希与版本 |
| 是否可以独立运行 | 是，固定结果包即可，不依赖 Graph |
| 支持运行模式 | 两种模式；`DecisionReport` 仅完整模式 |
| 独立运行最低输入与禁止输出 | 最低为请求、对应门禁和合法结果包；禁止自动 accepted、修改结构化结果、跨范围外推或自动导出 |

### 7.5 TC-18 `record_user_approval`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `record_user_approval` |
| 业务用途 | 对当前报告版本记录用户显式接受、修改、补数、拒绝或新建情景动作 |
| 调用者 | 只能由用户交互入口以已认证用户身份调用；报告生成 Service 不得调用 accept |
| 输入 Schema | `ApprovalCommand`、当前报告 `ReportHeader`、当前业务状态 |
| 输出 Schema | `ApprovalRecord`、更新后的 `ReportReviewStatus/BusinessStatus`；新情景时返回新 `scenario_id` |
| 核心处理逻辑 | 校验报告版本和 `needs_review`；按固定状态表转换；accept 要求 `explicit_confirmation=true`；追加不可变审批记录；不覆盖报告 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `audit_append`；用户动作不可变追加 |
| 可能错误 | `APPROVAL_REQUIRED`、`APPROVAL_VERSION_CONFLICT`、`CONTRACT_VALIDATION_ERROR`、重复/非法状态转换 |
| 超时和重试 | `P_LOCAL_IO`；按 report_id+version+用户动作幂等键检查后追加，未知提交结果先查询 |
| 缺少数据时返回值 | 缺显式确认、理由、修改项或补数项时保持 `needs_review`，返回字段错误；不得推断用户意图 |
| 单元测试要求 | 五种动作；accept 显式确认；版本冲突；重复提交幂等；修改/补数非空；拒绝理由；新情景不覆盖原报告；系统自动 accept 被拒 |
| 是否可以独立运行 | 是，但必须有待审报告和用户身份 |
| 支持运行模式 | 两种模式；接受专项报告不等于市场进入批准 |
| 独立运行最低输入与禁止输出 | 最低为当前待审报告、版本和显式用户动作；禁止自动接受、替用户填写原因、修改报告事实或触发真实采购/上架 |

### 7.6 TC-19 `export_approved_report`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `export_approved_report` |
| 业务用途 | 将已显式接受的报告精确导出为 Markdown |
| 调用者 | 用户导出动作；不得由 `build_report` 自动调用 |
| 输入 Schema | 已接受报告、对应 `ApprovalRecord(action=accept)`、目标输出位置、`format=markdown` |
| 输出 Schema | `ExportReceipt` |
| 核心处理逻辑 | 验证报告 ID/版本、accepted 状态、显式审批和内容哈希；原子写入；导出后再次核对哈希 |
| 是否调用 LLM | 否，必须为 0 |
| 是否调用外部 API | 否 |
| 是否具有副作用 | `user_export` |
| 可能错误 | `APPROVAL_REQUIRED`、`APPROVAL_VERSION_CONFLICT`、`EXPORT_INTEGRITY_ERROR`、文件写入错误 |
| 超时和重试 | `P_LOCAL_IO`；先检查目标哈希，避免重复/部分导出 |
| 缺少数据时返回值 | 未批准、版本不一致或正文不可读取时不创建导出文件，返回明确错误 |
| 单元测试要求 | 未审批拒绝；已审批成功；旧版本拒绝；内容篡改；重复导出幂等；Markdown 唯一格式；原子写入失败 |
| 是否可以独立运行 | 是 |
| 支持运行模式 | 两种模式 |
| 独立运行最低输入与禁止输出 | 最低为已接受报告和匹配审批记录；禁止自动批准、重新生成正文、改变内容或导出未审草稿 |

---

## 八、P2 Adapter 边界契约

### 8.1 AD-13 `authorized_shopee_data_adapter`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `authorized_shopee_data_adapter`（P2 Adapter） |
| 业务用途 | 在未来获得合法授权后，把平台/店铺商品与评论响应转换为 M02 可登记的数据快照 |
| 调用者 | 未来数据获取入口；MVP 不调用 |
| 输入 Schema | 授权引用、许可范围、市场、数据类型、快照时间范围和未来已批准的 Adapter 配置 |
| 输出 Schema | `DataSourceDescriptor`、可供 TC-02 接入的原始资产引用、适用范围和问题记录 |
| 核心处理逻辑 | 只获取授权范围内数据；保留原始响应、来源、时间、分页和授权范围；不计算业务指标 |
| 是否调用 LLM | 否 |
| 是否调用外部 API | 是，但当前未授权、未实施、不得真实调用 |
| 是否具有副作用 | 未来为 `artifact_write`；当前无副作用 |
| 可能错误 | 鉴权失败、许可范围不符、限流、响应 Schema 变化、分页不完整、来源时间缺失 |
| 超时和重试 | `P_EXTERNAL_P2`；鉴权/许可错误不重试，未来只对幂等瞬态失败按批准配置处理 |
| 缺少数据时返回值 | 返回 `requires_authorization/unavailable` 和问题记录，不生成 Demo 冒充平台数据 |
| 单元测试要求 | MVP 只做固定响应契约测试；授权范围、分页、来源时间、空响应、Schema 变化；不得发真实网络请求 |
| 是否可以独立运行 | 当前只能用离线 fixture 验证契约 |
| 支持运行模式 | 未来为两种模式提供数据，不直接感知业务决策模式 |
| 独立运行最低输入与禁止输出 | 最低为有效授权和已批准接口契约；禁止未授权抓取、声称公开全站 API、分析评论或生成决策 |

### 8.2 AD-14 `external_business_data_adapter`

| 契约项 | 内容 |
|---|---|
| 工具名称 | `external_business_data_adapter`（P2 Adapter） |
| 业务用途 | 未来接入汇率、物流费率、平台费、ERP、供应商或 WMS 数据并转换为 M02 可处理资产 |
| 调用者 | 未来企业/外部数据入口；MVP 不调用真实接口 |
| 输入 Schema | 授权引用、数据类型、市场/币种/企业范围、时间范围和已批准 Adapter 配置 |
| 输出 Schema | `DataSourceDescriptor`、原始资产引用、版本/时效/许可信息和问题记录 |
| 核心处理逻辑 | 保真取得授权数据并记录业务口径；不自行决定成本真实性、不执行采购或库存写回 |
| 是否调用 LLM | 否 |
| 是否调用外部 API | 未来是；当前只支持离线契约样例 |
| 是否具有副作用 | 未来为 `artifact_write`；不允许写回外部企业系统 |
| 可能错误 | 鉴权失败、口径不明、币种/单位缺失、时间失效、Schema 变化、企业权限越界 |
| 超时和重试 | `P_EXTERNAL_P2`；非幂等业务系统操作永不自动重试且本 Adapter 不执行写操作 |
| 缺少数据时返回值 | 返回 `requires_authorization/unavailable/requires_manual_input`，由 M02 继续三态判断 |
| 单元测试要求 | 离线 fixture；汇率时点；费率生效期；币种/单位；ERP/WMS 权限；空响应；禁止外部写回 |
| 是否可以独立运行 | 当前仅离线 fixture；未来授权后可独立取得快照 |
| 支持运行模式 | 未来为两种模式提供数据 |
| 独立运行最低输入与禁止输出 | 最低为有效授权和明确口径；禁止自动修改 ERP/WMS、批准成本、执行采购或生成分析结论 |

---

## 九、独立运行闭环与模式矩阵

### 9.1 专项能力最小契约链

下表描述可独立调用的业务闭环，不定义 LangGraph 节点或边。

| 专项模块 | 最小契约链 | 最低数据 | 允许报告 | 禁止输出 |
|---|---|---|---|---|
| M03 竞品 | TC-01 → SC-02 → TC-06 → TC-15 → SC-11 → TC-18/19 | 合法商品样本、市场/币种或数据集范围 | `ModuleReport(M03)` | 评论语义、物流/合规/利润、综合分、进入建议 |
| M04 评论 | TC-01 → SC-02 → SC-04 → TC-15 → SC-11 → TC-18/19 | 评论文本、来源/许可；关联可未知 | `ModuleReport(M04)` | 商品级评论量、市场外推、综合分、进入建议 |
| M05 合规 | TC-01 → SC-02 → TC-11 → TC-15 → SC-11 → TC-18/19 | 市场、品类/属性、政策文档 | `ModuleReport(M05)` 或缺口报告 | 法律/海关结论、完整进入建议 |
| M06 物流 | TC-01 → SC-02 → TC-12 → TC-15 → SC-11 → TC-18/19 | 规格/属性；规则不足可降级 | `ModuleReport(M06)` | 无证据可运/费用、盈利或进入建议 |
| M07 单位经济性 | TC-01 → SC-02 → TC-13 → TC-15 → SC-11 → TC-18/19 | 用户售价、成本/未知声明、币种、已知费用 | `ModuleReport(M07)` | 未知按 0、完整机会分或市场进入建议 |
| M08 库存 | TC-01 → SC-02 → TC-14 → TC-15 → SC-11 → TC-18/19 | 真实/人工情景/标准 Demo 库存输入 | `ModuleReport(M08)` | Demo 真实业务建议、复杂预测或采购执行 |

TC-18 只有用户实际审核时才调用；TC-19 只有报告已显式接受时才调用。契约链中的箭头仅表示数据依赖，不授权自动审批。

### 9.2 完整决策能力

完整模式的数据契约关系为：

1. TC-01 校验完整请求；
2. SC-02 分别为 M03-M08 生成独立 `DataReadinessResult`；
3. TC-06、SC-04、TC-11、TC-12、TC-13、TC-14 各自产生结构化结果；
4. TC-15 检查完整范围；
5. 只有 `sufficient` 时调用 TC-16 并由 SC-11 生成 `DecisionReport`；受控 D1 的 `technical_demo_sufficient=true` 只可验证该技术流程，产物必须保留 `demo_only`，不得解释为真实业务决策；
6. 门禁不足时跳过 TC-16，由 SC-11 生成 `GapReport(recommendation=insufficient_data)`；
7. 报告统一进入 `needs_review`，等待 TC-18 的显式用户动作；
8. 只有接受后才允许 TC-19 导出。

### 9.3 运行模式矩阵

| 契约 | 专项模式 | 完整模式 | 关键限制 |
|---|---:|---:|---|
| TC-01 至 SC-02 | 是 | 是 | 专项只检查所选模块 |
| TC-06 至 TC-14 | 是 | 是 | 专项只运行一个；完整运行 M03-M08 |
| TC-15 module_scope | 是 | 可用于模块诊断 | 不产生综合分 |
| TC-15 full_decision_scope | 否 | 是 | 必须覆盖 M03-M08 |
| TC-16 | 否 | 条件是 | 仅 sufficient 完整门禁 |
| TC-17/SC-11 | 是 | 是 | 报告类型严格隔离 |
| TC-18/TC-19 | 是 | 是 | 显式审批后才能导出 |
| AD-13/AD-14 | P2，当前否 | P2，当前否 | 未授权不调用 |

---

## 十、LLM 与本地模型调用矩阵

| 能力 | 本地 Python | 本地 ML | LLM | 外部事实 API | 失败后的业务结果 |
|---|---:|---:|---:|---:|---|
| 数据接入/校验/清洗/三态判断 | 是 | 可选语言/异常检测 | 0 | 否 | 结构化 `degraded/blocked` |
| 市场统计 | 是 | 否 | 0 | 否 | 禁用不可计算指标 |
| 评论 Embedding/聚类/统计 | 是 | 是 | 0 | 否 | 保留可用统计或证据不足 |
| 评论主题命名 | 校验输出 | 否 | 可选 | 否 | 使用 topic_id/关键词回退 |
| 合规检索与风险规则 | 是 | 可选本地检索模型 | 0 | MVP 否 | `unknown + needs_manual_review` |
| 物流/单位经济性/库存 | 是 | 否 | 0 | MVP 否 | unknown/limited，不造数值 |
| 证据门禁/评分/否决 | 是 | 否 | 0 | 否 | 缺口报告或不创建决策 |
| 报告语言与策略表达 | 固定模板/一致性校验 | 否 | 可选 | 否 | 确定性模板报告 |
| 用户审批和导出 | 是 | 否 | 0 | 否 | 保持 needs_review 或拒绝导出 |

模型调用约束：

- TC-07/08 的每次运行必须输出 `LocalMLRunMetadata`；
- 本地模型失败时不得无提示切换另一模型、参数、随机种子或缩减样本；
- TC-10/17 只能消费最小化结构化证据，任何输出都必须接受本地一致性校验；
- LLM 不可用不得阻止纯结构化分析、门禁或审批；
- Token 使用只统计 TC-10/17 的实际调用，M02 与数值模块必须为 0。

---

## 十一、副作用、幂等与版本规则

| 契约 | 幂等键/校验 | 版本行为 | 禁止行为 |
|---|---|---|---|
| TC-02 原始资产 | 来源 ID + 内容哈希 | 相同内容复用资产；新内容新版本 | 覆盖原始资产 |
| TC-03 清洗数据 | 原始哈希 + Schema/规则版本 | 规则变化生成新快照 | 原地修改清洗结果 |
| TC-07/08 模型产物 | 数据哈希 + 模型版本 + 参数 + 随机种子 | 任一变化产生新运行 ID | 静默替换模型 |
| TC-06/09/11-16 结构化结果 | 输入结果/数据哈希 + 配置版本 | 任一变化产生新结果 | 覆盖已进报告的结果 |
| SC-11 报告 | 输入结果哈希 + 模板/语言版本 | 修改内容产生新 `report_version` | 修改已接受报告正文 |
| TC-18 审批 | 报告 ID + 版本 + actor + action 请求 ID | 不可变追加 | 自动写 accept、覆盖历史动作 |
| TC-19 导出 | 报告 ID + 版本 + 内容哈希 + 目标 | 相同导出可返回已有 receipt | 导出未审或哈希不匹配内容 |

所有输出必须引用精确 `task_id`、`scenario_id`、`request_version`、数据/配置版本和结果哈希。版本冲突不得通过“使用最新值”静默解决。

---

## 十二、契约级验收清单

### 12.1 必须通过

1. 每个 M03-M08 分析契约可使用固定输入独立运行，不需要完整决策 Graph；
2. SC-02 对六个专业模块使用不同规则，准确返回三态且 LLM 调用为 0；
3. `degraded` 自动产出可用指标并携带禁用指标/限制，不触发无必要对话；
4. TC-07/08 使用本地模型并记录模型、版本、参数、随机种子、输入哈希和质量指标；
5. 商品级评分/评论量只由 TC-06 计算，评论级评分和文本主题只由 M04 契约计算；
6. TC-13 正确区分 M01 售价、M02 校验的成本/费率、M03 市场基准和 M06 物流费用；
7. TC-14 使用标准 Demo 得到精确公式结果，并写入 `function_only` 与禁止真实业务外推；
8. TC-15 的模块门禁通过不自动等于完整门禁通过；
9. TC-16 仅在完整门禁 sufficient 时运行，并且只输出五种冻结建议状态；
10. SC-11 在 LLM 完全不可用时仍可生成结构化 Markdown 报告；
11. 专项报告不含综合分、完整建议或未运行模块内容；
12. 完整门禁不足时不创建 `DecisionResult`，只生成 `GapReport + insufficient_data`；
13. 所有报告初始为 `needs_review`，系统调用无法伪造用户 accept；
14. TC-19 拒绝未审批、旧版本或内容哈希不一致的报告；
15. M13/M14 只做离线契约验证，不声称真实接口已经接入。

### 12.2 失败时不得声称

| 失败能力 | 不得声称 |
|---|---|
| 数据许可/范围未确认 | 数据可用于正式商业结论 |
| M03 缺商品样本 | 已掌握真实市场价格带或竞争强度 |
| M04 缺商品/市场关联 | 已证明特定商品或市场需求 |
| M05 无权威及时证据 | 已确认合法、合规或低风险 |
| M06 无规则/费率 | 已确认可运输或物流成本 |
| M07 缺必需成本 | 已确认盈利或推荐确定价格 |
| M08 仅标准 Demo | 已形成真实库存/补货建议 |
| 完整门禁不足 | 已计算综合机会分或形成积极进入建议 |
| LLM 报告调用失败 | 分析失败；结构化结果仍应保留 |
| 用户未显式接受 | 报告已审核或可作为已批准报告导出 |

---

## 十三、待配置但不阻塞契约冻结的事项

以下内容需要人工批准的版本化配置；本文件不虚构具体数值：

1. 各模块最小样本量、缺失率、关联覆盖率和时效阈值；
2. M04 本地模型名称、版本、聚类参数、随机种子和质量门槛；
3. M06 体积重除数、尺寸等级和渠道规则；
4. M07 汇率、平台/支付费、退货、税费及价格情景规则；
5. M08 服务水平、公式参数和取整规则；
6. M09 `sufficient/limited/insufficient_evidence` 的量化门槛；
7. M10 七维评分方向、权重、标准化、阈值和政策证据不足映射；
8. TC-10/17 的 LLM Provider、模型、最大上下文和架构级调用预算；
9. 各策略的具体超时数值和完整任务总时限；
10. M13/M14 的实际授权、接口和使用条款。

配置未批准时，对应 Tool 必须返回 `CONFIG_NOT_APPROVED`、证据不足或使用明确标准 Demo；不得把文档中的建议值硬编码成已确认业务规则。

---

## 十四、本步骤完成标准

- 已为每个 MVP 业务能力定义 Tool 或 Service 契约；
- 每个契约均说明名称、用途、调用者、输入、输出、逻辑、LLM/API、副作用、错误、超时重试、缺数返回、测试、独立运行、模式和禁止输出；
- 已将 M02 拆为本地 Python 接入、规范化、画像和三态判断能力，并提供单模块 Service；
- 已把评论 Embedding/聚类固定为本地机器学习能力，LLM 只可选命名主题；
- 已定义 M03-M08 的独立运行契约和专项报告边界；
- 已明确 M07 的 M01/M02/M03/M06 输入责任；
- 已将 M08 作为 P1 强制独立验收能力；
- 已定义模块级/完整决策级门禁，并禁止专项调用机会评分；
- 已定义三类报告和 LLM 不可用时的确定性回退；
- 已定义强制显式用户审批和仅已审报告导出；
- 已保留 M13/M14 为 P2 Adapter 边界，不声称真实接入；
- 未提前设计 Node、条件边、Graph、Checkpoint、API 路由或代码目录；
- 本文件经人工审查后，Work Step 6 可据此生成 `docs/Architecture.md`。
