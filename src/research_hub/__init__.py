"""Research Hub: Unified multi-source ingestion, clean raw storage, and curated research output."""

from research_hub.curated.sdk import ResearchHub
from research_hub.raw_store.store import RawStore

__version__ = "0.1.0"
__all__ = ["RawStore", "ResearchHub", "__version__"]
