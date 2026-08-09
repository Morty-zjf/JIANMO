# M04 R1 固定切片验证报告

## 结论

本次本地 POC 运行成功生成 `ModuleReport(needs_review)`，但门禁状态为
`limited`，不是完整业务验收通过。结果仅适用于本报告定义的固定 R1 切片，
不得外推到商品、市场、Shopee 平台或真实经营决策。

聚类的 Silhouette 为 `0.030012855`，表明当前 8 簇在该切片上的分离度较弱。
主题仅作为待人工复核的探索性分组，不能当作稳定业务主题或需求结论。

## 数据与范围

| 字段 | 值 |
|---|---|
| 原始快照 | `r1-local-poc-20260803` |
| 原始快照 SHA-256 | `d79f9a8fea246b19a377124ec77a2708ef67dd8b5454c44872ccee13c1b26fb5` |
| 原始非空评论数 | 50,253 |
| 选择输入数 | 1,000 |
| 实际可用评论数 | 901 |
| 切片选择规则 | 对每条 `Rating + Comment` 的规范 JSON 计算 SHA-256，按哈希升序选择前 1,000 条；哈希相同以 CSV 逻辑记录序号打破平局。 |
| 切片选择哈希 | `7155f2ae8e39ea0f4a3452355d08986100c511a8479fdb41dc5b7b1f1c85e503` |
| 清洗数据哈希 | `08de375ed27fc0ce36214293ae7caab4e4059f03e571be1f7ab154234bb3d4c4` |
| 数据许可语义 | `local_poc`；仅本地 POC，不可再分发 |
| 允许声明范围 | 固定 1,000 条 R1 本地 POC 切片内的评论评分与探索性主题分组 |

用户名、评论原文和 `label` 未写入本报告。`label` 定义尚未确认，未参与训练、调参或结论生成。

## 运行过程与资源

```text
原始 R1 快照
→ 可复现哈希切片（1,000 条）
→ 本地规范化与质量画像
→ M04 degraded 就绪状态
→ 本地 Embedding
→ 固定 KMeans 聚类
→ Silhouette 与主题统计
→ 模块级证据门禁（limited）
→ ModuleReport(needs_review)
```

| 阶段 | 实测结果 |
|---|---|
| 总运行时间 | 44.114 秒 |
| Embedding | 41.055 秒 |
| KMeans 与质量计算 | 1.206 秒 |
| 其他本地处理、门禁与报告 | 约 1.853 秒 |
| 本地 ML 调用 | 2（Embedding、聚类） |
| LLM 调用 | 0 |
| 外部事实 API 调用 | 0 |

## 参数与可追溯性

| 项目 | 值 |
|---|---|
| Embedding 模型 | `BAAI/bge-m3` |
| 模型 revision | `5617a9f61b028005a4858fdac845db406aefb181` |
| 模型权重 SHA-256 | `b5e0ce3470abf5ef3831aa1bd5553b486803e83251590ab7ff35a117cf6aad38` |
| 向量维度 | 1,024 |
| 最大 token 长度 | 512 |
| 批大小 | 16 |
| 向量归一化 | true |
| 聚类算法 | `sklearn.KMeans` 1.6.1 |
| 聚类数 | 8 |
| 初始化次数 | 10 |
| 最大迭代 | 300 |
| 随机种子 | 20260803 |
| 主题代表样本上限 | 每簇 3 条，仅保存在本地运行产物 |

## 评分分布

| 评分 | 占可用评论比例 |
|---:|---:|
| 5 | 65.48% |
| 4 | 10.77% |
| 3 | 8.88% |
| 2 | 4.88% |
| 1 | 9.99% |

## 聚类与质量

| 指标 | 值 | 解读 |
|---|---:|---|
| Silhouette | 0.030012855 | 分离度较弱；不支持将簇解释为稳定主题。 |
| 未分类比例 | 0 | 当前 KMeans 将所有可用评论分配到某一簇；这不等于聚类质量良好。 |
| 情感分类 | unknown | 未配置经批准的确定性情感分类器。 |
| 商品关联覆盖率 | 0 | 禁止商品级评论声明。 |
| 市场关联覆盖率 | 0 | 禁止市场级评论声明。 |

| 主题 ID | 评论数 | 占比 | 平均评分 | 高频关键词（仅自动统计） |
|---|---:|---:|---:|---|
| topic_0 | 133 | 14.76% | 4.45 | material, po, na, qualitygood, ang, good, naman, sya |
| topic_1 | 62 | 6.88% | 4.71 | quality, appearance, material, suitability, colour, you, sa, na |
| topic_2 | 111 | 12.32% | 4.86 | and, the, it, to, i, is, seller, good |
| topic_3 | 148 | 16.43% | 4.49 | sa, and, ang, ko, na, material, seller, po |
| topic_4 | 123 | 13.65% | 2.80 | na, ko, ang, sa, yung, lang, ng, order |
| topic_5 | 80 | 8.88% | 3.16 | na, ang, ng, sa, yung, ko, the, is |
| topic_6 | 124 | 13.76% | 4.86 | seller, na, po, sa, ang, ko, you, and |
| topic_7 | 120 | 13.32% | 3.89 | ok, na, sa, maganda, ang, and, po, ng |

关键词仅用于可复算的候选主题线索。它们包含常见停用词，且没有人工主题命名；不能据此形成产品卖点、负面需求或市场判断。

## 门禁与报告状态

| 字段 | 值 |
|---|---|
| M02 就绪状态 | `degraded` |
| 禁用指标 | `time_distribution`、`product_level_claims`、`market_level_claims` |
| M09 门禁状态 | `limited` |
| 是否可生成模块报告 | true |
| 是否可计算完整决策 | false |
| 报告类型 | `module_report` |
| 报告审核状态 | `needs_review` |
| 报告内容哈希 | `47f4986de8d7908d530d5a010c98b8ccd4ff69128aeabf9392d87a5ba05205e5` |
| 禁止声明 | `product_level_review_claims`、`market_level_review_claims`、`production_acceptance_claims` |

## 已知问题与下一步

1. 当前正式 ModuleReport 模板仅展示范围、证据和限制，未呈现本报告中的评分分布、质量指标和主题统计；若要在 UI 中展示这些事实，需要单独扩展报告 Schema、模板和测试。
2. UI 的 R1 入口传入 `confirmed_local_poc_only`，模块门禁目前只允许 `local_poc`；本次运行沿用既有专项测试使用的 `local_poc` POC 语义。该映射需在后续任务中明确并测试，不能静默替代。
3. 低 Silhouette 与高频停用词表明当前参数/预处理尚不足以支持高质量主题解释。下一轮应先批准固定切片、停用词/多语言预处理策略、聚类数候选集和人工主题抽查规则，再进行参数比较。
4. 本报告是临时本地运行证据，不替代 T20 的完整 MVP 验收记录或用户最终批准。
