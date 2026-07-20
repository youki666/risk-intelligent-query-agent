from dataclasses import dataclass


@dataclass
class EntityInfo:
    """风控实体信息，用于黑名单/名单匹配"""
    id: str
    entity_type: str
    entity_value: str
    entity_name: str
    risk_level: str
    source: str
