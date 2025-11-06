"""
Issue models using Pydantic for Couchbase compatibility.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum
from uuid import UUID


class IssueType(str, Enum):
    """Issue type enum."""
    customs_hold = "customs_hold"
    shipment_delay = "shipment_delay"
    documentation_issue = "documentation_issue"


class IssueStatus(str, Enum):
    """Issue status enum."""
    pending = "pending"
    resolved = "resolved"
    escalated = "escalated"
    auto_resolved = "auto_resolved"


class ResolutionOption(BaseModel):
    """Resolution option model."""
    id: str
    title: str
    description: str
    cost: Optional[float] = None
    estimated_time: Optional[str] = None


class Issue(BaseModel):
    """Issue model for tracking shipment problems and resolutions."""
    id: Optional[UUID] = None
    shipment_id: UUID
    type: IssueType
    description: str
    status: IssueStatus
    resolution_options: List[ResolutionOption] = Field(default_factory=list)
    selected_option: Optional[str] = None
    created_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
