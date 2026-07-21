# 智能风控取数系统 — 完整执行流程与 RBAC 权限详解

## 一、完整请求链路（6 层架构）

```
用户浏览器                     FastAPI                      LangGraph                   外部服务
   │                            │                            │                          │
   │  POST /api/query           │                            │                          │
   │  Header: X-User-Id: lisi   │                            │                          │
   │  Body: {"query":"..."}     │                            │                          │
   │ ─────────────────────────> │                            │                          │
   │                            │                            │                          │
   │                     ┌──────┴──────┐                     │                          │
   │                     │ Layer 1: 认证 │                    │                          │
   │                     │ extract_user │                    │                          │
   │                     │ _from_jwt()  │                    │                          │
   │                     └──────┬──────┘                     │                          │
   │                            │ user_id="lisi"             │                          │
   │                            │ user_name="李四"            │                          │
   │                     ┌──────┴──────┐                     │                          │
   │                     │ Layer 2: 授权 │                    │                          │
   │                     │ Permission   │ ────查询权限表────> │ MySQL meta2              │
   │                     │ Resolver     │ <──返回权限配置──── │ sys_user_role            │
   │                     └──────┬──────┘                     │ sys_role                 │
   │                            │ PermissionContext           │ sys_data_scope           │
   │                            │   roles: ["风控总监"]        │ sys_scene_permission     │
   │                            │   branch_ids: [] (全部)     │ sys_column_permission    │
   │                            │   allowed_scenes: [S1~S7]  │                          │
   │                            │   masked_columns: {}       │                          │
   │                            │   max_date_range: 1095天   │                          │
   │                     ┌──────┴──────┐                     │                          │
   │                     │ Layer 3: 编排 │                    │                          │
   │                     │ QueryService │                     │                          │
   │                     │ graph.astream│ ───────────────────>│                          │
   │                     └──────┬──────┘                     │                          │
   │                            │                            │                          │
   │                            │                    ┌───────┴───────┐                  │
   │                            │                    │ Layer 4: 15节点 │                 │
   │                            │                    │ LangGraph 流水线 │                │
   │                            │                    │                │                  │
   │                            │                    │ ① extract_keywords────> qwen-max │
   │                            │                    │ ② scene_authorize────> qwen-max │
   │                            │                    │ ③ 四路并行召回──────> Qdrant     │
   │                            │                    │                   │ Elasticsearch │
   │                            │                    │                   │ MySQL meta2  │
   │                            │                    │ ④ merge_retrieved_info           │
   │                            │                    │ ⑤ permission_filter              │
   │                            │                    │ ⑥ 过滤表&指标───────> qwen-max   │
   │                            │                    │ ⑦ 补充上下文                     │
   │                            │                    │ ⑧ generate_sql──────> qwen-max  │
   │                            │                    │ ⑨ validate_sql                   │
   │                            │                    │ ⑩ correct_sql────────> qwen-max  │
   │                            │                    │ ⑪ run_sql────────────> MySQL dw2 │
   │                            │                    │                │                  │
   │                            │                    └───────┬───────┘                  │
   │                            │                            │                          │
   │                            │  <── SSE stream ──────────│                          │
   │                            │                            │                          │
   │  <── SSE 事件流 ────────── │                            │                          │
   │  data: {"type":"progress"} │                            │                          │
   │  data: {"type":"result"}   │                            │                          │
```

---

## 二、RBAC 权限控制详解

### 2.1 五张权限表

```
┌─────────────────────────────────────────────────────────────────────┐
│                         RBAC 权限模型                                │
│                                                                     │
│  ┌──────────────┐     ┌──────────────────┐                         │
│  │   sys_role    │     │ sys_user_role     │                        │
│  │──────────────│     │──────────────────│                         │
│  │ role_id (PK)  │◄────│ role_id (PK,FK)   │                        │
│  │ role_name     │     │ user_id  (PK,FK)  │                        │
│  │ role_level    │     └──────────────────┘                         │
│  │ description   │                                                  │
│  └──────┬───────┘                                                   │
│         │                                                           │
│    ┌────┴────────────┬──────────────────┐                          │
│    │                  │                  │                           │
│    ▼                  ▼                  ▼                           │
│ ┌───────────────┐ ┌──────────────┐ ┌──────────────────┐            │
│ │sys_data_scope │ │sys_scene_    │ │sys_column_       │            │
│ │───────────────│ │ permission   │ │ permission       │            │
│ │ scope_id (PK) │ │──────────────│ │──────────────────│            │
│ │ role_id  (FK) │ │ scene_id(PK) │ │ col_perm_id (PK) │            │
│ │ scope_type ──┐│ │ role_id (FK) │ │ role_id     (FK) │            │
│ │ scope_value  ││ │ scene_code ──┤ │ table_name       │            │
│ │ is_exclude   ││ │ is_allowed   │ │ column_name      │            │
│ └──────────────┘│ │ max_date_range│ │ is_visible       │            │
│                 │ └──────────────┘ │ is_masked        │            │
│  行级数据过滤 ◄──┘   场景级鉴权      │ mask_rule        │            │
│  (WHERE注入)         (S1~S7)       └──────────────────┘            │
│                                      字段级脱敏                      │
│                                      (last4/encrypt/hash)            │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 三层控制维度

| 维度 | 控制表 | 控制内容 | 示例 |
|------|--------|---------|------|
| **行级** | `sys_data_scope` | 注入 WHERE 条件限制可见数据行 | R003 只能看 BJ003 营业部 |
| **场景级** | `sys_scene_permission` | 限制可查询的风控场景 | R003 只能查 S1/S3/S4，不能查 S2(市场风险) |
| **字段级** | `sys_column_permission` | 敏感字段脱敏或隐藏 | R003 查不到 cert_no/phone |

### 2.3 具体示例：三个人物角色的权限差异

#### 李四 (lisi, R001 风控总监)

```
├── roles: ["风控总监"]
├── 数据范围: 全部分支机构 (无 branch_ids 限制 = 看全部)
├── 场景: S1~S7 全部
├── 最大日期: 1095 天 (3年)
├── 脱敏: 无
└── SQL 效果: SELECT ... FROM fact_trade ...  (无额外 WHERE)
```

#### 王五 (wangwu, R002 风控分析师)

```
├── roles: ["风控分析师"]
├── 数据范围: 全部 (无 branch_ids 限制)
├── 场景: 按配置 (取决于 sys_scene_permission 中 R002 的记录)
├── 最大日期: 按配置
└── 脱敏: 可能有
```

#### 张三 (zhangsan, R003 营业部风控)

```
├── roles: ["营业部风控"]
├── 数据范围: ONLY BJ003 北京中关村营业部
├── 场景: 仅 S1/S3/S4
├── 最大日期: 90 天
├── 脱敏: cert_no(encrypt), phone(last4)
└── SQL 效果:
    SELECT ... FROM fact_trade
    WHERE dim_customer.branch_id IN ('BJ003')  ← 自动注入
    AND date_id >= 20260421                     ← 自动限制
```

---

## 三、场景鉴权到底有没有必要？

**有必要，场景鉴权和行级过滤是两件不同的事：**

- **行级过滤 (data_scope)**: 控制你能「看哪些数据」
  - 例：R003 只能看 BJ003 → `WHERE branch_id IN ('BJ003')`

- **场景鉴权 (scene)**: 控制你能「问哪类问题」
  - 例：R003 不能问 S2(市场风险) 的问题 → 在前端就拦截了 → 不会浪费一轮 LLM + SQL 执行的资源

**如果没有场景鉴权会怎样？**

1. 营业部风控问了「全公司的市场风险敞口」，行级过滤虽然把数据限制在了 BJ003，但 LLM 生成了复杂的 JOIN SQL，执行完才发现就几条数据——白跑了整个 pipeline
2. 场景鉴权发生在节点 2（`scene_authorize`），在四路召回之前就拦截了，省掉了 4 次向量检索 + LLM 调用的成本
3. 审计合规要求：你连问都不该问的问题，不能让你提交查询

---

## 四、LangGraph 流水线完整执行流程

```
POST /api/query
  │
  ▼
┌──────────────────────────────────────────────────────────────┐
│ ① extract_keywords — 抽取关键词                               │
│    输入: "查询北京中关村营业部近一周的大额卖出交易"              │
│    LLM 输出: ["北京中关村", "大额", "卖出", "近一周"]           │
│    依赖: qwen-max                                             │
├──────────────────────────────────────────────────────────────┤
│ ② scene_authorize — 场景鉴权 🔒                               │
│    LLM 识别场景 → S1(异常交易监控)                              │
│    校验: R003 能查 S1 吗? → allowed_scenes 含 S1 → 通过         │
│    提取实体: {type: 营业部, name: 北京中关村, code: BJ003}      │
│    校验实体: BJ003 在 R003 的 branch_ids 里吗? → 通过           │
│    输出 scene_code + authorized_entities + row_filters         │
├──────────────────────────────────────────────────────────────┤
│ ③ 四路并行召回 ════════════════════════════════════════       │
│    ┌─ recall_column ─┐  关键词向量化 → Qdrant 搜索字段语义向量  │
│    ├─ recall_value ──┤  关键词 → ES 全文搜索字段取值实例          │
│    ├─ recall_metric ─┤  关键词向量化 → Qdrant 搜索指标语义向量  │
│    └─ recall_entity ─┘  关键词 → ES + Qdrant 双路搜索风控实体   │
│    依赖: Qdrant + Elasticsearch + HuggingFace Embedding        │
├──────────────────────────────────────────────────────────────┤
│ ④ merge_retrieved_info — 信息归并                             │
│    按表组织字段 → 补齐主外键 → 补齐指标依赖列                    │
│    生成 table_infos (含中文描述、别名、示例值)                    │
│    依赖: MySQL meta2                                           │
├──────────────────────────────────────────────────────────────┤
│ ⑤ permission_filter — 权限过滤 🔒                             │
│    注入 row_filters: dim_customer.branch_id IN ('BJ003')      │
│    注入 max_date_range: 90 天                                  │
│    这些约束会在第⑧步生成SQL时强制加入                            │
├──────────────────────────────────────────────────────────────┤
│ ⑥ 两路并行过滤 ═══════════════════                            │
│    ┌─ filter_table ─┐  LLM 筛选相关表/字段 (强制保留主外键)     │
│    └─ filter_metric ┘  LLM 筛选相关指标                         │
│    依赖: qwen-max                                              │
├──────────────────────────────────────────────────────────────┤
│ ⑦ add_extra_context — 补充上下文                              │
│    注入: 当前日期 2026-07-20, 星期四, Q3                        │
│          数据库 dialect=MySQL, version=8.0                      │
├──────────────────────────────────────────────────────────────┤
│ ⑧ generate_sql — 生成 SQL                                     │
│    Prompt: 用户问题 + 表结构YAML + 指标 + JOIN路径               │
│            + 权限约束 + 日期上下文 + 最多查90天                   │
│    LLM 输出 SQL                                                │
│    依赖: qwen-max                                              │
├──────────────────────────────────────────────────────────────┤
│ ⑨ validate_sql — 校验 SQL                                     │
│    语法: EXPLAIN 检查                                          │
│    禁止 SELECT *                                               │
│    权限合规: 检查是否引用了脱敏字段                               │
│    ┌─ 通过 → ⑪ run_sql                                        │
│    └─ 失败 → ⑩ correct_sql → ⑨ (重试) → ⑪                    │
├──────────────────────────────────────────────────────────────┤
│ ⑩ correct_sql — 校正 SQL (条件分支)                            │
│    LLM 看到: 原始SQL + 错误信息 + 完整表结构 + JOIN路径           │
│    修复后 → 回到 ⑨ 再校验                                      │
│    依赖: qwen-max                                              │
├──────────────────────────────────────────────────────────────┤
│ ⑪ run_sql — 执行 SQL                                          │
│    剥离 markdown → 执行 SQL → 脱敏 → 中文化 → 审计日志           │
│    成功 → END                                                  │
│    失败 → 回到 ⑩ 校正 (最多3次)                                │
│    依赖: MySQL dw2                                             │
└──────────────────────────────────────────────────────────────┘
  │
  ▼
所有步骤通过 SSE 实时流式推送给前端
前端 StepRail SVG 动画展示每步状态
```

### 权限控制嵌入节点总览

| 节点 | 权限检查 | 拦截时机 |
|------|---------|---------|
| ② `scene_authorize` | 场景权限 + 实体权限 | **最早**，在召回之前拦截非法查询 |
| ⑤ `permission_filter` | 行级过滤 + 日期限制 | 注入 SQL WHERE 条件 |
| ⑨ `validate_sql` | 字段合规检查 | 防止 SQL 引用无权限字段 |
| ⑪ `run_sql` | 字段脱敏 | encrypt/last4 规则执行 |

---

## 五、风控场景编码 (S1-S7)

| 编码 | 场景名称 | 说明 |
|------|---------|------|
| S1 | 异常交易监控 | 大额交易、频繁交易、可疑交易 |
| S2 | 市场风险监控 | 市场波动、集中度、敞口 |
| S3 | 信用风险监控 | 两融维保比例、质押、违约 |
| S4 | 流动性风险监控 | 资金流向、头寸、备付金 |
| S5 | 合规监控 | 反洗钱、信息隔离墙、从业人员行为 |
| S6 | 操作风险监控 | 系统故障、操作失误、内控 |
| S7 | 审计稽核 | 审计底稿、整改追踪、专项稽核 |

---

## 六、关键技术栈总览

| 层级 | 技术 |
|------|------|
| Agent 编排 | LangGraph StateGraph (15 节点, 条件路由, 并行 Fan-out/Fan-in) |
| LLM | 阿里云 DashScope (qwen-max) |
| Embedding | HuggingFace TEI (bge-large-zh-v1.5, 1024维) |
| 向量检索 | Qdrant (3 个集合: column, metric, entity) |
| 全文检索 | Elasticsearch (2 个索引: value, entity) |
| 结构化检索 | MySQL (2 个库: meta2 元数据, dw2 交易数据) |
| 后端框架 | FastAPI + LangChain |
| 前端 | React 18 / Vue 3 + TypeScript + Vite + Tailwind CSS |
| 流式通信 | SSE (Server-Sent Events) + LangGraph custom stream mode |
| 权限体系 | RBAC + 数据范围 + 场景鉴权 + 字段脱敏 |
| 容器化 | Docker + docker-compose |


tunnel: fastapi-tunnel
credentials-file: /Users/yangjing/.cloudflared/ea0d0068-3ff1-4644-bf80-e58646fe75ef.json

ingress:
  - hostname: risk-query-agent.vercel.app
    service: http://localhost:8000
  - service: http_status:404

cloudflared tunnel route dns fastapi-tunnel risk-query-agent.vercel.app
