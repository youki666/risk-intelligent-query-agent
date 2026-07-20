import os
from dataclasses import dataclass
from pathlib import Path

from omegaconf import OmegaConf


@dataclass
class ColumnConfig:
    name: str
    type: str
    role: str
    examples: list
    description: str
    alias: list[str]


@dataclass
class TableConfig:
    name: str
    role: str
    description: str
    columns: list[ColumnConfig]


@dataclass
class MetricConfig:
    name: str
    description: str
    relevant_columns: list[str]
    alias: list[str]


@dataclass
class MetaConfig:
    tables: list[TableConfig]
    metrics: list[MetricConfig]


_config_name = os.getenv("META_CONFIG", "meta_config.yaml")
config_file = Path(__file__).parents[2] / 'conf' / _config_name
context = OmegaConf.load(config_file)
schema = OmegaConf.structured(MetaConfig)
meta_config: MetaConfig = OmegaConf.to_object(OmegaConf.merge(schema, context))
