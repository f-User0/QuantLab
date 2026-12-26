"""Pillar 1: Multi-source crawlers and data acquisition infrastructure."""

from research_hub.collectors.core.base import (
    BaseConnector,
    CandidateRef,
    FetchIssue,
    HealthStatus,
    InMemoryRawStore,
    RunSummary,
)
from research_hub.collectors.core.registry import ConnectorRegistry, load_registry

__all__ = [
    "BaseConnector",
    "CandidateRef",
    "ConnectorRegistry",
    "FetchIssue",
    "HealthStatus",
    "InMemoryRawStore",
    "RunSummary",
    "load_registry",
]
