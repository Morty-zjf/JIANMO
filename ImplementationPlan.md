# Cross-border Product Intelligence Agent 实施计划

## 文档信息

| 项目 | 内容 |
|---|---|
| 对应阶段 | Work Step 8：生成 Codex 开发规约和实施计划 |
| 执行规约 | `AGENTS.md` |
| 输入设计 | `docs/DesignReview.md`、`docs/V0ProjectBaseline.md`、`docs/BusinessWorkflow.md`、`docs/DataSourcePlan.md`、`docs/ModulePlan.md`、`docs/DataSchema.md`、`docs/ToolContracts.md`、`docs/Architecture.md`、`docs/Evaluation.md`、`docs/AcceptanceCriteria.md`、`docs/Limitations.md` |
| 计划目标 | 将 MVP 拆为一次只交付一个可观察增量、可独立测试和可人工审查的任务 |
| 当前状态 | 实施计划完成，尚未开始业务代码 |

## 一、执行规则

1. 严格按 T00→T20 顺序推进，未满足前置条件不得跳到完整 Graph；
2. 每次 Codex 任务只执行一个任务编号，不一次生成整个系统；
3. 每个任务先写/更新测试，再实现最小代码，通过本任务测试后停止；
4. 独立 Tool/Service 先验收，再接入专项 Graph；
5. T10 真实数据评论专项闭环通过后，才开始其他模块与完整 Graph；
6. 没有真实数据的模块使用受控合法样例或 Demo 实现接口、确定性逻辑和降级，不声称真实业务有效；
7. 所有人工审查点都要记录“批准/修改/阻断”、审查人和版本；
8. `NOT_RUN/NOT_EVALUABLE` 不得写成 PASS；
9. 任务发现设计冲突时只记录并请求确认，不擅自修改冻结契约；
10. 目录和文件名可在 T00 审查时做一次最小调整，之后不得随意重组。

### 1.1 计划中的最小目录

```text
cross-border-product-agent/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── dependency-lock-file
├── .env.example
├── configs/
├── src/cross_border_agent/
│   ├── app/
│   ├── schemas/
│   ├── config/
│   ├── adapters/
│   ├── tools/
│   ├── services/
│   ├── storage/
│   ├── graph/
│   ├── reporting/
│   └── observability/
├── demo/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── workflow/
│   ├── evaluation/
│   └── fixtures/
└── docs/
```

只创建当前任务实际使用的子目录和文件。不要在 T00 批量生成空模块。

### 1.2 阶段关系

```mermaid
flowchart LR
    A["基础契约 T00-T02"] --> B["本地数据入口 T03-T04"]
    B --> C["真实评论数据治理 T05"]
    C --> D["M04 独立能力 T06"]
    D --> E["门禁/报告/审批 T07-T09"]
    E --> F["首个专项闭环 T10"]
    F --> G["M08/M03/M05/M06/M07 T11-T15"]
    G --> H["完整 Demo 与配置 T16"]
    H --> I["完整门禁/评分 T17"]
    I --> J["完整 Graph T18"]
    J --> K["UI 与交付评估 T19-T20"]
```

---

## 二、基础工程与公共契约

## T00：仓库骨架、依赖和质量入口

| 项目 | 内容 |
|---|---|
| 目标 | 建立可安装、可测试、无业务空实现的最小 Python 工程 |
| 前置条件 | Step 1-8 文档已批准；确定仓库根目录 |
| 输入文件 | `AGENTS.md`、`docs/V0ProjectBaseline.md` 项目目录、`docs/AcceptanceCriteria.md` GitHub 交付要求 |
| 修改文件 | `pyproject.toml`、锁文件、`.gitignore`、`.env.example`、`README.md`、最小包 `src/cross_border_agent/__init__.py`、测试配置、CI 配置 |
| 实现内容 | 固定 Python 版本；声明最小运行/开发依赖；配置格式化、静态检查和测试命令；建立导入 smoke test；README 标注未完成能力和设计文档入口 |
| 禁止内容 | 不创建空 Tool/Node/Adapter；不接入 LLM/外部 API；不批量生成未来目录；不提交密钥或数据 |
| 测试 | 新环境安装；包导入；最小测试命令；CI 在失败测试时返回失败 |
| 完成标准 | 锁文件可复现安装；smoke test 与 CI 通过；仓库没有空业务实现 |
| 人工审查点 | 审查 Python 版本、依赖清单、锁文件类型、目录和许可证；批准后冻结基础依赖策略 |

## T01：领域 Schema、枚举和配置元数据

| 项目 | 内容 |
|---|---|
| 目标 | 将 DataSchema 的公共类型、请求、数据资产、三态、问题、血缘、模块结果头和版本字段实现为可校验模型 |
| 前置条件 | T00 通过 |
| 输入文件 | `docs/DataSchema.md` 第一至七、九、十四、十五、十七节；`docs/ToolContracts.md` 统一调用语义 |
| 修改文件 | `src/cross_border_agent/schemas/*.py`、`src/cross_border_agent/config/models.py`、`tests/unit/schemas/*`、必要配置 Schema |
| 实现内容 | 固定枚举；TypedValue/MoneyValue；AnalysisRequest；DataSource/DataAsset/CleanDataset/DataProfile/Readiness；Evidence/Assumption/Issue/Lineage；Runtime/ModuleExecution；approved/demo_only/config_version 元数据 |
| 禁止内容 | 不实现业务计算；不添加 Schema 外字段；不把 unknown 转 0；不创建组合模式字段 |
| 测试 | 合法/非法枚举；专项/完整请求交叉校验；Decimal、币种、单位、时间、null/unknown；序列化往返；版本缺失 |
| 完成标准 | 目标 Schema 均可解析和拒绝无效输入；与 DataSchema 字段清单逐项对照通过 |
| 人工审查点 | 审查字段映射、可空性、枚举和配置批准语义；任何契约差异必须先修正文档或实现 |

## T02：文件型 Artifact Store、哈希和版本一致性

| 项目 | 内容 |
|---|---|
| 目标 | 提供 MVP 唯一使用的本地不可变 Artifact 存储和引用解析能力 |
| 前置条件 | T01 通过 |
| 输入文件 | `docs/DataSchema.md` 持久化矩阵；`docs/ToolContracts.md` 副作用/幂等规则；`docs/Architecture.md` Checkpoint/Artifact 边界 |
| 修改文件 | `src/cross_border_agent/storage/artifacts.py`、`src/cross_border_agent/storage/hashing.py`、相关 Schema、`tests/unit/storage/*` |
| 实现内容 | 内容哈希；原子写入；不可变引用；元数据版本；安全路径解析；重复写幂等；哈希/版本校验；测试临时目录存储 |
| 禁止内容 | 不引入数据库/云存储抽象；不覆盖既有 artifact；不保存密钥、客户端或 Graph State；不使用宽泛路径删除 |
| 测试 | 相同内容幂等；内容改变新引用；哈希篡改；路径穿越；写入失败；并发/重复提交最小测试 |
| 完成标准 | Artifact 可写、读、验哈希且不可被静默覆盖；错误码符合契约 |
| 人工审查点 | 审查本地存储位置、数据最小化和保留边界；生产存储选型仍保持未决定 |

---

## 三、共享本地数据入口

## T03：TC-02/TC-03 数据登记与规范化

| 项目 | 内容 |
|---|---|
| 目标 | 实现 CSV/受控文档/手工输入的来源登记和确定性规范化 |
| 前置条件 | T01-T02 通过 |
| 输入文件 | `docs/DataSourcePlan.md` 数据治理与字段映射；`docs/DataSchema.md` 第五、六、十六节；`docs/ToolContracts.md` TC-02/TC-03 |
| 修改文件 | `src/cross_border_agent/adapters/csv_adapter.py`、`tools/data_assets.py`、`tools/normalization.py`、Schema、`tests/unit/data/*`、D2 最小夹具 |
| 实现内容 | 文件格式/编码/表头读取；来源和许可字段；资产哈希；显式 field_mapping；类型/单位/时间规范化；TransformationRecord；清洗结果引用 |
| 禁止内容 | 不做质量三态；不猜歧义字段；不调用 LLM；不自动联网；不把未知值补 0 |
| 测试 | UTF-8、空/损坏 CSV、不支持格式、歧义映射、非法类型、单位转换、重复运行、Demo real_time=false |
| 完成标准 | TC-02/03 契约测试通过；所有路径 LLM 调用数为 0；结果和转换可追溯 |
| 人工审查点 | 审查每种输入允许的固定映射、个人信息处理和错误信息是否最小充分 |

## T04：TC-04/TC-05/SC-02 质量画像与模块就绪三态

| 项目 | 内容 |
|---|---|
| 目标 | 实现模块专属质量配置、DataProfile 和 ready/degraded/blocked 路由结果 |
| 前置条件 | T03 通过 |
| 输入文件 | `docs/DataSourcePlan.md` 各模块最低校验与三态；`docs/ModulePlan.md` M02；`docs/ToolContracts.md` TC-04/05、SC-02；`docs/Evaluation.md` D2 |
| 修改文件 | `tools/data_profile.py`、`tools/readiness.py`、`services/data_preparation.py`、`configs/readiness/*.yaml`、`tests/unit/readiness/*`、`tests/integration/data_preparation/*` |
| 实现内容 | 缺失/重复/异常/关联覆盖率；模块专属 required/optional 字段；disabled_metrics、prohibited_claims 和最小修复项；SC-02 组合 TC-02-05；运行计数 |
| 禁止内容 | 不建立全量强耦合校验；degraded 不询问是否继续；blocked 不连带无关模块；不调用 LLM |
| 测试 | D2 ready/degraded/blocked；评论缺 product/market；M07 缺成本；M08 缺核心/缺 on_hand；跨模块隔离；data_processing_llm_calls=0 |
| 完成标准 | 三态与 IssueRecord 精确匹配 golden；degraded 可继续；blocked 只有目标模块停止；全部数据路径 LLM=0 |
| 人工审查点 | 审查各模块最低校验配置；未批准样本/时效阈值不得硬编码为生产值 |

## T05：R1 真实评论资产治理与冻结

| 项目 | 内容 |
|---|---|
| 目标 | 使至少一个真实获得的评论快照满足专项 POC 的来源、许可、范围、隐私和版本前置条件 |
| 前置条件 | T03-T04 通过；用户可提供数据说明 |
| 输入文件 | `data/shopee_comment_datasets_annotated.csv` 或合法替代文件；`docs/DataSourcePlan.md` 2.1-2.3；`docs/Evaluation.md` 3.2；`docs/AcceptanceCriteria.md` AC-REAL-01 |
| 修改文件 | `data/README.md` 或不可分发数据获取说明、来源/许可元数据、标签字典、隐私说明、测试用固定抽样索引/哈希；不一定提交原数据 |
| 实现内容 | 记录来源、许可、语言/市场/时间/采集范围、label 定义、PII 处理和内容哈希；建立不泄露原始敏感数据的固定评估切片规则 |
| 禁止内容 | 不分析或外推未确认范围；不假设许可；不提交无权分发的数据；不伪造 product_id/market |
| 测试 | 元数据 Schema；哈希匹配；许可状态；脱敏/最小化；读取固定快照；缺 product/market 预期 degraded |
| 完成标准 | AC-REAL-01 可实际判 PASS；若许可无法确认，明确 BLOCKED 并由用户提供替代真实数据，不能用 Demo 绕过 |
| 人工审查点 | 用户必须确认来源、许可、隐私和允许声明范围；这是进入 T10 正式 POC 的强制审查点 |

---

## 四、首个独立专业模块与专项闭环组件

## T06：M04 评论分析独立 Tool/Service

| 项目 | 内容 |
|---|---|
| 目标 | 在不接入 Graph 的情况下实现 TC-07/08/09/10 和 SC-04 的完整评论分析能力 |
| 前置条件 | T04 通过；T05 至少可提供合法调试/POC 范围；本地模型资产批准 |
| 输入文件 | `docs/DataSchema.md` ReviewInput/Topic/Result/LocalMLRunMetadata；`docs/ToolContracts.md` TC-07-10、SC-04；`docs/Evaluation.md` 评论测试 |
| 修改文件 | `tools/review_embeddings.py`、`tools/review_clustering.py`、`tools/review_insights.py`、`services/review_analysis.py`、`configs/models.yaml`、相关测试和 fixture |
| 实现内容 | 评论评分分布；本地 Embedding；固定 KMeans/配置聚类；代表样本；主题统计；模型/参数/seed/质量/输入输出哈希；可选命名接口和确定性回退 |
| 禁止内容 | 不下载/替换模型；不让 LLM 做聚类或评分；不声称数据集外需求；不因命名失败改变聚类；不接入 Graph |
| 测试 | 评分分布 golden；空/短/多语言文本；固定 seed 可追溯；版本冲突；单簇质量 not_evaluable；LLM 关闭/失败；调用预算 |
| 完成标准 | SC-04 独立调用返回合法 ReviewInsightResult；全部 ML 元数据齐全；结构化结果不依赖 LLM |
| 人工审查点 | 审查本地模型名称/版本/许可、参数、seed、质量指标和代表评论隐私 |

## T07：TC-15 模块级证据门禁

| 项目 | 内容 |
|---|---|
| 目标 | 实现 module_scope 门禁，先支持 M04，结构允许后续 M03-M08 复用 |
| 前置条件 | T06 通过 |
| 输入文件 | `docs/DataSchema.md` EvidenceGateResult；`docs/ToolContracts.md` TC-15；`docs/ModulePlan.md` M09；`docs/AcceptanceCriteria.md` AC-GATE-01/02 |
| 修改文件 | `tools/evidence_gate.py`、`configs/gates/module_*.yaml`、`tests/unit/gates/*` |
| 实现内容 | 检查 readiness、来源/许可/时效、关联、模型质量、disabled/prohibited；输出 sufficient/limited/insufficient_evidence、may_generate_report 和缺口 |
| 禁止内容 | 不实现 full gate；不计算分数；不改模块结果；不调用 LLM；不把 M04 通过视为完整通过 |
| 测试 | M04 ready/degraded/blocked；许可未知；模型质量不可评；过期；模块值非空；专项 may_calculate_decision=false |
| 完成标准 | 模块门禁 golden 全通过；limited 可生成受限报告；insufficient 只能生成缺口报告 |
| 人工审查点 | 审查 Demo/POC 门禁配置与 allowed/prohibited claims；生产阈值未批准时保持明确状态 |

## T08：SC-11 专项与缺口 Markdown 报告

| 项目 | 内容 |
|---|---|
| 目标 | 实现不依赖 Graph 的 ModuleReport/M04 和模块 GapReport 构建 |
| 前置条件 | T07 通过 |
| 输入文件 | `docs/DataSchema.md` ReportHeader/ModuleReport/GapReport；`docs/ToolContracts.md` TC-17/SC-11；`docs/Evaluation.md` 报告评估 |
| 修改文件 | `reporting/templates/*`、`tools/report_narrative.py`、`services/report_builder.py`、Schema、报告 golden 和测试 |
| 实现内容 | 确定性 Markdown 模板；范围、来源、模型、证据、限制、disabled 指标、补数动作；可选 TC-17 表达；内容哈希和版本 |
| 禁止内容 | 不实现 DecisionReport；不出现 overall_score/完整建议/未运行模块；不允许 LLM 改事实；不自动接受或导出 |
| 测试 | LLM 关闭/失败；Schema；golden 关键字段；证据映射；禁止声明扫描；新报告 needs_review |
| 完成标准 | 两类报告可独立生成、可追溯且确定性回退有效；AC-REAL-05/06 的自动部分通过 |
| 人工审查点 | 人工逐项检查范围、代表样本、隐私、限制和表达，不以语言流畅替代事实验收 |

## T09：TC-18/TC-19 审批与导出原语

| 项目 | 内容 |
|---|---|
| 目标 | 独立实现报告审批记录、版本安全和审批后 Markdown 导出 |
| 前置条件 | T08 通过；T02 Artifact Store 可用 |
| 输入文件 | `docs/DataSchema.md` ApprovalRecord；`docs/ToolContracts.md` TC-18/19；`docs/Architecture.md` 人工审核；`docs/AcceptanceCriteria.md` AC-APR |
| 修改文件 | `tools/approvals.py`、`tools/report_export.py`、相关 Schema、`tests/unit/approval/*` |
| 实现内容 | 五个显式动作；actor/version/hash/confirmation 校验；不可变 ApprovalRecord；accepted 后独立幂等导出；安全目标路径 |
| 禁止内容 | 不默认 accept；不自动导出；不触发上架/调价/采购/库存；不接受旧报告版本 |
| 测试 | accept 正/负向；旧版本；reject 原因；changes/data 必填；create_scenario；未审批导出；重复导出；路径穿越 |
| 完成标准 | TC-18/19 契约全部通过，副作用只限批准记录和受控文件导出 |
| 人工审查点 | 审查动作语义、actor 身份来源、导出目录和审计字段 |

---

## 五、首个真实数据专项 Graph

## T10：M04 专项 LangGraph、Checkpoint 和真实 POC

| 项目 | 内容 |
|---|---|
| 目标 | 完成第一个可暂停、可恢复、可审批的真实评论专项闭环 |
| 前置条件 | T05 人工批准；T06-T09 独立验收通过；选择最小持久化 Checkpointer |
| 输入文件 | `docs/Architecture.md` 专项路径/N00-N12；`docs/Evaluation.md` R1；`docs/AcceptanceCriteria.md` AC-REAL、AC-FLOW/ERR/APR；R1 固定数据版本 |
| 修改文件 | `graph/state.py`、`graph/nodes.py`、`graph/routing.py`、`graph/builder.py`、应用命令入口、Checkpoint 实现、workflow/integration tests |
| 实现内容 | StartAnalysis；N00/N01/N02/N04/N09M/N11M或N11G/N12W/N12A/N12E/NXI/NXF；增量 State/reducers；interrupt/resume；真实 R1 专项运行和报告 |
| 禁止内容 | 不接入 M03/M05-M08；不创建 N10 路径；不要求无关数据；不自动 accept/export；Node 不复制算法 |
| 测试 | Architecture A/B/H/I/J/K 的专项部分；degraded 自动继续；blocked NXI；Checkpoint 恢复不重复 ML/报告；调用预算；真实 R1 端到端 |
| 完成标准 | AC-REAL-01 至 07 实际 PASS；专项 State 无未选模块；报告 needs_review；显式审批后方可导出 |
| 人工审查点 | 强制里程碑：用户审查真实数据范围、报告、模型追踪、节点路径和审批证据；未批准不得进入 T11 |

---

## 六、其余独立专业模块

## T11：M08 库存基础公式与标准 Demo

| 项目 | 内容 |
|---|---|
| 目标 | 独立实现 P1 强制 TC-14，并通过 10/12/52/12.00 golden |
| 前置条件 | T10 通过；`inventory_formula_demo_v1` 人工确认 |
| 输入文件 | `docs/DataSchema.md` Inventory；`docs/ToolContracts.md` TC-14；`docs/Evaluation.md` 4.2；`docs/AcceptanceCriteria.md` AC-INV |
| 修改文件 | `tools/inventory.py`、`configs/formulas/inventory_demo.yaml`、Schema、fixtures、`tests/unit/inventory/*` |
| 实现内容 | 平均日销量输入/计算口径；安全库存、补货点、覆盖天数；Decimal/取整；formula_trace；basis/business_validity/claim_limit |
| 禁止内容 | 不做需求预测；不将 Demo 当真实建议；不调用 LLM；不触发采购；不接入 Graph |
| 测试 | 精确 golden；0/负销量；负波动；非正提前期；越界服务水平；缺 on_hand；Demo 隔离 |
| 完成标准 | AC-INV-01 至 06 PASS；TC-14 独立可运行；全部数值可复算 |
| 人工审查点 | 审查公式、z 配置、取整和“仅证明功能”声明 |

## T12：M03 市场基准独立 Tool

| 项目 | 内容 |
|---|---|
| 目标 | 实现 TC-06 固定商品样例的市场统计与范围限制 |
| 前置条件 | T10 通过；M03 Demo 商品 Schema/夹具可用 |
| 输入文件 | `docs/DataSchema.md` MarketBenchmark；`docs/ToolContracts.md` TC-06；`docs/DataSourcePlan.md` M03；`docs/AcceptanceCriteria.md` AC-CALC-01 |
| 修改文件 | `tools/market_benchmark.py`、M03 fixture/golden、单元测试 |
| 实现内容 | 价格/商品评分/评论量分布、样本集中度、范围/时点/来源、unknown 处理和血缘 |
| 禁止内容 | 不抓取平台；不声称样本代表全站；不调用 LLM；不实现评分或 Graph |
| 测试 | 手工 golden；空样本；缺价格；币种混用；重复商品；异常值；稳定顺序 |
| 完成标准 | TC-06 合同和 AC-CALC-01 PASS；报告所需结构化字段齐全 |
| 人工审查点 | 审查样本口径和禁止代表性声明 |

## T13：M05 本地政策 RAG 与 G1 黄金集

| 项目 | 内容 |
|---|---|
| 目标 | 实现 TC-11 固定权威语料检索、引用、时效过滤和拒答 |
| 前置条件 | T10 通过；合法政策样例和来源元数据可用 |
| 输入文件 | `docs/DataSchema.md` Policy/Compliance；`docs/ToolContracts.md` TC-11；`docs/Evaluation.md` G1/RAG；`docs/AcceptanceCriteria.md` AC-RAG |
| 修改文件 | `tools/compliance_retrieval.py`、最小本地索引/加载代码、`demo/policies/`、G1 查询/黄金证据、RAG 测试 |
| 实现内容 | 本地检索；市场/品类/日期过滤；EvidenceItem；冲突来源；unknown/needs_manual_review；引用解析和指标记录 |
| 禁止内容 | 不联网抓取；不让 LLM 生成政策；不输出法律结论；不以相似度最高自动替代适用性校验 |
| 测试 | 正确命中、错误市场、过期/替代、类别不适用、冲突和无资料；引用哈希；Hit@K 等指标仅实测 |
| 完成标准 | AC-RAG-01 至 05 PASS；无资料拒答；G1 和语料版本可复现 |
| 人工审查点 | 审查来源权威性、有效期、黄金标注和允许/禁止结论；一般化阈值仍可待定 |

## T14：M06 物流适配独立 Tool

| 项目 | 内容 |
|---|---|
| 目标 | 实现 TC-12 固定规格/规则/费率下的物流适配和 unknown 降级 |
| 前置条件 | T10 通过；受控物流规则/费率夹具可用 |
| 输入文件 | `docs/DataSchema.md` Logistics；`docs/ToolContracts.md` TC-12；`docs/DataSourcePlan.md` M06；`docs/AcceptanceCriteria.md` AC-CALC-02 |
| 修改文件 | `tools/logistics.py`、规则配置、fixtures/golden、单元测试 |
| 实现内容 | 实重/体积重/计费重；尺寸/重量/电池等限制；渠道状态；费用；规则 ID/生效期/来源；unknown |
| 禁止内容 | 不声称覆盖全部渠道；缺规则不确定可运；不调用外部 API/LLM；不接入 Graph |
| 测试 | 公式、单位、边界等于、超限、电池未知、过期规则、缺费率、币种和版本冲突 |
| 完成标准 | TC-12/AC-CALC-02 PASS；确定、未知、不可用严格区分 |
| 人工审查点 | 审查 Demo 规则、渠道限制、有效期和非真实覆盖声明 |

## T15：M07 单位经济性独立 Tool

| 项目 | 内容 |
|---|---|
| 目标 | 实现 TC-13 固定售价和完整成本情景的可复算单位经济性 |
| 前置条件 | T12/T14 独立结果可选可用；成本/汇率/费率 Demo 配置可用 |
| 输入文件 | `docs/DataSchema.md` UnitEconomics；`docs/ToolContracts.md` TC-13；`docs/DataSourcePlan.md` M07；`docs/AcceptanceCriteria.md` AC-CALC-03/04 |
| 修改文件 | `tools/unit_economics.py`、成本/汇率 fixture、golden、单元测试 |
| 实现内容 | M01 用户售价；M02 校验成本；可选 M03 基准/M06 物流；逐项成本、汇率时点、贡献毛利、情景结果、unknown 和血缘 |
| 禁止内容 | 不把 M02 校验写成业务批准；不把未知成本按 0；不生成真实利润承诺；不调用 LLM；不接入 Graph |
| 测试 | Decimal golden；多币种/缺汇率；缺成本；负/零毛利；售价边界；M03/M06 可用/失败回退；版本冲突 |
| 完成标准 | TC-13/AC-CALC-03/04 PASS；每个情景可独立复算 |
| 人工审查点 | 审查 Demo 成本、汇率、费率和允许的业务声明 |

---

## 七、完整决策夹具、门禁与评分

## T16：D1/D2 完整 Demo 包和批准配置

| 项目 | 内容 |
|---|---|
| 目标 | 建立 portable blender / Philippines 可复现完整 Demo 和预期结构化结果 |
| 前置条件 | T11-T15 通过；M04 已通过 T10；所有 Demo 数据来源允许提交 |
| 输入文件 | `docs/Evaluation.md` 第三至五节；`docs/V0ProjectBaseline.md` 标准输入；`docs/Limitations.md` Demo 边界 |
| 修改文件 | `demo/request.json`、products/reviews/policies/logistics/cost/inventory、gate/scoring 配置、expected golden、`demo/README.md`、D2 夹具 |
| 实现内容 | 固定请求和 M03-M08 输入；demo_only/real_time=false；内容哈希；expected 模块结果；配置 Schema；独立复算说明 |
| 禁止内容 | 不把基线建议权重当生产规则；不伪装真实 Shopee/Philippines 经营数据；不包含未授权数据；不生成 Graph |
| 测试 | 所有夹具 Schema/hash；模块独立 golden；配置权重/阈值/否决完整性；M08 function_only；损坏/缺失夹具 |
| 完成标准 | D1 可供六模块独立运行且 expected 可复算；D2 覆盖三态/错误；Demo 范围清楚 |
| 人工审查点 | 强制批准 `demo_gate_v1`、`demo_scoring_v1`、公式和 expected 状态；确认只用于技术验收 |

## T17：完整门禁与 TC-16 评分决策

| 项目 | 内容 |
|---|---|
| 目标 | 扩展 TC-15 full_decision_scope 并实现 TC-16 七维评分/否决/五状态 |
| 前置条件 | T16 Demo 配置人工批准；M03-M08 结构化结果可独立生成 |
| 输入文件 | `docs/DataSchema.md` EvidenceGate/Decision；`docs/ToolContracts.md` TC-15/16；`docs/BusinessWorkflow.md` D1-D5；`docs/AcceptanceCriteria.md` AC-GATE/DEC |
| 修改文件 | `tools/evidence_gate.py`、`tools/opportunity_decision.py`、配置加载、完整 gate/decision tests |
| 实现内容 | M03-M08 map 覆盖/null 缺口；sufficient/may_calculate；七维标准化/权重；明确否决；五状态；配置/结果版本和血缘 |
| 禁止内容 | 不调用 LLM；不接受专项输入；不补平均分；不在非 sufficient 时创建 DecisionResult；不将 Demo 配置用于生产 |
| 测试 | 六个模块分别缺失；module pass/full fail；过期/许可；七维、权重和阈值边界；五状态；否决有/无证据；未批准配置 |
| 完成标准 | AC-GATE-01 至 05、AC-DEC-01 至 07 的工具级部分 PASS；全部数值可复算 |
| 人工审查点 | 审查完整门禁、Demo 阈值/状态、否决原因和生产配置仍未批准的保护 |

---

## 八、完整 Graph、UI 和最终交付

## T18：完整决策 LangGraph

| 项目 | 内容 |
|---|---|
| 目标 | 在已有独立模块上组合完整并行、汇合、评分、报告和审批路径 |
| 前置条件 | T10 专项 Graph 通过；T11-T17 独立能力全部通过 |
| 输入文件 | `docs/Architecture.md` 完整路径、条件边、失败和 Checkpoint；`docs/ToolContracts.md` 运行矩阵；`docs/AcceptanceCriteria.md` AC-FLOW/GAP/ERR/APR/OPS |
| 修改文件 | `graph/nodes.py`、`graph/routing.py`、`graph/builder.py`、State reducer/Checkpoint、DecisionReport 模板、workflow tests |
| 实现内容 | full route；M03/M04/M05/M06/M08 并行；M07 等待 M03/M06 终态；join；N09F→N10或N11G；N11D；强制 N12W；局部/全局失败；调用计数 |
| 禁止内容 | Node 不复制算法；blocked 分支不阻塞其他分支；缺模块不评分；不自动批准/导出；不增加组合模式 |
| 测试 | Architecture C-G 及完整 H-K；并发不同延迟；每模块 blocked/failed；LLM 失败；Checkpoint/版本失败；预算≤18/17；State 最小化 |
| 完成标准 | D1 sufficient 正常路径和缺数 GapReport 路径均实际通过；Graph A-K 全覆盖；没有无限等待或伪结果 |
| 人工审查点 | 用户审查两条完整报告、节点轨迹、门禁、Demo 状态、调用预算和审批暂停 |

## T19：Streamlit 最小交互与可观测性

| 项目 | 内容 |
|---|---|
| 目标 | 提供非技术用户可完成任务、补数、审查和导出的最小界面，并展示必要运行证据 |
| 前置条件 | T18 通过 |
| 输入文件 | `docs/BusinessWorkflow.md` 用户动作；`docs/Architecture.md` 输入命令/审计；`docs/AcceptanceCriteria.md` 演示顺序；`docs/Limitations.md` 禁止声明 |
| 修改文件 | `app/streamlit_app.py`、应用服务、`observability/*`、UI tests/smoke、README 演示说明 |
| 实现内容 | 选择模式/单模块；上传/说明数据；显示三态和限制；启动/恢复；报告审查五动作；显式确认；审批后独立导出；节点/版本/调用摘要 |
| 禁止内容 | 不用文件类型自动升级完整模式；不隐藏 degraded/blocked；不默认 accept；不展示未运行模块；不加入自动商业执行或组合模式 |
| 测试 | 专项/完整 UI smoke；表单校验；等待审核；旧版本；未审批导出；Markdown 不可信输入转义；敏感日志检查 |
| 完成标准 | 用户可按 AcceptanceCriteria 第十三节完成演示；UI 不绕过任何 Tool/Graph/审批契约 |
| 人工审查点 | 用户审查交互是否清晰、限制是否显著、动作是否显式；页面美化不阻塞核心正确性 |

## T20：全量评估、CI、GitHub 交付与 MVP 验收

| 项目 | 内容 |
|---|---|
| 目标 | 执行 Step 7 全部 MUST 验收并形成可复现发布证据 |
| 前置条件 | T19 通过；R1/D1/D2/G1、配置、环境和用户审查人可用 |
| 输入文件 | `docs/Evaluation.md` 全文；`docs/AcceptanceCriteria.md` 全文；`docs/Limitations.md`；全部代码/测试/配置/数据说明 |
| 修改文件 | `tests/evaluation/*`、CI、README、评估运行记录、示例报告、变更记录、许可/安全说明；只修复验收发现且在范围内的问题 |
| 实现内容 | 单元/集成/工作流/RAG/报告/审批/安全测试；调用/Token/延迟记录；真实评论专项；完整正常/缺数；GitHub 交付清单；最终验收表 |
| 禁止内容 | 不把 NOT_RUN/NOT_EVALUABLE 写 PASS；不虚构准确率/SLA/节约；不提交无许可数据/密钥；不因验收失败放宽 MUST 标准 |
| 测试 | AC-SCOPE 至 AC-GH 全部逐项执行；固定环境重复运行；CI 全绿；手工报告审查；安全扫描；安装/演示复现 |
| 完成标准 | 所有 MUST=PASS、无阻断缺陷、GitHub 内容齐全、评估记录绑定 commit/data/config/model 版本；否则结论必须为 MVP_NOT_ACCEPTED |
| 人工审查点 | 最终用户显式批准验收记录后才能标记 MVP_ACCEPTED；批准不触发任何商业执行 |

---

## 九、任务状态与交付模板

### 9.1 状态

每个任务使用：

```text
pending
in_progress
blocked
ready_for_human_review
accepted
```

`blocked` 必须说明外部输入或决议，不得因实现困难滥用。`accepted` 只有在测试通过且人工审查点完成后使用。

### 9.2 单任务交付记录

```text
Task ID:
Objective:
Assumption:
Changed files:
Observable result:
Tests executed:
Test result:
Not run / not evaluable:
Remaining risk:
Human review evidence:
Decision: ready_for_human_review / accepted / blocked
```

### 9.3 不得跨越的里程碑

| 里程碑 | 必须满足后才能继续 |
|---|---|
| M-A 基础契约 | T00-T04 accepted；M02 三态和 LLM=0 |
| M-B 真实专项 | T05 来源/许可批准，T06-T10 accepted，真实专项报告经用户审核 |
| M-C 独立专业能力 | T11-T15 accepted；每个模块独立契约/降级通过 |
| M-D 完整决策配置 | T16 Demo/门禁/评分配置人工批准，T17 accepted |
| M-E 完整 Graph | T18 accepted；正常与 insufficient_data 均通过 |
| M-F MVP 发布 | T19-T20 accepted；所有 MUST PASS；用户显式签署 MVP_ACCEPTED |

---

## 十、计划完成标准

- 每个任务均包含目标、前置条件、输入文件、修改文件、实现内容、禁止内容、测试、完成标准和人工审查点；
- 顺序保证先独立模块、后 Graph，先真实专项、后完整决策；
- M02 是模块专属共享入口，不是全量强耦合门槛；
- 无数据模块先使用受控接口、Demo 和降级验收，不制造真实结论；
- M08、完整门禁、五状态、人工暂停审批和调用预算均有独立任务；
- 任意模块组合、实时接口、预测和复杂 Multi-Agent 未被暗中纳入；
- 最终发布必须以 `docs/AcceptanceCriteria.md` 的实际证据和用户显式批准为准。
