"""
Shipment models using Pydantic for Couchbase compatibility.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum
from uuid import UUID


class Status(str, Enum):
    """Shipment status enum."""
    in_transit = "in_transit"
    customs = "customs"
    delivered = "delivered"
    delayed = "delayed"


class CustomsStatus(str, Enum):
    """Customs status enum."""
    pending = "pending"
    cleared = "cleared"
    hold = "hold"


class SupplierInfo(BaseModel):
    """Supplier information model."""
    name: str
    location: str
    contact: str


class DestinationInfo(BaseModel):
    """Destination information model."""
    country: str
    city: str
    address: str


class TimelineEvent(BaseModel):
    """Timeline event model."""
    stage: str
    timestamp: datetime
    location: str


class Shipment(BaseModel):
    """Shipment model with tracking and status information."""
    id: Optional[UUID] = None
    tracking_number: str
    supplier: SupplierInfo
    destination: DestinationInfo
    status: Status
    customs_status: CustomsStatus
    current_location: str
    timeline: List[TimelineEvent] = Field(default_factory=list)
    has_issues: bool = False
    created_at: Optional[datetime] = None
    estimated_delivery: Optional[datetime] = None
