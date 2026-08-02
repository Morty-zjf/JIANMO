\# Cross-border Product Intelligence Agent



\## 项目设计与开发基线 v1.0



\## 1. 项目定位



本项目是一个面向Shopee跨境电商运营人员的新品决策分析系统。



它不是普通的商品信息总结器，也不是输入一个关键词后让大语言模型凭经验生成报告的聊天机器人。



系统需要把以下能力组合起来：



\* Shopee竞品数据整理

\* Python商业指标分析

\* 评论Embedding与主题聚类

\* 目标市场政策与物流知识检索

\* 产品成本、运输和利润测算

\* 库存与供应链风险分析

\* LLM语义解释与策略生成

\* 可追溯的选品决策报告



项目核心原则：



> 确定性计算由Python完成，语义理解由LLM完成，流程编排由LangGraph完成，事实依据由数据和知识库提供。



\---



\## 2. 目标用户



主要用户：



\* Shopee跨境电商运营

\* 新品开发人员

\* 品类运营负责人

\* 跨境供应链人员

\* 中小跨境卖家



典型问题：



\* 某个产品是否适合进入菲律宾或马来西亚市场？

\* 主流价格区间是多少？

\* 竞品是否已经高度同质化？

\* 消费者最关注哪些功能？

\* 产品重量、体积和属性是否适合跨境运输？

\* 当地是否存在禁限售、认证或标签风险？

\* 预计物流、平台费用和退货成本后是否还有利润？

\* 应采用什么售价、规格和卖点？

\* 初次备货量和补货点大致如何设置？



\---



\## 3. MVP边界



\### 3.1 MVP必须实现



用户输入：



\* 产品关键词

\* 目标Shopee市场

\* 产品品类

\* 预期采购成本

\* 产品重量

\* 产品长宽高

\* 目标售价区间

\* 可选产品属性，例如电池、液体、磁性、易碎



数据输入：



\* `products.csv`

\* `reviews.csv`

\* `market\\\\\\\_rules`知识文档

\* `logistics\\\\\\\_rules`知识文档

\* 可选的用户上传产品规格表



系统输出：



1\. 市场竞品概览

2\. 价格带分析

3\. 评分和评论量分布

4\. 竞争强度分析

5\. 评论主题聚类

6\. 正面需求与负面痛点

7\. 产品物流适配性

8\. 政策与合规风险提示

9\. 基础到岸成本和利润测算

10\. 产品机会评分

11\. 推荐产品规格与差异化方向

12\. 推荐价格区间

13\. Listing卖点草案

14\. Markdown分析报告

15\. 数据来源、假设和置信度说明



\### 3.2 MVP明确不做



\* 不直接承诺抓取Shopee全部公开竞品

\* 不绕过平台权限或反爬机制

\* 不自动发布商品

\* 不自动调整真实库存或价格

\* 不自动下采购订单

\* 不使用未经验证的数据训练价格预测模型

\* 不把LLM输出当成法律或海关结论

\* 不在第一版实现复杂自治Multi-Agent

\* 不在第一版实现Kafka或复杂消息队列

\* 不在第一版强制接入MCP



\---



\## 4. 总体工作流



```mermaid

flowchart TD

\\\&#x20;   A\\\\\\\[用户输入产品与目标市场] --> B\\\\\\\[输入校验与任务初始化]

\\\&#x20;   B --> C\\\\\\\[加载竞品、评论、产品规格和市场资料]



\\\&#x20;   C --> D1\\\\\\\[竞品与价格分析]

\\\&#x20;   C --> D2\\\\\\\[评论主题与需求分析]

\\\&#x20;   C --> D3\\\\\\\[物流适配分析]

\\\&#x20;   C --> D4\\\\\\\[政策合规检索]

\\\&#x20;   C --> D5\\\\\\\[成本利润分析]



\\\&#x20;   D1 --> E\\\\\\\[证据完整性检查]

\\\&#x20;   D2 --> E

\\\&#x20;   D3 --> E

\\\&#x20;   D4 --> E

\\\&#x20;   D5 --> E



\\\&#x20;   E -->|数据不足| F\\\\\\\[生成缺失数据和风险提示]

\\\&#x20;   E -->|数据可用| G\\\\\\\[机会评分与产品策略]

\\\&#x20;   F --> G



\\\&#x20;   G --> H\\\\\\\[生成Listing建议]

\\\&#x20;   H --> I\\\\\\\[生成选品报告]

\\\&#x20;   I --> J\\\\\\\[用户审核与导出]

```



\---



\## 5. LangGraph State设计



State只保存任务执行中需要共享的数据，不把所有临时对象和模型实例都塞进去。



```python

class ProductResearchState(TypedDict):

\\\&#x20;   request: dict

\\\&#x20;   source\\\\\\\_data: dict

\\\&#x20;   market\\\\\\\_metrics: dict

\\\&#x20;   review\\\\\\\_insights: dict

\\\&#x20;   logistics\\\\\\\_analysis: dict

\\\&#x20;   compliance\\\\\\\_analysis: dict

\\\&#x20;   unit\\\\\\\_economics: dict

\\\&#x20;   inventory\\\\\\\_analysis: dict

\\\&#x20;   decision: dict

\\\&#x20;   evidence: list

\\\&#x20;   assumptions: list

\\\&#x20;   warnings: list

\\\&#x20;   errors: list

\\\&#x20;   runtime: dict

\\\&#x20;   final\\\\\\\_report: str | None

```



\### 5.1 request



```json

{

\\\&#x20; "task\\\\\\\_id": "uuid",

\\\&#x20; "keyword": "portable blender",

\\\&#x20; "target\\\\\\\_market": "PH",

\\\&#x20; "category": "small kitchen appliance",

\\\&#x20; "currency": "PHP",

\\\&#x20; "target\\\\\\\_price\\\\\\\_min": 1200,

\\\&#x20; "target\\\\\\\_price\\\\\\\_max": 2000,

\\\&#x20; "purchase\\\\\\\_cost": 12.5,

\\\&#x20; "purchase\\\\\\\_currency": "USD",

\\\&#x20; "weight\\\\\\\_kg": 0.7,

\\\&#x20; "length\\\\\\\_cm": 22,

\\\&#x20; "width\\\\\\\_cm": 10,

\\\&#x20; "height\\\\\\\_cm": 10,

\\\&#x20; "has\\\\\\\_battery": true,

\\\&#x20; "contains\\\\\\\_liquid": false,

\\\&#x20; "is\\\\\\\_fragile": false

}

```



\### 5.2 source\_data



保存原始证据：



```json

{

\\\&#x20; "products": \\\\\\\[],

\\\&#x20; "reviews": \\\\\\\[],

\\\&#x20; "market\\\\\\\_documents": \\\\\\\[],

\\\&#x20; "logistics\\\\\\\_documents": \\\\\\\[],

\\\&#x20; "supplier\\\\\\\_data": \\\\\\\[]

}

```



\### 5.3 market\_metrics



保存Python计算结果：



```json

{

\\\&#x20; "product\\\\\\\_count": 0,

\\\&#x20; "mean\\\\\\\_price": 0,

\\\&#x20; "median\\\\\\\_price": 0,

\\\&#x20; "price\\\\\\\_quantiles": {},

\\\&#x20; "rating\\\\\\\_distribution": {},

\\\&#x20; "review\\\\\\\_count\\\\\\\_distribution": {},

\\\&#x20; "brand\\\\\\\_concentration": null,

\\\&#x20; "seller\\\\\\\_concentration": null,

\\\&#x20; "competition\\\\\\\_score": null

}

```



\### 5.4 review\_insights



```json

{

\\\&#x20; "cluster\\\\\\\_count": 0,

\\\&#x20; "topics": \\\\\\\[],

\\\&#x20; "positive\\\\\\\_topics": \\\\\\\[],

\\\&#x20; "negative\\\\\\\_topics": \\\\\\\[],

\\\&#x20; "pain\\\\\\\_points": \\\\\\\[],

\\\&#x20; "unclassified\\\\\\\_ratio": 0,

\\\&#x20; "model\\\\\\\_name": "",

\\\&#x20; "silhouette\\\\\\\_score": null

}

```



\### 5.5 logistics\_analysis



```json

{

\\\&#x20; "actual\\\\\\\_weight\\\\\\\_kg": 0,

\\\&#x20; "volumetric\\\\\\\_weight\\\\\\\_kg": 0,

\\\&#x20; "chargeable\\\\\\\_weight\\\\\\\_kg": 0,

\\\&#x20; "size\\\\\\\_class": "",

\\\&#x20; "special\\\\\\\_handling\\\\\\\_flags": \\\\\\\[],

\\\&#x20; "available\\\\\\\_shipping\\\\\\\_modes": \\\\\\\[],

\\\&#x20; "estimated\\\\\\\_shipping\\\\\\\_cost": null,

\\\&#x20; "estimated\\\\\\\_delivery\\\\\\\_days": null,

\\\&#x20; "last\\\\\\\_mile\\\\\\\_risks": \\\\\\\[]

}

```



\### 5.6 compliance\_analysis



```json

{

\\\&#x20; "market": "PH",

\\\&#x20; "category": "",

\\\&#x20; "risk\\\\\\\_level": "unknown",

\\\&#x20; "prohibited\\\\\\\_flags": \\\\\\\[],

\\\&#x20; "restricted\\\\\\\_flags": \\\\\\\[],

\\\&#x20; "possible\\\\\\\_certifications": \\\\\\\[],

\\\&#x20; "labeling\\\\\\\_requirements": \\\\\\\[],

\\\&#x20; "source\\\\\\\_citations": \\\\\\\[],

\\\&#x20; "effective\\\\\\\_dates": \\\\\\\[],

\\\&#x20; "needs\\\\\\\_manual\\\\\\\_review": true

}

```



\### 5.7 unit\_economics



```json

{

\\\&#x20; "selling\\\\\\\_price": 0,

\\\&#x20; "purchase\\\\\\\_cost": 0,

\\\&#x20; "international\\\\\\\_shipping": 0,

\\\&#x20; "last\\\\\\\_mile\\\\\\\_cost": 0,

\\\&#x20; "platform\\\\\\\_fee": 0,

\\\&#x20; "payment\\\\\\\_fee": 0,

\\\&#x20; "promotion\\\\\\\_cost": 0,

\\\&#x20; "expected\\\\\\\_return\\\\\\\_cost": 0,

\\\&#x20; "estimated\\\\\\\_tax": 0,

\\\&#x20; "contribution\\\\\\\_margin": 0,

\\\&#x20; "contribution\\\\\\\_margin\\\\\\\_rate": 0,

\\\&#x20; "break\\\\\\\_even\\\\\\\_units": null

}

```



\### 5.8 decision



```json

{

\\\&#x20; "demand\\\\\\\_score": null,

\\\&#x20; "competition\\\\\\\_score": null,

\\\&#x20; "differentiation\\\\\\\_score": null,

\\\&#x20; "profitability\\\\\\\_score": null,

\\\&#x20; "logistics\\\\\\\_score": null,

\\\&#x20; "compliance\\\\\\\_score": null,

\\\&#x20; "inventory\\\\\\\_score": null,

\\\&#x20; "overall\\\\\\\_score": null,

\\\&#x20; "recommendation": "insufficient\\\\\\\_data",

\\\&#x20; "recommended\\\\\\\_price\\\\\\\_range": null,

\\\&#x20; "recommended\\\\\\\_features": \\\\\\\[],

\\\&#x20; "main\\\\\\\_risks": \\\\\\\[],

\\\&#x20; "confidence": 0

}

```



\### 5.9 runtime



```json

{

\\\&#x20; "status": "pending",

\\\&#x20; "current\\\\\\\_node": "",

\\\&#x20; "started\\\\\\\_at": "",

\\\&#x20; "completed\\\\\\\_at": "",

\\\&#x20; "llm\\\\\\\_calls": 0,

\\\&#x20; "tool\\\\\\\_calls": 0,

\\\&#x20; "token\\\\\\\_usage": {},

\\\&#x20; "node\\\\\\\_timings": {},

\\\&#x20; "data\\\\\\\_versions": {}

}

```



\---



\## 6. 数据表设计



\### 6.1 products.csv



必须字段：



```text

product\\\\\\\_id

market

category

title

seller\\\\\\\_id

brand

price

currency

rating

review\\\\\\\_count

sold\\\\\\\_count

weight\\\\\\\_kg

length\\\\\\\_cm

width\\\\\\\_cm

height\\\\\\\_cm

features

source

collected\\\\\\\_at

```



可选字段：



```text

promotion\\\\\\\_price

discount\\\\\\\_rate

shop\\\\\\\_location

is\\\\\\\_preferred\\\\\\\_seller

shipping\\\\\\\_fee

estimated\\\\\\\_delivery\\\\\\\_days

stock\\\\\\\_status

```



\### 6.2 reviews.csv



```text

review\\\\\\\_id

product\\\\\\\_id

market

review\\\\\\\_text

rating

review\\\\\\\_time

variation

likes

source

collected\\\\\\\_at

```



\### 6.3 market\_documents



```text

document\\\\\\\_id

market

document\\\\\\\_type

title

source\\\\\\\_url\\\\\\\_or\\\\\\\_identifier

effective\\\\\\\_date

retrieved\\\\\\\_at

content

authority\\\\\\\_level

```



`document\\\\\\\_type`允许值：



```text

platform\\\\\\\_policy

prohibited\\\\\\\_product

restricted\\\\\\\_product

logistics\\\\\\\_rule

shipping\\\\\\\_fee

tax\\\\\\\_rule

customs\\\\\\\_rule

labeling\\\\\\\_rule

certification\\\\\\\_rule

return\\\\\\\_policy

seller\\\\\\\_performance

```



\### 6.4 logistics\_rates.csv



```text

market

carrier

shipping\\\\\\\_mode

weight\\\\\\\_min\\\\\\\_kg

weight\\\\\\\_max\\\\\\\_kg

size\\\\\\\_limit

base\\\\\\\_fee

incremental\\\\\\\_fee

estimated\\\\\\\_days

cod\\\\\\\_supported

remote\\\\\\\_area\\\\\\\_rule

effective\\\\\\\_date

source

```



\---



\## 7. 工具契约



每个Tool必须包含：



\* Pydantic输入模型

\* Pydantic输出模型

\* 类型提示

\* docstring

\* 输入校验

\* 明确异常

\* 日志记录

\* 单元测试

\* 不依赖LLM也可独立运行



\### 7.1 load\_product\_dataset



用途：



加载CSV或用户上传数据。



禁止：



自动伪造真实Shopee数据。



输出：



```json

{

\\\&#x20; "rows": \\\\\\\[],

\\\&#x20; "row\\\\\\\_count": 0,

\\\&#x20; "warnings": \\\\\\\[]

}

```



\### 7.2 normalize\_product\_data



功能：



\* 价格转数值

\* 货币字段标准化

\* 评分转数值

\* 重量和尺寸单位统一

\* 缺失值处理

\* 重复商品处理

\* 时间字段标准化



\### 7.3 calculate\_market\_metrics



使用：



\* pandas

\* numpy



计算：



\* 均值

\* 中位数

\* 四分位数

\* 主流价格带

\* 评分分布

\* 评论量分布

\* 品牌或卖家集中度

\* 高评分高评论商品占比

\* 低价竞争程度



输出必须为结构化数据，不输出自然语言长文。



\### 7.4 embed\_reviews



将清洗后的评论转换为Embedding。



要求：



\* Embedding Provider可替换

\* 支持缓存

\* 记录模型名称和向量维度

\* 不把空评论送入模型

\* 不把API密钥写入代码



\### 7.5 cluster\_reviews



使用：



\* KMeans作为基础方案

\* 可选MiniBatchKMeans

\* 可选PCA或UMAP只用于可视化



输出：



\* 每条评论的cluster\_id

\* 每个Cluster的样本数

\* 代表评论

\* 关键词

\* Silhouette Score

\* 无法归类比例



LLM只能给Cluster命名和解释，不能修改聚类数量或统计结果。



\### 7.6 retrieve\_market\_rules



输入：



\* target\_market

\* category

\* product\_attributes

\* query



输出：



\* 检索到的文档片段

\* 来源

\* 生效日期

\* 检索时间

\* 可信等级



没有可靠资料时必须返回：



```json

{

\\\&#x20; "status": "insufficient\\\\\\\_evidence",

\\\&#x20; "needs\\\\\\\_manual\\\\\\\_review": true

}

```



\### 7.7 assess\_logistics\_fit



输入：



\* 重量

\* 长宽高

\* 电池属性

\* 液体属性

\* 磁性属性

\* 易碎属性

\* 目标市场

\* 可用物流规则



计算：



\* 体积重

\* 计费重

\* 尺寸等级

\* 特殊运输风险

\* 可用运输模式

\* 预计费用区间

\* 最后一公里风险

\* 逆向物流风险



\### 7.8 calculate\_unit\_economics



输入：



\* 售价

\* 采购成本

\* 汇率

\* 国际物流

\* 最后一公里配送

\* 平台费率

\* 支付费率

\* 广告或促销成本

\* 预计退货率

\* 预计退货损失

\* 税费假设



输出：



\* 单位贡献毛利

\* 贡献毛利率

\* 盈亏平衡销量

\* 成本构成

\* 缺失假设



\### 7.9 simulate\_inventory



MVP只实现基础模型：



\* 平均日销量

\* 采购提前期

\* 需求标准差

\* 服务水平

\* 安全库存

\* 补货点

\* 库存覆盖天数



数据不足时不进行虚假预测。



\### 7.10 calculate\_opportunity\_score



基础评分建议：



```text

市场需求          20%

竞争环境          15%

差异化空间        20%

盈利能力          20%

物流适配          10%

政策合规          10%

库存与供应链       5%

```



注意：



\* 权重必须保存在配置文件中

\* 报告必须展示分项得分

\* 缺失指标必须降低置信度

\* 高合规风险可以触发一票否决

\* 不允许LLM直接编造总分



\### 7.11 generate\_strategy



LLM输入只能使用已经计算和检索到的结构化证据。



必须输出：



\* 进入建议

\* 推荐市场定位

\* 推荐价格区间

\* 推荐核心规格

\* 需要规避的特性

\* 差异化卖点

\* 主要风险

\* 数据缺口

\* 置信度



\### 7.12 generate\_report



输出Markdown。



所有关键判断必须能够追溯到：



\* 数据指标

\* 评论样本

\* 政策文档

\* 物流文档

\* 用户假设



\---



\## 8. 决策节点与条件边



\### 输入检查



以下字段缺失时不得进行完整决策：



\* target\_market

\* category

\* product data

\* purchase cost或明确未知

\* weight和dimensions或明确未知



\### 证据质量检查



满足以下任意条件时降低置信度：



\* 商品样本少于设定阈值

\* 评论样本过少

\* 政策文档过期

\* 物流费用缺失

\* 采购成本缺失

\* 评论聚类质量过低



\### 一票否决条件



\* 明确命中禁售类别

\* 物流渠道不接受该商品属性

\* 估算贡献毛利持续为负

\* 核心政策资料缺失且风险较高



\---



\## 9. 项目目录



```text

cross-border-product-agent/

├── AGENTS.md

├── README.md

├── pyproject.toml

├── .env.example

├── configs/

│   ├── markets.yaml

│   ├── scoring.yaml

│   └── models.yaml

├── src/

│   └── cross\\\\\\\_border\\\\\\\_agent/

│       ├── app/

│       │   ├── streamlit\\\\\\\_app.py

│       │   └── api.py

│       ├── graph/

│       │   ├── state.py

│       │   ├── nodes.py

│       │   ├── routing.py

│       │   └── builder.py

│       ├── schemas/

│       │   ├── request.py

│       │   ├── product.py

│       │   ├── review.py

│       │   ├── logistics.py

│       │   ├── compliance.py

│       │   └── decision.py

│       ├── adapters/

│       │   ├── base.py

│       │   ├── csv\\\\\\\_adapter.py

│       │   └── shopee\\\\\\\_adapter\\\\\\\_stub.py

│       ├── analytics/

│       │   ├── market\\\\\\\_metrics.py

│       │   ├── review\\\\\\\_clustering.py

│       │   ├── logistics.py

│       │   ├── unit\\\\\\\_economics.py

│       │   ├── inventory.py

│       │   └── opportunity\\\\\\\_score.py

│       ├── rag/

│       │   ├── loaders.py

│       │   ├── index.py

│       │   ├── retriever.py

│       │   └── citations.py

│       ├── llm/

│       │   ├── provider.py

│       │   ├── prompts.py

│       │   └── structured\\\\\\\_output.py

│       ├── reporting/

│       │   ├── markdown\\\\\\\_report.py

│       │   └── templates/

│       └── observability/

│           ├── logging.py

│           └── tracing.py

├── data/

│   ├── demo/

│   ├── knowledge/

│   └── processed/

├── tests/

│   ├── unit/

│   ├── integration/

│   ├── fixtures/

│   └── evaluation/

├── docs/

│   ├── PRD.md

│   ├── docs/Architecture.md

│   ├── docs/DataSchema.md

│   ├── docs/Evaluation.md

│   └── docs/Limitations.md

└── demo/

\\\&#x20;   ├── screenshots/

\\\&#x20;   └── sample\\\\\\\_reports/

```



\---



\## 10. 通信设计



MVP只需要：



```text

Streamlit

\\\&#x20;   ↓

Python Service

\\\&#x20;   ↓

LangGraph

\\\&#x20;   ↓

Tools

```



可选FastAPI接口：



```text

POST /analysis

GET /analysis/{task\\\\\\\_id}

GET /health

```



第一版不需要Customer-Agent式的复杂Channel、Message、Bridge和WebSocket。



原因：



\* 本项目是任务型分析，不是持续接收多平台客户消息

\* 用户主动发起一次分析任务

\* 没有微信、网页客服、邮件等多渠道适配需求

\* 没有高频双向消息流



但内部应保留统一请求模型，未来接入批量Excel、Webhook或ERP时不用重写核心Graph。



\---



\## 11. 评估体系



\### 确定性工具



\* 数值结果是否正确

\* 缺失值是否正确处理

\* 单位转换是否正确

\* 相同输入是否产生相同输出



\### 评论聚类



\* Silhouette Score

\* Cluster覆盖率

\* 小Cluster比例

\* 代表评论合理性

\* 人工抽查主题一致性



\### RAG



\* Hit@K

\* 来源正确率

\* 市场匹配率

\* 时间有效性

\* 无资料时拒答率



\### Agent工作流



\* 节点完成率

\* 工具调用正确率

\* 条件路由正确率

\* 错误恢复率

\* 每次任务Token

\* 每个节点耗时



\### 业务报告



\* 分析完整性

\* 结论与证据一致性

\* 数据缺口披露

\* 建议可执行性

\* 幻觉率

\* 不同运行结果稳定性



\---



\## 12. MVP验收流程



演示输入：



```text

Keyword: portable blender

Market: Philippines

Category: small kitchen appliance

Purchase cost: 12.5 USD

Weight: 0.7 kg

Dimensions: 22 × 10 × 10 cm

Battery: yes

Target price: 1,200–2,000 PHP

```



必须演示：



1\. 加载竞品与评论数据

2\. 输出价格带和竞争指标

3\. 运行评论Embedding和KMeans

4\. 输出用户痛点及占比

5\. 检索目标市场政策

6\. 分析电池类商品物流风险

7\. 测算基础单位经济性

8\. 生成分项机会评分

9\. 展示数据缺口和风险

10\. 生成Markdown报告

11\. 导出结果

12\. 测试全部通过



\---



\## 13. 版本路线



\### MVP



\* CSV数据

\* pandas市场分析

\* 评论Embedding和KMeans

\* 政策RAG

\* 物流适配

\* 单位经济性

\* 机会评分

\* Streamlit

\* Markdown报告



\### V1.5



\* 多目标市场横向比较

\* 库存安全量和补货模拟

\* 供应商评分

\* 退货和逆向物流分析

\* 情景模拟

\* SQLite Checkpoint

\* 人工审批节点



\### V2



\* 合法授权的Shopee数据适配器

\* 定时竞品监控

\* 需求预测

\* 价格弹性或价格建议模型

\* 真实汇率和物流费率

\* FastAPI

\* Postgres

\* MCP或企业系统集成

\* 专业Subgraph或Multi-Agent



