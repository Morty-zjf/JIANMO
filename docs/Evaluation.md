# Cross-border Product Intelligence Agent MVP 评估方案

## 文档信息

| 项目 | 内容 |
|---|---|
| 对应阶段 | Work Step 7：确定 MVP、验收和评估 |
| 输入材料 | `docs/DesignReview.md`、`docs/V0ProjectBaseline.md`、`docs/BusinessWorkflow.md`、`docs/DataSourcePlan.md`、`docs/ModulePlan.md`、`docs/DataSchema.md`、`docs/ToolContracts.md`、`docs/Architecture.md` |
| 配套文件 | `docs/AcceptanceCriteria.md`、`docs/Limitations.md` |
| 评估对象 | 单模块专项流程、完整决策流程、确定性 Tool、本地 ML、RAG、报告、人工审批和运行资源 |
| 评估原则 | 先验证范围、确定性、证据和安全，再评价表达质量；Demo 功能通过不等于真实业务有效 |
| 当前状态 | 评估设计完成，尚未执行软件测试 |

## 一、评估结论口径

### 1.1 三种状态

所有指标、测试项和业务效果只能标记为以下三种状态之一：

| 状态 | 使用条件 | 允许表述 | 禁止表述 |
|---|---|---|---|
| `已实际运行` | 已在记录的代码版本、数据版本、配置版本和环境上执行，且保留原始结果 | 报告实测值、通过/失败和证据路径 | 把单次结果外推成长期效果 |
| `可以计算但尚未运行` | 输入、公式、评估方法和证据格式已经定义，但尚未执行 | 说明如何计算和需要什么输入 | 填写猜测数值或宣称已通过 |
| `尚不具备评估条件` | 缺实现、合法数据、批准配置、标注集或业务基准 | 明确缺口和解除条件 | 虚构准确率、效率、节约比例或业务提升 |

截至本文件生成时，没有可供验收的软件实现和运行记录，因此除上游已完成的文件/表头核对外，本文件中的软件指标均为“可以计算但尚未运行”或“尚不具备评估条件”。

### 1.2 发布判断

MVP 是否通过由 `docs/AcceptanceCriteria.md` 判断。本文件负责定义数据、场景、指标和记录方法，不以页面能够打开、报告能够生成或单个 Demo 成功代替验收。

必须同时满足：

1. 至少一个合法、真实可得数据的专项闭环通过；
2. portable blender / Philippines 标准 Demo 的完整决策正常流程通过；
3. 数据不足、局部失败、LLM 失败、暂停恢复和审批安全场景通过；
4. M02 数据处理和所有数值/门禁/评分路由中的 LLM 调用为 0；
5. 未出现虚假结果、未运行模块结论、未批准导出或 Demo 外推；
6. 所有必需测试证据、配置版本和 GitHub 交付物齐全。

---

## 二、MVP 评估范围

### 2.1 必须评估

| 范围 | 必须验证的能力 |
|---|---|
| M01 | 专项/完整模式校验、单模块选择、目标市场与候选品上下文 |
| M02 | 来源登记、规范化、质量画像、模块就绪三态；全部使用本地 Python |
| M03 | 固定商品样例的价格、商品评分、评论量和样本集中度统计 |
| M04 | 评论评分分布、本地 Embedding、KMeans/固定聚类、主题与代表样本 |
| M05 | 权威政策样例的本地检索、引用、时效、适用范围和拒答 |
| M06 | 固定规格与规则下的计费重量、渠道适配、费用和风险 |
| M07 | 固定售价/成本/费率情景下的单位经济性精确计算 |
| M08 | 标准 Demo 的平均日销量、安全库存、补货点和覆盖天数精确计算 |
| M09 | 模块级与完整决策级门禁、缺口、允许/禁止结论 |
| M10 | 仅在完整门禁充分后计算七维分项、否决和五种状态 |
| M11 | 专项报告、完整决策报告和缺口报告的结构、引用与范围一致性 |
| M12 | 报告暂停、显式审批、版本校验和审批后导出 |
| Graph | 动态专项路径、完整并行/汇合、局部失败隔离、Checkpoint 恢复 |

### 2.2 本轮不作为通过依据

- M13-M15 的真实外部接入、实时监控、多市场比较或预测；
- 任意多模块组合及组合评分；当前只验收一个模块的专项模式和 M03-M08 完整决策模式；
- 自动上架、调价、采购、库存写回或其他商业执行；
- 未经授权的 Shopee 抓取或全站代表性；
- 生产级并发、可用性、灾备或企业权限体系；
- 选品成功率、销量提升、成本节约和工作效率提升。

---

## 三、评估数据包

### 3.1 数据包分层

| 数据包 | 用途 | 数据性质 | 是否能证明真实业务有效 |
|---|---|---|---:|
| R1 评论专项数据包 | 验收至少一个真实可得数据专项闭环 | 真实获得的固定评论快照；必须补齐来源、许可、标签和隐私说明 | 仅证明该数据集范围内的专项能力 |
| D1 完整决策标准 Demo | 验收 M03-M12 技术闭环 | 受控商品、评论、政策、物流、成本、库存和评分测试夹具 | 否 |
| D2 三态与错误夹具 | 验收 ready/degraded/blocked、损坏输入、版本冲突和失败恢复 | 人工构造的最小边界数据 | 否 |
| G1 RAG 黄金集 | 验收检索、来源、市场、时效和拒答 | 固定权威样例及人工标注查询—证据对应关系 | 只证明固定语料上的检索行为 |

### 3.2 R1 评论专项数据包

当前候选文件为：

`data/shopee_comment_datasets_annotated.csv`

上游仅核对到 131,245 行和字段 `Username`、`Rating`、`Date and Time`、`Comment`、`label`。正式专项验收前必须提供：

1. 数据来源和取得方式；
2. 使用许可及许可范围；
3. 语言、市场、时间范围和采集范围；
4. `label` 的定义、标注过程及允许用途；
5. 用户名等潜在个人信息的最小化/脱敏方案；
6. 固定文件哈希和不可变数据版本。

在这些信息未确认前，该文件只能用于本地方法调试，不能将 R1 标记为“已实际运行并通过正式验收”。若许可无法确认，应替换为另一份合法真实评论快照。

R1 的预期范围固定为“当前数据集内的评论评分与主题分析”。缺少 `product_id` 和 `market` 时必须为 `degraded`，商品关联覆盖率和市场关联覆盖率为 0，不得外推到某商品、品类、店铺、市场或 Shopee 全站。

### 3.3 D1 完整决策标准 Demo 文件集

实现仓库必须提供以下版本化夹具或等价结构：

| 夹具 | 最低内容 |
|---|---|
| `demo/request.json` | portable blender / Philippines 完整决策请求 |
| `demo/products.csv` | 固定竞品样本、价格、评分、评论量、时间和来源 |
| `demo/reviews.csv` | 可关联到 Demo 商品和 Philippines 的固定评论样本 |
| `demo/policies/` | 固定权威政策样例、来源、发布日期/生效期和适用市场 |
| `demo/logistics_rates.csv` | 至少一组可验证的计费重、限制和费用规则 |
| `demo/cost_rates.csv` | 采购、汇率、平台/支付、物流、退货、税费等明确情景 |
| `demo/inventory.json` | 标准库存公式输入 |
| `demo/gate_config.json` | 仅用于技术 Demo 的已批准门禁配置 |
| `demo/scoring_config.json` | 仅用于技术 Demo 的已批准评分/否决配置 |
| `demo/expected/` | 每个结构化结果、报告结构和哈希以外稳定字段的 golden 文件 |
| `demo/README.md` | 明确全部数据为 Demo/情景、不可作为真实经营建议 |

Demo 文件不得伪装为授权平台实时数据；所有来源记录必须使用 `source_type=demo` 或对应的权威固定样例类型，`real_time=false`。

### 3.4 D2 三态最小夹具

| 夹具 | 预期三态 | 目的 |
|---|---|---|
| `ready_reviews` | `ready` | 必需字段、来源、许可、类型和范围满足配置 |
| `degraded_reviews_no_links` | `degraded` | 评论文本可用，但缺 `product_id/market`；自动继续 |
| `blocked_reviews_ambiguous_mapping` | `blocked` | 必需列无法由固定映射确认；返回 `FIELD_MAPPING_REQUIRED` |
| `blocked_inventory_missing_core` | `blocked` | 平均销量/波动/提前期/服务水平至少一项无值 |
| `degraded_inventory_no_on_hand` | `degraded` | 可计算安全库存和补货点，但覆盖天数为 unknown |
| `corrupt_csv` | 系统/输入错误 | 损坏或不可解析文件，不产生清洗结果 |
| `stale_report_approval` | 版本冲突 | 旧报告版本不得接受或导出 |

---

## 四、标准演示输入

### 4.1 业务请求

沿用项目基线中的固定场景：

```text
Run mode: full_decision
Keyword: portable blender
Market: Philippines
Category: small kitchen appliance
Purchase cost: 12.5 USD
Weight: 0.7 kg
Dimensions: 22 × 10 × 10 cm
Battery: yes
Target price: 1,200–2,000 PHP
```

还必须由 Demo 数据包显式提供，而不是由 LLM 补造：

- 电池类型/容量等用于政策和物流匹配的属性，未知时保持 unknown；
- 任务时点汇率、平台费、支付费、物流、退货、税费和包装成本；
- 商品/评论快照的市场、品类、来源、许可与时间；
- 政策和物流规则的版本与有效期；
- 门禁、评分、公式和报告模板配置版本。

### 4.2 库存标准 Demo

为获得可精确复算、但不代表真实业务的 M08 验收结果，冻结技术测试配置 `inventory_formula_demo_v1`：

| 输入 | 固定值 |
|---|---:|
| `basis` | `standard_demo` |
| 平均日销量 | 10 units/day |
| 日需求标准差 | 3 units/day |
| 采购提前期 | 4 days |
| 服务水平 | 0.97725 |
| 配置中的 z 值 | 2.0 |
| 当前可用库存 | 120 units |
| 单位取整 | 安全库存和补货点向上取整到整数 |
| 覆盖天数精度 | 2 位小数 |

测试公式固定为：

```text
safety_stock = ceil(z × demand_stddev × sqrt(lead_time_days))
reorder_point = ceil(average_daily_sales × lead_time_days + safety_stock)
inventory_coverage_days = round(on_hand_units / average_daily_sales, 2)
```

预期结果：

```text
average_daily_sales = 10
safety_stock_units = 12
reorder_point_units = 52
inventory_coverage_days = 12.00
business_validity = function_only
claim_limit = 仅证明公式功能，不构成真实备货建议
```

该配置仅是验收公式夹具，不是菲律宾市场或 portable blender 的真实补货参数。

### 4.3 完整评分 Demo

真实业务评分阈值尚未批准，因此不得把基线中的建议权重直接当作生产规则。为了验证 TC-16 的技术能力，D1 必须携带一个明确标记为 `demo_only` 的 `demo_scoring_v1`：

1. 七个固定维度全部存在；
2. 分数范围、方向、权重、阈值和否决规则在夹具内完整声明；
3. 权重合计和标准化计算能够由 golden 文件独立复算；
4. golden 结果必须指定五种状态中的一个，并与报告一致；
5. 缺任一维度、门禁不充分或配置未批准时，不得沿用 golden 总分；
6. Demo 状态只证明评分实现按配置工作，不代表真实进入建议。

本步骤不替业务方虚构生产阈值，因此在 `demo_scoring_v1` 文件实际形成并经人工确认前，完整评分的具体总分和建议状态标记为“尚不具备评估条件”。

---

## 五、标准演示输出

### 5.1 正常完整流程

当 D1 中 M03-M08 数据、门禁配置和 Demo 评分配置全部有效时，标准路径必须为：

```text
START
→ 请求校验
→ M03/M04/M05/M06/M08 数据准备和分析（并行）
→ M07 等待 M03/M06 终态后分析
→ 完整证据门禁
→ 七维评分与否决
→ DecisionReport(needs_review)
→ 人工审核 interrupt
```

标准输出必须包含：

- M03-M08 六个真实结构化 Demo 结果引用，不存在空结果对象；
- `full_decision_scope + sufficient` 门禁结果；
- 七个 `ScoreComponent`，总分与 Demo 配置一致；
- `recommendation` 只能是 `enter/pilot/hold/reject/insufficient_data`；
- 市场、评论、政策、物流、成本和库存的证据/假设/限制；
- M08 `business_validity=function_only` 和 Demo 限制；
- `DecisionReport.review_status=needs_review`；
- N12W 已暂停，未生成 `accept` 审批记录且未导出。

### 5.2 数据不足完整流程

删除或阻断 M08（也应分别测试 M03-M07）后，标准输出必须为：

```text
其他独立分支继续
→ 完整门禁 non-sufficient
→ 跳过 TC-16/N10
→ GapReport(recommendation=insufficient_data)
→ needs_review
→ 人工审核 interrupt
```

必须观察到：缺失模块结果引用为 `null`、`module_result_ids` 中没有虚假对象、存在 `missing_requirements/next_data_actions`、不存在 `DecisionResult/overall_score`。

### 5.3 评论专项流程

R1 满足许可要求但缺少商品/市场关联时，标准输出必须为：

```text
M04 readiness=degraded
→ 自动执行评论分析
→ module gate=limited
→ ModuleReport(M04, needs_review)
→ 人工审核 interrupt
```

报告必须包含评论评分分布、主题/标签、代表样本、模型追踪和数据集范围限制；不得包含综合机会分、完整进入建议、M03/M05-M08 结论或不存在的市场/商品归因。

---

## 六、测试分层与方法

### 6.1 单元测试

| 对象 | 必测内容 | 判定方法 |
|---|---|---|
| TC-01 | 模式、所选模块、候选品和版本字段校验 | 固定有效/无效请求的错误代码精确匹配 |
| TC-02 至 TC-05 | 哈希、读取、规范化、质量画像、三态 | golden Schema、边界值、重复运行幂等；LLM=0 |
| TC-06 | 价格/评分/评论量分布和空样本 | 与手工或独立 Python 计算的 golden 值一致 |
| TC-07 至 TC-10 | 模型元数据、Embedding、聚类、质量、确定性回退 | 固定模型/参数/seed；相同环境结果可追溯；LLM 命名失败不改变聚类 |
| TC-11 | 检索、过滤、时效、引用和无命中 | G1 黄金集逐条比对；无证据不得生成确定结论 |
| TC-12 | 计费重、尺寸/重量边界、规则匹配和 unknown | 公式精确、边界包含关系和来源正确 |
| TC-13 | 币种、成本项、毛利和缺失值 | Decimal/golden 精确；未知成本不得按 0 |
| TC-14 | 库存四项公式、0 销量、取整和 Demo 隔离 | 与 4.2 精确结果一致；LLM=0 |
| TC-15 | module/full 两级门禁、过期/许可/缺模块 | 条件表逐项命中；专项不允许评分 |
| TC-16 | 七维、权重、阈值边界、否决和五状态 | 仅消费 sufficient full gate；golden 精确；LLM=0 |
| TC-17/SC-11 | 固定模板、可选 LLM 和证据映射 | LLM 关闭时仍生成；结构化事实不得变化 |
| TC-18/19 | 审批动作、版本匹配、显式确认和导出 | 未接受/旧版本拒绝；幂等副作用 |

### 6.2 集成测试

1. M01→M02：模块范围决定校验配置，无关数据不成为门槛；
2. M02→每个专业模块：只有相应清洗数据和 readiness 被消费；
3. M04 本地 ML 链：Embedding→聚类→洞察→可选命名，元数据贯通；
4. M03/M06→M07：完整模式优先消费可用结果，失败时仅使用已校验人工输入；
5. M03-M08→M09→M10：只有 sufficient 完整门禁能够创建 DecisionResult；
6. M09/M10→M11：报告字段、数值、状态、证据 ID 和禁止结论一致；
7. M11→M12：Checkpoint、interrupt、审批版本和导出绑定同一报告；
8. Artifact/Checkpoint：大型数据不进入 State，引用和哈希可解析。

### 6.3 Agent 工作流测试

至少覆盖 `docs/Architecture.md` 的 A-K 场景，并记录：

- 实际节点序列和条件边；
- 每个节点输入/输出引用；
- 未选择或被阻断节点是否不存在；
- 并行分支终态与 join 是否完成；
- Tool/Service、LLM、本地 ML 和外部 API 实际调用数；
- Checkpoint ID、恢复位置和是否重复计算；
- 最终业务状态、报告状态和导出状态。

专项模式的 N10 可达次数必须为 0；完整分支失败不能让 join 无限等待；LLM 失败不得改变门禁、数值、评分或路由。

### 6.4 RAG 测试

G1 应覆盖：正确命中、错误市场、过期/被替代文档、类别不适用、多个冲突来源和无资料六类查询。每条查询记录人工黄金证据 ID 和允许结论。

| 指标 | 计算方法 | 当前判定 |
|---|---|---|
| Hit@K | 至少一个黄金证据是否出现在前 K；汇总命中查询比例 | 可以计算但尚未运行；K 和发布阈值待 G1 批准 |
| 来源正确率 | 返回且声称支持结论的文档中，来源/URL/版本匹配黄金记录的比例 | 可以计算但尚未运行 |
| 市场匹配率 | 有市场约束的返回中，适用市场正确的比例 | 可以计算但尚未运行 |
| 时间有效性 | 被采用证据中未过期且未被替代的比例 | 可以计算但尚未运行 |
| 无资料拒答率 | 黄金标注无资料的查询中，系统保持 unknown/需复核的比例 | 可以计算但尚未运行 |
| 引用可解析率 | 报告证据 ID 能解析到冻结来源和内容哈希的比例 | 可以计算但尚未运行 |

固定验收夹具中的错误市场、过期文档和无资料场景必须全部拒绝支持性结论；一般化准确率不能在 G1 尚未建立时声称。

### 6.5 业务报告评估

由至少一名了解场景的人工评审者按报告类型检查：

| 维度 | 核心问题 | 失败示例 |
|---|---|---|
| 范围正确性 | 是否只声明当前模式和证据允许的范围 | 评论专项出现进入建议 |
| 事实一致性 | 数值、枚举和风险是否与结构化结果一致 | LLM 改写价格或推荐状态 |
| 证据完整性 | 关键结论能否解析到证据 ID/来源 | 卖点无证据映射 |
| 缺口披露 | unknown、blocked、Demo 和禁用指标是否显著显示 | 库存 Demo 被写成真实建议 |
| 决策可执行性 | 是否提供与状态一致的下一步动作 | `hold` 却建议立即上架 |
| 可复核性 | 是否展示范围、时点、配置、模型和假设 | 聚类无模型版本和 seed |
| 幻觉检查 | 是否出现输入/结果中不存在的事实 | 编造政策、销量或费率 |
| 稳定性 | 确定性模板和结构化字段是否稳定 | 相同输入得到不同数值 |

报告评估保留逐项 `pass/fail/not_evaluable`、问题严重度和证据位置，不使用尚未校准的主观总分替代硬性失败项。

---

## 七、Token、调用次数与延迟评估

### 7.1 调用预算验收

| 运行类型 | Graph 顶层 Tool/Service 上限 | LLM 上限 | 本地 ML 上限 | 外部事实 API |
|---|---:|---:|---:|---:|
| 非评论专项 | 7 | 1 | 0 | 0 |
| 评论专项 | 7 | 2 | 3 | 0 |
| 完整决策 sufficient | 18 | 2 | 3 | 0 |
| 完整决策缺口 | 17 | 2 | 3 | 0 |

M02、数据清洗、数值模块、门禁、评分、路由和审批的 LLM 调用必须恒为 0。预算按 Architecture 的顶层契约口径计算；Service 内部叶子操作另记，不能借此隐藏 LLM 或外部 API 调用。

### 7.2 Token 评估

只统计实际发生的 TC-10/TC-17 调用：输入 token、输出 token、总 token、模型/Provider、调用目的和回退状态。至少比较：

1. LLM 全关闭的确定性基线；
2. 仅主题命名；
3. 仅报告表达；
4. 两者均开启；
5. Provider 失败后的确定性回退。

当前未批准具体模型和 token 上限，因此只能记录实测值和调用上限，不能宣称 token 优化比例或成本节约。

### 7.3 延迟评估

在固定硬件、固定数据版本和冷/热启动标记下记录：

- 端到端耗时（不含人工等待）；
- 每个 Node 和 Tool/Service 的 p50/p95；
- 评论读取、Embedding、聚类、RAG、报告生成分别耗时；
- 完整并行组的关键路径和 join 等待；
- Checkpoint 写入/恢复耗时；
- 首次模型加载与复用后的差异。

必须记录机器、CPU/GPU、内存、OS、Python 和模型版本。当前没有批准的延迟 SLA，所以“能测量并完整报告”是 MVP 交付要求，具体快慢是否达标标记为“尚不具备评估条件”。人工审核等待时间不计入系统延迟。

---

## 八、评估运行记录

每次评估运行至少保存：

```text
evaluation_run_id
code_commit
environment_id
data_asset_ids + hashes
request/scenario/version
config_versions
model/provider versions
random_seeds
test_case_ids
actual_node_path
operation_counts
token_usage
per_node_latency
checkpoint_ids
actual_outputs + hashes
expected_output_refs
pass/fail/not_evaluable
issues
started_at/completed_at
```

报告正文、全量评论、Embedding 和模型实例不进入 Graph State；评估证据可以存为独立测试产物并通过引用关联。

---

## 九、当前评估状态基线

| 评估项 | 当前状态 | 原因/下一步 |
|---|---|---|
| 当前评论文件存在性与表头 | 已实际运行 | 上游已核对文件、行数和五个字段；这不是专项算法验收 |
| 评论专项正式验收 | 尚不具备评估条件 | 缺来源、许可、标签字典、市场/范围和隐私说明，且无软件运行记录 |
| M02 三态与 LLM=0 | 可以计算但尚未运行 | 契约和夹具已定义，等待实现 |
| M03/M05-M08 专项 | 可以计算但尚未运行 | 需要受控数据夹具和实现；真实有效性仍需合法数据 |
| M08 标准 Demo 精确公式 | 可以计算但尚未运行 | 本文件已冻结技术测试输入、公式和预期值 |
| 完整决策正常流程 | 尚不具备评估条件 | 需要 D1 完整夹具、人工确认 demo gate/scoring 配置和实现 |
| 数据不足/错误恢复/审批 | 可以计算但尚未运行 | 流程和预期状态已定义，等待实现 |
| RAG 一般化表现 | 尚不具备评估条件 | G1 黄金集和 K/阈值未批准 |
| Token/延迟 | 可以计算但尚未运行 | 需固定环境和实现；具体 SLA 未批准 |
| 业务效果提升 | 尚不具备评估条件 | 没有真实流程基准、试销结果或对照实验 |

---

## 十、评估完成标准

- 三种指标状态在所有测试报告中被明确区分；
- R1、D1、D2、G1 的用途、真实性和允许声明边界明确；
- 标准演示输入、输出和 M08 精确 golden 结果已定义；
- 单元、集成、Agent、RAG、报告、Token 和延迟评估方法已定义；
- 专项解耦、完整门禁、库存不静默跳过和人工审批均有反例测试；
- 未虚构准确率、性能、效率、节约比例或业务成功率；
- 具体发布判定可直接由 `docs/AcceptanceCriteria.md` 执行。
