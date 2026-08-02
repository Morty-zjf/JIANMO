\# Task -1：将项目设计落盘



请在当前空仓库中完成项目设计文档初始化。



本轮只允许创建和整理设计文档，禁止编写业务代码、LangGraph代码、Tool代码、RAG代码或UI代码。



\## 一、创建目录



创建：



```text

docs/

data/

data/raw/

data/raw/policies/

data/raw/logistics/

data/knowledge/

data/demo/

```



\## 二、创建设计母文档



将我提供的完整内容：



`Cross-border Product Intelligence Agent 项目设计与开发基线 v1.0`



原样保存为：



```text

docs/ProjectBaseline.md

```



该文件是项目设计的Single Source of Truth。



不得删除以下内容：



\* 项目定位

\* MVP边界

\* 总体工作流

\* ProductResearchState

\* 数据表设计

\* 工具契约

\* 决策节点和条件边

\* 项目目录

\* 通信设计

\* 评估体系

\* MVP验收流程

\* 版本路线



不得自行扩大或缩小MVP。



\## 三、创建Codex开发规约



将我提供的完整`AGENTS.md`内容保存到仓库根目录：



```text

AGENTS.md

```



\## 四、从设计母文档拆分专项文档



根据`docs/ProjectBaseline.md`创建：



```text

docs/PRD.md

docs/Architecture.md

docs/DataSchema.md

docs/Evaluation.md

docs/Limitations.md

```



\### docs/PRD.md



只包含：



\* 项目背景

\* 目标用户

\* 用户痛点

\* 产品目标

\* MVP功能

\* 明确不做的内容

\* 用户流程

\* 验收场景

\* 版本路线



\### docs/Architecture.md



只包含：



\* 总体系统架构

\* LangGraph工作流

\* 并行分析分支

\* Node职责

\* State更新方式

\* Tool层

\* RAG层

\* Adapter层

\* 通信方式

\* 异常和降级策略



\### docs/DataSchema.md



只包含：



\* ProductResearchRequest

\* ProductResearchState

\* ProductRecord

\* ReviewRecord

\* MarketDocument

\* LogisticsRule

\* MarketMetrics

\* ReviewInsights

\* UnitEconomics

\* OpportunityDecision

\* CSV字段

\* 字段来源和数据类型



\### docs/Evaluation.md



只包含：



\* 确定性工具评估

\* 评论聚类评估

\* RAG评估

\* Graph评估

\* 报告评估

\* Token和延迟记录

\* 测试案例

\* 验收条件



\### docs/Limitations.md



必须明确记录：



\* Shopee Open API主要针对授权店铺

\* 不假设存在公开全站竞品API

\* Demo数据不是实时Shopee数据

\* 不实施未经授权的抓取

\* 政策资料不构成法律意见

\* 缺失费率不得自动当作0

\* 第一版不实现复杂Multi-Agent

\* 第一版不实现自动发布、调价或采购



\## 五、创建数据来源说明



创建：



```text

data/README.md

```



说明四种数据来源：



1\. Shopee授权店铺数据

2\. 第三方或公开竞品样例

3\. 政策和物流文档

4\. 用户输入的成本和供应链数据



每一种数据必须标记：



```text

source

market

collected\_at或retrieved\_at

official

real\_time

license\_or\_permission

```



\## 六、检查一致性



完成文件创建后，检查：



\* State字段是否在Architecture和DataSchema中一致

\* Tool名称是否一致

\* MVP边界是否一致

\* 目录名称是否一致

\* 评分维度是否一致

\* 数据来源限制是否一致



如果发现冲突：



\* 不要自行修改ProjectBaseline.md

\* 将冲突写入`docs/DesignIssues.md`



\## 七、完成标准



本轮完成后必须满足：



\* `AGENTS.md`存在

\* `docs/ProjectBaseline.md`存在

\* 五个专项设计文件存在

\* `data/README.md`存在

\* 没有创建`src/`

\* 没有编写Python业务代码

\* 没有添加依赖

\* 没有声称已经接入Shopee API



最后汇报：



1\. 创建的文件

2\. 每个文件的用途

3\. 发现的设计冲突

4\. 下一步是否可以执行Task 0



