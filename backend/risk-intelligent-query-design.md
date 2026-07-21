# 券商智能风控取数系统 — 设计方案

## 一、系统概述

基于 LangGraph 多节点编排 + Qdrant/ES/MySQL 混合检索 + DeepSeek LLM 的智能取数架构，面向券商风控场景，叠加**角色权限管控**，实现"不同人问同一个问题，看到的只是自己权限范围内的数据"。

### 核心设计原则

- **权限下沉到 SQL**：行级权限在 SQL 生成阶段通过注入 WHERE 条件实现，而非在查询结果上做后过滤
- **权限信息不进 State**：权限上下文走 `DataAgentContext`（运行时注入），不参与图节点状态合并
- **最小化暴露**：无权限的表和字段在 prompt 上下文中直接不可见，LLM 无感知即无法生成

---

## 二、角色权限体系

### 2.1 角色定义

```
┌──────────────────────────────────────────────────────────────────┐
│                        券商智能取数 — 角色矩阵                       │
├──────────────┬─────────────────────┬──────────────────────────────┤
│     角色     │      职责范围         │        典型取数需求           │
├──────────────┼─────────────────────┼──────────────────────────────┤
│ 风控总监      │ 全公司风险敞口、制度     │ "全市场两融维保比例分布"        │
│              │ 执行情况、监管报送     │ "全公司可疑交易趋势"            │
├──────────────┼─────────────────────┼──────────────────────────────┤
│ 风控分析师   │ 日常监控、预警处置、  │ "近一周我负责的账户组出现        │
│              │ 风险报告撰写          │  的异常交易明细"               │
├──────────────┼─────────────────────┼──────────────────────────────┤
│ 营业部风控   │ 本营业部客户异常行为、│ "我部近一月休眠账户突然大额交易   │
│              │ 适当性检查、回访      │  的客户清单"                   │
├──────────────┼─────────────────────┼──────────────────────────────┤
│ 合规专员     │ 反洗钱、从业人员行为、│ "近 3 个月从业人员及其关联账户    │
│              │ 信息隔离墙            │  的全部交易记录"               │
├──────────────┼─────────────────────┼──────────────────────────────┤
│ 审计人员     │ 定期稽核、专项审计    │ "2025Q1 所有触发异常交易预警且   │
│              │ 回溯、底稿生成        │  处理超 48h 的工单明细"         │
├──────────────┼─────────────────────┼──────────────────────────────┤
│ 投资经理     │ 自有组合风险监控      │ "我管理的组合中集中度超限的      │
│              │                      │  持仓明细"                     │
└──────────────┴─────────────────────┴──────────────────────────────┘
```

### 2.2 权限维度

权限不是单一维度，而是多个维度的**交集**：

| 权限维度 | 说明 | 注入方式 |
|----------|------|----------|
| 机构范围 | 允许查看哪些营业部/部门的数据 | WHERE branch_id IN (...) |
| 账户组范围 | 允许查看哪些客户/账户的数据 | WHERE account_id IN (SELECT ... FROM account_permission) |
| 证券范围 | 允许查看哪些证券品种（如禁止查看自营持仓标的） | WHERE security_id NOT IN (自营池) |
| 场景白名单 | 允许执行哪些类型的查询（如不允许查从业人员） | 图入口校验，阻断不合规场景 |
| 操作类型 | 只读 / 可导出 / 可执行 | API 层 + Graph 节点层双重校验 |
| 时间范围 | 允许查询的历史数据跨度（如最多 3 年） | WHERE date_id >= 当前日 - 权限天数 |
| 敏感字段 | 是否允许查看脱敏前的证件号、手机号等 | column 级过滤，无权限则在 prompt 中不暴露该字段 |

---

## 三、权限模型设计

### 3.1 权限配置表

```sql
-- 角色定义表
CREATE TABLE sys_role (
    role_id         VARCHAR(20)  PRIMARY KEY,
    role_name       VARCHAR(50)  NOT NULL COMMENT '角色名称',
    role_level      INT          NOT NULL COMMENT '角色层级，越小权限越高',
    description     VARCHAR(200)
);

-- 用户角色关联表
CREATE TABLE sys_user_role (
    user_id         VARCHAR(20)  NOT NULL,
    role_id         VARCHAR(20)  NOT NULL,
    PRIMARY KEY (user_id, role_id)
);

-- 数据范围权限表（行级）
CREATE TABLE sys_data_scope (
    scope_id        VARCHAR(30)  PRIMARY KEY,
    role_id         VARCHAR(20)  NOT NULL,
    scope_type      VARCHAR(20)  NOT NULL COMMENT '机构/账户组/证券/行业',
    scope_value     VARCHAR(100) NOT NULL COMMENT '权限值：branch_id值或账户组ID',
    scope_operator  VARCHAR(5)   DEFAULT 'IN' COMMENT 'IN/NOT_IN/EQ',
    is_exclude      TINYINT      DEFAULT 0 COMMENT '0-白名单/1-黑名单',
    INDEX idx_role (role_id)
);

-- 场景权限表
CREATE TABLE sys_scene_permission (
    scene_id        VARCHAR(30)  PRIMARY KEY,
    scene_code      VARCHAR(50)  NOT NULL COMMENT '场景编码 S1-S7',
    role_id         VARCHAR(20)  NOT NULL,
    is_allowed      TINYINT      DEFAULT 1 COMMENT '1-允许/0-禁止',
    max_date_range  INT          DEFAULT 365 COMMENT '最大查询天数',
    UNIQUE KEY uk_role_scene (role_id, scene_code)
);

-- 字段权限表（列级）
CREATE TABLE sys_column_permission (
    col_perm_id     VARCHAR(30)  PRIMARY KEY,
    role_id         VARCHAR(20)  NOT NULL,
    table_name      VARCHAR(100) NOT NULL,
    column_name     VARCHAR(100) NOT NULL COMMENT '字段名，*表示整表',
    is_visible      TINYINT      DEFAULT 1 COMMENT '是否可见',
    is_masked       TINYINT      DEFAULT 0 COMMENT '是否需要脱敏',
    mask_rule       VARCHAR(50)  COMMENT '脱敏规则：last4/encrypt/hash',
    UNIQUE KEY uk_role_col (role_id, table_name, column_name)
);

-- 操作审计日志表
CREATE TABLE sys_query_audit (
    audit_id        VARCHAR(30)  PRIMARY KEY,
    user_id         VARCHAR(20)  NOT NULL,
    role_id         VARCHAR(20),
    query_text      TEXT         NOT NULL COMMENT '用户原始问题',
    scene_code      VARCHAR(50)  COMMENT '识别到的场景编码',
    generated_sql   TEXT         COMMENT '最终执行的SQL',
    permission_ctx  JSON         COMMENT '本次查询的权限上下文快照',
    execution_time  INT          COMMENT '执行耗时(ms)',
    result_rows     INT          COMMENT '返回行数',
    is_abnormal     TINYINT      DEFAULT 0 COMMENT '是否标记为异常查询',
    query_time      DATETIME     DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_time (user_id, query_time)
);
```

### 3.2 权限上下文数据结构

```python
from dataclasses import dataclass, field
from datetime import date

@dataclass
class PermissionContext:
    """一次查询请求携带的权限上下文，注入到 DataAgentContext 中"""

    user_id: str
    user_name: str
    roles: list[str]                          # ["风控分析师", "营业部风控"]

    # 行级权限：查询时自动注入的 WHERE 子句
    branch_ids: list[str] = field(default_factory=list)     # ["BJ001", "BJ002"]
    account_groups: list[str] = field(default_factory=list)  # ["GRP_A", "GRP_B"]
    excluded_securities: list[str] = field(default_factory=list)  # 禁止查看的证券

    # 场景权限
    allowed_scenes: list[str] = field(default_factory=list)       # ["S1","S3","S4"]
    max_date_range_days: int = 365                                 # 最大查询跨度

    # 字段权限
    masked_columns: dict[str, list[str]] = field(default_factory=dict)
    # {"fact_trade": ["trade_amount"], "dim_customer": ["cert_no"]}

    # 操作权限
    can_execute: bool = True     # 是否允许实际执行 SQL
    can_export: bool = False     # 是否允许导出结果

    @property
    def row_filters(self) -> list[str]:
        """生成行级权限的 WHERE 条件列表，由 filter 节点注入 SQL"""
        filters = []
        if self.branch_ids:
            filters.append(
                f"dim_customer.branch_id IN ({','.join(repr(b) for b in self.branch_ids)})"
            )
        if self.account_groups:
            filters.append(
                f"dim_account.account_id IN (SELECT account_id FROM account_group_member WHERE group_id IN ({','.join(repr(g) for g in self.account_groups)}))"
            )
        if self.excluded_securities:
            filters.append(
                f"fact_trade.security_id NOT IN ({','.join(repr(s) for s in self.excluded_securities)})"
            )
        return filters
```

---

## 四、架构集成方案

### 4.1 整体流程

```
                        ┌──────────────────────────┐
                        │      用户发起查询          │
                        │  "近一周我部    │
                        │   大额异常交易明细"        │
                        └────────────┬─────────────┘
                                     │
                                     ▼
                        ┌──────────────────────────┐
                        │   1. 权限解析中间件         │
                        │   FastAPI Middleware       │
                        │   JWT → user_id → roles   │
                        │   → PermissionContext     │
                        └────────────┬─────────────┘
                                     │
                                     ▼
                        ┌──────────────────────────┐
                        │   2. 场景识别与鉴权         │
                        │   extract_keywords 后     │
                        │   新增 scene_auth 节点     │
                        │   → 识别场景 → 校验白名单  │
                        └────────────┬─────────────┘
                                     │
                    ┌────────────────┼────────────────┐
                    │                │                │
                    ▼                ▼                ▼
           ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
           │ recall_column │ │ recall_value  │ │ recall_metric │
           │ (字段可见性    │ │ (取值脱敏感知)│ │ (指标白名单   │
           │  裁剪)        │ │              │ │  裁剪)       │
           └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
                  │                │                │
                  └────────────────┼────────────────┘
                                   │
                                   ▼
                        ┌──────────────────────────┐
                        │  merge_retrieved_info     │
                        │  + permission_filter 节点  │
                        │  → 列级字段裁剪            │
                        │  → 注入行级 WHERE 子句提示  │
                        └────────────┬─────────────┘
                                     │
                                     ▼
                        ┌──────────────────────────┐
                        │  generate_sql             │
                        │  prompt 中包含：           │
                        │  - 权限过滤条件（必须遵守） │
                        │  - 可见字段列表（不可越界） │
                        │  - 脱敏规则（输出前处理）   │
                        └────────────┬─────────────┘
                                     │
                                     ▼
                        ┌──────────────────────────┐
                        │  validate_sql             │
                        │  + 权限合规校验            │
                        │  → 检查SQL是否引用了       │
                        │    无权限的表/字段          │
                        └────────────┬─────────────┘
                                     │
                                     ▼
                        ┌──────────────────────────┐
                        │  run_sql                   │
                        │  + 结果脱敏                │
                        │  + 审计日志写入            │
                        └──────────────────────────┘
```

### 4.2 DataAgentContext 扩展

```python
class DataAgentContext(TypedDict):
    """LangGraph Runtime 中传递的上下文对象"""

    # ========== 原有依赖 ==========
    column_qdrant_repository: ColumnQdrantRepository
    embedding_client: HuggingFaceEndpointEmbeddings
    metric_qdrant_repository: MetricQdrantRepository
    value_es_repository: ValueESRepository
    meta_mysql_repository: MetaMySQLRepository
    dw_mysql_repository: DWMySQLRepository

    # ========== 风控新增依赖 ==========
    entity_es_repository: EntityESRepository       # 黑名单/实体全文检索
    permission_context: PermissionContext          # 本次查询的权限上下文
```

### 4.3 新增 Graph 节点

```
extract_keywords
       │
       ▼
scene_authorize   (新增)  ← LLM识别查询场景 → 校验用户是否有该场景权限
       │
       ├──→ recall_column    (改造: 根据 column_permission 裁剪召回范围)
       ├──→ recall_value     (改造: 排除无权限字段的取值召回)
       ├──→ recall_metric    (改造: 根据 scene_permission 过滤指标)
       └──→ recall_entity    (新增: ES/Redis 黑名单匹配)
       │
       ▼
merge_retrieved_info
       │
       ▼
permission_filter  (新增)  ← 列裁剪 + 行级WHERE提示注入
       │
       ├──→ filter_table
       └──→ filter_metric
       │
       ▼
generate_sql        (改造: prompt中嵌入权限约束)
       │
       ▼
validate_sql        (改造: 增加权限合规校验)
       │
       ├──→ correct_sql
       │         │
       │         ▼
       └─────→ run_sql     (改造: 结果脱敏 + 审计日志)
```

### 4.4 关键节点实现要点

#### scene_authorize 节点

```python
async def scene_authorize(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """识别用户查询场景并校验权限"""
    writer = runtime.stream_writer
    writer({"type": "progress", "step": "场景鉴权", "status": "running"})

    permission_ctx: PermissionContext = runtime.context["permission_context"]
    query = state["query"]

    # 用 LLM 识别场景 + 提取关键实体词
    scene_code = await identify_scene(query)           # → "S1"(异常交易监控)
    entities = await extract_entities(query)           # → ["营业部A", "张三", "600000"]

    # 校验场景权限
    if scene_code not in permission_ctx.allowed_scenes:
        raise PermissionError(f"您没有权限查询场景：{scene_code}")

    # 校验实体权限
    for entity in entities:
        if not is_entity_authorized(entity, permission_ctx):
            raise PermissionError(f"您没有权限查询实体：{entity}")

    # 将识别结果写入 state，供后续节点使用
    return {
        "scene_code": scene_code,
        "authorized_entities": entities,
        "row_filters": permission_ctx.row_filters,  # 行级 WHERE 条件注入
    }
```

#### permission_filter 节点

```python
async def permission_filter(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    """基于权限裁剪字段和表结构上下文"""
    writer = runtime.stream_writer
    writer({"type": "progress", "step": "权限过滤", "status": "running"})

    permission_ctx = runtime.context["permission_context"]
    table_infos = state["table_infos"]

    # 列级裁剪：去掉用户无权查看的字段
    filtered_table_infos = []
    for table_info in table_infos:
        visible_columns = [
            col for col in table_info["columns"]
            if is_column_visible(
                permission_ctx.roles,
                table_info["name"],
                col["name"],
            )
        ]
        if visible_columns:  # 有可见字段才保留该表
            filtered_table_infos.append({
                **table_info,
                "columns": visible_columns,
            })

    return {"table_infos": filtered_table_infos}
```

#### generate_sql 改造

在 prompt 模板中增加权限约束段：

```
## 权限约束（必须严格遵守）

以下 WHERE 条件必须包含在 SQL 中，不可省略：
{% for filter in row_filters %}
  AND {{ filter }}
{% endfor %}

以下字段不可出现在 SQL 的任何位置（SELECT/WHERE/GROUP BY 等）：
{% for col in forbidden_columns %}
  - {{ col }}
{% endfor %}

查询时间范围限制：最多查询 {{ max_date_range_days }} 天内的数据。
```

---

## 五、端到端案例

### 案例：营业部风控岗查询"我部近一周大额卖出"

**用户**: 张三（营业部风控岗，归属 BJ003 营业部，场景权限 S1/S3/S4，最大查询 90 天）

**流程**:

```
1. 请求进入 → FastAPI Middleware
   JWT 解析 → user_id="zhangsan" → 查询角色="营业部风控"
   → 查询 sys_data_scope → branch_ids=["BJ003"]
   → 查询 sys_scene_permission → allowed_scenes=["S1","S3","S4"], max_range=90

2. scene_authorize 节点
   query="我部近一周大额卖出交易明细"
   LLM识别 → scene="S1"(异常交易监控), entities=["BJ003", "卖出", "大额"]
   ✓ S1 在白名单内
   ✓ "BJ003" 在 branch_ids 内
   → 注入 row_filters: ["dim_customer.branch_id IN ('BJ003')"]

3. recall_column → Qdrant 召回字段 trade_amount, trade_volume, trade_time...
   (字段权限过滤：cert_no 不可见，不在召回结果中出现)

4. recall_value → ES 召回 "卖出", "大额"
   (无禁查实体，正常召回)

5. recall_metric → Qdrant 召回指标 "大额交易笔数"
   (S1 场景允许该指标，保留)

6. permission_filter → 裁剪 table_infos:
   dim_customer 中去掉 cert_no, cert_type 字段
   → prompt 上下文中这些字段不可见，LLM 无法生成引用

7. generate_sql → prompt 包含权限约束:
   AND dim_customer.branch_id IN ('BJ003')

   生成:
   SELECT c.customer_name, s.security_name, t.trade_time,
          t.trade_price, t.trade_volume, t.trade_amount
   FROM fact_trade t
   JOIN dim_account a ON t.account_id = a.account_id
   JOIN dim_customer c ON a.customer_id = c.customer_id
   JOIN dim_security s ON t.security_id = s.security_id
   WHERE t.trade_type = '卖出'
     AND t.trade_amount > 5000000
     AND t.trade_time >= DATE_SUB(NOW(), INTERVAL 7 DAY)
     AND c.branch_id IN ('BJ003')          ← 权限注入
   ORDER BY t.trade_amount DESC

8. validate_sql
   ✓ EXPLAIN 通过
   ✓ 权限合规校验通过（未引用 forbidden 列）

9. run_sql
   → 执行查询 → 返回 17 行
   → cert_no 返回时强制置为 "****"
   → 写入审计日志 sys_query_audit
```

---

## 六、项目文件结构

```
shop-agent/
├── app/
│   ├── agent/
│   │   ├── nodes/
│   │   │   ├── extract_keywords.py          # 关键词抽取
│   │   │   ├── scene_authorize.py           # [新增] 场景识别与鉴权
│   │   │   ├── recall_column.py             # 字段召回（改造：字段可见性裁剪）
│   │   │   ├── recall_value.py              # 取值召回
│   │   │   ├── recall_metric.py             # 指标召回（改造：场景过滤）
│   │   │   ├── recall_entity.py             # [新增] 实体/名单匹配
│   │   │   ├── merge_retrieved_info.py      # 合并召回
│   │   │   ├── permission_filter.py         # [新增] 权限裁剪
│   │   │   ├── filter_table.py              # 表过滤
│   │   │   ├── filter_metric.py             # 指标过滤
│   │   │   ├── generate_sql.py              # SQL生成（改造：prompt嵌入权限约束）
│   │   │   ├── validate_sql.py              # SQL校验（改造：权限合规校验）
│   │   │   ├── correct_sql.py               # SQL修正
│   │   │   └── run_sql.py                   # SQL执行（改造：脱敏+审计）
│   │   ├── graph.py                         # 图编排（新增节点注册）
│   │   ├── state.py                         # 状态定义（新增权限字段）
│   │   └── context.py                       # 上下文（新增 PermissionContext）
│   ├── security/
│   │   ├── __init__.py
│   │   ├── permission_context.py            # PermissionContext 数据类
│   │   ├── permission_resolver.py           # 权限解析服务（查表拼装）
│   │   └── middleware.py                    # FastAPI 权限中间件
│   ├── repositories/
│   │   ├── mysql/
│   │   │   ├── meta/
│   │   │   │   ├── meta_mysql_repository.py  # 元数据仓储（原有）
│   │   │   │   └── permission_repository.py  # [新增] 权限表查询
│   │   │   └── dw/
│   │   │       └── dw_mysql_repository.py    # 数仓仓储（原有）
│   │   ├── qdrant/
│   │   │   ├── column_qdrant_repository.py
│   │   │   ├── metric_qdrant_repository.py
│   │   │   └── entity_qdrant_repository.py   # [新增] 实体向量检索
│   │   └── es/
│   │       ├── value_es_repository.py
│   │       └── entity_es_repository.py       # [新增] 实体全文检索
│   ├── services/
│   │   ├── query_service.py                  # 查询服务（注入权限上下文）
│   │   └── permission_service.py             # [新增] 权限解析服务
│   └── api/
│       ├── routers/
│       │   └── query_router.py               # 查询路由
│       └── dependencies.py                   # 依赖注入（新增权限相关）
└── prompts/
    ├── generate_sql.prompt                   # [改造] 加入权限约束模板
    ├── scene_identify.prompt                 # [新增] 场景识别
    └── entity_extract.prompt                 # [新增] 实体抽取
```

---

## 七、安全性设计

| 关卡 | 位置 | 策略 |
|------|------|------|
| 身份认证 | FastAPI Middleware | JWT 解析 + 权限表查询 → PermissionContext |
| 场景鉴权 | scene_authorize 节点 | LLM 识别场景 → 对照白名单 → 不通过直接抛 PermissionError |
| 实体鉴权 | scene_authorize 节点 | 提取查询中的实体 → 校验是否在数据范围内 |
| 字段可见性 | recall_column / permission_filter | 列级权限裁剪，无权限字段在 prompt 中不可见 |
| 行级注入 | generate_sql prompt | row_filters 作为强制性 WHERE 条件嵌入 |
| SQL 合规校验 | validate_sql 节点 | 正则+AST 检查 SQL 是否引用了 forbidden 表/字段 |
| 结果脱敏 | run_sql 节点 | 遍历返回字段 → 匹配脱敏规则 → 打码处理 |
| 审计追踪 | run_sql 节点 | 全量记录 query/SQL/permission_ctx/result_rows |
| 异常检测 | 后台定时任务 | 分析审计日志 → 高频查询/大结果集/非工作时间查询标记异常 |
