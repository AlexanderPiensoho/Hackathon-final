"""
Dashboard routes for the API.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..models.shipment import Status
from ..models.issue import IssueStatus
from ..db.couchbase import ShipmentRepository, IssueRepository
from ..utils.log import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/dashboard", tags=["dashboard"])


# Response Models
class DashboardStats(BaseModel):
    total_shipments: int
    in_transit: int
    delivered: int
    issues_count: int
    pending_issues: int
    resolved_issues: int
    customs_pending: int
    customs_cleared: int


@router.get("/stats", response_model=DashboardStats)
async def get_dashboard_stats():
    """
    Get dashboard statistics including shipment counts and issue counts.
    
    Returns:
    - total_shipments: Total number of shipments in the system
    - in_transit: Number of shipments currently in transit
    - delivered: Number of delivered shipments
    - issues_count: Total number of issues (pending + resolved)
    - pending_issues: Number of unresolved issues
    - resolved_issues: Number of resolved issues
    - customs_pending: Number of shipments with pending customs status
    - customs_cleared: Number of shipments with cleared customs status
    """
    try:
        shipment_repo = ShipmentRepository()
        issue_repo = IssueRepository()
        
        # Get all shipments
        all_shipments = shipment_repo.list_shipments()
        
        # Calculate shipment statistics
        total_shipments = len(all_shipments)
        in_transit = len([s for s in all_shipments if s.status == Status.in_transit])
        delivered = len([s for s in all_shipments if s.status == Status.delivered])
        
        # Calculate customs statistics
        from ..models.shipment import CustomsStatus
        customs_pending = len([s for s in all_shipments if s.customs_status == CustomsStatus.pending])
        customs_cleared = len([s for s in all_shipments if s.customs_status == CustomsStatus.cleared])
        
        # Get all issues
        all_issues = issue_repo.list_issues()
        
        # Calculate issue statistics
        issues_count = len(all_issues)
        pending_issues = len([i for i in all_issues if i.status == IssueStatus.pending])
        resolved_issues = len([i for i in all_issues if i.status in [IssueStatus.resolved, IssueStatus.auto_resolved]])
        
        logger.info(f"Dashboard stats: {total_shipments} shipments, {in_transit} in transit, {pending_issues} pending issues")
        
        return DashboardStats(
            total_shipments=total_shipments,
            in_transit=in_transit,
            delivered=delivered,
            issues_count=issues_count,
            pending_issues=pending_issues,
            resolved_issues=resolved_issues,
            customs_pending=customs_pending,
            customs_cleared=customs_cleared,
        )
        
    except Exception as e:
        logger.error(f"Failed to get dashboard stats: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get dashboard stats: {str(e)}")
