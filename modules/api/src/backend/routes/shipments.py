"""
Shipment routes for the API.
"""

import asyncio
import json
from typing import Optional, List
from uuid import UUID
from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel
from datetime import datetime
from sse_starlette.sse import EventSourceResponse

from ..models.shipment import Shipment, Status, CustomsStatus, SupplierInfo, DestinationInfo
from ..db.couchbase import ShipmentRepository, EventRepository
from ..utils.log import get_logger
from ..utils.sse import get_sse_manager

logger = get_logger(__name__)
router = APIRouter(prefix="/shipments", tags=["shipments"])


# Request/Response Models
class CreateShipmentRequest(BaseModel):
    tracking_number: str
    supplier: SupplierInfo
    destination: DestinationInfo
    current_location: str
    estimated_delivery: Optional[datetime] = None


class ShipmentResponse(BaseModel):
    id: UUID
    tracking_number: str
    supplier: SupplierInfo
    destination: DestinationInfo
    status: Status
    customs_status: CustomsStatus
    current_location: str
    timeline: List[dict]
    has_issues: bool
    created_at: datetime
    estimated_delivery: Optional[datetime] = None


class ShipmentsListResponse(BaseModel):
    shipments: List[ShipmentResponse]
    total: int


@router.post("/demo", response_model=ShipmentResponse, status_code=201)
async def create_demo_shipment(request: Request):
    """
    Create a demo shipment with predefined values for testing.
    """
    import random
    from datetime import timedelta
    
    # Generate random demo data
    demo_tracking_number = f"DEMO-{random.randint(10000, 99999)}"
    
    demo_shipment_request = CreateShipmentRequest(
        tracking_number=demo_tracking_number,
        supplier=SupplierInfo(
            name="Acme Corp",
            location="Shanghai, China",
            contact="supplier@acmecorp.com"
        ),
        destination=DestinationInfo(
            country="USA",
            city="New York",
            address="123 Main St, New York, NY 10001"
        ),
        current_location="Shanghai Port",
        estimated_delivery=datetime.utcnow() + timedelta(days=14)
    )
    
    # Use the regular create shipment logic
    return await create_shipment(request, demo_shipment_request)


@router.post("/demo-with-issue", response_model=ShipmentResponse, status_code=201)
async def create_demo_shipment_with_issue(request: Request):
    """
    Create a demo shipment that will GUARANTEED encounter a customs issue for testing.
    This shipment will pause the workflow and wait for human approval.
    """
    import random
    import os
    from datetime import timedelta
    
    # Temporarily force issues to occur (save old value)
    old_probability = os.getenv("ISSUE_INJECTION_PROBABILITY", "0.5")
    
    # Set to 100% probability for this shipment
    os.environ["ISSUE_INJECTION_PROBABILITY"] = "1.0"
    
    try:
        # Generate random demo data
        demo_tracking_number = f"ISSUE-{random.randint(10000, 99999)}"
        
        demo_shipment_request = CreateShipmentRequest(
            tracking_number=demo_tracking_number,
            supplier=SupplierInfo(
                name="ProblematicSupplier Inc",
                location="Shenzhen, China",
                contact="issues@problematic.com"
            ),
            destination=DestinationInfo(
                country="Sweden",
                city="Stockholm",
                address="Kungsgatan 1, Stockholm 111 43"
            ),
            current_location="Shenzhen, China",
            estimated_delivery=datetime.utcnow() + timedelta(days=10)
        )
        
        logger.info(f"Creating demo shipment with GUARANTEED customs issue: {demo_tracking_number}")
        
        # Use the regular create shipment logic
        result = await create_shipment(request, demo_shipment_request)
        
        return result
        
    finally:
        # Restore the original probability
        os.environ["ISSUE_INJECTION_PROBABILITY"] = old_probability


@router.post("", response_model=ShipmentResponse, status_code=201)
async def create_shipment(request: Request, shipment_request: CreateShipmentRequest):
    """
    Create a new shipment and trigger Temporal workflow.
    """
    try:
        # Create shipment in Couchbase
        repo = ShipmentRepository()
        
        shipment = Shipment(
            tracking_number=shipment_request.tracking_number,
            supplier=shipment_request.supplier,
            destination=shipment_request.destination,
            status=Status.in_transit,
            customs_status=CustomsStatus.pending,
            current_location=shipment_request.current_location,
            timeline=[],
            has_issues=False,
            estimated_delivery=shipment_request.estimated_delivery,
        )
        
        created_shipment = repo.create_shipment(shipment)
        
        # Start Temporal workflow if available
        if hasattr(request.app.state, 'temporal_client'):
            try:
                temporal_client = request.app.state.temporal_client
                workflow_id = f"shipment-{created_shipment.id}"
                
                # Import workflow here to avoid circular imports
                from ..workflows.shipment_tracking import ShipmentTrackingWorkflow
                
                await temporal_client.start_workflow(
                    ShipmentTrackingWorkflow.run,
                    args=[str(created_shipment.id)],
                    id=workflow_id,
                    task_queue=temporal_client._config.task_queue,
                )
                
                logger.info(f"Started Temporal workflow for shipment: {workflow_id}")
            except Exception as e:
                logger.error(f"Failed to start Temporal workflow: {e}")
                # Continue anyway - shipment is created
        else:
            logger.warning("Temporal client not configured - shipment created but workflow not started")
        
        return ShipmentResponse(
            id=created_shipment.id,
            tracking_number=created_shipment.tracking_number,
            supplier=created_shipment.supplier,
            destination=created_shipment.destination,
            status=created_shipment.status,
            customs_status=created_shipment.customs_status,
            current_location=created_shipment.current_location,
            timeline=created_shipment.timeline,
            has_issues=created_shipment.has_issues,
            created_at=created_shipment.created_at,
            estimated_delivery=created_shipment.estimated_delivery,
        )
        
    except Exception as e:
        logger.error(f"Failed to create shipment: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create shipment: {str(e)}")


@router.get("", response_model=ShipmentsListResponse)
async def list_shipments(
    status: Optional[Status] = Query(None, description="Filter by shipment status"),
    customs_status: Optional[CustomsStatus] = Query(None, description="Filter by customs status"),
    has_issues: Optional[bool] = Query(None, description="Filter by issues flag"),
    tracking_number: Optional[str] = Query(None, description="Filter by tracking number"),
):
    """
    List all shipments with optional filtering.
    """
    try:
        repo = ShipmentRepository()
        
        # Build filters
        filters = {}
        if status:
            filters['status'] = status
        if customs_status:
            filters['customs_status'] = customs_status
        if has_issues is not None:
            filters['has_issues'] = has_issues
        if tracking_number:
            filters['tracking_number'] = tracking_number
        
        shipments = repo.list_shipments(filters=filters if filters else None)
        
        shipment_responses = [
            ShipmentResponse(
                id=s.id,
                tracking_number=s.tracking_number,
                supplier=s.supplier,
                destination=s.destination,
                status=s.status,
                customs_status=s.customs_status,
                current_location=s.current_location,
                timeline=[event.model_dump() if hasattr(event, 'model_dump') else event for event in s.timeline],
                has_issues=s.has_issues,
                created_at=s.created_at,
                estimated_delivery=s.estimated_delivery,
            )
            for s in shipments
        ]
        
        return ShipmentsListResponse(
            shipments=shipment_responses,
            total=len(shipment_responses),
        )
        
    except Exception as e:
        logger.error(f"Failed to list shipments: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to list shipments: {str(e)}")


@router.get("/{shipment_id}", response_model=ShipmentResponse)
async def get_shipment(shipment_id: UUID):
    """
    Get shipment details by ID.
    """
    try:
        repo = ShipmentRepository()
        shipment = repo.get_shipment(str(shipment_id))
        
        if not shipment:
            raise HTTPException(status_code=404, detail="Shipment not found")
        
        return ShipmentResponse(
            id=shipment.id,
            tracking_number=shipment.tracking_number,
            supplier=shipment.supplier,
            destination=shipment.destination,
            status=shipment.status,
            customs_status=shipment.customs_status,
            current_location=shipment.current_location,
            timeline=[event.model_dump() if hasattr(event, 'model_dump') else event for event in shipment.timeline],
            has_issues=shipment.has_issues,
            created_at=shipment.created_at,
            estimated_delivery=shipment.estimated_delivery,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get shipment {shipment_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to get shipment: {str(e)}")


@router.get("/{shipment_id}/events")
async def get_shipment_events_sse(shipment_id: UUID):
    """
    Server-Sent Events (SSE) endpoint for real-time shipment updates.
    
    This endpoint streams events as they occur for a specific shipment.
    The client should connect using EventSource in JavaScript:
    
    ```javascript
    const eventSource = new EventSource('/shipments/{shipment_id}/events');
    
    eventSource.addEventListener('shipment', (event) => {
        const data = JSON.parse(event.data);
        console.log('Initial shipment data:', data);
    });
    
    eventSource.addEventListener('update', (event) => {
        const data = JSON.parse(event.data);
        console.log('Event update:', data);
    });
    
    eventSource.addEventListener('status_change', (event) => {
        const data = JSON.parse(event.data);
        console.log('Status changed:', data);
    });
    
    eventSource.onerror = (error) => {
        console.error('SSE Error:', error);
        eventSource.close();
    };
    ```
    """
    # Check if shipment exists
    shipment_repo = ShipmentRepository()
    shipment = shipment_repo.get_shipment(str(shipment_id))
    
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    
    # Get SSE manager
    sse_manager = get_sse_manager()
    
    async def event_generator():
        """Generate SSE events for the shipment using the SSE manager."""
        # Register this connection with the SSE manager
        queue = await sse_manager.connect(str(shipment_id))
        
        try:
            # Send initial shipment state
            initial_data = {
                "id": str(shipment.id),
                "tracking_number": shipment.tracking_number,
                "status": shipment.status,
                "customs_status": shipment.customs_status,
                "current_location": shipment.current_location,
                "has_issues": shipment.has_issues,
                "timeline": [event.model_dump() if hasattr(event, 'model_dump') else event for event in shipment.timeline],
                "estimated_delivery": shipment.estimated_delivery.isoformat() if shipment.estimated_delivery else None,
            }
            yield {
                "event": "shipment",
                "data": json.dumps(initial_data)
            }
            
            # Send historical events
            event_repo = EventRepository()
            events = event_repo.get_events_by_shipment(str(shipment_id))
            
            for event in reversed(events[-10:]):  # Send last 10 events
                event_data = {
                    "id": str(event.id),
                    "shipment_id": str(event.shipment_id),
                    "event_type": event.event_type,
                    "description": event.description,
                    "timestamp": event.timestamp.isoformat(),
                    "metadata": event.event_metadata,
                }
                yield {
                    "event": "update",
                    "data": json.dumps(event_data)
                }
            
            # Keep connection alive and listen for new events from the queue
            while True:
                try:
                    # Wait for new events from the queue (with timeout for keepalive)
                    message = await asyncio.wait_for(queue.get(), timeout=30.0)
                    
                    # Send the event to the client
                    yield {
                        "event": message["event"],
                        "data": json.dumps(message["data"])
                    }
                    
                except asyncio.TimeoutError:
                    # Send keepalive comment to keep connection alive
                    yield {
                        "comment": "keepalive"
                    }
                    
        except asyncio.CancelledError:
            logger.info(f"SSE connection cancelled for shipment {shipment_id}")
            raise
        except Exception as e:
            logger.error(f"Error in SSE stream for shipment {shipment_id}: {e}")
            yield {
                "event": "error",
                "data": json.dumps({"error": "Internal error"})
            }
        finally:
            # Disconnect from SSE manager
            await sse_manager.disconnect(str(shipment_id), queue)
            logger.info(f"Client disconnected from shipment {shipment_id}")
    
    return EventSourceResponse(event_generator())
