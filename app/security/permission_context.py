from dataclasses import dataclass, field


@dataclass
class PermissionContext:
    """一次查询请求携带的权限上下文，注入到 DataAgentContext 中"""

    user_id: str
    user_name: str
    roles: list[str] = field(default_factory=list)

    # 行级权限：查询时自动注入的 WHERE 子句
    branch_ids: list[str] = field(default_factory=list)
    account_groups: list[str] = field(default_factory=list)
    excluded_securities: list[str] = field(default_factory=list)

    # 场景权限
    allowed_scenes: list[str] = field(default_factory=list)
    max_date_range_days: int = 365

    # 字段权限
    masked_columns: dict[str, list[str]] = field(default_factory=dict)

    # 操作权限
    can_execute: bool = True
    can_export: bool = False

    @property
    def row_filters(self) -> list[str]:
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

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "roles": self.roles,
            "branch_ids": self.branch_ids,
            "account_groups": self.account_groups,
            "allowed_scenes": self.allowed_scenes,
            "max_date_range_days": self.max_date_range_days,
        }
