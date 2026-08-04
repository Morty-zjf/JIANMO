"""Common version and approval metadata for versioned configurations."""

from dataclasses import dataclass

from cross_border_agent.schemas.models import SchemaModel


@dataclass
class VersionedConfig(SchemaModel):
    config_version: str
    approved: bool
    demo_only: bool
