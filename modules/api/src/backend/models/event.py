"""
Event models using Pydantic for Couchbase compatibility.
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime
from uuid import UUID


class Event(BaseModel):
    """Event model for tracking shipment-related events."""
    id: Optional[UUID] = None
    shipment_id: UUID
    event_type: str
    description: str
    timestamp: Optional[datetime] = None
    event_metadata: Optional[Dict[str, Any]] = None
