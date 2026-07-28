SET NAMES utf8mb4;
CREATE DATABASE meta DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
GRANT ALL PRIVILEGES ON meta.* TO 'didilili'@'%';

USE meta;

DROP TABLE IF EXISTS table_info;
CREATE TABLE table_info
(
    id          VARCHAR(64) PRIMARY KEY COMMENT '表编号',
    name        VARCHAR(128) COMMENT '表名称',
    role        VARCHAR(32) COMMENT '表类型(fact/dim)',
    description TEXT COMMENT '表描述'
);



DROP TABLE IF EXISTS column_info;
CREATE TABLE column_info
(
    id          VARCHAR(64) PRIMARY KEY COMMENT '列编号',
    name        VARCHAR(128) COMMENT '列名称',
    type        VARCHAR(64) COMMENT '数据类型',
    role        VARCHAR(32) COMMENT '列类型(primary_key,foreign_key,measure,dimension)',
    examples    JSON COMMENT '数据示例',
    description TEXT COMMENT '列描述',
    alias       JSON COMMENT '列别名',
    table_id    VARCHAR(64) COMMENT '所属表编号'
);

DROP TABLE IF EXISTS metric_info;
CREATE TABLE metric_info
(
    id               VARCHAR(64) PRIMARY KEY COMMENT '指标编码',
    name             VARCHAR(128) COMMENT '指标名称',
    description      TEXT COMMENT '指标描述',
    relevant_columns JSON COMMENT '关联的列',
    alias            JSON COMMENT '指标别名'
);


DROP TABLE IF EXISTS column_metric;
CREATE TABLE column_metric
(
    column_id VARCHAR(64) COMMENT '列编号',
    metric_id VARCHAR(64) COMMENT '指标编号',
    PRIMARY KEY (column_id, metric_id)
);


-- ========== 用户认证表 ==========

DROP TABLE IF EXISTS sys_user;
CREATE TABLE sys_user
(
    user_id       VARCHAR(64)  PRIMARY KEY,
    username      VARCHAR(128) NOT NULL UNIQUE COMMENT '登录用户名',
    password_hash VARCHAR(256) NOT NULL COMMENT 'bcrypt 密码哈希',
    display_name  VARCHAR(128) NOT NULL COMMENT '显示名称',
    is_active     TINYINT      DEFAULT 1 COMMENT '是否启用',
    created_at    DATETIME     DEFAULT CURRENT_TIMESTAMP,
    updated_at    DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- 初始化测试用户（密码均为 risk123）
INSERT INTO sys_user (user_id, username, password_hash, display_name) VALUES
('zhangsan', 'zhangsan', '$2b$12$9LvUk0o.nYycO4J579LkbOtqw1931.LDxbdTZ0lNfk9HUTPMzIeU2', '张三'),
('lisi', 'lisi', '$2b$12$9LvUk0o.nYycO4J579LkbOtqw1931.LDxbdTZ0lNfk9HUTPMzIeU2', '李四'),
('wangwu', 'wangwu', '$2b$12$9LvUk0o.nYycO4J579LkbOtqw1931.LDxbdTZ0lNfk9HUTPMzIeU2', '王五');

-- ========== 风控权限体系表 ==========

DROP TABLE IF EXISTS sys_role;
CREATE TABLE sys_role
(
    role_id     VARCHAR(20) PRIMARY KEY,
    role_name   VARCHAR(50)  NOT NULL COMMENT '角色名称',
    role_level  INT          NOT NULL COMMENT '角色层级，越小权限越高',
    description VARCHAR(200)
);

DROP TABLE IF EXISTS sys_user_role;
CREATE TABLE sys_user_role
(
    user_id VARCHAR(20) NOT NULL,
    role_id VARCHAR(20) NOT NULL,
    PRIMARY KEY (user_id, role_id)
);

DROP TABLE IF EXISTS sys_data_scope;
CREATE TABLE sys_data_scope
(
    scope_id       VARCHAR(30) PRIMARY KEY,
    role_id        VARCHAR(20)  NOT NULL,
    scope_type     VARCHAR(20)  NOT NULL COMMENT '机构/账户组/证券/行业',
    scope_value    VARCHAR(100) NOT NULL COMMENT '权限值',
    scope_operator VARCHAR(5)   DEFAULT 'IN' COMMENT 'IN/NOT_IN/EQ',
    is_exclude     TINYINT      DEFAULT 0 COMMENT '0-白名单/1-黑名单',
    INDEX idx_role (role_id)
);

DROP TABLE IF EXISTS sys_scene_permission;
CREATE TABLE sys_scene_permission
(
    scene_id       VARCHAR(30) PRIMARY KEY,
    scene_code     VARCHAR(50)  NOT NULL COMMENT '场景编码 S1-S7',
    role_id        VARCHAR(20)  NOT NULL,
    is_allowed     TINYINT      DEFAULT 1 COMMENT '1-允许/0-禁止',
    max_date_range INT          DEFAULT 365 COMMENT '最大查询天数',
    UNIQUE KEY uk_role_scene (role_id, scene_code)
);

DROP TABLE IF EXISTS sys_column_permission;
CREATE TABLE sys_column_permission
(
    col_perm_id VARCHAR(30)  PRIMARY KEY,
    role_id     VARCHAR(20)  NOT NULL,
    table_name  VARCHAR(100) NOT NULL,
    column_name VARCHAR(100) NOT NULL COMMENT '字段名，*表示整表',
    is_visible  TINYINT      DEFAULT 1 COMMENT '是否可见',
    is_masked   TINYINT      DEFAULT 0 COMMENT '是否需要脱敏',
    mask_rule   VARCHAR(50)  COMMENT '脱敏规则：last4/encrypt/hash',
    UNIQUE KEY uk_role_col (role_id, table_name, column_name)
);

DROP TABLE IF EXISTS sys_query_audit;
CREATE TABLE sys_query_audit
(
    audit_id       VARCHAR(36)  PRIMARY KEY,
    user_id        VARCHAR(20)  NOT NULL,
    role_id        VARCHAR(20),
    query_text     TEXT         NOT NULL COMMENT '用户原始问题',
    scene_code     VARCHAR(50)  COMMENT '识别到的场景编码',
    generated_sql  TEXT         COMMENT '最终执行的SQL',
    permission_ctx JSON         COMMENT '本次查询的权限上下文快照',
    execution_time INT          COMMENT '执行耗时(ms)',
    result_rows    INT          COMMENT '返回行数',
    is_abnormal    TINYINT      DEFAULT 0 COMMENT '是否标记为异常查询',
    query_time     DATETIME     DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_time (user_id, query_time)
);

-- ========== 会话管理表 ==========

DROP TABLE IF EXISTS sys_session;
CREATE TABLE sys_session
(
    session_id VARCHAR(36)  PRIMARY KEY,
    user_id    VARCHAR(20)  NOT NULL,
    title      VARCHAR(200) DEFAULT '',
    created_at DATETIME     DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME     DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user (user_id)
);

DROP TABLE IF EXISTS sys_session_message;
CREATE TABLE sys_session_message
(
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    session_id     VARCHAR(36) NOT NULL,
    role           VARCHAR(20) NOT NULL COMMENT 'user/assistant',
    content        TEXT        NOT NULL,
    `sql`            TEXT        COMMENT '生成的SQL',
    result_summary VARCHAR(500) COMMENT '结果摘要',
    created_at     DATETIME    DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_session (session_id),
    FOREIGN KEY (session_id) REFERENCES sys_session(session_id) ON DELETE CASCADE
);


-- 初始化测试角色和权限数据
INSERT INTO sys_role (role_id, role_name, role_level, description) VALUES
('R001', '风控总监', 1, '全公司风险敞口、制度执行情况、监管报送'),
('R002', '风控分析师', 2, '日常监控、预警处置、风险报告撰写'),
('R003', '营业部风控', 3, '本营业部客户异常行为、适当性检查、回访'),
('R004', '合规专员', 4, '反洗钱、从业人员行为、信息隔离墙'),
('R005', '审计人员', 5, '定期稽核、专项审计回溯、底稿生成'),
('R006', '投资经理', 6, '自有组合风险监控');

INSERT INTO sys_user_role (user_id, role_id) VALUES
('zhangsan', 'R003'),
('lisi', 'R001'),
('wangwu', 'R002');

INSERT INTO sys_scene_permission (scene_id, scene_code, role_id, is_allowed, max_date_range) VALUES
('S1-R001', 'S1', 'R001', 1, 1095),
('S2-R001', 'S2', 'R001', 1, 1095),
('S3-R001', 'S3', 'R001', 1, 1095),
('S4-R001', 'S4', 'R001', 1, 1095),
('S5-R001', 'S5', 'R001', 1, 1095),
('S6-R001', 'S6', 'R001', 1, 1095),
('S7-R001', 'S7', 'R001', 1, 1095),
('S1-R003', 'S1', 'R003', 1, 90),
('S3-R003', 'S3', 'R003', 1, 90),
('S4-R003', 'S4', 'R003', 1, 90);

INSERT INTO sys_data_scope (scope_id, role_id, scope_type, scope_value, scope_operator, is_exclude) VALUES
('DS-R003', 'R003', '机构', 'BJ003', 'IN', 0);

INSERT INTO sys_column_permission (col_perm_id, role_id, table_name, column_name, is_visible, is_masked, mask_rule) VALUES
('CP-R003-CERT', 'R003', 'dim_customer', 'cert_no', 0, 1, 'encrypt'),
('CP-R003-PHONE', 'R003', 'dim_customer', 'phone', 0, 1, 'last4');

