# 智能风控取数系统 — 项目简历亮点

## 项目概述

基于 LangGraph 多智能体编排的券商智能风控取数系统，支持自然语言问数、自动 SQL 生成与纠错、细粒度权限管控，实现「一句话查询风控数据」的端到端闭环。

---

## 核心技术亮点

### 1. 多智能体流水线编排（LangGraph StateGraph）

设计 15 节点智能体流水线，覆盖「语义解析 → 多路并行召回 → 信息归并 → 权限过滤 → 上下文增强 → SQL 生成 → 校验 → 纠错 → 执行」完整链路：

- **4 路并行召回**：Qdrant 向量检索（字段/指标/实体）+ Elasticsearch 全文检索（取值/实体），混合检索策略
- **Fan-out/Fan-in 模式**：场景鉴权后四路并行召回汇入合并节点，权限过滤后两路并行过滤，最大化并发效率
- **SQL 自愈闭环**：校验失败 → 自动纠错 → 重试执行（最多 3 次），将数据库报错信息反馈给 LLM 重新生成，形成 self-correction loop
- **条件路由**：validate_sql 根据 error 状态自动分流到执行或纠错节点

### 2. 细粒度权限管控体系（RBAC + ABAC + 数据范围）

实现多层安全网关，权限检查贯穿整个查询链路：

- **场景级鉴权**：LLM 识别查询场景（S1-S7），校验用户场景权限，越权直接拦截
- **行级数据过滤**：根据用户角色自动注入 WHERE 条件（营业部范围、排除证券），确保不同角色看到不同数据
- **字段级脱敏**：敏感字段（证件号、手机号等）自动脱敏处理，支持 last4/encrypt/hash 多种规则
- **查询范围限制**：按角色限制最大查询天数（如营业部风控 90 天 vs 风控总监 1095 天）
- **审计日志**：全量记录每次查询的用户、SQL、权限上下文快照、执行耗时、结果行数

### 3. 混合检索引擎（RAG）

三路检索引擎协同工作，为 LLM 提供精准的数据库上下文：

- **Qdrant 向量库**：存储字段、指标、实体的语义向量（bge-large-zh-v1.5），支持中文语义相似度召回
- **Elasticsearch**：存储字段取值和风控实体，支持全文检索和模糊匹配
- **MySQL 元数据库**：存储完整的表结构、字段关系、指标定义，补齐主外键和关联路径
- **中文分词优化**：使用 jieba 分词 + LLM 关键词扩展，提升中文风控术语的召回精度

### 4. 智能 SQL 生成与纠错

- **结构化 Prompt 工程**：将表结构 YAML、指标信息、JOIN 路径、日期上下文、权限约束统一注入 LLM 上下文
- **双重校验**：语法校验（EXPLAIN）+ 权限合规校验（禁止引用无权限字段、禁止 SELECT *）
- **三重重试兜底**：SQL 执行失败时自动捕获数据库报错，反馈给 LLM 修正后重试，耗尽重试次数后返回友好错误信息
- **Markdown 清洗**：自动剥离 LLM 输出中的代码块标记和解释文本，提取纯 SQL
- **结果中文化**：根据元数据自动将英文字段名翻译为中文列名，同时要求 LLM 使用 AS 中文别名

### 5. 流式实时反馈（SSE）

- FastAPI SSE 端点 + LangGraph custom stream mode，将每一步执行状态实时推送到前端
- React 前端 SVG 流程图组件，严格按执行顺序展示 15 个节点的运行状态（pending/running/success/error）
- 并行节点并排展示，串行节点垂直连线，一目了然

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端框架 | FastAPI + LangGraph + LangChain |
| LLM | 阿里云 DashScope (qwen-max) |
| Embedding | HuggingFace TEI (bge-large-zh-v1.5) |
| 向量库 | Qdrant |
| 搜索引擎 | Elasticsearch |
| 关系数据库 | MySQL (asyncmy + SQLAlchemy) |
| 前端 | React 18 + TypeScript + Vite + Tailwind CSS |
| 容器化 | Docker + docker-compose |
| 配置管理 | OmegaConf + YAML |

---

## 关键数据

- **代码量**：Python 2,700+ 行，TypeScript 950+ 行
- **智能体节点**：15 个，含 4 个并行分支、2 个条件路由
- **元数据规模**：6 张表、53 个字段、14 个风控指标
- **知识库**：Qdrant 3 个向量集合 + ES 2 个索引
- **权限体系**：6 种角色、7 个风控场景、行级+字段级双重管控
- **查询语言**：自然语言中文 → 自动 SQL，支持聚合/过滤/排序/多表 JOIN

---

## 简历话术（可直接使用）

### 项目经历版

> **智能风控取数系统** | 独立开发 | 2026.07
>
> 基于 LangGraph 多智能体架构，为券商风控部门打造的自然语言取数平台。用户以中文描述查询需求（如"统计各营业部本月异常交易笔数"），系统自动完成场景鉴权、多路混合召回、SQL 生成与校验、结果脱敏的端到端闭环。
>
> - 设计 15 节点 LangGraph 流水线，包含 4 路并行向量/全文混合召回、条件路由、SQL 自愈重试等高级编排模式
> - 实现 RBAC+ABAC 多层权限体系：场景级鉴权 + 行级 SQL 注入过滤 + 字段级脱敏 + 审计全链路追踪
> - 构建 Qdrant + Elasticsearch + MySQL 三路混合检索引擎，结合 jieba 分词与 LLM 关键词扩展提升中文风控术语召回精度
> - 基于 SSE 实现流式执行反馈，React 前端 SVG 流程图实时展示 15 步执行状态

### 技能关键词版

- **LLM 应用开发**：LangGraph 多智能体编排、条件路由、自愈重试、Prompt Engineering
- **RAG 检索增强**：Qdrant 向量检索 + Elasticsearch 全文检索 + MySQL 结构化检索，混合召回策略
- **智能问数/SQL 生成**：自然语言转 SQL、Text-to-SQL、SQL 校验与自动纠错
- **权限与安全**：RBAC/ABAC、行级数据过滤、字段级脱敏、审计日志
- **全栈开发**：FastAPI + LangChain + React + TypeScript，SSE 流式通信
- **工程化**：Docker 容器化、OmegaConf 配置管理、Repository 模式、元数据驱动架构





一、ER 关系图

                    ┌──────────────┐
                    │   sys_role   │  6个预置角色
                    │──────────────│
                    │ role_id  PK  │◄──────────┬──────────────────┬──────────────────┐
                    │ role_name    │           │                  │                  │
                    │ role_level   │           │                  │                  │
                    │ description  │           │                  │                  │
                    └──────────────┘           │                  │                  │
                            │                 │                  │                  │
                ┌───────────┼─────────────────┘                  │                  │
                │           │                                    │                  │
                ▼           ▼                                    ▼                  ▼
     ┌──────────────┐  ┌──────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐
     │sys_user_role │  │ sys_data_scope   │  │ sys_scene_permission │  │ sys_column_permission│
     │──────────────│  │──────────────────│  │──────────────────────│  │──────────────────────│
     │ user_id  PK  │  │ scope_id    PK   │  │ scene_id        PK   │  │ col_perm_id     PK   │
     │ role_id  PK  │──│ role_id     FK   │──│ scene_code           │  │ role_id         FK   │──┐
     └──────────────┘  │ scope_type       │  │ role_id         FK   │──│ table_name            │  │
          │            │ scope_value      │  │ is_allowed           │  │ column_name           │  │
          │            │ scope_operator   │  │ max_date_range       │  │ is_visible            │  │
          │            │ is_exclude       │  └──────────────────────┘  │ is_masked             │  │
          │            └──────────────────┘                            │ mask_rule             │  │
          │                      │                                     └──────────────────────┘  │
          │        ┌─────────────┘                                                               │
          │        │ (scope_type: 机构)                                                          │
          │        ▼                                                                             │
          │   branch_ids[]          ──►  dim_customer.branch_id IN (...)                         │
          │                                                                                      │
          │        ┌─────────────┘                                                               │
          │        │ (scope_type: 证券, is_exclude=1)                                             │
          │        ▼                                                                             │
          │   excluded_securities[]  ──►  fact_trade.security_id NOT IN (...)                    │
          │                                                                                      │
          │        ┌────────────────── allowed_scenes[] + max_date_range_days                    │
          │        │     ┌────────────────────────────────────────────────── masked_columns{}    │
          │        │     │                                                                       │
          ▼        ▼     ▼                                                                       │
   ┌─────────────────────────────────────┐                                                       │
   │        PermissionContext             │◄─────────────────────────────────────────────────────┘
   │─────────────────────────────────────│
   │  user_id, user_name, roles          │
   │  branch_ids[]      ← sys_data_scope │
   │  account_groups[]  ← sys_data_scope │
   │  excluded_securities[] ← sys_data_scope
   │  allowed_scenes[]  ← sys_scene_permission
   │  max_date_range_days ← sys_scene_permission
   │  masked_columns{}  ← sys_column_permission
   │  row_filters[]     ← 运行时自动生成 WHERE 子句
   └─────────────────────────────────────┘
   ┌──────────────────────┐
   │   sys_query_audit    │  每次查询后写入
   │──────────────────────│
   │  audit_id       PK   │
   │  user_id              │
   │  role_id              │
   │  query_text           │
   │  scene_code           │
   │  generated_sql        │
   │  permission_ctx (JSON)│  ← 权限上下文快照
   │  execution_time       │
   │  result_rows          │
   │  is_abnormal          │
   └──────────────────────┘
二、ER 关系解读（用测试数据说话）
当前测试数据刻画了 3 个用户、6 个角色、1 条数据范围、2 条场景、2 条列权限：


用户 ──多对多──► 角色 ──1对多──► 数据范围/场景/列权限
2.1 用户-角色（sys_user_role）


user_id	role_id	角色含义
lisi	R001	风控总监（可查全公司全场景，1095天）
wangwu	R002	风控分析师（日常监控，可查全公司）
zhangsan	R003	营业部风控（仅限本营业部，90天）
2.2 数据范围（sys_data_scope）
只有 zhangsan(R003) 配了数据范围：



role_id	scope_type	scope_value	operator	is_exclude	含义
R003	机构	BJ003	IN	0	只能查 BJ003（北京中关村营业部）
lisi(R001) 和 wangwu(R002) 没有配任何 sys_data_scope → branch_ids=[] → 不生成行级过滤条件 → 可查全公司。

2.3 场景权限（sys_scene_permission）


role_id	scene_code	is_allowed	max_date_range
R001	S1~S7 全7条	1	1095天（3年）
R003	S1, S3, S4 共3条	1	90天
zhangsan(R003) 只能查 3 个场景，查询范围不超过 90 天；lisi(R001) 能查全部 7 个场景，3 年范围。

2.4 列权限（sys_column_permission）


role_id	table_name	column_name	is_visible	is_masked	mask_rule
R003	dim_customer	cert_no	0	1	encrypt
R003	dim_customer	phone	0	1	last4
zhangsan(R003) 查询客户维度表时，cert_no（证件号）和 phone（手机号）这两个字段会被从可见列表中移除，且结果脱敏。

三、运行时流程：权限如何逐层生效
整个权限的生命周期如下（5 个阶段）：


HTTP 请求（X-User-Id: zhangsan）
        │
        ▼
┌─ 阶段1：权限解析（app/api/dependencies.py）────────────────┐
│                                                          │
│  PermissionResolver.resolve("zhangsan", "张三")           │
│    │                                                     │
│    ├─► get_user_roles("zhangsan") → [{role_id: "R003",   │
│    │      role_name: "营业部风控", role_level: 3}]         │
│    │                                                     │
│    ├─► get_data_scopes(["R003"]) → [{scope_type: "机构",  │
│    │      scope_value: "BJ003", is_exclude: 0}]           │
│    │     → branch_ids = ["BJ003"]                        │
│    │     → account_groups = []                           │
│    │     → excluded_securities = []                      │
│    │                                                     │
│    ├─► get_scene_permissions(["R003"]) → [{scene_code:   │
│    │      "S1", max_date_range: 90}, ...]                │
│    │     → allowed_scenes = ["S1", "S3", "S4"]           │
│    │     → max_date_range_days = 90                      │
│    │                                                     │
│    └─► get_column_permissions(["R003"]) → [{             │
│    │      table_name: "dim_customer", column_name:       │
│    │      "cert_no", is_masked: 1, mask_rule: "encrypt"} │
│    │     ... ]                                           │
│    │     → masked_columns = {"dim_customer":             │
│    │        ["cert_no", "phone"]}                        │
│    │                                                     │
│    └─► 返回 PermissionContext，注入 DataAgentContext       │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌─ 阶段2：场景鉴权（scene_authorize 节点）──────────────────┐
│                                                          │
│  用户问："查询北京中关村营业部近一周的大额卖出交易"          │
│                                                          │
│  LLM 解析 → scene_code: "S1", entities: [                │
│    {type: "营业部", name: "北京中关村营业部", code: "BJ003"}│
│  ]                                                       │
│                                                          │
│  检查1: S1 ∈ allowed_scenes(["S1","S3","S4"])? ✓       │
│  检查2: "BJ003" ∈ branch_ids(["BJ003"])? ✓              │
│                                                          │
│  如果用户问"查询上海陆家嘴营业部"：                         │
│  检查: "SH001" ∈ branch_ids(["BJ003"])? ✗               │
│  → 抛 PermissionError("您没有权限查询 营业部: 上海陆家嘴") │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌─ 阶段3：SQL 生成前-列裁剪 + 行过滤注入（permission_filter）─┐
│                                                          │
│  拿到 table_infos 后：                                    │
│  • 移除 dim_customer.cert_no 和 dim_customer.phone       │
│    （从 table_info 的 columns 列表中删除，             │
│     LLM 生成 SQL 时就看不到这些字段）                      │
│                                                          │
│  • row_filters = [                                      │
│      "dim_customer.branch_id IN ('BJ003')"               │
│    ]                                                     │
│    → 注入到 SQL 生成提示词中，让 LLM 在 SQL 里加上         │
│    → WHERE dim_customer.branch_id = 'BJ003'              │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌─ 阶段4：SQL 执行后-脱敏 + 结果过滤（run_sql）───────────┐
│                                                          │
│  如果 SQL 结果里 cert_no 字段存在，对其值执行 mask_rule:   │
│      encrypt: 对证件号加密处理                             │
│      last4:   手机号只保留后4位                            │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌─ 阶段5：结果二次校验（enforce_permission_result）─────────┐
│                                                          │
│  再次过滤结果中的 excluded_securities（如果有的话）          │
│  检查结果行数是否异常大（可能绕过日期范围限制）               │
└──────────────────────────────────────────────────────────┘
        │
        ▼
┌─ 阶段6：审计（permission_repository.insert_audit_log）───┐
│                                                          │
│  写入 sys_query_audit，记录：                              │
│  • 用户原始问题                                            │
│  • 识别的场景编码                                          │
│  • 最终执行的 SQL                                          │
│  • 本次权限上下文快照（JSON）                               │
│  • 是否标记为异常查询                                       │
└──────────────────────────────────────────────────────────┘
四、两个具体例子
例1：zhangsan(R003) 查询自己营业部

问题: "查询北京中关村营业部近一周的大额卖出交易"
执行路径:
  鉴权 → 场景S1 ∊ {S1,S3,S4} ✓
        → 实体BJ003 ∊ branch_ids ✓
  过滤 → 移除 cert_no, phone 列（生成SQL时不出现）
        → 注入 WHERE dim_customer.branch_id = 'BJ003'
  生成SQL:
    SELECT trade_date, security_name, trade_amount
    FROM fact_trade
    JOIN dim_branch ON fact_trade.branch_id = dim_branch.branch_id
    WHERE dim_branch.branch_id = 'BJ003'      ← 自动注入
      AND trade_date >= '2026-07-20'
      AND trade_type = '卖出'
  执行  → 结果脱敏（无敏感列，跳过）
  校验  → 无排除证券，通过
例2：zhangsan(R003) 试图越权查询

问题: "查询上海陆家嘴营业部的客户信息"
执行路径:
  鉴权 → 场景S1 ∊ {S1,S3,S4} ✓
        → 实体SH001 ∉ branch_ids(["BJ003"]) ✗
        → 直接拒绝，抛 PermissionError
        → 前端显示: "您没有权限查询 营业部: 上海陆家嘴营业部 (SH001)，允许的范围: BJ003"
总结：权限不是简单的"这个用户能不能访问这个表"，而是4 张配置表驱动（角色→数据范围→场景→列权限），通过 PermissionResolver 拼装成一个 PermissionContext 对象，然后在鉴权→列裁剪→行过滤→结果脱敏→结果校验 共 5 个阶段逐层生效，最后写入审计日志。


Ask before edits
