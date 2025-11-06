"""
Models package for the API backend.

This package contains all SQLModel and Pydantic models used throughout the application.
"""

# Import all models to make them available at package level
from .shipment import (
    Shipment,
    SupplierInfo,
    DestinationInfo,
    TimelineEvent,
    Status,
    CustomsStatus,
)
from .issue import (
    Issue,
    ResolutionOption,
    IssueType,
    IssueStatus,
)
from .event import Event

__all__ = [
    # Shipment models
    "Shipment",
    "SupplierInfo",
    "DestinationInfo",
    "TimelineEvent",
    "Status",
    "CustomsStatus",
    # Issue models
    "Issue",
    "ResolutionOption",
    "IssueType",
    "IssueStatus",
    # Event models
    "Event",
]
