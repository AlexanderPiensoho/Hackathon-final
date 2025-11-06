"""
Temporal activities for shipment workflow.
Each activity updates the shipment status, creates events, and simulates processing time.
"""

import asyncio
import random
import os
from datetime import datetime
from typing import Dict, Any
from uuid import UUID, uuid4

from temporalio import activity

from backend.db.couchbase import ShipmentRepository, EventRepository, IssueRepository
from backend.models.shipment import TimelineEvent, Status, CustomsStatus
from backend.models.event import Event
from backend.models.issue import Issue, IssueType, IssueStatus, ResolutionOption
from backend.utils.log import get_logger
from backend.utils.event_broadcaster import get_event_broadcaster

logger = get_logger(__name__)

# Fast-forward mode for demo - reduces wait times by 90%
FAST_FORWARD_MODE = os.getenv("FAST_FORWARD_MODE", "false").lower() == "true"
FAST_FORWARD_MULTIPLIER = 0.1 if FAST_FORWARD_MODE else 1.0

# Issue injection probability (0.5 = 50% chance)
ISSUE_INJECTION_PROBABILITY = float(os.getenv("ISSUE_INJECTION_PROBABILITY", "0.5"))

def get_sleep_time(base_seconds: int) -> int:
    """Calculate sleep time based on fast-forward mode."""
    return int(base_seconds * FAST_FORWARD_MULTIPLIER)


@activity.defn(name="pickup_from_supplier")
async def pickup_from_supplier(shipment_id: str) -> Dict[str, Any]:
    """
    Pick up shipment from supplier.
    
    Args:
        shipment_id: The shipment ID
        
    Returns:
        Status information including location and timestamp
    """
    logger.info(f"Starting pickup_from_supplier activity for shipment: {shipment_id}")
    
    shipment_repo = ShipmentRepository()
    event_repo = EventRepository()
    
    try:
        # Simulate processing time
        await asyncio.sleep(get_sleep_time(10))
        
        # Get the shipment
        shipment = shipment_repo.get_shipment(shipment_id)
        if not shipment:
            raise ValueError(f"Shipment {shipment_id} not found")
        
        # Update shipment location and status
        current_location = f"{shipment.supplier.location}, China"
        timeline_entry = TimelineEvent(
            stage="Picked up from supplier",
            timestamp=datetime.utcnow(),
            location=current_location
        )
        
        # Ensure all timeline entries are properly serialized as dicts
        existing_timeline = [
            entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
            for entry in shipment.timeline
        ]
        
        # Update the shipment
        updates = {
            "current_location": current_location,
            "status": Status.in_transit.value,
            "timeline": existing_timeline + [timeline_entry.model_dump(mode='json')]
        }
        shipment_repo.update_shipment(shipment_id, updates)
        
        # Create event in Couchbase
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="pickup",
            description=f"Shipment picked up from supplier at {shipment.supplier.location}",
            event_metadata={
                "location": current_location,
                "supplier": shipment.supplier.name
            }
        )
        event_repo.create_event(event)
        
        logger.info(f"Completed pickup_from_supplier for shipment: {shipment_id}")
        
        return {
            "status": "success",
            "stage": "pickup_from_supplier",
            "location": current_location,
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Shipment picked up from supplier"
        }
        
    except Exception as e:
        logger.error(f"Error in pickup_from_supplier for shipment {shipment_id}: {e}")
        raise


@activity.defn(name="transit_to_port")
async def transit_to_port(shipment_id: str) -> Dict[str, Any]:
    """
    Transit shipment to port.
    
    Args:
        shipment_id: The shipment ID
        
    Returns:
        Status information including location and timestamp
    """
    logger.info(f"Starting transit_to_port activity for shipment: {shipment_id}")
    
    shipment_repo = ShipmentRepository()
    event_repo = EventRepository()
    
    try:
        # Simulate processing time
        await asyncio.sleep(get_sleep_time(20))
        
        # Get the shipment
        shipment = shipment_repo.get_shipment(shipment_id)
        if not shipment:
            raise ValueError(f"Shipment {shipment_id} not found")
        
        # Update shipment location
        current_location = "Shanghai Port, China"
        timeline_entry = TimelineEvent(
            stage="Arrived at port",
            timestamp=datetime.utcnow(),
            location=current_location
        )
        
        # Ensure all timeline entries are properly serialized as dicts
        existing_timeline = [
            entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
            for entry in shipment.timeline
        ]
        
        # Update the shipment
        updates = {
            "current_location": current_location,
            "timeline": existing_timeline + [timeline_entry.model_dump(mode='json')]
        }
        shipment_repo.update_shipment(shipment_id, updates)
        
        # Create event in Couchbase
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="transit",
            description="Shipment arrived at Shanghai Port for loading",
            event_metadata={
                "location": current_location,
                "destination": "Sweden"
            }
        )
        event_repo.create_event(event)
        
        logger.info(f"Completed transit_to_port for shipment: {shipment_id}")
        
        return {
            "status": "success",
            "stage": "transit_to_port",
            "location": current_location,
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Shipment arrived at port"
        }
        
    except Exception as e:
        logger.error(f"Error in transit_to_port for shipment {shipment_id}: {e}")
        raise


@activity.defn(name="departure_from_china")
async def departure_from_china(shipment_id: str) -> Dict[str, Any]:
    """
    Departure from China port.
    
    Args:
        shipment_id: The shipment ID
        
    Returns:
        Status information including location and timestamp
    """
    logger.info(f"Starting departure_from_china activity for shipment: {shipment_id}")
    
    shipment_repo = ShipmentRepository()
    event_repo = EventRepository()
    
    try:
        # Simulate processing time
        await asyncio.sleep(get_sleep_time(15))
        
        # Get the shipment
        shipment = shipment_repo.get_shipment(shipment_id)
        if not shipment:
            raise ValueError(f"Shipment {shipment_id} not found")
        
        # Update shipment location
        current_location = "Departed Shanghai Port, China"
        timeline_entry = TimelineEvent(
            stage="Departed from China",
            timestamp=datetime.utcnow(),
            location=current_location
        )
        
        # Ensure all timeline entries are properly serialized as dicts
        existing_timeline = [
            entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
            for entry in shipment.timeline
        ]
        
        # Update the shipment
        updates = {
            "current_location": current_location,
            "timeline": existing_timeline + [timeline_entry.model_dump(mode='json')]
        }
        shipment_repo.update_shipment(shipment_id, updates)
        
        # Create event in Couchbase
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="departure",
            description="Shipment departed from Shanghai Port",
            event_metadata={
                "location": current_location,
                "vessel": f"VESSEL-{random.randint(1000, 9999)}"
            }
        )
        event_repo.create_event(event)
        
        logger.info(f"Completed departure_from_china for shipment: {shipment_id}")
        
        return {
            "status": "success",
            "stage": "departure_from_china",
            "location": current_location,
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Shipment departed from China"
        }
        
    except Exception as e:
        logger.error(f"Error in departure_from_china for shipment {shipment_id}: {e}")
        raise


@activity.defn(name="in_transit_to_sweden")
async def in_transit_to_sweden(shipment_id: str) -> Dict[str, Any]:
    """
    Shipment in transit to Sweden.
    
    Args:
        shipment_id: The shipment ID
        
    Returns:
        Status information including location and timestamp
    """
    logger.info(f"Starting in_transit_to_sweden activity for shipment: {shipment_id}")
    
    shipment_repo = ShipmentRepository()
    event_repo = EventRepository()
    
    try:
        # Simulate processing time
        await asyncio.sleep(get_sleep_time(30))
        
        # Get the shipment
        shipment = shipment_repo.get_shipment(shipment_id)
        if not shipment:
            raise ValueError(f"Shipment {shipment_id} not found")
        
        # Update shipment location
        current_location = "En route to Sweden (International Waters)"
        timeline_entry = TimelineEvent(
            stage="In transit to Sweden",
            timestamp=datetime.utcnow(),
            location=current_location
        )
        
        # Ensure all timeline entries are properly serialized as dicts
        existing_timeline = [
            entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
            for entry in shipment.timeline
        ]
        
        # Update the shipment
        updates = {
            "current_location": current_location,
            "timeline": existing_timeline + [timeline_entry.model_dump(mode='json')]
        }
        shipment_repo.update_shipment(shipment_id, updates)
        
        # Create event in Couchbase
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="transit",
            description="Shipment is crossing international waters en route to Sweden",
            event_metadata={
                "location": current_location,
                "progress": "50%"
            }
        )
        event_repo.create_event(event)
        
        logger.info(f"Completed in_transit_to_sweden for shipment: {shipment_id}")
        
        return {
            "status": "success",
            "stage": "in_transit_to_sweden",
            "location": current_location,
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Shipment in transit to Sweden"
        }
        
    except Exception as e:
        logger.error(f"Error in in_transit_to_sweden for shipment {shipment_id}: {e}")
        raise


@activity.defn(name="arrival_in_sweden")
async def arrival_in_sweden(shipment_id: str) -> Dict[str, Any]:
    """
    Arrival in Sweden port.
    
    Args:
        shipment_id: The shipment ID
        
    Returns:
        Status information including location and timestamp
    """
    logger.info(f"Starting arrival_in_sweden activity for shipment: {shipment_id}")
    
    shipment_repo = ShipmentRepository()
    event_repo = EventRepository()
    
    try:
        # Simulate processing time
        await asyncio.sleep(get_sleep_time(15))
        
        # Get the shipment
        shipment = shipment_repo.get_shipment(shipment_id)
        if not shipment:
            raise ValueError(f"Shipment {shipment_id} not found")
        
        # Update shipment location
        current_location = "Gothenburg Port, Sweden"
        timeline_entry = TimelineEvent(
            stage="Arrived in Sweden",
            timestamp=datetime.utcnow(),
            location=current_location
        )
        
        # Ensure all timeline entries are properly serialized as dicts
        existing_timeline = [
            entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
            for entry in shipment.timeline
        ]
        
        # Update the shipment
        updates = {
            "current_location": current_location,
            "customs_status": CustomsStatus.pending.value,
            "timeline": existing_timeline + [timeline_entry.model_dump(mode='json')]
        }
        shipment_repo.update_shipment(shipment_id, updates)
        
        # Create event in Couchbase
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="arrival",
            description="Shipment arrived at Gothenburg Port, awaiting customs processing",
            event_metadata={
                "location": current_location,
                "customs_status": "pending"
            }
        )
        event_repo.create_event(event)
        
        logger.info(f"Completed arrival_in_sweden for shipment: {shipment_id}")
        
        return {
            "status": "success",
            "stage": "arrival_in_sweden",
            "location": current_location,
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Shipment arrived in Sweden"
        }
        
    except Exception as e:
        logger.error(f"Error in arrival_in_sweden for shipment {shipment_id}: {e}")
        raise


@activity.defn(name="customs_processing")
async def customs_processing(shipment_id: str) -> Dict[str, Any]:
    """
    Process shipment through customs.
    Has a 50% chance to inject a random issue.
    
    Args:
        shipment_id: The shipment ID
        
    Returns:
        Status information including customs status and optional issue_id
    """
    logger.info(f"Starting customs_processing activity for shipment: {shipment_id}")
    
    shipment_repo = ShipmentRepository()
    event_repo = EventRepository()
    issue_repo = IssueRepository()
    
    try:
        # Simulate processing time
        await asyncio.sleep(get_sleep_time(30))
        
        # Get the shipment
        shipment = shipment_repo.get_shipment(shipment_id)
        if not shipment:
            raise ValueError(f"Shipment {shipment_id} not found")
        
        # Configurable chance to inject an issue
        has_issue = random.random() < ISSUE_INJECTION_PROBABILITY
        issue_id = None
        customs_status = CustomsStatus.cleared.value
        
        if has_issue:
            logger.info(f"Injecting customs issue for shipment: {shipment_id}")
            customs_status = CustomsStatus.hold.value
            
            # Create an issue
            issue = Issue(
                shipment_id=UUID(shipment_id),
                type=IssueType.customs_hold,
                description="Customs processing issue detected. Documentation discrepancy requires resolution.",
                status=IssueStatus.pending,
                resolution_options=[
                    ResolutionOption(
                        id="pay_extra",
                        title="Pay Extra for Faster Handling",
                        description="Pay additional fees for expedited customs processing and faster resolution",
                        cost=500.0,
                        estimated_time="24 hours"
                    ),
                    ResolutionOption(
                        id="wait_customs",
                        title="Wait for Customs to Handle",
                        description="Allow customs to process the issue through standard procedures",
                        cost=0.0,
                        estimated_time="5-7 business days"
                    ),
                    ResolutionOption(
                        id="call_customs",
                        title="Call Customs",
                        description="Contact customs authorities directly to resolve the issue",
                        cost=0.0,
                        estimated_time="1-3 business days"
                    )
                ]
            )
            created_issue = issue_repo.create_issue(issue)
            issue_id = str(created_issue.id)
            
            # Start the issue resolution workflow
            try:
                from temporalio.client import Client
                import os
                
                # Get Temporal client connection info from environment
                temporal_host = os.getenv("TEMPORAL_HOST", "localhost:7233")
                temporal_namespace = os.getenv("TEMPORAL_NAMESPACE", "default")
                temporal_task_queue = os.getenv("TEMPORAL_TASK_QUEUE", "shipment-tracking")
                
                # Connect to Temporal and start issue resolution workflow
                temp_client = await Client.connect(temporal_host, namespace=temporal_namespace)
                
                await temp_client.start_workflow(
                    "IssueResolutionWorkflow",
                    args=[issue_id, shipment_id],
                    id=f"issue-resolution-{issue_id}",
                    task_queue=temporal_task_queue,
                )
                
                logger.info(f"Started issue resolution workflow for issue {issue_id}")
                
            except Exception as e:
                logger.error(f"Failed to start issue resolution workflow: {e}")
                # Continue anyway - issue is created, workflow can be started manually
            
            # Ensure all timeline entries are properly serialized as dicts
            existing_timeline = [
                entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
                for entry in shipment.timeline
            ]
            
            # Update shipment with issue flag
            updates = {
                "customs_status": customs_status,
                "has_issues": True,
                "status": Status.delayed.value,
                "current_location": "Customs - Gothenburg Port, Sweden",
                "timeline": existing_timeline + [
                    TimelineEvent(
                        stage="Customs hold",
                        timestamp=datetime.utcnow(),
                        location="Customs - Gothenburg Port, Sweden"
                    ).model_dump(mode='json')
                ]
            }
            
            # Create event for the issue
            event = Event(
                shipment_id=UUID(shipment_id),
                event_type="customs_hold",
                description="Shipment held at customs due to documentation discrepancy",
                event_metadata={
                    "location": "Customs - Gothenburg Port, Sweden",
                    "issue_id": issue_id,
                    "issue_type": "customs_hold"
                }
            )
        else:
            # Ensure all timeline entries are properly serialized as dicts
            existing_timeline = [
                entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
                for entry in shipment.timeline
            ]
            
            # No issue - cleared customs
            updates = {
                "customs_status": customs_status,
                "current_location": "Cleared Customs - Gothenburg Port, Sweden",
                "timeline": existing_timeline + [
                    TimelineEvent(
                        stage="Customs cleared",
                        timestamp=datetime.utcnow(),
                        location="Cleared Customs - Gothenburg Port, Sweden"
                    ).model_dump(mode='json')
                ]
            }
            
            # Create event for successful customs clearance
            event = Event(
                shipment_id=UUID(shipment_id),
                event_type="customs_cleared",
                description="Shipment successfully cleared customs",
                event_metadata={
                    "location": "Cleared Customs - Gothenburg Port, Sweden",
                    "customs_status": "cleared"
                }
            )
        
        shipment_repo.update_shipment(shipment_id, updates)
        event_repo.create_event(event)
        
        logger.info(f"Completed customs_processing for shipment: {shipment_id}, has_issue: {has_issue}")
        
        result = {
            "status": "success",
            "stage": "customs_processing",
            "customs_status": customs_status,
            "has_issue": has_issue,
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Customs hold - documentation issue" if has_issue else "Customs cleared successfully"
        }
        
        if issue_id:
            result["issue_id"] = issue_id
            
        return result
        
    except Exception as e:
        logger.error(f"Error in customs_processing for shipment {shipment_id}: {e}")
        raise


@activity.defn(name="final_delivery")
async def final_delivery(shipment_id: str) -> Dict[str, Any]:
    """
    Final delivery to destination.
    
    Args:
        shipment_id: The shipment ID
        
    Returns:
        Status information including delivery confirmation
    """
    logger.info(f"Starting final_delivery activity for shipment: {shipment_id}")
    
    shipment_repo = ShipmentRepository()
    event_repo = EventRepository()
    
    try:
        # Simulate processing time
        await asyncio.sleep(get_sleep_time(20))
        
        # Get the shipment
        shipment = shipment_repo.get_shipment(shipment_id)
        if not shipment:
            raise ValueError(f"Shipment {shipment_id} not found")
        
        # Update shipment to delivered status
        destination_location = f"{shipment.destination.address}, {shipment.destination.city}, {shipment.destination.country}"
        timeline_entry = TimelineEvent(
            stage="Delivered",
            timestamp=datetime.utcnow(),
            location=destination_location
        )
        
        # Ensure all timeline entries are properly serialized as dicts
        existing_timeline = [
            entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
            for entry in shipment.timeline
        ]
        
        # Update the shipment
        updates = {
            "current_location": destination_location,
            "status": Status.delivered.value,
            "timeline": existing_timeline + [timeline_entry.model_dump(mode='json')]
        }
        shipment_repo.update_shipment(shipment_id, updates)
        
        # Create event in Couchbase
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="delivery",
            description=f"Shipment successfully delivered to {destination_location}",
            event_metadata={
                "location": destination_location,
                "delivery_status": "completed",
                "signature": f"SIG-{random.randint(10000, 99999)}"
            }
        )
        event_repo.create_event(event)
        
        logger.info(f"Completed final_delivery for shipment: {shipment_id}")
        
        return {
            "status": "success",
            "stage": "final_delivery",
            "location": destination_location,
            "timestamp": datetime.utcnow().isoformat(),
            "message": "Shipment delivered successfully"
        }
        
    except Exception as e:
        logger.error(f"Error in final_delivery for shipment {shipment_id}: {e}")
        raise


@activity.defn(name="emit_workflow_status")
async def emit_workflow_status(
    shipment_id: str, 
    stage: str, 
    status: str, 
    retry_count: int
) -> Dict[str, Any]:
    """
    Emit workflow status updates via SSE for real-time frontend updates.
    
    Args:
        shipment_id: The shipment ID
        stage: Current workflow stage
        status: Status (running, retrying, completed, failed, needs_human_intervention)
        retry_count: Number of retry attempts
        
    Returns:
        Confirmation of status emission
    """
    logger.info(f"Emitting workflow status for shipment {shipment_id}: stage={stage}, status={status}, retry_count={retry_count}")
    
    event_repo = EventRepository()
    broadcaster = get_event_broadcaster()
    
    try:
        # Create event in Couchbase
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="workflow_status",
            description=f"Workflow stage '{stage}' is {status}" + (f" (retry {retry_count})" if retry_count > 0 else ""),
            event_metadata={
                "stage": stage,
                "status": status,
                "retry_count": retry_count,
                "workflow_type": "shipment_tracking"
            }
        )
        created_event = event_repo.create_event(event)
        
        # Broadcast via SSE
        await broadcaster.broadcast_shipment_event(
            str(created_event.shipment_id),
            {
                "id": str(created_event.id),
                "shipment_id": str(created_event.shipment_id),
                "event_type": created_event.event_type,
                "description": created_event.description,
                "timestamp": created_event.timestamp.isoformat(),
                "metadata": created_event.event_metadata
            }
        )
        
        logger.info(f"Workflow status emitted successfully for shipment {shipment_id}")
        
        return {
            "status": "success",
            "message": "Workflow status emitted",
            "event_id": str(created_event.id)
        }
        
    except Exception as e:
        logger.error(f"Error emitting workflow status for shipment {shipment_id}: {e}")
        # Don't fail the workflow if status emission fails
        return {
            "status": "error",
            "message": str(e)
        }


@activity.defn(name="create_human_intervention_issue")
async def create_human_intervention_issue(
    shipment_id: str,
    stage: str,
    error_message: str
) -> Dict[str, Any]:
    """
    Create an issue requiring human intervention after max retries.
    
    Args:
        shipment_id: The shipment ID
        stage: The workflow stage that failed
        error_message: The error message from the failed activity
        
    Returns:
        Created issue information
    """
    logger.info(f"Creating human intervention issue for shipment {shipment_id} at stage {stage}")
    
    issue_repo = IssueRepository()
    event_repo = EventRepository()
    broadcaster = get_event_broadcaster()
    
    try:
        # Create an issue with human intervention options
        issue = Issue(
            shipment_id=UUID(shipment_id),
            type=IssueType.shipment_delay,
            description=f"Workflow stage '{stage}' failed after 3 retries. Human intervention required. Error: {error_message}",
            status=IssueStatus.escalated,
            resolution_options=[
                ResolutionOption(
                    id="call_supplier",
                    title="Call Supplier",
                    description="Contact the supplier directly to resolve the issue at the source",
                    cost=0.0,
                    estimated_time="2-4 hours"
                ),
                ResolutionOption(
                    id="call_customs",
                    title="Call Customs",
                    description="Contact customs authorities to expedite or clarify the shipment status",
                    cost=0.0,
                    estimated_time="1-3 business days"
                ),
                ResolutionOption(
                    id="autopay_extra",
                    title="Auto-pay Extra Fees",
                    description="Automatically pay additional fees or charges to resolve delays",
                    cost=750.0,
                    estimated_time="24 hours"
                ),
                ResolutionOption(
                    id="manual_resolution",
                    title="Manual Resolution",
                    description="Manually investigate and resolve the issue through custom actions",
                    cost=0.0,
                    estimated_time="Variable"
                )
            ]
        )
        created_issue = issue_repo.create_issue(issue)
        issue_id = str(created_issue.id)
        
        # Update shipment with issue flag
        shipment_repo = ShipmentRepository()
        shipment = shipment_repo.get_shipment(shipment_id)
        
        if shipment:
            # Ensure all timeline entries are properly serialized as dicts
            existing_timeline = [
                entry.model_dump(mode='json') if isinstance(entry, TimelineEvent) else entry
                for entry in shipment.timeline
            ]
            
            new_timeline_entry = TimelineEvent(
                stage=f"Escalated - {stage}",
                timestamp=datetime.utcnow(),
                location=shipment.current_location
            ).model_dump(mode='json')
            
            updates = {
                "has_issues": True,
                "status": Status.delayed.value,
                "timeline": existing_timeline + [new_timeline_entry]
            }
            shipment_repo.update_shipment(shipment_id, updates)
        
        # Create event for the escalation
        event = Event(
            shipment_id=UUID(shipment_id),
            event_type="workflow_escalated",
            description=f"Workflow escalated to human intervention at stage '{stage}'",
            event_metadata={
                "stage": stage,
                "issue_id": issue_id,
                "error_message": error_message,
                "retry_count": 3
            }
        )
        created_event = event_repo.create_event(event)
        
        # Broadcast via SSE
        await broadcaster.broadcast_shipment_event(
            shipment_id,
            {
                "id": str(created_event.id),
                "shipment_id": shipment_id,
                "event_type": created_event.event_type,
                "description": created_event.description,
                "timestamp": created_event.timestamp.isoformat(),
                "metadata": created_event.event_metadata
            }
        )
        
        # Start the issue resolution workflow
        try:
            from temporalio.client import Client
            import os
            
            temporal_host = os.getenv("TEMPORAL_HOST", "localhost:7233")
            temporal_namespace = os.getenv("TEMPORAL_NAMESPACE", "default")
            temporal_task_queue = os.getenv("TEMPORAL_TASK_QUEUE", "shipment-tracking")
            
            temp_client = await Client.connect(temporal_host, namespace=temporal_namespace)
            
            await temp_client.start_workflow(
                "IssueResolutionWorkflow",
                args=[issue_id, shipment_id],
                id=f"issue-resolution-{issue_id}",
                task_queue=temporal_task_queue,
            )
            
            logger.info(f"Started issue resolution workflow for issue {issue_id}")
            
        except Exception as e:
            logger.error(f"Failed to start issue resolution workflow: {e}")
        
        logger.info(f"Created human intervention issue {issue_id} for shipment {shipment_id}")
        
        return {
            "status": "success",
            "issue_id": issue_id,
            "message": "Human intervention issue created"
        }
        
    except Exception as e:
        logger.error(f"Error creating human intervention issue for shipment {shipment_id}: {e}")
        raise
