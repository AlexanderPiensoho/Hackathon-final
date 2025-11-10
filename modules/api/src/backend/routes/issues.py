"""
Issue routes for the API.
"""

from typing import List
from uuid import UUID
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from datetime import datetime

from ..models.issue import Issue, IssueType, IssueStatus, ResolutionOption
from ..db.couchbase import IssueRepository, ShipmentRepository
from ..utils.log import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/issues", tags=["issues"])


# Request/Response Models
class IssueResponse(BaseModel):
    id: UUID
    shipment_id: UUID
    type: IssueType
    description: str
    status: IssueStatus
    resolution_options: List[ResolutionOption]
    selected_option: str | None
    created_at: datetime
    resolved_at: datetime | None


class IssuesListResponse(BaseModel):
    issues: List[IssueResponse]
    total: int


class ResolveIssueRequest(BaseModel):
    selected_option: str


class ResolveIssueResponse(BaseModel):
    id: UUID
    status: IssueStatus
    selected_option: str
    resolved_at: datetime
    message: str


@router.get("", response_model=IssuesListResponse)
async def list_issues():
    """
    List all issues in the system.
    """
    try:
        repo = IssueRepository()
        issues = repo.list_issues()
        
        issue_responses = [
            IssueResponse(
                id=i.id,
                shipment_id=i.shipment_id,
                type=i.type,
                description=i.description,
                status=i.status,
                resolution_options=i.resolution_options,
                selected_option=i.selected_option,
                created_at=i.created_at,
                resolved_at=i.resolved_at,
            )
            for i in issues
        ]
        
        return IssuesListResponse(
            issues=issue_responses,
            total=len(issue_responses),
        )
        
    except Exception as e:
        logger.error(f"Failed to list issues: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list issues: {str(e)}")


@router.get("/{issue_id}", response_model=IssueResponse)
async def get_issue(issue_id: UUID):
    """
    Get issue details by ID.
    """
    try:
        repo = IssueRepository()
        issue = repo.get_issue(str(issue_id))
        
        if not issue:
            raise HTTPException(status_code=404, detail="Issue not found")
        
        return IssueResponse(
            id=issue.id,
            shipment_id=issue.shipment_id,
            type=issue.type,
            description=issue.description,
            status=issue.status,
            resolution_options=issue.resolution_options,
            selected_option=issue.selected_option,
            created_at=issue.created_at,
            resolved_at=issue.resolved_at,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get issue {issue_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get issue: {str(e)}")


@router.post("/{issue_id}/resolve", response_model=ResolveIssueResponse)
async def resolve_issue(issue_id: UUID, request: Request, resolve_request: ResolveIssueRequest):
    """
    Submit a human decision for issue resolution.
    
    This endpoint allows a user to select one of the available resolution options
    for an issue. Once resolved, it will signal the Temporal workflow to continue.
    """
    try:
        repo = IssueRepository()
        
        # First, verify the issue exists and is pending
        issue = repo.get_issue(str(issue_id))
        if not issue:
            raise HTTPException(status_code=404, detail="Issue not found")
        
        if issue.status != IssueStatus.pending:
            raise HTTPException(
                status_code=400,
                detail=f"Issue is already {issue.status} and cannot be resolved again"
            )
        
        # Verify the selected option is valid
        valid_options = [opt.id for opt in issue.resolution_options]
        if resolve_request.selected_option not in valid_options:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid resolution option. Must be one of: {', '.join(valid_options)}"
            )
        
        # Resolve the issue
        resolved_issue = repo.resolve_issue(str(issue_id), resolve_request.selected_option)
        
        # Signal the issue resolution workflow if available
        if hasattr(request.app.state, 'temporal_client'):
            try:
                temporal_client = request.app.state.temporal_client
                resolution_workflow_id = f"issue-resolution-{issue_id}"
                
                # Get issue resolution workflow handle and send decision
                handle = temporal_client.get_workflow_handle(resolution_workflow_id)
                await handle.signal(
                    "submit_resolution",
                    resolve_request.selected_option,  # option_id as positional argument
                    None  # notes as positional argument
                )
                
                logger.info(
                    f"Sent resolution decision to issue resolution workflow "
                    f"{resolution_workflow_id} for issue {issue_id}"
                )
            except Exception as e:
                logger.error(f"Failed to signal issue resolution workflow: {e}")
                # Continue anyway - issue is resolved in DB
                
                # Fallback: try to signal shipment workflow directly
                try:
                    shipment_workflow_id = f"shipment-{issue.shipment_id}"
                    shipment_handle = temporal_client.get_workflow_handle(shipment_workflow_id)
                    await shipment_handle.signal("resume_workflow", True)  # issue_resolved as positional argument
                    logger.info(f"Sent fallback resume signal to shipment workflow {shipment_workflow_id}")
                except Exception as e2:
                    logger.error(f"Failed to signal shipment workflow as fallback: {e2}")
        else:
            logger.warning("Temporal client not configured - issue resolved but workflow not signaled")
        
        # Update shipment's has_issues flag if all issues are resolved
        try:
            shipment_repo = ShipmentRepository()
            all_issues = repo.list_issues()
            shipment_issues = [i for i in all_issues if i.shipment_id == issue.shipment_id]
            pending_issues = [i for i in shipment_issues if i.status == IssueStatus.pending]
            
            if not pending_issues:
                # No more pending issues, update shipment
                shipment_repo.update_shipment(
                    str(issue.shipment_id),
                    {"has_issues": False}
                )
                logger.info(f"Cleared has_issues flag for shipment {issue.shipment_id}")
        except Exception as e:
            logger.error(f"Failed to update shipment has_issues flag: {e}")
            # Don't raise - resolution was successful
        
        return ResolveIssueResponse(
            id=resolved_issue.id,
            status=resolved_issue.status,
            selected_option=resolved_issue.selected_option,
            resolved_at=resolved_issue.resolved_at,
            message=f"Issue resolved with option: {resolve_request.selected_option}",
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resolve issue {issue_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to resolve issue: {str(e)}")
